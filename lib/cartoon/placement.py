"""Draft / validate animatic placement.json."""

from __future__ import annotations

from typing import Any

_FACINGS = ("left", "right", "camera")


def draft_placement(beat_plan: dict[str, Any]) -> dict[str, Any]:
    beats_out: list[dict[str, Any]] = []
    n = len(beat_plan.get("beats") or [])
    for i, beat in enumerate(beat_plan.get("beats") or []):
        # Fan hero slightly per beat so drafts are not identical stickers
        t = i / max(n - 1, 1)
        hero_x = 0.28 + t * 0.12
        interaction = beat.get("interaction") or ""
        facing = "camera"
        if interaction in ("hide_reveal", "bump", "press_wipe"):
            facing = "right"
        elif interaction in ("fall", "sneeze_chain"):
            facing = "camera"
        elif interaction in ("lock", "stick_close"):
            facing = "left"
        scale = 1.05 if interaction in ("fall", "sneeze_chain", "lock") else 1.0
        beats_out.append(
            {
                "beat_id": beat.get("id"),
                "hero_xy": [round(hero_x, 3), 0.72],
                "buddy_xy": [round(hero_x + 0.14, 3), 0.74],
                "prop_xy": [round(0.62 + t * 0.06, 3), 0.55 if interaction == "fall" else 0.7],
                "facing": facing,
                "scale": scale,
                "notes": beat.get("see") or beat.get("interaction") or "",
            }
        )
    return {
        "version": "1.0",
        "fps": int(beat_plan.get("fps") or 30),
        "approved": False,
        "beats": beats_out,
        "metadata": {"source": "lib.cartoon.placement", "editable": True},
    }


def validate_placement(placement: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(placement, dict):
        return ["placement must be an object"]
    beats = placement.get("beats")
    if not isinstance(beats, list) or not beats:
        return ["placement.beats must be a non-empty array"]
    ids: set[str] = set()
    for i, row in enumerate(beats):
        prefix = f"beats[{i}]"
        if not isinstance(row, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        bid = row.get("beat_id")
        if not bid:
            errors.append(f"{prefix}: missing beat_id")
        elif bid in ids:
            errors.append(f"{prefix}: duplicate beat_id")
        else:
            ids.add(str(bid))
        for key in ("hero_xy", "facing", "scale"):
            if key not in row:
                errors.append(f"{prefix}: missing {key}")
        if row.get("facing") not in _FACINGS and "facing" in row:
            errors.append(f"{prefix}: facing must be left|right|camera")
        xy = row.get("hero_xy")
        if isinstance(xy, list) and len(xy) == 2:
            try:
                float(xy[0])
                float(xy[1])
            except (TypeError, ValueError):
                errors.append(f"{prefix}: hero_xy must be numbers")
        elif "hero_xy" in row:
            errors.append(f"{prefix}: hero_xy must be [x,y]")
    return errors
