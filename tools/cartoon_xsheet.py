#!/usr/bin/env python3
"""Expand / validate cartoon xsheet JSON files.

Usage:
    uv run tools/cartoon_xsheet.py validate --project examples/cartoon-pack-smoke
    uv run tools/cartoon_xsheet.py expand --project examples/cartoon-pack-smoke --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.cartoon.xsheet_ops import expand_xsheet, validate_xsheet


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("validate", "expand"))
    parser.add_argument("--project", required=True)
    parser.add_argument("--step", type=int, default=2)
    parser.add_argument("--min-hold", type=int, default=2)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    xdir = project / "artifacts" / "cartoon" / "xsheets"
    if not xdir.is_dir():
        print(f"error: missing {xdir}", file=sys.stderr)
        return 1

    reports = []
    ok = True
    for path in sorted(xdir.glob("*.json")):
        sheet = json.loads(path.read_text(encoding="utf-8"))
        if args.command == "validate":
            rep = validate_xsheet(sheet, min_hold=args.min_hold)
        else:
            rep = expand_xsheet(sheet, step=args.step, min_hold=args.min_hold)
            out = xdir / f"{path.stem}.expanded.json"
            out.write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            rep["wrote"] = str(out)
        rep["file"] = path.name
        reports.append(rep)
        if rep.get("result") == "FAIL":
            ok = False

    summary = {"ok": ok, "command": args.command, "reports": reports, "film_regen_allowed": False}
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(f"cartoon_xsheet {args.command}: {'OK' if ok else 'FAIL'} ({len(reports)} sheets)")
        for r in reports:
            probs = r.get("problems") or []
            warns = r.get("warnings") or []
            print(f"  {r.get('file')}: {r.get('result')} problems={len(probs)} warnings={len(warns)}")
        print("film_regen_allowed: false")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
