"""Detect music onsets and snap flexible cut times to nearby beats.

Cheapest step of ROADMAP "Music that follows the picture":
snap act cuts / line entrances to onsets within ±tolerance (default 0.3s).
Never move narration-anchored boundaries.

Onset detection adapted from tools/pick_music.py (same flux + local threshold).
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import numpy as np

SR = 22050
HOP = 512
WIN = 2048
FPS = SR / HOP


def decode_mono(path: Path) -> np.ndarray:
    raw = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-ac",
            "1",
            "-ar",
            str(SR),
            "-f",
            "f32le",
            "-",
        ],
        check=True,
        capture_output=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32)


def detect_onsets(path: Path) -> list[float]:
    """Return onset times in seconds (at most one per 0.1s)."""
    x = decode_mono(path)
    n = 1 + max(0, (len(x) - WIN) // HOP)
    if n < 3:
        return []
    idx = np.arange(WIN)[None, :] + HOP * np.arange(n)[:, None]
    pad = np.pad(x, (0, max(0, int(idx.max()) + 1 - len(x))))
    fr = pad[idx]
    mag = np.abs(np.fft.rfft(fr * np.hanning(WIN), axis=1))
    logmag = np.log1p(100 * mag)
    flux = np.concatenate([[0.0], np.maximum(0, np.diff(logmag, axis=0)).sum(axis=1)])
    k = max(1, int(1.5 * FPS))
    smooth = np.convolve(flux, np.ones(k) / k, mode="same")
    thr = np.maximum(smooth + flux.std(), 0.2 * np.percentile(flux, 99.5))
    peaks = [
        i
        for i in range(1, len(flux) - 1)
        if flux[i] > thr[i] and flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1]
    ]
    onsets_i: list[int] = []
    for i in peaks:
        if not onsets_i or i - onsets_i[-1] >= 0.1 * FPS:
            onsets_i.append(i)
    return [round(i / FPS, 4) for i in onsets_i]


def nearest_onset(t: float, onsets: list[float], tolerance: float) -> tuple[float, float] | None:
    """Return (onset, delta) if some onset lies within ±tolerance of t."""
    if not onsets:
        return None
    best = min(onsets, key=lambda o: abs(o - t))
    delta = best - t
    if abs(delta) <= tolerance + 1e-9:
        return best, delta
    return None


def snap_times(
    times: list[float],
    onsets: list[float],
    *,
    tolerance: float = 0.3,
    locked: set[int] | None = None,
) -> list[dict[str, Any]]:
    """Snap each time to the nearest onset within tolerance.

    locked indices are left unchanged (narration / word-anchor boundaries).
    """
    locked = locked or set()
    rows: list[dict[str, Any]] = []
    for i, t in enumerate(times):
        if i in locked:
            rows.append(
                {
                    "index": i,
                    "original": round(t, 4),
                    "snapped": round(t, 4),
                    "delta": 0.0,
                    "snapped_bool": False,
                    "locked": True,
                }
            )
            continue
        hit = nearest_onset(t, onsets, tolerance)
        if hit is None:
            rows.append(
                {
                    "index": i,
                    "original": round(t, 4),
                    "snapped": round(t, 4),
                    "delta": 0.0,
                    "snapped_bool": False,
                    "locked": False,
                }
            )
        else:
            onset, delta = hit
            rows.append(
                {
                    "index": i,
                    "original": round(t, 4),
                    "snapped": round(onset, 4),
                    "delta": round(delta, 4),
                    "snapped_bool": abs(delta) > 1e-4,
                    "locked": False,
                }
            )
    return rows


def boundaries_from_scene_plan(plan: dict[str, Any]) -> tuple[list[float], set[int]]:
    """Interior boundaries between scenes + locked indices (anchored / VO-led)."""
    scenes = [s for s in (plan.get("scenes") or []) if isinstance(s, dict)]
    times: list[float] = []
    locked: set[int] = set()
    for i in range(len(scenes) - 1):
        a, b = scenes[i], scenes[i + 1]
        # Prefer explicit end of A / start of B
        t = a.get("end_sec")
        if t is None:
            t = b.get("start_sec")
        if t is None:
            continue
        times.append(float(t))
        # Lock if either side has sentence anchors (narration-driven)
        if a.get("anchors") or b.get("anchors"):
            locked.add(len(times) - 1)
        # Lock VO-led footage that is not exclude_from_vo_sync
        if not a.get("exclude_from_vo_sync") and a.get("type") not in (
            "footage_beat",
            "end_card",
            "endcard",
        ):
            # flexible only when explicitly motion/music-led or footage_beat
            if str(a.get("visual_mode") or "") not in ("live_action", "hybrid") and a.get(
                "type"
            ) not in ("footage_beat", "story_beat", "cartoon_beat"):
                locked.add(len(times) - 1)
    return times, locked


def apply_scene_plan_boundaries(plan: dict[str, Any], snaps: list[dict[str, Any]]) -> dict[str, Any]:
    """Return a copy of plan with scene start/end shifted to snapped boundaries."""
    import copy

    out = copy.deepcopy(plan)
    scenes = [s for s in (out.get("scenes") or []) if isinstance(s, dict)]
    for snap in snaps:
        if not snap.get("snapped_bool"):
            continue
        i = int(snap["index"])
        new_t = float(snap["snapped"])
        if i >= len(scenes) - 1:
            continue
        a, b = scenes[i], scenes[i + 1]
        a["end_sec"] = round(new_t, 4)
        if "start_sec" in a and "duration_sec" in a:
            a["duration_sec"] = round(float(a["end_sec"]) - float(a["start_sec"]), 4)
        elif "start_sec" in a:
            a["duration_sec"] = round(new_t - float(a["start_sec"]), 4)
        b["start_sec"] = round(new_t, 4)
        if "end_sec" in b:
            b["duration_sec"] = round(float(b["end_sec"]) - new_t, 4)
    out["scenes"] = scenes
    return out


def boundaries_from_edl(edl: dict[str, Any]) -> list[float]:
    """Cumulative beat ends (interior cuts) from an EDL timeline."""
    t = 0.0
    cuts: list[float] = []
    beats = [b for b in (edl.get("timeline") or []) if isinstance(b, dict)]
    for i, beat in enumerate(beats):
        dur = float(beat.get("duration") or 0)
        if beat.get("type") == "clip" and beat.get("start") is not None and beat.get("end") is not None:
            dur = float(beat["end"]) - float(beat["start"])
        t += max(0.0, dur)
        if i < len(beats) - 1:
            cuts.append(round(t, 4))
    return cuts
