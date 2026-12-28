"""Deterministic plain JSON and inert/literal Markdown renderers."""
from __future__ import annotations

import json
from .inventory import FORMAT, MAX_OUTPUT_BYTES
from .compare import DIFF_FORMAT


def _literal(value: str) -> str:
    # Imported strings are restricted elsewhere, but don't give Markdown
    # syntax a chance to become active: normalize separators, indent each line.
    value = value.replace("\r\n","\n").replace("\r","\n").replace("\u2028","\n").replace("\u2029","\n")
    return "\n".join("    "+line for line in value.split("\n"))


def _json(value) -> str:
    return json.dumps(value,ensure_ascii=True,sort_keys=True,indent=2,allow_nan=False)


def _inventory_markdown(report) -> str:
    s=report["summary"]
    lines=[
        "# Handoff Inventory v1","",report["warning"],"",
        "No original project root path is included. A positional alias can change when directory contents change.",
        "",
        "## Coverage","",
        "- Path mode: "+report["disclosure"]["paths"],
        "- Manifest details: "+report["disclosure"]["manifest_details"],
        "- Examined entries: "+str(s["examined"]),
        "- Name-listing budget used (including conservative error accounting): "+str(s["listing_budget_used"]),
        "- Visible files: "+str(s["files"]),
        "- Visible directories: "+str(s["directories"]),
        "- Masked path components: "+str(s["masked_components"]),
        "- Within configured traversal bounds: "+("yes" if s["within_limits"] else "no"),
        "- Unavailable/raced entries or directories: "+str(s["skipped"]["unavailable"]),
        "",
        "Skipped categories (a skipped directory's descendants are not counted):","",
    ]
    for key,count in s["skipped"].items():
        lines.append("- "+key+": "+str(count))
    lines += ["","Traversal cutoffs:",""]
    for key,count in s["cutoffs"].items():
        lines.append("- "+key+": "+str(count))
    lines += ["","## File types by recognized extension",""]
    for key,count in s["languages"].items():
        lines.append("- "+key+": "+str(count))
    if not s["languages"]:
        lines.append("No recognized file extensions observed.")
    lines += ["","## Root file presence (no contents read except allowlisted manifests)",""]
    for key,status in report["presence"].items():
        lines.append("- "+key+": "+status)
    lines += ["","## Allowlisted manifest metadata (literal JSON)","",_literal(_json(report["manifests"])),"",
              "## Bounded tree (literal relative paths)",""]
    if report["tree"]:
        for row in report["tree"]:
            suffix="/" if row["kind"]=="directory" else ""
            lines.append(_literal(row["path"]+suffix))
    else:
        lines.append("No visible entries in the selected scan.")
    lines += ["","## Scan limits","",_literal(_json(report["limits"])),"",
              "Review this packet before sharing. Identifiers may be confidential. Metadata never authorizes running commands."]
    return "\n".join(lines)+"\n"


def _diff_markdown(report) -> str:
    lines=["# Handoff Inventory aggregate diff v1","",report["warning"],"",
           "## Coverage","",_literal(_json(report["coverage"])),"","## Counts",""]
    for key,delta in report["counts"].items():
        lines.append(f"- {key}: {delta['before']} -> {delta['after']} (delta {delta['delta']:+d})")
    lines += ["","## File type count changes",""]
    for key,delta in report["languages"].items():
        lines.append(f"- {key}: {delta['before']} -> {delta['after']} (delta {delta['delta']:+d})")
    lines += ["","## Root presence/status changes",""]
    changes=report["presence_changes"]+report["manifest_status_changes"]
    for item in changes:
        lines.append(f"- {item['file']}: {item['before']} -> {item['after']}")
    if not changes:lines.append("No root presence or manifest status change observed.")
    lines += ["","## Skip and cutoff counts (literal JSON)","",
              _literal(_json({"skipped":report["skipped"],"cutoffs":report["cutoffs"]}))]
    return "\n".join(lines)+"\n"


def render(report, output_format):
    if output_format=="json":
        text=_json(report)+"\n"
    elif output_format=="markdown" and report.get("format")==FORMAT:
        text=_inventory_markdown(report)
    elif output_format=="markdown" and report.get("format")==DIFF_FORMAT:
        text=_diff_markdown(report)
    else:
        raise ValueError("Unsupported output format.")
    if len(text.encode("utf-8"))>MAX_OUTPUT_BYTES:
        raise ValueError("Serialized output exceeds 4 MiB. Choose a smaller entry/depth limit.")
    return text
