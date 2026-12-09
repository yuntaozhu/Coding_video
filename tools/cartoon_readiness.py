#!/usr/bin/env python3
"""Write artifacts/cartoon/READINESS.json (+ READINESS.md) from craft checklist.

Never sets film_regen_allowed true. Exit 0 always when report is written;
use --strict to exit 1 when craft blockers remain.

Usage:
    uv run tools/cartoon_readiness.py --project examples/cartoon-pack-smoke
    uv run tools/cartoon_readiness.py --project projects/my-short --strict --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.cartoon.readiness import assess_readiness, readiness_markdown


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()

    report = assess_readiness(project)
    cartoon = project / "artifacts" / "cartoon"
    cartoon.mkdir(parents=True, exist_ok=True)
    out_json = cartoon / "READINESS.json"
    out_md = cartoon / "READINESS.md"
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    out_md.write_text(readiness_markdown(report), encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(
            f"cartoon_readiness: craft_ready={report['craft_ready']} "
            f"blockers={len(report['blockers'])} soft={len(report['soft_gaps'])}"
        )
        print(f"  wrote {out_json}")
        print(f"  wrote {out_md}")
        for b in report["blockers"]:
            print(f"  blocker: {b['id']} — {b['detail']}")
        print("film_regen_allowed: false")

    if args.strict and not report["craft_ready"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
