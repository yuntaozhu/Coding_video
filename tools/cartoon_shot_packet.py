#!/usr/bin/env python3
"""Draft or validate artifacts/cartoon/shot_packets.json.

Usage:
    uv run tools/cartoon_shot_packet.py --project examples/cartoon-pack-smoke --force
    uv run tools/cartoon_shot_packet.py --project examples/cartoon-pack-smoke --validate
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.cartoon.shot_packets import draft_shot_packets, validate_shot_packets


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    cartoon = project / "artifacts" / "cartoon"
    out = cartoon / "shot_packets.json"

    if args.validate:
        if not out.is_file():
            print(f"error: missing {out}", file=sys.stderr)
            return 1
        doc = json.loads(out.read_text(encoding="utf-8"))
        errors = validate_shot_packets(doc)
        if args.json:
            print(json.dumps({"ok": not errors, "errors": errors}, indent=2))
        else:
            if errors:
                print("shot_packets INVALID:")
                for e in errors:
                    print(f"  - {e}")
            else:
                print(f"shot_packets OK ({len(doc.get('packets') or [])} packets)")
            print("film_regen_allowed: false")
        return 0 if not errors else 1

    beat_path = cartoon / "beat_plan.json"
    if not beat_path.is_file():
        print(f"error: missing {beat_path}", file=sys.stderr)
        return 1
    if out.exists() and not args.force:
        print(f"keep {out} (use --force to overwrite)")
        return 0

    plan = json.loads(beat_path.read_text(encoding="utf-8"))
    placement = None
    place_path = cartoon / "placement.json"
    if place_path.is_file():
        placement = json.loads(place_path.read_text(encoding="utf-8"))
    doc = draft_shot_packets(plan, placement)
    out.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.json:
        print(
            json.dumps(
                {"ok": True, "path": str(out), "packets": len(doc["packets"])},
                indent=2,
            )
        )
    else:
        print(f"wrote {out} ({len(doc['packets'])} packets, approved=false)")
        print("film_regen_allowed: false")
    return 0


if __name__ == "__main__":
    sys.exit(main())
