#!/usr/bin/env python3
"""Draft lipsync_cues.json from action_timeline captions (spelling guess).

Usage:
    uv run tools/cartoon_lipsync.py --project examples/cartoon-pack-smoke
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.cartoon.lipsync_cues import lipsync_from_timeline


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--char-frames", type=int, default=3)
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
    doc = lipsync_from_timeline(timeline, char_frames=args.char_frames)
    out = cartoon / "lipsync_cues.json"
    out.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    n = sum(len(b.get("cues") or []) for b in doc.get("beats") or [])
    if args.json:
        print(json.dumps({"ok": True, "path": str(out), "cues": n}, indent=2))
    else:
        print(f"wrote {out} ({len(doc.get('beats') or [])} beats, {n} cues)")
        print("film_regen_allowed: false")
    return 0


if __name__ == "__main__":
    sys.exit(main())
