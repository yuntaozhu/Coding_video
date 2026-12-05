#!/usr/bin/env python3
"""Concat chunked part renders (YouTube documentary ≤2min parts pattern).

Usage:
  uv run tools/chunk_concat.py --parts projects/my-doc/out/part01.mp4 projects/my-doc/out/part02.mp4 \\
      --out projects/my-doc/out/storyfilm.mp4
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parts", nargs="+", required=True, help="Ordered part mp4 paths")
    parser.add_argument("--out", required=True, help="Master output mp4")
    args = parser.parse_args()

    parts = [Path(p) for p in args.parts]
    for p in parts:
        if not p.is_file():
            print(f"error: missing {p}", file=sys.stderr)
            return 1
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as fh:
        for p in parts:
            fh.write(f"file '{p.resolve().as_posix()}'\n")
        list_path = Path(fh.name)

    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(list_path),
        "-c",
        "copy",
        str(out),
    ]
    print("+", " ".join(cmd))
    try:
        subprocess.check_call(cmd)
    finally:
        list_path.unlink(missing_ok=True)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
