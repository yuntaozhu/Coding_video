"""Structural motion QA + optional PNG energy (stickman verify distill)."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def motion_qa_checklist(
    timeline: dict[str, Any],
    contact: dict[str, Any] | None = None,
) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    beats = timeline.get("beats") or []
    items.append(
        {
            "id": "MQ0",
            "status": "pass" if beats else "fail",
            "detail": f"{len(beats)} beats in timeline",
        }
    )
    impact_beats = sum(
        1
        for b in beats
        if any(a.get("kind") == "impact" for a in (b.get("actions") or []))
    )
    items.append(
        {
            "id": "MQ1",
            "status": "pass" if impact_beats else "warn",
            "detail": f"{impact_beats} beats with impact",
        }
    )
    idle_beats = sum(
        1
        for b in beats
        if any(a.get("kind") == "living_idle" for a in (b.get("actions") or []))
    )
    items.append(
        {
            "id": "MQ2",
            "status": "pass" if idle_beats == len(beats) else "warn",
            "detail": f"{idle_beats}/{len(beats)} beats have living_idle",
        }
    )
    if contact:
        count = int(contact.get("count") or len(contact.get("frames") or []))
        items.append(
            {
                "id": "MQ3",
                "status": "pass" if count >= max(4, len(beats)) else "warn",
                "detail": f"contact_frames count={count}",
            }
        )
    else:
        items.append(
            {
                "id": "MQ3",
                "status": "warn",
                "detail": "no contact_frames.json yet",
            }
        )
    return {
        "items": items,
        "film_regen_allowed": False,
        "note": "Pixel energy runs only when still PNGs exist under stills_dir",
    }


def png_motion_energy(stills_dir: Path) -> dict[str, Any]:
    """Mean abs frame-to-frame diff across sorted PNGs (Pillow)."""
    paths = sorted(stills_dir.glob("*.png"))
    if len(paths) < 2:
        return {
            "ok": False,
            "reason": "need >=2 pngs",
            "pairs": [],
            "film_regen_allowed": False,
        }
    try:
        from PIL import Image
        import numpy as np
    except ImportError:
        return {
            "ok": False,
            "reason": "pillow/numpy unavailable",
            "pairs": [],
            "film_regen_allowed": False,
        }

    pairs: list[dict[str, Any]] = []
    prev = None
    prev_name = None
    for path in paths:
        img = Image.open(path).convert("L").resize((160, 90))
        arr = np.asarray(img, dtype=np.float32)
        if prev is not None:
            energy = float(np.mean(np.abs(arr - prev)))
            pairs.append(
                {
                    "a": prev_name,
                    "b": path.name,
                    "energy": round(energy, 3),
                    "flat": energy < 1.5,
                }
            )
        prev = arr
        prev_name = path.name

    flat = [p for p in pairs if p["flat"]]
    return {
        "ok": True,
        "pairs": pairs,
        "flat_pairs": len(flat),
        "warn": len(flat) > max(1, len(pairs) // 3),
        "film_regen_allowed": False,
    }
