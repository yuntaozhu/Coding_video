#!/usr/bin/env python3
"""Chroma-key a green-screen sheet to a transparent PNG (Pillow).

Optional asset helper. Does not render films.

Usage:
    uv run tools/cartoon_split_green.py --input sheet.png --out-dir public/cast/hero --name hero
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--name", default="cast")
    parser.add_argument("--threshold", type=int, default=40, help="Green dominance threshold")
    args = parser.parse_args()

    try:
        from PIL import Image
    except ImportError:
        print("error: pillow required", file=sys.stderr)
        return 1

    src = args.input
    if not src.is_file():
        print(f"error: missing {src}", file=sys.stderr)
        return 1

    im = Image.open(src).convert("RGBA")
    pixels = im.load()
    assert pixels is not None
    w, h = im.size
    thr = args.threshold
    for y in range(h):
        for x in range(w):
            r, g, b, a = pixels[x, y]
            if g > r + thr and g > b + thr and g > 80:
                pixels[x, y] = (r, g, b, 0)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    out = args.out_dir / f"{args.name}.png"
    im.save(out)
    print(f"wrote {out}")
    print("film_regen_allowed: false")
    return 0


if __name__ == "__main__":
    sys.exit(main())
