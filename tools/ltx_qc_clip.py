#!/usr/bin/env python3
"""Four-lane LTX clip preflight (strip + cuts + waveform + optional ASR).

Inspired by ONE PROMPT AWAY practice: machine precheck before human gate.

  uv run tools/ltx_qc_clip.py --clip out/shot.mp4 --out-dir out/qc/shot
  uv run tools/ltx_qc_clip.py --clip out/shot.mp4 --expect-cuts 0
  uv run tools/ltx_qc_clip.py --clip out/shot.mp4 --asr --expect-text "hello"
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True)


def probe_duration(path: Path) -> float:
    r = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=nw=1:nk=1",
            str(path),
        ]
    )
    try:
        return float((r.stdout or "0").strip())
    except ValueError:
        return 0.0


def extract_grid(clip: Path, out: Path, count: int = 6) -> None:
    dur = max(probe_duration(clip), 0.5)
    vf = (
        f"fps={count / dur},"
        f"scale=320:180:force_original_aspect_ratio=decrease,"
        f"pad=320:180:(ow-iw)/2:(oh-ih)/2,tile={count}x1"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    r = run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(clip),
            "-vf",
            vf,
            "-frames:v",
            "1",
            str(out),
        ]
    )
    if r.returncode:
        raise SystemExit(r.stderr[-800:] or "ffmpeg grid failed")


def extract_waveform(clip: Path, out: Path) -> bool:
    """Draw a mono waveform PNG if the clip has audio; return False if silent/no-a."""
    out.parent.mkdir(parents=True, exist_ok=True)
    r = run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(clip),
            "-filter_complex",
            "aformat=channel_layouts=mono,showwavespic=s=1280x200:colors=#4ecdc4",
            "-frames:v",
            "1",
            str(out),
        ]
    )
    if r.returncode or not out.exists():
        if out.exists():
            out.unlink(missing_ok=True)
        return False
    return True


def scene_cuts(clip: Path) -> list[float]:
    r = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_frames",
            "-of",
            "csv=p=0",
            "-f",
            "lavfi",
            f"movie={clip.as_posix()},select=gt(scene\\,0.3)",
        ]
    )
    if r.returncode:
        return []
    times: list[float] = []
    for line in (r.stdout or "").splitlines():
        parts = line.split(",")
        if len(parts) >= 3:
            try:
                times.append(float(parts[2]))
            except ValueError:
                pass
    return times


def audio_stats(clip: Path) -> dict:
    r = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=codec_name,channels,sample_rate",
            "-of",
            "json",
            str(clip),
        ]
    )
    if r.returncode:
        return {"has_audio": False}
    data = json.loads(r.stdout or "{}")
    streams = data.get("streams") or []
    if not streams:
        return {"has_audio": False}
    s0 = streams[0]
    return {
        "has_audio": True,
        "codec": s0.get("codec_name"),
        "channels": s0.get("channels"),
        "sample_rate": s0.get("sample_rate"),
    }


def asr_transcribe(clip: Path) -> dict:
    """Optional Whisper ASR. Needs `uv sync --extra whisper`."""
    try:
        import whisper  # type: ignore
    except ImportError:
        return {
            "ok": False,
            "error": "whisper not installed; run: uv sync --extra whisper",
        }
    try:
        model = whisper.load_model("tiny")
        result = model.transcribe(str(clip), fp16=False)
        text = (result.get("text") or "").strip()
        return {"ok": True, "text": text, "model": "tiny"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


def _normalize(s: str) -> str:
    return " ".join("".join(c.lower() if c.isalnum() or c.isspace() else " " for c in s).split())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--clip", required=True)
    ap.add_argument("--out-dir", default="")
    ap.add_argument("--frames", type=int, default=6)
    ap.add_argument("--expect-cuts", type=int, default=-1, help="-1 = no assertion")
    ap.add_argument("--asr", action="store_true", help="Whisper ASR (needs whisper extra)")
    ap.add_argument("--expect-text", default="", help="substring expected in ASR (with --asr)")
    args = ap.parse_args()
    clip = Path(args.clip)
    if not clip.exists():
        print(f"missing {clip}", file=sys.stderr)
        return 1
    out_dir = Path(args.out_dir) if args.out_dir else clip.parent / f"{clip.stem}_qc"
    out_dir.mkdir(parents=True, exist_ok=True)

    grid = out_dir / "storyboard_strip.jpg"
    extract_grid(clip, grid, count=args.frames)

    wave = out_dir / "waveform.png"
    has_wave = extract_waveform(clip, wave)

    cuts = scene_cuts(clip)
    audio = audio_stats(clip)
    report: dict = {
        "clip": str(clip),
        "duration_sec": probe_duration(clip),
        "storyboard_strip": str(grid),
        "waveform": str(wave) if has_wave else None,
        "scene_cuts": cuts,
        "audio": audio,
    }

    exit_code = 0
    if args.asr:
        asr = asr_transcribe(clip)
        report["asr"] = asr
        if args.expect_text:
            got = _normalize(asr.get("text") or "")
            want = _normalize(args.expect_text)
            if not asr.get("ok"):
                print(f"!! ASR failed: {asr.get('error')}", file=sys.stderr)
                exit_code = 1
            elif want and want not in got:
                print(
                    f"!! ASR miss: expected substring {args.expect_text!r}, got {asr.get('text')!r}",
                    file=sys.stderr,
                )
                exit_code = 1

    (out_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if args.expect_cuts >= 0 and len(cuts) != args.expect_cuts:
        print(
            f"!! expected {args.expect_cuts} scene cuts, found {len(cuts)}",
            file=sys.stderr,
        )
        exit_code = 1
    if exit_code == 0:
        print(f"OK wrote {grid}" + (f" + {wave.name}" if has_wave else " (no waveform)"))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
