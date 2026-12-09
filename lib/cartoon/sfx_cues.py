"""Derive SFX / music cue sheet from compiled action_timeline (no audio render)."""

from __future__ import annotations

from typing import Any

_FX_TO_SFX = {
    "kick": "hit_thud",
    "punch": "hit_pop",
    "flash": "whoosh_short",
    "shake": "rattle",
    "squash": "land_soft",
    "shadow_lift0": None,
}


def sfx_cues_from_timeline(timeline: dict[str, Any]) -> dict[str, Any]:
    fps = int(timeline.get("fps") or 30)
    cues: list[dict[str, Any]] = []
    for beat in timeline.get("beats") or []:
        bid = beat.get("id")
        base = int(beat.get("from") or 0)
        for action in beat.get("actions") or []:
            kind = action.get("kind")
            at = base + int(action.get("at") or 0)
            if kind == "impact":
                for fx in action.get("fx") or ["kick"]:
                    sfx = _FX_TO_SFX.get(str(fx))
                    if not sfx:
                        continue
                    cues.append(
                        {
                            "frame": at,
                            "sec": round(at / fps, 3),
                            "beat": bid,
                            "sfx": sfx,
                            "fx": fx,
                            "gain_db": -6,
                        }
                    )
            elif kind == "caption_cue" and beat.get("caption"):
                cues.append(
                    {
                        "frame": at,
                        "sec": round(at / fps, 3),
                        "beat": bid,
                        "sfx": "ui_caption",
                        "text": beat.get("caption"),
                        "gain_db": -18,
                    }
                )
            elif kind == "sneeze_chain" or (
                kind == "perform" and action.get("pose") == "sneeze"
            ):
                cues.append(
                    {
                        "frame": at,
                        "sec": round(at / fps, 3),
                        "beat": bid,
                        "sfx": "sneeze",
                        "gain_db": -3,
                    }
                )

    # De-dupe identical frame+sfx
    seen: set[tuple[Any, Any]] = set()
    unique: list[dict[str, Any]] = []
    for c in sorted(cues, key=lambda x: (x["frame"], x["sfx"])):
        key = (c["frame"], c["sfx"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(c)

    return {
        "version": "1.0",
        "fps": fps,
        "music": {
            "role": "bed",
            "duck_under_speech_db": -12,
            "note": "Add bed only after look-still; VO deferred",
        },
        "cues": unique,
        "film_regen_allowed": False,
        "metadata": {"source": "lib.cartoon.sfx_cues"},
    }
