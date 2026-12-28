"""Conservative filename and manifest-value projection rules, not a secret scanner."""
from __future__ import annotations

import re
from pathlib import PurePath

BUILTIN_IGNORES = {
    "node_modules", "dist", "build", "out", "target", "vendor", "coverage",
    "__pycache__", "venv", "env", "cache", "caches", "tmp", "temp", "logs",
    "packages-cache", "egg-info", "site-packages",
}
SENSITIVE_SUFFIXES = {
    ".pem", ".key", ".p12", ".pfx", ".crt", ".cer", ".der", ".jks",
    ".keystore", ".kdbx", ".gpg", ".asc", ".ovpn", ".kubeconfig", ".pub", ".ppk", ".p8",
    ".sqlite", ".sqlite3", ".db", ".log", ".zip", ".tar", ".gz", ".7z",
    ".rar", ".bz2", ".xz", ".backup", ".bak", ".dump",
}
SENSITIVE_EXACT = {
    "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "authorized_keys",
    "known_hosts", "netrc", "npmrc", "pypirc", "kubeconfig",
    "credentials", "secrets", "service-account", "config.local", "dockerconfigjson",
}
# Do not classify every use of ordinary words like "private" as secret; catch
# conventional secret labels and high-risk token-shaped strings. False
# positives intentionally skip names. This cannot recognize every secret.
SECRET_LABEL = re.compile(
    r"(?:^|[._@/\s-])(?:secrets?|credentials?|passwords?|passwd|tokens?|api[_-]?keys?|private[_-]?keys?|access[_-]?keys?|client[_-]?secrets?|service[_-]?accounts?|auth[_-]?tokens?)(?:$|[._@/\s-])",
    re.I,
)
SECRET_SHAPE = re.compile(
    r"(?:\bsk-[A-Za-z0-9_-]{12,}|\bgh[pousr]_[A-Za-z0-9_]{10,}|\bgithub_pat_[A-Za-z0-9_]{10,}|\bxox[baprs]-[A-Za-z0-9-]{10,}|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|\beyJ[A-Za-z0-9_-]{12,}|[A-Fa-f0-9]{24,}|[A-Za-z0-9]{32,})"
)
SAFE_COMPONENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._ -]{0,95}$")
NPM_NAME = re.compile(r"^(?:@[A-Za-z0-9][A-Za-z0-9._-]{0,63}/)?[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
PY_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
SCRIPT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9:._-]{0,63}$")
VERSION_TOKEN = re.compile(
    r"(?:~=|==|!=|>=|<=|>|<|\^|~|=)?(?:[vV]?\d{1,6}(?:\.(?:\d{1,6}|[xX*])){0,5}"
    r"(?:(?:[-.]?)(?:alpha|beta|preview|canary|post|dev|pre|rc|a|b)(?:[-.]?\d{1,6}){0,3})?|[xX*])",
    re.I,
)
VERSION_TAGS = {"*", "latest", "next"}
KNOWN_DIRS = {"src", "lib", "app", "apps", "packages", "tests", "test", "docs",
              "assets", "public", "scripts", "examples", "fixtures", "include",
              "config", "server", "client", "frontend", "backend", "components"}
PRESENCE_FILES = (
    "package.json", "pyproject.toml", "package-lock.json", "npm-shrinkwrap.json",
    "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb", "uv.lock",
    "poetry.lock", "pdm.lock", "Pipfile.lock", "requirements.txt",
    "Dockerfile", "Containerfile", "compose.yaml", "compose.yml",
    "docker-compose.yaml", "docker-compose.yml", "README", "README.md",
    "README.rst", "README.txt", "LICENSE", "LICENSE.md", "Makefile",
)
KNOWN_FILES = set(PRESENCE_FILES) | {"Cargo.toml", "Cargo.lock", "go.mod", "go.sum", "tsconfig.json", "CMakeLists.txt"}
LANGUAGES = {
    ".py": "Python", ".pyi": "Python", ".js": "JavaScript", ".mjs": "JavaScript",
    ".cjs": "JavaScript", ".jsx": "JavaScript", ".ts": "TypeScript",
    ".tsx": "TypeScript", ".go": "Go", ".rs": "Rust", ".java": "Java",
    ".kt": "Kotlin", ".kts": "Kotlin", ".cs": "C#", ".c": "C", ".h": "C/C++",
    ".cpp": "C++", ".cc": "C++", ".hpp": "C++", ".swift": "Swift", ".rb": "Ruby",
    ".php": "PHP", ".sh": "Shell", ".bash": "Shell", ".ps1": "PowerShell",
    ".sql": "SQL", ".html": "HTML", ".css": "CSS", ".scss": "SCSS", ".vue": "Vue",
    ".svelte": "Svelte", ".dart": "Dart", ".json": "JSON", ".yaml": "YAML",
    ".yml": "YAML", ".toml": "TOML", ".md": "Markdown", ".rst": "reStructuredText",
    ".txt": "Text", ".xml": "XML",
}


def secret_like(value: str) -> bool:
    return bool(SECRET_LABEL.search(value) or SECRET_SHAPE.search(value))


def ignore_reason(name: str) -> str | None:
    low = name.casefold()
    if low.startswith("."):
        return "hidden"
    if low in BUILTIN_IGNORES or low.endswith((".egg-info", ".dist-info")):
        return "generated_or_cache"
    # Backup archives/databases/certificates are skipped, not inspected.
    if low in SENSITIVE_EXACT or PurePath(low).suffix in SENSITIVE_SUFFIXES or secret_like(name):
        return "sensitive_name_or_type"
    if low.startswith(("config.local.", "config.secret.", "local.settings.", "settings.local.", "auth.")):
        return "sensitive_name_or_type"
    return None


def safe_identifier(value, pattern=NPM_NAME) -> str | None:
    if not isinstance(value, str) or len(value) > 128 or secret_like(value) or not pattern.fullmatch(value):
        return None
    return value


def safe_version(value) -> str | None:
    if not isinstance(value, str) or len(value) > 100 or secret_like(value):
        return None
    text = value.strip()
    if text in VERSION_TAGS:
        return text
    # Accept only a deliberately narrow numeric/range syntax. Never emit
    # arbitrary package tags, direct refs, local paths or URL/user info.
    if not text or any(char in text for char in "\r\n:/\\@%+\"'") or re.search(r"(?<!\|)\|(?!\|)", text):
        return None
    normalized = re.sub(r"([<>=!~^]+)[ \t]+", r"\1", text)
    if not re.fullmatch(r"[A-Za-z0-9.*^~<>=!|, \t-]+", normalized):
        return None
    parts = [part for part in re.split(r"[ \t,]+|\|\|", normalized) if part]
    if not parts or len(parts) > 16:
        return None
    for i, part in enumerate(parts):
        if part == "-" and 0 < i < len(parts)-1:
            continue
        if not VERSION_TOKEN.fullmatch(part):
            return None
    if not any(char.isdigit() for char in text) and text not in {"*", "x", "X"}:
        return None
    return text


def path_component(name: str, kind: str, ordinal: int, show_paths: bool) -> tuple[str, bool]:
    known = KNOWN_DIRS if kind == "directory" else KNOWN_FILES
    if name in known:
        return name, False
    if show_paths and SAFE_COMPONENT.fullmatch(name) and not secret_like(name) and not name.endswith((" ", ".")):
        return name, False
    suffix = PurePath(name).suffix.casefold()
    extension = suffix if kind == "file" and suffix in LANGUAGES else ""
    return (f"[folder-{ordinal:04d}]" if kind == "directory" else f"[file-{ordinal:04d}]{extension}"), True


def language_for(name: str) -> str | None:
    return LANGUAGES.get(PurePath(name).suffix.casefold())
