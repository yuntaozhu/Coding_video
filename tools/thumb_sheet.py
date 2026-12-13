#!/usr/bin/env python3
"""Judge a thumbnail among its search neighbours at 320px (light + dark mock page).

  uv run tools/thumb_sheet.py --candidate out/thumbnail.png --title "What it costs" \
    --neighbours scratch/search-thumbs --out out/thumb-sheet.png
  uv run tools/thumb_sheet.py --candidate a.png --candidate b.png --title "Hook" \
    --query "agent video toolkit" --account personal --out out/thumb-sheet.png

Fetches neighbours with YouTube search.list when --query is set (needs the youtube
extra and a cached OAuth token). Or pass a folder of competitor thumbs with
--neighbours. Measures mean luminance vs the page ground the same way mark_sheet
checks logo contrast; warns when a candidate sinks into a dark or light page.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.production.thumb_sheet import (  # noqa: E402
    build_sheet,
    fetch_youtube_thumbnails,
    list_neighbour_images,
)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument(
        "--candidate",
        action="append",
        default=[],
        type=Path,
        help="Candidate thumbnail (repeatable). Label is the stem unless --label is used in parallel",
    )
    p.add_argument(
        "--label",
        action="append",
        default=[],
        help="Label for each --candidate in order (optional)",
    )
    p.add_argument("--title", required=True, help="Title shown under your candidates on the mock page")
    p.add_argument("--query", default="", help="Search query (also used when fetching from YouTube)")
    p.add_argument(
        "--neighbours",
        type=Path,
        default=None,
        help="Folder of neighbour thumbnails (png/jpg/webp)",
    )
    p.add_argument(
        "--fetch-dir",
        type=Path,
        default=None,
        help="Where to save fetched YouTube thumbs (default: scratch/thumb-neighbours/<slug>)",
    )
    p.add_argument("--account", default="default", help="youtube_upload OAuth account name")
    p.add_argument("--max-results", type=int, default=9)
    p.add_argument("--out", type=Path, default=Path("out/thumb-sheet.png"))
    p.add_argument("--json", action="store_true")
    p.add_argument("--strict", action="store_true", help="Exit 1 when a candidate sinks into the page")
    args = p.parse_args(argv)

    if not args.candidate:
        print("error: pass at least one --candidate", file=sys.stderr)
        return 2
    labels = list(args.label)
    while len(labels) < len(args.candidate):
        labels.append(args.candidate[len(labels)].stem)
    candidates: list[tuple[str, Path]] = []
    for label, path in zip(labels, args.candidate):
        path = path.resolve()
        if not path.is_file():
            print(f"error: candidate not found: {path}", file=sys.stderr)
            return 2
        candidates.append((label, path))

    neighbours: list[Path] = []
    if args.neighbours:
        neighbours = list_neighbour_images(args.neighbours.resolve())
        if not neighbours:
            print(f"error: no images in {args.neighbours}", file=sys.stderr)
            return 2
    elif args.query:
        slug = "".join(c if c.isalnum() or c in "-_" else "-" for c in args.query.lower())[:48].strip("-")
        dest = (args.fetch_dir or (ROOT / "scratch" / "thumb-neighbours" / (slug or "query"))).resolve()
        try:
            neighbours = fetch_youtube_thumbnails(
                args.query,
                account=args.account,
                max_results=args.max_results,
                dest=dest,
            )
        except Exception as exc:  # noqa: BLE001
            print(f"error: YouTube fetch failed: {exc}", file=sys.stderr)
            print("hint: pass --neighbours DIR with saved competitor thumbs instead", file=sys.stderr)
            return 2
        if not neighbours:
            print("error: search returned no thumbnails", file=sys.stderr)
            return 2
        print(f"fetched {len(neighbours)} neighbour(s) into {dest}")
    else:
        print("error: pass --neighbours DIR or --query to load search neighbours", file=sys.stderr)
        return 2

    report = build_sheet(
        candidates,
        neighbours,
        title=args.title,
        query=args.query,
        out=args.out.resolve(),
    )
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"sheet: {report['sheet']}")
        for theme, rows in (report.get("candidates") or {}).items():
            for row in rows:
                flag = " SINKS" if row.get("sinks") else ""
                print(
                    f"  {theme}/{row.get('label')}: luminance {row.get('mean_luminance')} "
                    f"page contrast {row.get('page_contrast')}:1{flag}"
                )
        for w in report.get("warnings") or []:
            print(f"  WARN  {w}")
        if not report.get("warnings"):
            print("  no sink warnings on light or dark page")
    return 1 if args.strict and report.get("warnings") else 0


if __name__ == "__main__":
    raise SystemExit(main())
