#!/usr/bin/env python3
"""Export LTX storyboard.json → artifacts/scene_plan.json for pipeline_gate.

  uv run tools/ltx_to_scene_plan.py --storyboard examples/ltx-storyboard/storyboard.json \\
    --project examples/ltx-storyboard --force
  uv run tools/ltx_to_scene_plan.py --storyboard board.json --out artifacts/scene_plan.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lib.ltx.storyboard import load_storyboard, validate_storyboard  # noqa: E402
from lib.ltx.to_scene_plan import storyboard_to_scene_plan  # noqa: E402
from lib.production.scene_plan_io import write_scene_plan  # noqa: E402
from lib.production.validate_artifacts import validate_scene_plan  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--storyboard", required=True, type=Path)
    ap.add_argument("--project", type=Path, help="writes <project>/artifacts/scene_plan.json")
    ap.add_argument("--out", type=Path, help="explicit output path")
    ap.add_argument("--promise", default="motion_led")
    ap.add_argument("--runtime", default="ffmpeg", choices=("ffmpeg", "remotion", "openmotion", "hyperframes"))
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    board_path = args.storyboard
    if not board_path.is_absolute():
        board_path = (Path.cwd() / board_path).resolve()
    board = load_storyboard(board_path)
    hits = validate_storyboard(board)
    blocking = [h for h in hits if h.level == "error"]
    for h in hits:
        print(f"{'!!' if h.level == 'error' else '??'} {h.rule}: {h.message}")
    if blocking:
        print("blocking storyboard errors", file=sys.stderr)
        return 1

    project_id = args.project.name if args.project else board_path.stem
    plan = storyboard_to_scene_plan(
        board,
        project_id=project_id,
        delivery_promise=args.promise,
        render_runtime=args.runtime,
    )
    errors = validate_scene_plan(plan)

    if args.out:
        out = args.out
    elif args.project:
        project = args.project if args.project.is_absolute() else (Path.cwd() / args.project).resolve()
        out = project / "artifacts" / "scene_plan.json"
    else:
        out = board_path.parent / "artifacts" / "scene_plan.json"

    if out.exists() and not args.force:
        print(f"keep {out} (use --force to overwrite)", file=sys.stderr)
        return 1 if errors else 0

    project_for_write = out.parent.parent if out.name == "scene_plan.json" else out.parent
    write_scene_plan(project_for_write, plan, path=out)

    summary = {
        "ok": not errors,
        "path": str(out),
        "scenes": len(plan.get("scenes") or []),
        "errors": errors,
    }
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(f"wrote {out} ({summary['scenes']} scenes)")
        for e in errors:
            print(f"  validate: {e}")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
