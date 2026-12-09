#!/usr/bin/env python3
"""Write still-batch job list + shell script from contact_frames.json.

Does not run Remotion. Safe during capability build.

Usage:
    uv run tools/cartoon_still_batch.py --project examples/cartoon-pack-smoke
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.cartoon.still_batch import still_batch_json, still_batch_script


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--composition", default="CartoonFilm")
    parser.add_argument("--entry", default="src/index.ts")
    args = parser.parse_args()

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    cartoon = project / "artifacts" / "cartoon"
    contact_path = cartoon / "contact_frames.json"
    if not contact_path.is_file():
        print(f"error: missing {contact_path}", file=sys.stderr)
        print("hint: uv run tools/cartoon_compile.py --project …", file=sys.stderr)
        return 1

    contact = json.loads(contact_path.read_text(encoding="utf-8"))
    jobs = still_batch_json(
        contact, composition=args.composition, entry=args.entry
    )
    script = still_batch_script(
        contact, composition=args.composition, entry=args.entry
    )

    jobs_path = cartoon / "still_batch.json"
    sh_path = cartoon / "still_batch.sh"
    jobs_path.write_text(json.dumps(jobs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sh_path.write_text(script, encoding="utf-8")
    print(f"wrote {jobs_path} ({jobs['count']} jobs)")
    print(f"wrote {sh_path}")
    print("film_regen_allowed: false (script not executed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
