"""Chapter grouping + YouTube chapter rules for youtube-longform builds."""

from __future__ import annotations

import math
from typing import Any


def estimate_duration(text: str, *, wps: float = 2.5) -> float:
    """Fallback VO length when vo_durations.json has no measured value (~150 wpm)."""
    return max(2.0, len((text or "").split()) / max(wps, 0.1))


def fmt_ts(seconds: float) -> str:
    """YouTube chapter timestamp: M:SS, or H:MM:SS past an hour."""
    s = int(seconds)
    h, m, sec = s // 3600, (s % 3600) // 60, s % 60
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def fmt_srt(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_timeline(
    scenes: list[dict[str, Any]],
    durations: dict[str, float],
    *,
    fps: int = 30,
    lead: float = 0.4,
    tail: float = 0.8,
    start_pad: float = 0.3,
    end_pad: float = 1.5,
) -> tuple[list[dict[str, Any]], float]:
    """Group scenes into chapters and anchor every scene to real VO durations.

    Chapter lengths are rounded to whole frames so concatenated chapters land
    where the audio track expects them. Mutates scene dicts with _local_start,
    _vo_local, _vo, _measured, _dur (same contract as templates/youtube-longform).
    """
    chapters: list[dict[str, Any]] = []
    for s in scenes:
        title = s.get("chapter") or (chapters[-1]["title"] if chapters else "Intro")
        if not chapters or title != chapters[-1]["title"]:
            chapters.append({"title": title, "scenes": []})
        chapters[-1]["scenes"].append(s)

    t = 0.0
    for ci, ch in enumerate(chapters):
        ch["index"] = ci + 1
        ch["start"] = t
        local = start_pad if ci == 0 else 0.0
        for s in ch["scenes"]:
            sid = str(s.get("id") or "")
            measured = sid in durations
            vo = float(durations.get(sid) or estimate_duration(str(s.get("text") or "")))
            s["_local_start"] = local
            s["_vo_local"] = local + lead
            s["_vo"] = vo
            s["_measured"] = measured
            s["_dur"] = lead + vo + tail
            local += s["_dur"]
        if ci == len(chapters) - 1:
            local += end_pad
        ch["duration"] = math.ceil(local * fps - 1e-6) / fps
        t += ch["duration"]
    return chapters, t


def youtube_chapter_notes(chapters: list[dict[str, Any]]) -> list[str]:
    """Warnings when YouTube will ignore the chapter list (≥3 chapters, each ≥10s)."""
    notes: list[str] = []
    if len(chapters) < 3:
        notes.append(f"only {len(chapters)} chapter(s); YouTube needs at least 3 for the list to activate")
    for ch in chapters:
        dur = float(ch.get("duration") or 0)
        if dur < 10:
            notes.append(f"chapter {ch.get('index')} {ch.get('title')!r} is {dur:.1f}s (<10s)")
    return notes
