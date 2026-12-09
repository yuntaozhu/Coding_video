#!/usr/bin/env python3
"""Structural motion QA (+ optional PNG energy if stills exist).

Usage:
    uv run tools/cartoon_motion_qa.py --project examples/cartoon-pack-smoke
    uv run tools/cartoon_motion_qa.py --project examples/cartoon-pack-smoke --stills artifacts/cartoon/stills
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.cartoon.motion_qa import motion_qa_checklist, png_motion_energy


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--stills", type=Path, help="Directory of PNG stills")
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
    contact = None
    contact_path = cartoon / "contact_frames.json"
    if contact_path.is_file():
        contact = json.loads(contact_path.read_text(encoding="utf-8"))

    report = motion_qa_checklist(timeline, contact)
    stills = args.stills
    if stills is None:
        candidate = cartoon / "stills"
        if candidate.is_dir():
            stills = candidate
    if stills is not None:
        if not stills.is_absolute():
            stills = (Path.cwd() / stills).resolve()
        report["png_energy"] = png_motion_energy(stills)
    else:
        report["png_energy"] = {
            "ok": False,
            "reason": "no stills dir (structural checklist only)",
            "film_regen_allowed": False,
        }

    out = cartoon / "motion_qa.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    fails = sum(1 for i in report["items"] if i.get("status") == "fail")
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"cartoon_motion_qa: {fails} fail")
        for i in report["items"]:
            print(f"  [{i['status']}] {i['id']}: {i['detail']}")
        pe = report.get("png_energy") or {}
        print(f"  png_energy: {pe.get('reason') or pe.get('ok')}")
        print(f"  wrote {out}")
        print("film_regen_allowed: false")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
