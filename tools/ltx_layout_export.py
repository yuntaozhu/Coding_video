#!/usr/bin/env python3
"""Export a layout / depth-proxy clip for LTX structure control.

Produces a grayscale motion plate (layout.mp4) + manifest that storyboard /
ltx2 --layout-video / guide_keyframes can consume.

Modes:
  still   — Ken-Burns luma plate from a reference still (no Blender needed)
  blender — optional JSON shot via tools/blender_render.py when Blender is installed

  uv run tools/ltx_layout_export.py still --input map.png --out-dir out/layout/s01 \\
      --frames 73 --move push-in
  uv run tools/ltx_layout_export.py blender --spec shots/layout.json --out-dir out/layout/s01
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-1200:] or r.stdout[-800:], file=sys.stderr)
        raise SystemExit(r.returncode)


def export_still(
    still: Path,
    out_dir: Path,
    *,
    frames: int,
    fps: int,
    width: int,
    height: int,
    move: str,
) -> dict:
    from PIL import Image

    out_dir.mkdir(parents=True, exist_ok=True)
    img = Image.open(still).convert("L").resize((width, height), Image.Resampling.LANCZOS)
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(exist_ok=True)

    # Soft parallax / push by cropping a zooming window on the luma plate.
    zoom_end = {"push-in": 1.12, "pull-back": 0.92, "static": 1.0, "pan": 1.04}.get(move, 1.08)
    pan_x = 1 if move == "pan" else 0

    for i in range(frames):
        t = i / max(frames - 1, 1)
        z = 1.0 + (zoom_end - 1.0) * t
        crop_w = int(width / z)
        crop_h = int(height / z)
        x0 = int((width - crop_w) * (0.5 + 0.15 * pan_x * t))
        y0 = (height - crop_h) // 2
        x0 = max(0, min(x0, width - crop_w))
        patch = img.crop((x0, y0, x0 + crop_w, y0 + crop_h)).resize(
            (width, height), Image.Resampling.LANCZOS
        )
        # Emphasize edges as a cheap depth/layout cue for IC-LoRA / human review
        patch.save(frames_dir / f"f{i:04d}.png")

    layout = out_dir / "layout.mp4"
    _run([
        "ffmpeg", "-y", "-v", "error",
        "-framerate", str(fps),
        "-i", str(frames_dir / "f%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        str(layout),
    ])
    # Mid / end guide stills for TI2Vid guide_keyframes (no IC-LoRA required)
    mid = frames // 2
    end = frames - 1
    guides = {
        "mid": str(frames_dir / f"f{mid:04d}.png"),
        "end": str(frames_dir / f"f{end:04d}.png"),
    }
    manifest = {
        "mode": "still",
        "source": str(still),
        "layout_video": str(layout),
        "frames": frames,
        "fps": fps,
        "width": width,
        "height": height,
        "move": move,
        "guide_keyframes": [
            {"path": guides["mid"], "frame_idx": mid, "strength": 0.75},
            {"path": guides["end"], "frame_idx": end, "strength": 0.7},
        ],
        "ltx2_hint": (
            "Prefer --guide-keyframe on TI2Vid. Use --layout-video only on "
            "LTX2_VERSION=2.5 with LTX_IC_LORA_PATH set."
        ),
    }
    man_path = out_dir / "layout_manifest.json"
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def export_blender(spec: Path, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    # Delegate to blender_render when available; otherwise fail clearly.
    doctor = subprocess.run(
        ["uv", "run", "tools/blender_render.py", "doctor", "--no-bench"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if doctor.returncode != 0:
        print(
            "Blender not ready (doctor failed). Use: ltx_layout_export.py still …",
            file=sys.stderr,
        )
        print(doctor.stderr[-800:], file=sys.stderr)
        raise SystemExit(1)
    out_mp4 = out_dir / "layout.mp4"
    r = subprocess.run(
        [
            "uv", "run", "tools/blender_render.py", "render", str(spec),
            "--out", str(out_mp4),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if r.returncode:
        print(r.stderr[-1200:] or r.stdout[-800:], file=sys.stderr)
        raise SystemExit(r.returncode)
    manifest = {
        "mode": "blender",
        "spec": str(spec),
        "layout_video": str(out_mp4),
        "ltx2_hint": "Pass --layout-video to ltx2 when IC-LoRA is deployed; else extract stills as guides.",
    }
    (out_dir / "layout_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_s = sub.add_parser("still", help="luma Ken-Burns layout from a still")
    p_s.add_argument("--input", required=True, type=Path)
    p_s.add_argument("--out-dir", required=True, type=Path)
    p_s.add_argument("--frames", type=int, default=73)
    p_s.add_argument("--fps", type=int, default=24)
    p_s.add_argument("--width", type=int, default=768)
    p_s.add_argument("--height", type=int, default=448)
    p_s.add_argument("--move", default="push-in", choices=["push-in", "pull-back", "static", "pan"])

    p_b = sub.add_parser("blender", help="render layout via blender_render.py")
    p_b.add_argument("--spec", required=True, type=Path)
    p_b.add_argument("--out-dir", required=True, type=Path)

    args = ap.parse_args()
    if args.cmd == "still":
        if (args.frames - 1) % 8 != 0:
            print("frames should satisfy (n-1)%8==0 for LTX", file=sys.stderr)
        man = export_still(
            args.input,
            args.out_dir,
            frames=args.frames,
            fps=args.fps,
            width=args.width,
            height=args.height,
            move=args.move,
        )
    else:
        man = export_blender(args.spec, args.out_dir)

    print(json.dumps(man, indent=2))
    print(f"wrote {args.out_dir / 'layout_manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
