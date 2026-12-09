#!/usr/bin/env python3
"""Export action_timeline → artifacts/scene_plan.json (motion_led stub).

Does not render films. Useful so pipeline_gate can see cartoon beats.

Usage:
    uv run tools/cartoon_export_scene_plan.py --project examples/cartoon-pack-smoke
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.cartoon.to_scene_plan import timeline_to_scene_plan
from lib.production.validate_artifacts import validate_scene_plan


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    timeline_path = project / "artifacts" / "cartoon" / "action_timeline.json"
    if not timeline_path.is_file():
        print(f"error: missing {timeline_path}", file=sys.stderr)
        return 1

    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    plan = timeline_to_scene_plan(timeline, project_id=project.name)
    errors = validate_scene_plan(plan)
    out = project / "artifacts" / "scene_plan.json"
    if out.exists() and not args.force:
        print(f"keep {out} (use --force to overwrite)")
        if errors:
            print("validate warnings:")
            for e in errors:
                print(f"  - {e}")
        return 0 if not errors else 1

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    summary = {
        "ok": not errors,
        "path": str(out),
        "scenes": len(plan.get("scenes") or []),
        "errors": errors,
        "film_regen_allowed": False,
    }
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(f"wrote {out} ({summary['scenes']} scenes)")
        for e in errors:
            print(f"  validate: {e}")
        print("film_regen_allowed: false")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
