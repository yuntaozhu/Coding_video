"""Draft shot packets from beat_plan (+ optional placement)."""

from __future__ import annotations

from typing import Any


def draft_shot_packets(
    plan: dict[str, Any],
    placement: dict[str, Any] | None = None,
) -> dict[str, Any]:
    place_by = {}
    if placement:
        for row in placement.get("beats") or []:
            if isinstance(row, dict) and row.get("beat_id"):
                place_by[str(row["beat_id"])] = row

    packets: list[dict[str, Any]] = []
    prefer_turn = {"fall", "sneeze_chain", "lock", "land"}
    for beat in plan.get("beats") or []:
        if not isinstance(beat, dict):
            continue
        bid = str(beat.get("id") or "")
        place = place_by.get(bid) or {}
        interaction = beat.get("interaction")
        packets.append(
            {
                "beat_id": bid,
                "intent": beat.get("see") or beat.get("caption") or interaction,
                "camera": beat.get("camera") or "hold",
                "hero": beat.get("hero"),
                "prop": beat.get("prop"),
                "contact": beat.get("contact") or beat.get("ground"),
                "blocking": {
                    "hero_xy": place.get("hero_xy"),
                    "facing": place.get("facing"),
                    "scale": place.get("scale"),
                },
                "interaction": interaction,
                "look_still": interaction in prefer_turn,
                "risks": [],
                "notes": "approve before still_batch / plates",
            }
        )
        if place and place.get("facing") == "camera" and interaction not in prefer_turn:
            packets[-1]["risks"].append("flat camera facing on non-turn beat")

    return {
        "version": "1.0",
        "fps": int(plan.get("fps") or 30),
        "packets": packets,
        "approved": False,
        "film_regen_allowed": False,
    }


def validate_shot_packets(doc: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    packets = doc.get("packets")
    if not isinstance(packets, list) or not packets:
        return ["packets empty"]
    for i, p in enumerate(packets):
        if not isinstance(p, dict):
            errors.append(f"packets[{i}] not object")
            continue
        if not p.get("beat_id"):
            errors.append(f"packets[{i}] missing beat_id")
        if not p.get("intent"):
            errors.append(f"packets[{i}] missing intent")
    return errors
