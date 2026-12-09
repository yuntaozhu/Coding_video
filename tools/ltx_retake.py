#!/usr/bin/env python3
"""Retake a bad time window (native Modal RetakePipeline or I2V+splice fallback).

Default: extract a still near --start, run ltx2 I2V, FFmpeg-splice into [start,end).
With --native: call ltx2 --retake-video (needs LTX2_VERSION=2.5 deploy); on
retake_native_unavailable, fall back to splice unless --native-only.

  uv run tools/ltx_retake.py --input clip.mp4 --start 1.2 --end 3.0 \\
    --prompt "Slow push-in, soft ambient room tone" --output clip.retake.mp4
  uv run tools/ltx_retake.py ... --native --dry-run
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-1200:] or r.stdout[-800:], file=sys.stderr)
        raise SystemExit(r.returncode)


def probe_dur(path: Path) -> float:
    r = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=nw=1:nk=1", str(path),
        ],
        capture_output=True,
        text=True,
    )
    try:
        return float((r.stdout or "0").strip() or 0)
    except ValueError:
        return 0.0


def try_native(args: argparse.Namespace) -> int:
    cmd = [
        "uv", "run", "tools/ltx2.py",
        "--prompt", args.prompt,
        "--retake-video", str(args.input),
        "--retake-start", str(args.start),
        "--retake-end", str(args.end),
        "--width", str(args.width),
        "--height", str(args.height),
        "--output", str(args.output),
        "--no-open",
        "--pipeline", "retake",
        "--cache",
    ]
    if args.seed is not None:
        cmd += ["--seed", str(args.seed)]
    print("==> native RetakePipeline via ltx2")
    return subprocess.run(cmd, cwd=ROOT).returncode


def splice_fallback(args: argparse.Namespace, start: float, end: float, dur: float) -> int:
    with tempfile.TemporaryDirectory(prefix="ltx_retake_") as td:
        td_path = Path(td)
        still = td_path / "still.png"
        mid = start + 0.05
        run([
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{mid:.3f}", "-i", str(args.input),
            "-frames:v", "1", str(still),
        ])
        cont = td_path / "retake.mp4"
        cmd = [
            "uv", "run", "tools/ltx2.py",
            "--input", str(still),
            "--prompt", args.prompt,
            "--width", str(args.width),
            "--height", str(args.height),
            "--num-frames", str(args.num_frames),
            "--output", str(cont),
            "--no-open",
            "--i2v-mode",
            "--lint",
            "--allow-lint-errors",
            "--cache",
        ]
        if args.seed is not None:
            cmd += ["--seed", str(args.seed)]
        print("==> splice fallback LTX I2V window", f"{start:.2f}-{end:.2f}")
        r = subprocess.run(cmd, cwd=ROOT)
        if r.returncode:
            return r.returncode

        win = end - start
        cont_dur = max(probe_dur(cont), 0.05)
        mid_n = td_path / "mid_n.mp4"
        run([
            "ffmpeg", "-y", "-v", "error", "-i", str(cont),
            "-filter_complex",
            f"setpts=PTS*{cont_dur / win:.6f},fps=24,scale={args.width}:{args.height},format=yuv420p",
            "-t", f"{win:.3f}", "-an", str(mid_n),
        ])
        head = td_path / "head.mp4"
        tail = td_path / "tail.mp4"
        parts: list[Path] = []
        if start > 0.05:
            run([
                "ffmpeg", "-y", "-v", "error", "-i", str(args.input),
                "-t", f"{start:.3f}", "-an",
                "-vf", f"fps=24,scale={args.width}:{args.height},format=yuv420p",
                str(head),
            ])
            parts.append(head)
        parts.append(mid_n)
        if end < dur - 0.05:
            run([
                "ffmpeg", "-y", "-v", "error", "-ss", f"{end:.3f}", "-i", str(args.input),
                "-an",
                "-vf", f"fps=24,scale={args.width}:{args.height},format=yuv420p",
                str(tail),
            ])
            parts.append(tail)
        lst = td_path / "concat.txt"
        lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        run([
            "ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
            "-i", str(lst), "-c", "copy", str(args.output),
        ])
        print("wrote", args.output)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--start", type=float, required=True, help="window start seconds")
    ap.add_argument("--end", type=float, required=True, help="window end seconds")
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--width", type=int, default=768)
    ap.add_argument("--height", type=int, default=448)
    ap.add_argument("--num-frames", type=int, default=73)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--native", action="store_true", help="try Modal RetakePipeline first")
    ap.add_argument("--native-only", action="store_true", help="do not fall back to splice")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    src = args.input
    if not src.exists():
        print(f"missing {src}", file=sys.stderr)
        return 1
    dur = probe_dur(src)
    start = max(0.0, args.start)
    end = min(dur, args.end) if dur > 0 else args.end
    if end - start < 0.4:
        print("window too short", file=sys.stderr)
        return 1

    if args.dry_run:
        print(json.dumps({
            "input": str(src),
            "duration_sec": dur,
            "window": [start, end],
            "mode": "native" if (args.native or args.native_only) else "splice",
            "would_call": (
                "ltx2 --retake-video (2.5)" if (args.native or args.native_only)
                else "ltx2 I2V + FFmpeg splice"
            ),
            "output": str(args.output),
        }, indent=2))
        return 0

    if args.native or args.native_only:
        code = try_native(args)
        if code == 0:
            return 0
        if args.native_only:
            return code
        print("native retake failed; falling back to splice", file=sys.stderr)

    return splice_fallback(args, start, end, dur)


if __name__ == "__main__":
    raise SystemExit(main())
