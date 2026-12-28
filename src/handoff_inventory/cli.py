"""CLI: explicit inputs, stdout only, no subprocesses or network."""
from __future__ import annotations
import argparse
import sys
from . import __version__
from .inventory import ScanOptions, scan
from .compare import compare, load_inventory
from .render import render
from .safefs import UnsafePath


def parser():
    root=argparse.ArgumentParser(prog="handoff-inventory",
        description="Local-only project inventory, not a source-code dump or progress report.")
    root.add_argument("--version",action="version",version=f"Handoff Inventory {__version__}")
    sub=root.add_subparsers(dest="command",required=True)
    p=sub.add_parser("scan",help="Inventory the explicitly selected local project directory")
    p.add_argument("directory",help="Local directory; filesystem-root and symlink ancestors refused")
    p.add_argument("--format",choices=("markdown","json"),default="markdown")
    p.add_argument("--max-depth",type=int,default=8,help="Visible path depth, 1–20 (default 8)")
    p.add_argument("--max-entries",type=int,default=5000,help="Examined entries, 1–20000 (default 5000)")
    disclosure=p.add_mutually_exclusive_group()
    disclosure.add_argument("--show-paths",action="store_true",help="Opt in to safe-shaped relative names after manual review")
    disclosure.add_argument("--counts-only",action="store_true",help="Omit manifest names/versions, retain masked tree and counts")
    d=sub.add_parser("diff",help="Compare aggregate facts in two selected inventory JSONs")
    d.add_argument("before")
    d.add_argument("after")
    d.add_argument("--format",choices=("markdown","json"),default="markdown")
    return root


def main(argv=None):
    args=parser().parse_args(argv)
    try:
        if args.command=="scan":
            report=scan(args.directory,ScanOptions(args.max_entries,args.max_depth,args.show_paths,args.counts_only))
        else:
            report=compare(load_inventory(args.before),load_inventory(args.after))
        text=render(report,args.format)
        if hasattr(sys.stdout,"buffer"):
            sys.stdout.buffer.write(text.encode("utf-8"))
        else:
            sys.stdout.write(text)
        return 0
    except BrokenPipeError:
        return 1
    except (UnsafePath,ValueError) as error:
        print("error: "+str(error),file=sys.stderr)
        return 2
    except (OSError,UnicodeError,RecursionError,OverflowError):
        print("error: Selected local input is unavailable or cannot be safely processed.",file=sys.stderr)
        return 2
