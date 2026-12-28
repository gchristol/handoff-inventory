"""Allowlisted projection of two known root manifests; everything else presence only."""
from __future__ import annotations

import json
import re
import stat
import tomllib

from .policy import PRESENCE_FILES, PY_NAME, SCRIPT_NAME, safe_identifier, safe_version
from .safefs import Directory, UnsafePath, TooLarge, is_link_or_reparse

MANIFEST_BYTES = 256 * 1024
DETAIL_LIMIT = 128
PACKAGE_GROUPS = ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies")
# PEP 508 subset: retain name and conservative numeric specifier only.
PY_DEP = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]{0,127})(?![A-Za-z0-9._-])(?:\[[^\]\r\n]{0,256}\])?(.*)$")


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(_):
    raise ValueError("Non-JSON constant")


def _probe(directory: Directory, name: str):
    try:
        st = directory.lstat(name)
    except FileNotFoundError:
        return "absent", None
    except (OSError, UnsafePath):
        return "unavailable", None
    if is_link_or_reparse(st) or not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_dev != directory.device:
        return "unsafe", None
    return "present", st


def _load(directory: Directory, name: str, status: str, st):
    if status != "present":
        return status, None
    try:
        data = directory.read_regular(name, st, MANIFEST_BYTES).decode("utf-8", errors="strict")
        if name == "package.json":
            obj = json.loads(data, object_pairs_hook=_unique_pairs, parse_constant=_reject_constant)
        else:
            obj = tomllib.loads(data)
        if not isinstance(obj, dict):
            return "unsupported", None
        return "parsed", obj
    except TooLarge:
        return "too_large", None
    except (UnsafePath, OSError):
        return "unsafe", None
    except (ValueError, UnicodeError, RecursionError, OverflowError):
        return "invalid", None


def _package_group(raw, counts_only):
    if not isinstance(raw, dict):
        return {"total": 0, "items": [], "omitted_identifiers": 0, "omitted_versions": 0,
                "truncated": False, "supported": raw is None}
    total = len(raw)
    # At most DETAIL_LIMIT items are inspected/projected; counts are the exact
    # collection length, not a promise of package validity.
    items, invalid_names, invalid_versions = [], 0, 0
    for name in sorted(raw)[:DETAIL_LIMIT]:
        safe = safe_identifier(name)
        if safe is None:
            invalid_names += 1
            continue
        version = safe_version(raw[name])
        if version is None:
            invalid_versions += 1
        if not counts_only:
            items.append({"name": safe, "version": version})
    return {"total": total, "items": items, "omitted_identifiers": invalid_names,
            "omitted_versions": invalid_versions, "truncated": total > DETAIL_LIMIT, "supported": True}


def _package(obj, counts_only):
    result = {"status": "parsed"}
    if not counts_only:
        result["name"] = safe_identifier(obj.get("name"))
        result["version"] = safe_version(obj.get("version"))
    scripts = obj.get("scripts")
    if isinstance(scripts, dict):
        names = [name for name in sorted(scripts)[:DETAIL_LIMIT] if safe_identifier(name, SCRIPT_NAME) is not None]
        result["scripts"] = {"total": len(scripts), "names": [] if counts_only else names,
                             "omitted_identifiers": min(len(scripts), DETAIL_LIMIT)-len(names),
                             "truncated": len(scripts)>DETAIL_LIMIT, "supported": True}
    else:
        result["scripts"] = {"total":0,"names":[],"omitted_identifiers":0,"truncated":False,"supported":scripts is None}
    result["dependencies"] = {key:_package_group(obj.get(key), counts_only) for key in PACKAGE_GROUPS}
    return result


def _python_dep(raw):
    if not isinstance(raw, str) or len(raw) > 2048 or "\n" in raw or "\r" in raw:
        return None
    match = PY_DEP.fullmatch(raw)
    if not match:
        return None
    name = safe_identifier(match[1], PY_NAME)
    if not name:
        return None
    rest = match[2].strip()
    specifier, marker, _ = rest.partition(";")
    specifier = specifier.strip()
    if specifier.startswith("(") and specifier.endswith(")"):
        specifier = specifier[1:-1].strip()
    version = safe_version(specifier) if specifier else None
    return {"name":name,"version":version,"conditional":bool(marker)}, bool(specifier and version is None)


def _python_group(raw, counts_only):
    if not isinstance(raw, list):
        return {"total":0,"items":[],"omitted_identifiers":0,"omitted_versions":0,
                "truncated":False,"supported":raw is None}
    items, invalid_names, invalid_versions = [],0,0
    # Deterministic for a given manifest; preserve declared order.
    for dependency in raw[:DETAIL_LIMIT]:
        parsed = _python_dep(dependency)
        if not parsed:
            invalid_names += 1
            continue
        item, invalid_version = parsed
        invalid_versions += int(invalid_version)
        if not counts_only:
            items.append(item)
    return {"total":len(raw),"items":items,"omitted_identifiers":invalid_names,
            "omitted_versions":invalid_versions,"truncated":len(raw)>DETAIL_LIMIT,"supported":True}


def _python_optional(raw, counts_only):
    if not isinstance(raw, dict):
        return _python_group(None if raw is None else raw, counts_only)
    subset, total, valid = [], 0, True
    for key in sorted(raw):
        group = raw[key]
        if not isinstance(group, list):
            valid = False
            continue
        total += len(group)
        if len(subset) < DETAIL_LIMIT:
            subset.extend(group[:DETAIL_LIMIT-len(subset)])
    result = _python_group(subset, counts_only)
    result["total"] = total
    result["truncated"] = total > DETAIL_LIMIT
    result["supported"] = valid
    # Group names intentionally omitted.
    return result


def _pyproject(obj, counts_only):
    project = obj.get("project")
    if not isinstance(project, dict):
        return {"status":"unsupported"}
    result = {"status":"parsed"}
    if not counts_only:
        result["name"] = safe_identifier(project.get("name"), PY_NAME)
        result["requires_python"] = safe_version(project.get("requires-python"))
    result["dependencies"] = _python_group(project.get("dependencies"), counts_only)
    result["optional_dependencies"] = _python_optional(project.get("optional-dependencies"), counts_only)
    return result


def project_manifests(directory: Directory, counts_only: bool):
    probes = {name:_probe(directory,name) for name in PRESENCE_FILES}
    presence = {name:status for name,(status,_) in probes.items()}
    manifests = {}
    for name in ("package.json", "pyproject.toml"):
        status, obj = _load(directory,name,*probes[name])
        if status != "parsed":
            manifests[name] = {"status":status}
        elif name == "package.json":
            manifests[name] = _package(obj, counts_only)
        else:
            manifests[name] = _pyproject(obj, counts_only)
    return presence, manifests
