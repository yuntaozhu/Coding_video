#!/usr/bin/env python3
"""Run structural acting gates on compiled action_timeline.json.

Writes artifacts/cartoon/GATES.md. Does not render films.

Usage:
    uv run tools/cartoon_gates.py --project examples/cartoon-pack-smoke
    uv run tools/cartoon_gates.py --project examples/cartoon-pack-smoke --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.cartoon.gates import (
    check_action_timeline,
    check_placement,
    gates_markdown,
    look_still_frame,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit 1 when any finding status is fail",
    )
    args = parser.parse_args()

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    cartoon = project / "artifacts" / "cartoon"
    timeline_path = cartoon / "action_timeline.json"
    if not timeline_path.is_file():
        print(f"error: missing {timeline_path}", file=sys.stderr)
        print("hint: uv run tools/cartoon_compile.py --project …", file=sys.stderr)
        return 1

    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    findings = check_action_timeline(timeline)
    placement_path = cartoon / "placement.json"
    placement = None
    if placement_path.is_file():
        placement = json.loads(placement_path.read_text(encoding="utf-8"))
    findings.extend(check_placement(placement, timeline))
    look = look_still_frame(timeline)

    gates_path = cartoon / "GATES.md"
    gates_path.write_text(gates_markdown(findings), encoding="utf-8")

    look_path = cartoon / "look_still.json"
    look_path.write_text(json.dumps(look, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    fails = sum(1 for f in findings if f.get("status") == "fail")
    warns = sum(1 for f in findings if f.get("status") == "warn")
    summary = {
        "ok": fails == 0,
        "fails": fails,
        "warns": warns,
        "findings": findings,
        "look_still": look,
        "gates_md": str(gates_path),
        "film_regen_allowed": False,
    }

    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(f"cartoon_gates: {fails} fail, {warns} warn")
        print(f"  wrote {gates_path}")
        print(f"  look_still frame={look.get('frame')} beat={look.get('beat_id')}")
        print(f"  hint: {look.get('remotion_still')}")
        print("film_regen_allowed: false")

    if args.strict and fails:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
