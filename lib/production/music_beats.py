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


def estimate_bpm(onsets: list[float], *, min_bpm: float = 60.0, max_bpm: float = 180.0) -> dict[str, Any]:
    """Estimate tempo from inter-onset intervals (IOI), folding double/half tempos."""
    if len(onsets) < 4:
        return {"bpm": None, "beat_sec": None, "confidence": 0.0, "ioi_count": 0}
    raw = np.diff(np.asarray(onsets, dtype=float))
    # Keep a wide raw band, then fold into [min_bpm, max_bpm]
    raw = raw[(raw > 0.05) & (raw < 2.0)]
    if len(raw) < 3:
        return {"bpm": None, "beat_sec": None, "confidence": 0.0, "ioi_count": int(len(raw))}
    lo, hi = 60.0 / max_bpm, 60.0 / min_bpm
    folded: list[float] = []
    for d in raw:
        x = float(d)
        while x < lo:
            x *= 2.0
        while x > hi:
            x *= 0.5
        if lo <= x <= hi:
            folded.append(x)
    if len(folded) < 3:
        return {"bpm": None, "beat_sec": None, "confidence": 0.0, "ioi_count": len(folded)}
    beat_sec = float(np.median(folded))
    bpm = 60.0 / beat_sec if beat_sec > 0 else None
    if bpm is None:
        return {"bpm": None, "beat_sec": None, "confidence": 0.0, "ioi_count": len(folded)}
    close = sum(1 for x in folded if abs(x - beat_sec) / beat_sec <= 0.08)
    conf = close / len(folded)
    return {
        "bpm": round(bpm, 2),
        "beat_sec": round(beat_sec, 4),
        "confidence": round(conf, 3),
        "ioi_count": len(folded),
    }


def bar_grid(
    bpm: float,
    *,
    phase: float = 0.0,
    duration: float,
    beats_per_bar: int = 4,
    bar_lines_only: bool = True,
) -> list[float]:
    """Return bar (or beat) grid times for [0, duration]."""
    if bpm <= 0 or duration <= 0:
        return []
    beat_sec = 60.0 / bpm
    step = beat_sec * (beats_per_bar if bar_lines_only else 1)
    # phase is downbeat offset in seconds (first bar line)
    t0 = phase % step
    times: list[float] = []
    t = t0
    # include 0-adjacent bars covering the span
    while t > 0:
        t -= step
    while t <= duration + 1e-6:
        if t >= -1e-6:
            times.append(round(max(0.0, t), 4))
        t += step
    return times


def fit_bpm_to_cuts(
    cuts: list[float],
    *,
    bpm_min: float = 70.0,
    bpm_max: float = 140.0,
    bpm_step: float = 1.0,
    beats_per_bar: int = 4,
    seed_bpm: float | None = None,
) -> dict[str, Any]:
    """Search BPM + downbeat phase so cuts land near bar lines.

    Phase is searched over one bar in small steps. Returns best bpm/phase and MAE.
    """
    flexible = [float(c) for c in cuts]
    if not flexible:
        return {"bpm": None, "phase": 0.0, "mae": None, "hits": 0}
    duration = max(flexible) + 4.0
    candidates: list[float] = list(
        np.arange(bpm_min, bpm_max + bpm_step * 0.5, bpm_step, dtype=float)
    )
    if seed_bpm is not None:
        # Prefer neighbourhood of measured tempo
        local = [
            seed_bpm + d
            for d in (-4, -2, -1, 0, 1, 2, 4)
            if bpm_min <= seed_bpm + d <= bpm_max
        ]
        for b in local:
            if all(abs(b - c) > 1e-6 for c in candidates):
                candidates.append(float(b))

    best: dict[str, Any] | None = None
    for bpm in candidates:
        beat_sec = 60.0 / bpm
        bar_sec = beat_sec * beats_per_bar
        # phase samples: 0 .. bar_sec
        n_phase = max(8, int(round(bar_sec / 0.05)))
        for pi in range(n_phase):
            phase = (pi / n_phase) * bar_sec
            grid = bar_grid(bpm, phase=phase, duration=duration, beats_per_bar=beats_per_bar)
            if not grid:
                continue
            errs = []
            for c in flexible:
                g = min(grid, key=lambda x: abs(x - c))
                errs.append(abs(g - c))
            mae = float(np.mean(errs))
            hits = sum(1 for e in errs if e <= 0.3)
            row = {
                "bpm": round(float(bpm), 2),
                "phase": round(phase, 4),
                "mae": round(mae, 4),
                "hits_within_0_3": hits,
                "cut_count": len(flexible),
            }
            if best is None or mae < best["mae"] - 1e-9 or (
                abs(mae - best["mae"]) < 1e-9 and hits > best["hits_within_0_3"]
            ):
                best = row
    return best or {"bpm": None, "phase": 0.0, "mae": None, "hits": 0}


def snap_times_to_grid(
    times: list[float],
    grid: list[float],
    *,
    tolerance: float = 0.3,
    locked: set[int] | None = None,
) -> list[dict[str, Any]]:
    """Snap each time to the nearest grid line within tolerance."""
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
                    "grid": "bar",
                }
            )
            continue
        if not grid:
            rows.append(
                {
                    "index": i,
                    "original": round(t, 4),
                    "snapped": round(t, 4),
                    "delta": 0.0,
                    "snapped_bool": False,
                    "locked": False,
                    "grid": "bar",
                }
            )
            continue
        best = min(grid, key=lambda g: abs(g - t))
        delta = best - t
        ok = abs(delta) <= tolerance + 1e-9
        rows.append(
            {
                "index": i,
                "original": round(t, 4),
                "snapped": round(best if ok else t, 4),
                "delta": round(delta if ok else 0.0, 4),
                "snapped_bool": ok and abs(delta) > 1e-4,
                "locked": False,
                "grid": "bar",
            }
        )
    return rows


def bpm_fidelity(requested: float, measured: float | None) -> dict[str, Any]:
    """Compare music_gen --bpm to onset-estimated BPM (ACE-Step fidelity check)."""
    base = {"requested_bpm": requested, "measured_bpm": measured}
    if measured is None or requested <= 0:
        return {
            **base,
            "ok": False,
            "matched_bpm": None,
            "delta_bpm": None,
            "rel_error": None,
            "within_5pct": False,
        }
    # Allow half/double tempo confusion
    cands = [measured, measured * 2, measured * 0.5]
    best = min(cands, key=lambda m: abs(m - requested))
    delta = best - requested
    rel = abs(delta) / requested
    return {
        **base,
        "ok": rel <= 0.05,
        "matched_bpm": round(best, 2),
        "delta_bpm": round(delta, 2),
        "rel_error": round(rel, 4),
        "within_5pct": rel <= 0.05,
    }


def repaint_windows(
    cuts: list[float],
    *,
    duration: float,
    window: float = 2.0,
    min_span: float = 1.0,
) -> list[dict[str, float]]:
    """Build non-overlapping ACE-Step repaint intervals around act cuts.

    Each cut at ``t`` becomes ``[t - window, t + window]`` clamped to
    ``[0, duration]``. Overlapping intervals merge so sequential repaints
    do not thrash the same region twice. Process later windows first when
    chaining (caller should reverse) so earlier splice context stays fresh.
    """
    if duration <= 0 or window <= 0 or not cuts:
        return []
    spans: list[tuple[float, float]] = []
    for t in sorted(float(c) for c in cuts):
        if t < 0 or t > duration:
            continue
        start = max(0.0, t - window)
        end = min(duration, t + window)
        if end - start < min_span:
            # Expand toward the longer side so ACE-Step still has a usable mask.
            mid = (start + end) / 2.0
            start = max(0.0, mid - min_span / 2.0)
            end = min(duration, start + min_span)
            start = max(0.0, end - min_span)
        if end - start < 0.05:
            continue
        spans.append((start, end))
    if not spans:
        return []
    merged: list[list[float]] = [[spans[0][0], spans[0][1]]]
    for start, end in spans[1:]:
        if start <= merged[-1][1] + 1e-6:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [{"start": round(a, 4), "end": round(b, 4)} for a, b in merged]
