#!/usr/bin/env python3
"""Draft look-still capture command (+ optional schematic placeholder PNG).

Does not run Remotion. Placeholder PNG is NOT craft approval.

Usage:
    uv run tools/cartoon_look_still.py --project examples/cartoon-pack-smoke
    uv run tools/cartoon_look_still.py --project … --placeholder
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.cartoon.gates import look_still_frame
from lib.cartoon.look_still_ops import (
    look_still_capture_doc,
    look_still_shell,
    write_placeholder_png,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--composition", default="CartoonFilm")
    parser.add_argument("--entry", default="src/index.ts")
    parser.add_argument(
        "--placeholder",
        action="store_true",
        help="Write look-turn.placeholder.png (does not count as approved)",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    cartoon = project / "artifacts" / "cartoon"
    timeline_path = cartoon / "action_timeline.json"
    if not timeline_path.is_file():
        print(f"error: missing {timeline_path}", file=sys.stderr)
        return 1

    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    look = timeline.get("look_still") or look_still_frame(timeline)
    # Refresh look_still.json from timeline / recompute
    if not timeline.get("look_still"):
        look = look_still_frame(timeline)
    look_path = cartoon / "look_still.json"
    look_path.write_text(json.dumps(look, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    doc = look_still_capture_doc(
        look,
        composition=args.composition,
        entry=args.entry,
        out="artifacts/cartoon/look-turn.png",
    )
    cap_path = cartoon / "look_still_capture.json"
    sh_path = cartoon / "look_still_capture.sh"
    cap_path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sh_path.write_text(look_still_shell(doc), encoding="utf-8")

    placeholder_path = None
    if args.placeholder:
        placeholder_path = cartoon / "look-turn.placeholder.png"
        ok = write_placeholder_png(
            placeholder_path, frame=int(doc["frame"]), beat_id=doc.get("beat_id")
        )
        if not ok:
            print("warn: Pillow missing; skipped placeholder PNG", file=sys.stderr)
            placeholder_path = None
        else:
            doc["placeholder_path"] = str(placeholder_path)
            doc["placeholder"] = True
            cap_path.write_text(
                json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )

    if args.json:
        print(json.dumps(doc, indent=2, ensure_ascii=False))
    else:
        print(f"wrote {look_path}")
        print(f"wrote {cap_path}")
        print(f"wrote {sh_path}")
        if placeholder_path:
            print(f"wrote {placeholder_path} (NOT approved)")
        print(f"capture: {doc['command']}")
        print("film_regen_allowed: false")
    return 0


if __name__ == "__main__":
    sys.exit(main())
