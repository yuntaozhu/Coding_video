#!/usr/bin/env python3
"""Draft pose_library.json from rig_plan (+ optional timeline pose ids).

Does not render films.

Usage:
    uv run tools/cartoon_pose_draft.py --project examples/cartoon-pack-smoke
    uv run tools/cartoon_pose_draft.py --project examples/cartoon-pack-smoke --force
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.cartoon.pose_draft import draft_pose_library, poses_needed_by_timeline


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    cartoon = project / "artifacts" / "cartoon"
    rig_path = cartoon / "rig_plan.json"
    if not rig_path.is_file():
        print(f"error: missing {rig_path}", file=sys.stderr)
        return 1

    rig = json.loads(rig_path.read_text(encoding="utf-8"))
    extra: list[str] = []
    timeline_path = cartoon / "action_timeline.json"
    if timeline_path.is_file():
        timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
        extra = poses_needed_by_timeline(timeline)

    library = draft_pose_library(rig, extra_pose_ids=extra)
    out = cartoon / "pose_library.json"
    if out.exists() and not args.force:
        print(f"keep {out} (use --force to overwrite)")
        if args.json:
            print(json.dumps({"ok": True, "kept": True, "poses": len(library["poses"])}, indent=2))
        return 0

    out.write_text(json.dumps(library, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary = {
        "ok": True,
        "path": str(out),
        "poses": [p["id"] for p in library["poses"]],
        "from_timeline": extra,
        "film_regen_allowed": False,
    }
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(f"wrote {out} ({len(library['poses'])} poses)")
        print("film_regen_allowed: false")
    return 0


if __name__ == "__main__":
    sys.exit(main())
