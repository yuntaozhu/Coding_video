#!/usr/bin/env python3
"""Build a 1280x720 thumbnail from a render frame, hook phrase, and optional logo.

  # Pick frames from the master, then compose
  uv run tools/thumbnail_compose.py extract --video out/storyfilm.loudnorm.mp4 \
    --at 12 --at 45 --at 90 --dir thumbnail/frames
  uv run tools/thumbnail_compose.py compose --frame thumbnail/frames/frame-01-45.0s.png \
    --phrase "WHAT IT COSTS" --logo brands/video-toolkit/assets/mark.png \
    --out out/thumbnail.png

Prefer this over a pure Ideogram card when the video already shows the result
(docs/thumbnails.md). Then judge with tools/thumb_sheet.py.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.production.thumbnail_compose import (  # noqa: E402
    compose_thumbnail,
    extract_candidate_frames,
    extract_frame,
)


def cmd_extract(args: argparse.Namespace) -> int:
    video = Path(args.video).resolve()
    if not video.is_file():
        print(f"error: video not found: {video}", file=sys.stderr)
        return 2
    times = list(args.at) if args.at else []
    if args.every and args.duration:
        t = 0.0
        while t < args.duration:
            times.append(t)
            t += args.every
    if not times:
        print("error: pass --at SEC (repeatable) or --every with --duration", file=sys.stderr)
        return 2
    dest = Path(args.dir).resolve()
    paths = extract_candidate_frames(video, times, dest, prefix=args.prefix)
    if args.json:
        print(json.dumps({"frames": [str(p) for p in paths]}, indent=2))
    else:
        for p in paths:
            print(p)
    return 0


def cmd_compose(args: argparse.Namespace) -> int:
    frame = Path(args.frame).resolve()
    if not frame.is_file():
        print(f"error: frame not found: {frame}", file=sys.stderr)
        return 2
    if args.video and args.at is not None:
        # Convenience: extract then compose in one shot
        frame = extract_frame(Path(args.video).resolve(), float(args.at), frame)
    logo = Path(args.logo).resolve() if args.logo else None
    if logo and not logo.is_file():
        print(f"error: logo not found: {logo}", file=sys.stderr)
        return 2
    report = compose_thumbnail(
        frame,
        phrase=args.phrase,
        out=Path(args.out).resolve(),
        logo=logo,
        phrase_side=args.side,
        text_color=args.color,
        logo_corner=args.logo_corner,
        logo_max=args.logo_max,
    )
    print(json.dumps(report, indent=2) if args.json else f"wrote {report['out']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("extract", help="Pull candidate PNG frames from a render")
    e.add_argument("--video", required=True)
    e.add_argument("--at", action="append", type=float, default=[], help="Timestamp in seconds (repeatable)")
    e.add_argument("--every", type=float, default=None, help="Sample every N seconds")
    e.add_argument("--duration", type=float, default=None, help="With --every, stop before this second")
    e.add_argument("--dir", default="thumbnail/frames")
    e.add_argument("--prefix", default="frame")
    e.add_argument("--json", action="store_true")
    e.set_defaults(func=cmd_extract)

    c = sub.add_parser("compose", help="Phrase (+ logo) over a frame → 1280x720")
    c.add_argument("--frame", required=True, help="Source PNG/JPG, or dest path when using --video --at")
    c.add_argument("--video", default=None, help="Optional: extract this frame first")
    c.add_argument("--at", type=float, default=None, help="With --video: seconds")
    c.add_argument("--phrase", required=True)
    c.add_argument("--logo", default=None, help="PNG/SVG raster logo to lay on (real mark, not Ideogram)")
    c.add_argument("--logo-corner", default="top-right", choices=("top-right", "top-left", "bottom-left"))
    c.add_argument("--logo-max", type=int, default=160)
    c.add_argument("--side", default="left", choices=("left", "right"))
    c.add_argument("--color", default="#ffffff")
    c.add_argument("--out", default="out/thumbnail.png")
    c.add_argument("--json", action="store_true")
    c.set_defaults(func=cmd_compose)

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
