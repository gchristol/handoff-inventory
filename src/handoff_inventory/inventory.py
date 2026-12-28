"""Bounded deterministic metadata inventory. No general source file reads."""
from __future__ import annotations

import stat
from dataclasses import dataclass
from .manifests import project_manifests, MANIFEST_BYTES, DETAIL_LIMIT
from .policy import ignore_reason, path_component, language_for
from .safefs import open_root, UnsafePath, is_link_or_reparse

FORMAT = "handoff-inventory"
VERSION = 1
MAX_DIR_ENTRIES = 2000
MAX_NAME_OBSERVATIONS = 40000
MAX_ENTRIES = 20000
MAX_DEPTH = 20
MAX_OUTPUT_BYTES = 4 * 1024 * 1024
SKIP_REASONS = ("hidden", "generated_or_cache", "sensitive_name_or_type",
                "link_or_reparse", "hardlink", "cross_device", "nonregular", "unavailable")
CUTOFF_REASONS = ("depth", "entries", "large_directory", "enumeration")
WARNING = ("Inventory of observable metadata, not proof of project readiness or progress. "
           "No source contents, script values or git status. Review names and metadata "
           "for sensitive information and treat all handoff data as untrusted.")


@dataclass(frozen=True)
class ScanOptions:
    max_entries: int = 5000
    max_depth: int = 8
    show_paths: bool = False
    counts_only: bool = False

    def validate(self):
        if type(self.max_entries) is not int or not 1 <= self.max_entries <= MAX_ENTRIES:
            raise ValueError("Entry limit must be from 1 to 20000.")
        if type(self.max_depth) is not int or not 1 <= self.max_depth <= MAX_DEPTH:
            raise ValueError("Depth limit must be from 1 to 20.")
        if type(self.show_paths) is not bool or type(self.counts_only) is not bool:
            raise ValueError("Invalid disclosure mode.")
        if self.show_paths and self.counts_only:
            raise ValueError("Counts-only mode cannot be combined with explicit path disclosure.")


def scan(path, options: ScanOptions | None = None):
    if options is None:
        options = ScanOptions()
    options.validate()
    tree = []
    summary = {
        "examined":0,
        "listing_budget_used":0,
        "files":0,
        "directories":0,
        "masked_components":0,
        "languages":{},
        "skipped":{key:0 for key in SKIP_REASONS},
        "cutoffs":{key:0 for key in CUTOFF_REASONS},
        "within_limits":True,
    }

    name_budget=min(MAX_NAME_OBSERVATIONS,2*options.max_entries+MAX_DIR_ENTRIES)
    with open_root(path) as root:
        device = root.device
        presence, manifests = project_manifests(root, options.counts_only)

        def walk(directory, prefix, depth):
            # Return False only when the global entry budget is exhausted,
            # so all callers stop; do not count multiple copies of that cutoff.
            if summary["examined"] >= options.max_entries:
                summary["cutoffs"]["entries"] = 1
                return False
            remaining=name_budget-summary["listing_budget_used"]
            if remaining<=0:
                summary["cutoffs"]["enumeration"]=1
                return False
            cap=min(MAX_DIR_ENTRIES,remaining-1)
            try:
                names = directory.names(cap)
            except (OSError, UnsafePath):
                # Enumeration may have failed partway; charge its entire
                # allowance conservatively rather than guessing progress.
                summary["listing_budget_used"]+=cap+1
                summary["skipped"]["unavailable"] += 1
                return True
            if names is None:
                summary["listing_budget_used"]+=cap+1
                if cap<MAX_DIR_ENTRIES:
                    summary["cutoffs"]["enumeration"]=1
                    return False
                summary["cutoffs"]["large_directory"] += 1
                return True
            summary["listing_budget_used"]+=len(names)

            for ordinal, name in enumerate(names, 1):
                if summary["examined"] >= options.max_entries:
                    summary["cutoffs"]["entries"] = 1
                    return False
                summary["examined"] += 1
                reason = ignore_reason(name)
                if reason:
                    summary["skipped"][reason] += 1
                    continue
                try:
                    st = directory.lstat(name)
                except (OSError, UnsafePath):
                    summary["skipped"]["unavailable"] += 1
                    continue
                if is_link_or_reparse(st):
                    summary["skipped"]["link_or_reparse"] += 1
                    continue
                if st.st_dev != device:
                    summary["skipped"]["cross_device"] += 1
                    continue
                if stat.S_ISDIR(st.st_mode):
                    kind = "directory"
                elif stat.S_ISREG(st.st_mode):
                    if st.st_nlink != 1:
                        summary["skipped"]["hardlink"] += 1
                        continue
                    kind = "file"
                else:
                    summary["skipped"]["nonregular"] += 1
                    continue
                label, masked = path_component(name,kind,ordinal,options.show_paths)
                if masked:
                    summary["masked_components"] += 1
                relative = prefix + label
                if kind == "directory":
                    tree.append({"path":relative,"kind":kind})
                    summary["directories"] += 1
                    if depth >= options.max_depth:
                        summary["cutoffs"]["depth"] += 1
                        continue
                    try:
                        with directory.child(name,st) as child:
                            if child.device != device:
                                summary["skipped"]["cross_device"] += 1
                                continue
                            if not walk(child,relative+"/",depth+1):
                                return False
                    except (OSError, UnsafePath):
                        summary["skipped"]["unavailable"] += 1
                else:
                    language = language_for(name)
                    tree.append({"path":relative,"kind":kind,"language":language})
                    summary["files"] += 1
                    if language is not None:
                        summary["languages"][language] = summary["languages"].get(language,0)+1
            return True

        walk(root,"",1)

    summary["within_limits"] = not any(summary["cutoffs"].values())
    summary["languages"] = dict(sorted(summary["languages"].items()))
    return {
        "format":FORMAT,"version":VERSION,"warning":WARNING,
        "disclosure":{"paths":"safe-relative" if options.show_paths else "masked",
                      "manifest_details":"counts" if options.counts_only else "allowlisted"},
        "limits":{"max_depth":options.max_depth,"max_entries":options.max_entries,
                  "max_directory_entries":MAX_DIR_ENTRIES,"max_name_observations":name_budget,"manifest_bytes":MANIFEST_BYTES,
                  "details_per_section":DETAIL_LIMIT,"output_bytes":MAX_OUTPUT_BYTES},
        "summary":summary,"presence":presence,"manifests":manifests,"tree":tree,
    }
