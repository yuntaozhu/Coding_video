#!/usr/bin/env python3
"""Refresh public/audio/timestamps.json and scene_plan anchors from measured VO.

Usage:
  uv run tools/sync_timing_anchors.py --project projects/<name>
  uv run tools/sync_timing_anchors.py --project projects/<name> --beats
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.production.scene_plan_io import (  # noqa: E402
    apply_anchors_to_plan,
    load_scene_plan,
    sync_beats_from_plan,
    write_scene_plan,
)
from lib.production.timing_anchors import sync_project_timestamps  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", required=True)
    ap.add_argument("--beats", action="store_true", help="Also write artifacts/beats/<id>/contract.json")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    plan = load_scene_plan(project)
    if not plan:
        print(f"error: missing artifacts/scene_plan.json under {project}", file=sys.stderr)
        return 1

    result = sync_project_timestamps(project, plan)
    plan = apply_anchors_to_plan(plan, result.get("anchors_by_scene") or {})
    path = write_scene_plan(project, plan)
    beat_paths: list[str] = []
    if args.beats:
        beat_paths = [str(p) for p in sync_beats_from_plan(project, plan)]

    summary = {
        "ok": True,
        "scene_plan": str(path),
        "timestamps": str(project / "public" / "audio" / "timestamps.json"),
        "scenes": list((result.get("anchors_by_scene") or {}).keys()),
        "beats": beat_paths,
    }
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(f"updated {path}")
        print(f"timestamps → {summary['timestamps']} ({len(summary['scenes'])} scenes)")
        if beat_paths:
            print(f"beats → {len(beat_paths)} contracts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
