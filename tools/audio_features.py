#!/usr/bin/env python3
"""Bake per-frame band energy for a picture that should hit the mix.

Remotion must not decode audio while it renders. This writes
artifacts/audio_features.json: one low/mid/high row per frame, plus onset
times in seconds. The composition reads a row with energyAt() from
lib/audio/features.ts.

Usage:
    uv sync --extra audio
    uv run tools/audio_features.py --input music.wav --fps 30 --out projects/my-video/artifacts/audio_features.json
    uv run tools/audio_features.py --project projects/my-video --input public/audio/bed.mp3

Bands: low 20-250 Hz, mid 250-4000 Hz, high 4000 Hz to Nyquist. All three
share one peak, so a bass hit stays near 0 in the high band. librosa loads
the file and marks onsets. Install it with: uv sync --extra audio
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

DEFAULT_FPS = 30
DEFAULT_SR = 22050


class MissingLibrosa(RuntimeError):
    """Raised when the audio extra is not installed."""


def _librosa():
    try:
        import librosa
    except ImportError as exc:
        raise MissingLibrosa(
            "librosa is not installed. From the toolkit root: uv sync --extra audio"
        ) from exc
    return librosa


def load_mono(path: Path, sr: int = DEFAULT_SR) -> tuple[np.ndarray, int]:
    """Load a mix as mono float samples at sr."""
    librosa = _librosa()
    samples, got = librosa.load(str(path), sr=sr, mono=True)
    return np.asarray(samples, dtype=np.float64), int(got)


def detect_onsets(samples: np.ndarray, sr: int) -> list[float]:
    """Onset times in seconds, from librosa."""
    librosa = _librosa()
    times = librosa.onset.onset_detect(y=samples, sr=sr, units="time")
    return [round(float(t), 3) for t in np.asarray(times).reshape(-1)]


def _band(spec: np.ndarray, freqs: np.ndarray, lo: float, hi: float | None) -> float:
    upper = float(freqs[-1]) + 1.0 if hi is None else hi
    mask = (freqs >= lo) & (freqs < upper)
    if not np.any(mask):
        return 0.0
    return float(spec[mask].sum())


def bands_for_frames(samples: np.ndarray, sr: int, fps: int) -> list[dict]:
    """Low/mid/high energy, one object per frame, scaled by one shared peak.

    A quiet band stays quiet. An empty buffer yields a single silent frame.
    """
    y = np.asarray(samples, dtype=np.float64).reshape(-1)
    if fps < 1:
        raise ValueError("fps must be >= 1")
    if sr < 1:
        raise ValueError("sample rate must be >= 1")
    if y.size == 0:
        return [{"low": 0.0, "mid": 0.0, "high": 0.0}]

    n_frames = max(1, int(round(y.size / sr * fps)))
    edges = np.linspace(0, y.size, n_frames + 1).astype(int)
    raw = np.zeros((n_frames, 3), dtype=np.float64)
    for i in range(n_frames):
        seg = y[edges[i] : edges[i + 1]]
        if seg.size < 16:
            continue
        window = np.hanning(seg.size)
        spec = np.abs(np.fft.rfft(seg * window)) ** 2
        freqs = np.fft.rfftfreq(seg.size, d=1.0 / sr)
        raw[i, 0] = _band(spec, freqs, 20.0, 250.0)
        raw[i, 1] = _band(spec, freqs, 250.0, 4000.0)
        raw[i, 2] = _band(spec, freqs, 4000.0, None)
    peak = float(raw.max())
    if peak <= 1e-12:
        peak = 1.0
    norm = raw / peak
    rows: list[dict] = []
    for i in range(n_frames):
        rows.append(
            {
                "low": round(float(norm[i, 0]), 4),
                "mid": round(float(norm[i, 1]), 4),
                "high": round(float(norm[i, 2]), 4),
            }
        )
    return rows


def build_document(
    samples: np.ndarray,
    sr: int,
    fps: int,
    onsets: list[float],
    analyzer: str = "librosa",
) -> dict:
    return {
        "version": 1,
        "fps": fps,
        "sample_rate": sr,
        "analyzer": analyzer,
        "bands_hz": {
            "low": [20, 250],
            "mid": [250, 4000],
            "high": [4000, None],
        },
        "frames": bands_for_frames(samples, sr, fps),
        "onsets_sec": onsets,
    }


def fps_from_project(project: Path) -> int | None:
    path = project / "project.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    for key in ("fps",):
        if data.get(key):
            return int(data[key])
    video = data.get("video")
    if isinstance(video, dict) and video.get("fps"):
        return int(video["fps"])
    return None


def write_features(source: Path, dest: Path, fps: int, sr: int = DEFAULT_SR) -> dict:
    samples, got = load_mono(source, sr)
    document = build_document(samples, got, fps, detect_onsets(samples, got))
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return document


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="WAV or MP3 mix")
    parser.add_argument("--out", help="JSON path (default: <project>/artifacts/audio_features.json)")
    parser.add_argument("--project", help="Project directory, used for default --out and fps")
    parser.add_argument("--fps", type=int, help=f"Frames per second (default {DEFAULT_FPS}, or project.json)")
    parser.add_argument("--sr", type=int, default=DEFAULT_SR, help=f"Analysis sample rate (default {DEFAULT_SR})")
    args = parser.parse_args(argv)

    source = Path(args.input)
    if not source.is_file():
        print(f"input not found: {source}", file=sys.stderr)
        return 2

    project = Path(args.project).resolve() if args.project else None
    if args.out:
        dest = Path(args.out)
    elif project is not None:
        dest = project / "artifacts" / "audio_features.json"
    else:
        print("pass --out or --project", file=sys.stderr)
        return 2

    fps = args.fps
    if fps is None and project is not None:
        fps = fps_from_project(project)
    if fps is None:
        fps = DEFAULT_FPS
    if fps < 1:
        print("fps must be >= 1", file=sys.stderr)
        return 2

    try:
        document = write_features(source, dest, fps, args.sr)
    except MissingLibrosa as exc:
        print(str(exc), file=sys.stderr)
        return 2

    print(
        f"wrote {dest} ({len(document['frames'])} frames, "
        f"{len(document['onsets_sec'])} onsets, fps={fps})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
