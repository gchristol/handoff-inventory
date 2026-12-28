"""Compare bounded aggregate facts, never re-emit input paths, names or contents."""
from __future__ import annotations
import json
from pathlib import Path
from .inventory import FORMAT, VERSION, MAX_ENTRIES, MAX_DEPTH, MAX_DIR_ENTRIES, MAX_NAME_OBSERVATIONS, MAX_OUTPUT_BYTES, SKIP_REASONS, CUTOFF_REASONS
from .policy import LANGUAGES, PRESENCE_FILES
from .safefs import read_selected_regular, UnsafePath, TooLarge
from .manifests import _unique_pairs, _reject_constant

COUNT_KEYS = ("examined", "listing_budget_used", "files", "directories", "masked_components")
PRESENCE_STATES = {"present","absent","unsafe","unavailable"}
MANIFEST_STATES = PRESENCE_STATES | {"parsed","invalid","unsupported","too_large"}
LANGUAGE_NAMES = set(LANGUAGES.values())
DIFF_FORMAT = "handoff-inventory-diff"


def _integer(value, minimum=0, maximum=MAX_ENTRIES):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError("Inventory contains an invalid bounded numeric field.")
    return value


def _map(value):
    if not isinstance(value, dict):
        raise ValueError("Inventory contains an unsupported structure.")
    return value


def _enum(value, allowed):
    if not isinstance(value, str) or value not in allowed:
        raise ValueError("Inventory contains an invalid categorical field.")
    return value


def _validate(value):
    data = _map(value)
    if data.get("format") != FORMAT or type(data.get("version")) is not int or data["version"] != VERSION:
        raise ValueError("Only version 1 Handoff Inventory JSON snapshots can be compared.")
    summary = _map(data.get("summary"))
    counts = {key:_integer(summary.get(key),maximum=MAX_NAME_OBSERVATIONS if key=="listing_budget_used" else MAX_ENTRIES) for key in COUNT_KEYS}
    if counts["files"] + counts["directories"] > counts["examined"] or counts["masked_components"] > counts["files"] + counts["directories"] or counts["examined"]>counts["listing_budget_used"]:
        raise ValueError("Inventory counts are inconsistent.")
    tree = data.get("tree")
    if not isinstance(tree,list) or len(tree)!=counts["files"]+counts["directories"]:
        raise ValueError("Inventory tree count is inconsistent.")
    langs = _map(summary.get("languages"))
    if any(key not in LANGUAGE_NAMES for key in langs):
        raise ValueError("Inventory contains an unknown language category.")
    languages = {key:_integer(value) for key,value in langs.items()}
    if sum(languages.values()) > counts["files"]:
        raise ValueError("Inventory language counts are inconsistent.")
    skip = _map(summary.get("skipped"))
    skipped = {key:_integer(skip.get(key),maximum=MAX_ENTRIES*2+1) for key in SKIP_REASONS}
    cuts = _map(summary.get("cutoffs"))
    cutoffs = {key:_integer(cuts.get(key),maximum=MAX_ENTRIES+1) for key in CUTOFF_REASONS}
    within = summary.get("within_limits")
    if type(within) is not bool or within != (not any(cutoffs.values())):
        raise ValueError("Inventory coverage flag is inconsistent.")
    presence_map = _map(data.get("presence"))
    presence = {key:_enum(presence_map.get(key),PRESENCE_STATES) for key in PRESENCE_FILES}
    manifests_map = _map(data.get("manifests"))
    manifests = {
        name:_enum(_map(manifests_map.get(name)).get("status"),MANIFEST_STATES)
        for name in ("package.json","pyproject.toml")
    }
    limits_map = _map(data.get("limits"))
    limits = {
        "max_depth":_integer(limits_map.get("max_depth"),1,MAX_DEPTH),
        "max_entries":_integer(limits_map.get("max_entries"),1,MAX_ENTRIES),
        "max_directory_entries":_integer(limits_map.get("max_directory_entries"),1,MAX_DIR_ENTRIES),
        "max_name_observations":_integer(limits_map.get("max_name_observations"),1,MAX_NAME_OBSERVATIONS),
    }
    if counts["examined"]>limits["max_entries"] or counts["listing_budget_used"]>limits["max_name_observations"]:
        raise ValueError("Inventory exceeded its stated entry limit.")
    return {"counts":counts,"languages":languages,"skipped":skipped,"cutoffs":cutoffs,
            "within_limits":within,"presence":presence,"manifests":manifests,"limits":limits}


def load_inventory(path):
    if Path(path).suffix.casefold()!=".json":
        raise ValueError("Select a JSON inventory file for comparison.")
    try:
        raw = read_selected_regular(path,MAX_OUTPUT_BYTES)
        data = json.loads(raw.decode("utf-8"),object_pairs_hook=_unique_pairs,parse_constant=_reject_constant)
        _validate(data)
        return data
    except (OSError,UnsafePath,TooLarge):
        raise ValueError("A selected inventory file is unavailable, linked, unsafe or oversized.") from None
    except (UnicodeError,RecursionError,OverflowError):
        raise ValueError("A selected inventory file is malformed or too complex.") from None
    except ValueError:
        # JSON parser errors and validation errors can quote raw values;
        # avoid propagating any arbitrary input or paths.
        raise ValueError("A selected inventory is not valid version 1 inventory JSON.") from None


def _delta(before,after):
    return {"before":before,"after":after,"delta":after-before}


def compare(before,after):
    old,new = _validate(before),_validate(after)
    return {
        "format":DIFF_FORMAT,"version":VERSION,
        "warning":("Aggregate differences in observed inventory facts only, not proof of changes to code, "
                   "git status, project readiness or progress. Alias paths are not compared. "
                   "Different limits or skipped/unavailable entries can account for differences."),
        "coverage":{"same_limits":old["limits"]==new["limits"],
                    "before_within_limits":old["within_limits"],"after_within_limits":new["within_limits"],
                    "before_unavailable":old["skipped"]["unavailable"],"after_unavailable":new["skipped"]["unavailable"]},
        "counts":{key:_delta(old["counts"][key],new["counts"][key]) for key in COUNT_KEYS},
        "languages":{key:_delta(old["languages"].get(key,0),new["languages"].get(key,0))
                     for key in sorted(set(old["languages"]) | set(new["languages"]))},
        "skipped":{key:_delta(old["skipped"][key],new["skipped"][key]) for key in SKIP_REASONS},
        "cutoffs":{key:_delta(old["cutoffs"][key],new["cutoffs"][key]) for key in CUTOFF_REASONS},
        "presence_changes":[{"file":key,"before":old["presence"][key],"after":new["presence"][key]}
                            for key in PRESENCE_FILES if old["presence"][key]!=new["presence"][key]],
        "manifest_status_changes":[{"file":key,"before":old["manifests"][key],"after":new["manifests"][key]}
                                  for key in ("package.json","pyproject.toml") if old["manifests"][key]!=new["manifests"][key]],
    }
