#!/usr/bin/env python3
"""Select a story flow and write artifacts/cartoon/story_flow.json.

Usage:
    uv run tools/cartoon_story_flow.py --list
    uv run tools/cartoon_story_flow.py --project examples/cartoon-pack-smoke --flow gag-short
    uv run tools/cartoon_story_flow.py --project … --flow odd-couple --apply --force
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.cartoon.story_flows import (
    flow_to_beat_plan,
    list_flows,
    select_flow,
    validate_flow_selection,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project")
    parser.add_argument("--flow", default="gag-short")
    parser.add_argument("--list", action="store_true")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Also write beat_plan.json from flow slots (needs --force if exists)",
    )
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if args.list:
        flows = list_flows()
        print(json.dumps({"flows": flows}, indent=2) if args.json else "\n".join(flows))
        return 0

    if not args.project:
        print("error: --project required (or use --list)", file=sys.stderr)
        return 1

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    cartoon = project / "artifacts" / "cartoon"
    cartoon.mkdir(parents=True, exist_ok=True)

    try:
        selection = select_flow(args.flow)
    except KeyError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    errors = validate_flow_selection(selection)
    if errors:
        print("flow INVALID:", *errors, sep="\n  ", file=sys.stderr)
        return 1

    out = cartoon / "story_flow.json"
    if out.exists() and not args.force:
        print(f"keep {out} (use --force to overwrite)")
    else:
        out.write_text(json.dumps(selection, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {out} ({selection['flow_id']}, {len(selection['slots'])} slots)")

    if args.apply:
        beat_path = cartoon / "beat_plan.json"
        if beat_path.exists() and not args.force:
            print(f"keep {beat_path} (use --force with --apply)")
        else:
            plan = flow_to_beat_plan(selection)
            beat_path.write_text(
                json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            print(f"wrote {beat_path} from flow {args.flow}")

    print("film_regen_allowed: false")
    if args.json:
        print(json.dumps(selection, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
