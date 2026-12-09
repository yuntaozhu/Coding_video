"""Fables-style story flow catalog → selected flow document / beat skeleton."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CATALOG = (
    ROOT
    / ".agents"
    / "skills"
    / "cartoon-story-craft"
    / "templates"
    / "story_flows.example.json"
)


def load_flow_catalog(path: Path | None = None) -> dict[str, Any]:
    p = path or DEFAULT_CATALOG
    data = json.loads(p.read_text(encoding="utf-8"))
    flows = data.get("flows") if isinstance(data, dict) else {}
    if not isinstance(flows, dict):
        return {}
    return flows


def list_flows(catalog: dict[str, Any] | None = None) -> list[str]:
    return sorted((catalog or load_flow_catalog()).keys())


def select_flow(
    flow_id: str,
    *,
    catalog: dict[str, Any] | None = None,
    fps: int = 30,
    dur_per_beat: int = 225,
) -> dict[str, Any]:
    flows = catalog or load_flow_catalog()
    if flow_id not in flows:
        raise KeyError(f"unknown flow_id {flow_id!r}; have {sorted(flows)}")
    raw = flows[flow_id]
    slots_in = raw.get("slots") or []
    slots: list[dict[str, Any]] = []
    for s in slots_in:
        if not isinstance(s, dict):
            continue
        slot = dict(s)
        slot.setdefault("dur", dur_per_beat)
        slot.setdefault("see", f"TODO picture for {slot.get('id')}")
        slots.append(slot)
    return {
        "version": "1.0",
        "flow_id": flow_id,
        "title": raw.get("title") or flow_id,
        "fps": fps,
        "duration_hint_sec": round(len(slots) * dur_per_beat / fps, 2),
        "slots": slots,
        "film_regen_allowed": False,
    }


def flow_to_beat_plan(selection: dict[str, Any], *, hero: str = "hero", secondary: str = "buddy") -> dict[str, Any]:
    fps = int(selection.get("fps") or 30)
    beats: list[dict[str, Any]] = []
    cursor = 0
    for slot in selection.get("slots") or []:
        dur = int(slot.get("dur") or 225)
        beats.append(
            {
                "id": slot.get("id"),
                "from": cursor,
                "dur": dur,
                "interaction": slot.get("interaction"),
                "cam": slot.get("cam") or "hold",
                "hero": hero,
                "secondary": secondary,
                "ground": "stage floor",
                "see": slot.get("see"),
                "caption": slot.get("caption") or "",
                "plate": "default",
            }
        )
        cursor += dur
    return {
        "version": "1.0",
        "fps": fps,
        "duration_frames": cursor,
        "flow_id": selection.get("flow_id"),
        "beats": beats,
        "film_regen_allowed": False,
    }


def validate_flow_selection(doc: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not doc.get("flow_id"):
        errors.append("missing flow_id")
    slots = doc.get("slots")
    if not isinstance(slots, list) or not slots:
        errors.append("slots empty")
        return errors
    for i, s in enumerate(slots):
        if not isinstance(s, dict):
            errors.append(f"slots[{i}] not object")
            continue
        if not s.get("id"):
            errors.append(f"slots[{i}] missing id")
        if not s.get("interaction"):
            errors.append(f"slots[{i}] missing interaction")
    return errors
