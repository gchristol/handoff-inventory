"""Read-only, bounded filesystem primitives. No source paths in error messages."""
from __future__ import annotations

import os
import stat
from contextlib import contextmanager, ExitStack
from pathlib import Path


class UnsafePath(ValueError):
    """Unsafe, ambiguous or unavailable selected path."""


class TooLarge(ValueError):
    """Selected regular file exceeds its explicit byte cap."""


def is_link_or_reparse(st: os.stat_result) -> bool:
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400)


def _same_object(a: os.stat_result, b: os.stat_result) -> bool:
    return bool(a.st_ino and b.st_ino) and (a.st_dev, a.st_ino, stat.S_IFMT(a.st_mode)) == (
        b.st_dev, b.st_ino, stat.S_IFMT(b.st_mode)
    )


def _component(name: str) -> None:
    if not name or name in {".", ".."} or "/" in name or "\\" in name or "\0" in name:
        raise UnsafePath("An unsafe path component was rejected.")
    if os.name == "nt" and (":" in name or name.endswith((" ", "."))):
        raise UnsafePath("An unsafe Windows path component was rejected.")


def _absolute_directory(path: os.PathLike | str) -> Path:
    raw = os.fspath(path)
    if not isinstance(raw, str) or not raw or "\0" in raw:
        raise UnsafePath("Select an explicit local directory.")
    p = Path(raw)
    if ".." in p.parts:
        raise UnsafePath("Parent-directory components are not accepted.")
    if os.name == "nt" and (raw.startswith(("\\\\", "//")) or (p.drive and not p.is_absolute())):
        raise UnsafePath("Network, device and drive-relative paths are not supported.")
    absolute = Path(os.path.abspath(raw))
    if absolute == absolute.parent:
        raise UnsafePath("Scanning an entire filesystem or drive root is not supported.")
    return absolute


if os.name == "nt":
    # The Windows path API checks each final component using
    # FILE_FLAG_OPEN_REPARSE_POINT. Directory handles are held without
    # FILE_SHARE_DELETE during access; this is not a sandbox against hostile
    # concurrent filesystem mutation.
    import ctypes
    import msvcrt
    from ctypes import wintypes

    _kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    _kernel.CreateFileW.restype = wintypes.HANDLE
    _kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel.CloseHandle.restype = wintypes.BOOL
    _kernel.GetDriveTypeW.argtypes = [wintypes.LPCWSTR]
    _kernel.GetDriveTypeW.restype = wintypes.UINT

    class _ByHandleInfo(ctypes.Structure):
        _fields_ = [
            ("attributes", wintypes.DWORD),
            ("creation", wintypes.FILETIME),
            ("access", wintypes.FILETIME),
            ("modified", wintypes.FILETIME),
            ("volume", wintypes.DWORD),
            ("size_high", wintypes.DWORD),
            ("size_low", wintypes.DWORD),
            ("links", wintypes.DWORD),
            ("index_high", wintypes.DWORD),
            ("index_low", wintypes.DWORD),
        ]

    _kernel.GetFileInformationByHandle.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ByHandleInfo)]
    _kernel.GetFileInformationByHandle.restype = wintypes.BOOL
    _INVALID_HANDLE = ctypes.c_void_p(-1).value

    def _win_info(handle: int) -> _ByHandleInfo:
        info = _ByHandleInfo()
        if not _kernel.GetFileInformationByHandle(handle, ctypes.byref(info)):
            raise UnsafePath("Windows file attributes could not be verified.")
        if info.attributes & 0x400:
            raise UnsafePath("A Windows reparse point was rejected.")
        return info

    def _win_open(path: Path, directory: bool) -> int:
        # 0x00200000 = OPEN_REPARSE_POINT; 0x02000000 = BACKUP_SEMANTICS.
        flags = 0x00200000 | (0x02000000 if directory else 0)
        desired = 0 if directory else 0x80000000  # GENERIC_READ only for allowlisted regular files
        share = 0x1 | (0x2 if directory else 0)  # no FILE_SHARE_DELETE; files also deny writes
        handle = _kernel.CreateFileW(str(path), desired, share, None, 3, flags, None)
        if handle is None or handle == _INVALID_HANDLE:
            raise UnsafePath("A Windows filesystem object could not be safely opened.")
        try:
            info = _win_info(handle)
            if bool(info.attributes & 0x10) != directory:
                raise UnsafePath("Windows filesystem object changed type.")
            if not directory and info.links != 1:
                raise UnsafePath("Hardlinked files are not read.")
            return handle
        except BaseException:
            _kernel.CloseHandle(handle)
            raise


class Directory:
    """A validated directory handle, used without following child links."""

    def __init__(self, path: Path, descriptor=None, win_handle=None, observed=None):
        self.path = path  # internal only, never exported
        self.fd = descriptor
        self.win_handle = win_handle
        self.observed = observed

    def _validate(self):
        if self.fd is not None:
            st = os.fstat(self.fd)
            if not stat.S_ISDIR(st.st_mode):
                raise UnsafePath("Opened directory changed type.")
            return st
        if os.name != "nt" or self.win_handle is None:
            raise UnsafePath("Safe directory access is not available on this platform.")
        _win_info(self.win_handle)
        st = os.lstat(self.path)
        if is_link_or_reparse(st) or not stat.S_ISDIR(st.st_mode) or not _same_object(st, self.observed):
            raise UnsafePath("A Windows directory changed during inspection.")
        return st

    @property
    def device(self):
        return self._validate().st_dev

    def names(self, cap: int) -> list[str] | None:
        """Return sorted immediate names, or None if cap exceeded (no random sample)."""
        self._validate()
        source = self.fd if self.fd is not None else self.path
        names = []
        with os.scandir(source) as iterator:
            for entry in iterator:
                if len(names) == cap:
                    return None
                names.append(entry.name)
        self._validate()
        return sorted(names, key=lambda n: (n.casefold(), n))

    def lstat(self, name: str) -> os.stat_result:
        _component(name)
        self._validate()
        if self.fd is not None:
            return os.stat(name, dir_fd=self.fd, follow_symlinks=False)
        return os.lstat(self.path / name)

    @contextmanager
    def child(self, name: str, expected: os.stat_result):
        _component(name)
        self._validate()
        if is_link_or_reparse(expected) or not stat.S_ISDIR(expected.st_mode):
            raise UnsafePath("Unsafe child directory.")
        if self.fd is not None:
            flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
            fd = os.open(name, flags, dir_fd=self.fd)
            try:
                observed = os.fstat(fd)
                if not _same_object(expected, observed):
                    raise UnsafePath("A child directory changed during inspection.")
                yield Directory(self.path / name, descriptor=fd, observed=observed)
            finally:
                os.close(fd)
        else:
            path = self.path / name
            handle = _win_open(path, directory=True)
            try:
                st = os.lstat(path)
                if is_link_or_reparse(st) or not _same_object(expected, st):
                    raise UnsafePath("A child directory changed during inspection.")
                yield Directory(path, win_handle=handle, observed=st)
            finally:
                _kernel.CloseHandle(handle)

    def read_regular(self, name: str, expected: os.stat_result, limit: int) -> bytes:
        """Read at most limit+1 bytes after validating exact regular file identity."""
        _component(name)
        self._validate()
        if is_link_or_reparse(expected) or not stat.S_ISREG(expected.st_mode) or expected.st_nlink != 1:
            raise UnsafePath("Only nonlinked regular files can be read.")
        if expected.st_size > limit:
            raise TooLarge("File exceeds the manifest byte limit.")
        if self.fd is not None:
            flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0)
            fd = os.open(name, flags, dir_fd=self.fd)
        else:
            handle = _win_open(self.path / name, directory=False)
            try:
                fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
            except BaseException:
                _kernel.CloseHandle(handle)
                raise
        try:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not _same_object(before, expected):
                raise UnsafePath("A file changed during inspection.")
            if before.st_size > limit:
                raise TooLarge("File exceeds the manifest byte limit.")
            with os.fdopen(fd, "rb", closefd=False) as stream:
                content = stream.read(limit + 1)
            after = os.fstat(fd)
            if not _same_object(before, after) or after.st_nlink != 1 or (
                before.st_size, before.st_mtime_ns, before.st_ctime_ns
            ) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
                raise UnsafePath("A file changed while being inspected.")
            if len(content) > limit:
                raise TooLarge("File exceeds the manifest byte limit.")
            return content
        finally:
            os.close(fd)


@contextmanager
def open_root(path: os.PathLike | str):
    absolute = _absolute_directory(path)
    if os.name == "nt":
        if _kernel.GetDriveTypeW(absolute.anchor) not in {2, 3, 6}:
            raise UnsafePath("Only local Windows drives are supported.")
        # Lock ancestor handles from the verified local drive to the root.
        with ExitStack() as stack:
            current = Path(absolute.anchor)
            for component in absolute.parts[1:]:
                _component(component)
                current = current / component
                try:
                    st = os.lstat(current)
                    if is_link_or_reparse(st) or not stat.S_ISDIR(st.st_mode):
                        raise UnsafePath("A linked or non-directory root component was rejected.")
                    handle = _win_open(current, directory=True)
                    stack.callback(_kernel.CloseHandle, handle)
                    observed = os.lstat(current)
                    if is_link_or_reparse(observed) or not _same_object(st, observed):
                        raise UnsafePath("A root component changed during inspection.")
                except OSError as error:
                    raise UnsafePath("The selected directory is unavailable or unsafe.") from None
            yield Directory(current, win_handle=handle, observed=observed)
    else:
        if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY") or os.scandir not in os.supports_fd:
            raise UnsafePath("Safe descriptor-relative directory access is unavailable.")
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
        fd = os.open(absolute.anchor, flags)
        try:
            for component in absolute.parts[1:]:
                _component(component)
                new_fd = os.open(component, flags, dir_fd=fd)
                os.close(fd)
                fd = new_fd
        except OSError:
            os.close(fd)
            raise UnsafePath("The selected directory is unavailable or unsafe.") from None
        except BaseException:
            os.close(fd)
            raise
        try:
            yield Directory(absolute, descriptor=fd, observed=os.fstat(fd))
        finally:
            os.close(fd)


def read_selected_regular(path: os.PathLike | str, limit: int) -> bytes:
    raw = Path(path)
    if ".." in raw.parts or not raw.name:
        raise UnsafePath("Select an explicit local manifest file.")
    absolute = Path(os.path.abspath(os.fspath(raw)))
    with open_root(absolute.parent) as parent:
        st = parent.lstat(absolute.name)
        return parent.read_regular(absolute.name, st, limit)
