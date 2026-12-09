"""Contact-sheet frame list from action_timeline (for stills / qc later)."""

from __future__ import annotations

from typing import Any


def contact_frames_from_timeline(timeline: dict[str, Any]) -> dict[str, Any]:
    fps = int(timeline.get("fps") or 30)
    frames: list[dict[str, Any]] = []
    for beat in timeline.get("beats") or []:
        bid = beat.get("id")
        base = int(beat.get("from") or 0)
        # establish
        frames.append(
            {
                "frame": base + 4,
                "beat": bid,
                "label": "establish",
                "sec": round((base + 4) / fps, 3),
            }
        )
        for action in beat.get("actions") or []:
            kind = action.get("kind")
            if kind in ("impact", "perform", "caption_cue"):
                f = base + int(action.get("at") or 0)
                frames.append(
                    {
                        "frame": f,
                        "beat": bid,
                        "label": kind,
                        "pose": action.get("pose"),
                        "sec": round(f / fps, 3),
                    }
                )
        # end hold
        end = base + int(beat.get("dur") or 0) - 6
        if end > base:
            frames.append(
                {
                    "frame": end,
                    "beat": bid,
                    "label": "hold",
                    "sec": round(end / fps, 3),
                }
            )

    # de-dupe by frame keeping first label
    seen: set[int] = set()
    unique: list[dict[str, Any]] = []
    for row in sorted(frames, key=lambda r: r["frame"]):
        if row["frame"] in seen:
            continue
        seen.add(row["frame"])
        unique.append(row)

    look = timeline.get("look_still") or {}
    return {
        "version": "1.0",
        "fps": fps,
        "look_still_frame": look.get("frame"),
        "frames": unique,
        "count": len(unique),
        "film_regen_allowed": False,
        "note": "Use with Remotion still batch after regen gate; not a render.",
    }
