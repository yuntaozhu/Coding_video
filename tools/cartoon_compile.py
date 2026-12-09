#!/usr/bin/env python3
"""Validate and compile cartoon beat_plan into action_timeline + x-sheets + cues.ts.

Does not render films.

Usage:
    uv run tools/cartoon_compile.py --project projects/my-short
    uv run tools/cartoon_compile.py --project projects/my-short --ts
    uv run tools/cartoon_compile.py --beat-plan path/to/beat_plan.json --out-dir out/
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.cartoon.compile_timeline import compile_beat_plan, write_cues_ts
from lib.cartoon.contact_frames import contact_frames_from_timeline
from lib.cartoon.gates import look_still_frame
from lib.cartoon.recipes import load_recipe_overrides, merge_plan_recipes
from lib.cartoon.validate import (
    validate_beat_plan,
    validate_pose_library,
    validate_rig_plan,
)


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", help="projects/<name> with artifacts/cartoon/")
    parser.add_argument("--beat-plan", type=Path, help="Explicit beat_plan.json")
    parser.add_argument("--out-dir", type=Path, help="Output directory override")
    parser.add_argument(
        "--ts",
        action="store_true",
        help="Also write src/generated/cartoonCues.ts under the project",
    )
    parser.add_argument("--json", action="store_true", help="Print machine summary")
    args = parser.parse_args()

    project: Path | None = None
    if args.project:
        project = Path(args.project)
        if not project.is_absolute():
            project = (Path.cwd() / project).resolve()

    if args.beat_plan:
        beat_path = args.beat_plan
        if not beat_path.is_absolute():
            beat_path = (Path.cwd() / beat_path).resolve()
    elif project:
        beat_path = project / "artifacts" / "cartoon" / "beat_plan.json"
    else:
        print("error: need --project or --beat-plan", file=sys.stderr)
        return 1

    if not beat_path.is_file():
        print(f"error: missing {beat_path}", file=sys.stderr)
        print("hint: uv run tools/cartoon_scaffold.py --project …", file=sys.stderr)
        return 1

    out_dir = args.out_dir
    if out_dir is None:
        out_dir = beat_path.parent
    if not out_dir.is_absolute():
        out_dir = (Path.cwd() / out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    plan = _load(beat_path)
    errors = validate_beat_plan(plan)

    rig_errors: list[str] = []
    pose_errors: list[str] = []
    rig_path = out_dir / "rig_plan.json"
    pose_path = out_dir / "pose_library.json"
    if rig_path.is_file():
        rig_errors = validate_rig_plan(_load(rig_path))
    if pose_path.is_file():
        pose_errors = validate_pose_library(_load(pose_path))

    if errors:
        print("beat_plan INVALID:")
        for e in errors:
            print(f"  - {e}")
        if args.json:
            print(
                json.dumps(
                    {"ok": False, "beat_errors": errors, "rig_errors": rig_errors, "pose_errors": pose_errors},
                    indent=2,
                )
            )
        return 1

    recipes_path = out_dir / "recipes.json"
    recipes = merge_plan_recipes(plan, load_recipe_overrides(recipes_path))
    timeline = compile_beat_plan(plan, recipes=recipes)
    timeline_path = out_dir / "action_timeline.json"
    # Store xsheets beside timeline, not nested dump of full map twice
    xsheets = timeline.pop("xsheets", {})
    look = look_still_frame({**timeline, "beats": timeline.get("beats") or []})
    timeline["look_still"] = look
    timeline_path.write_text(
        json.dumps(timeline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (out_dir / "look_still.json").write_text(
        json.dumps(look, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    contact = contact_frames_from_timeline(timeline)
    (out_dir / "contact_frames.json").write_text(
        json.dumps(contact, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    xdir = out_dir / "xsheets"
    xdir.mkdir(parents=True, exist_ok=True)
    for bid, sheet in xsheets.items():
        (xdir / f"{bid}.json").write_text(
            json.dumps(sheet, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    ts_path = None
    if args.ts and project is not None:
        ts_path = project / "src" / "generated" / "cartoonCues.ts"
        # Re-attach xsheets only for compile memory; write_cues uses beats
        write_cues_ts(timeline, ts_path)

    # Progress bump if present
    progress_path = out_dir / "progress.json"
    if progress_path.is_file():
        try:
            progress = _load(progress_path)
            progress["compiled_timeline"] = True
            progress["action_timeline"] = str(
                timeline_path.relative_to(ROOT)
                if timeline_path.is_relative_to(ROOT)
                else timeline_path
            )
            progress_path.write_text(
                json.dumps(progress, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            pass

    summary = {
        "ok": True,
        "beat_plan": str(beat_path),
        "action_timeline": str(timeline_path),
        "xsheets": len(xsheets),
        "duration_frames": timeline.get("duration_frames"),
        "beats": len(timeline.get("beats") or []),
        "rig_warnings": rig_errors,
        "pose_warnings": pose_errors,
        "cues_ts": str(ts_path) if ts_path else None,
        "film_regen_allowed": False,
    }

    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print("cartoon_compile: OK")
        print(f"  action_timeline: {timeline_path}")
        print(f"  xsheets: {len(xsheets)} files → {xdir}")
        print(f"  duration_frames: {timeline.get('duration_frames')}")
        if rig_errors:
            print("  rig_plan warnings:")
            for e in rig_errors:
                print(f"    - {e}")
        if pose_errors:
            print("  pose_library warnings:")
            for e in pose_errors:
                print(f"    - {e}")
        if ts_path:
            print(f"  cues_ts: {ts_path}")
        print("film_regen_allowed: false")

    # Warnings do not fail compile (rig/pose still editable)
    return 0


if __name__ == "__main__":
    sys.exit(main())
