#!/usr/bin/env python3
"""Write artifacts/cartoon/timeline_preview.html from action_timeline.json.

Usage:
    uv run tools/cartoon_preview.py --project examples/cartoon-pack-smoke
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.cartoon.preview_html import write_timeline_preview


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    args = parser.parse_args()

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    timeline_path = project / "artifacts" / "cartoon" / "action_timeline.json"
    if not timeline_path.is_file():
        print(f"error: missing {timeline_path}", file=sys.stderr)
        return 1
    cartoon = project / "artifacts" / "cartoon"
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    placement = None
    place_path = cartoon / "placement.json"
    if place_path.is_file():
        placement = json.loads(place_path.read_text(encoding="utf-8"))
    lipsync = None
    lips_path = cartoon / "lipsync_cues.json"
    if lips_path.is_file():
        lipsync = json.loads(lips_path.read_text(encoding="utf-8"))
    out = cartoon / "timeline_preview.html"
    write_timeline_preview(timeline, out, placement=placement, lipsync=lipsync)
    print(f"wrote {out}")
    print("film_regen_allowed: false")
    return 0


if __name__ == "__main__":
    sys.exit(main())
