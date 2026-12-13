"""Release-notes scene brief: screen / action / target / narration over a kit.

Agents draft these before rebuilding `templates/ds-release-notes` scenes. Recurring
shapes become `video_job` scenes later; for now validate the contract and list kits.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

VERSION = "1.0"

KITS = ("room", "dash", "ac", "cards", "custom")
ACTIONS = (
    "click",
    "type",
    "hover",
    "scroll",
    "toggle",
    "select",
    "open",
    "close",
    "pan",
    "wait",
    "cut",
)


def empty_brief(
    *,
    release: str = "",
    brand: str = "digital-samba",
    title: str = "",
) -> dict[str, Any]:
    return {
        "version": VERSION,
        "release": release,
        "brand": brand,
        "title": title,
        "kits": ["room", "dash", "ac"],
        "scenes": [],
    }


def scene_stub(
    scene_id: str,
    *,
    screen: str,
    action: str = "click",
    target: str = "",
    narration: str = "",
    kit: str = "room",
) -> dict[str, Any]:
    return {
        "id": scene_id,
        "kit": kit,
        "screen": screen,  # rebuilt UI surface, e.g. room.settings.captions
        "action": action,
        "target": target,  # control / string / cue word the cursor hits
        "narration": narration,
        "phrases": [],  # optional list of phrase file stems
        "notes": "",
    }


def validate_brief(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["brief must be a JSON object"]
    if data.get("version") != VERSION:
        errors.append(f"unsupported version {data.get('version')!r} (want {VERSION})")
    if not data.get("release"):
        errors.append("missing release (e.g. '650')")
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        errors.append("scenes must be a non-empty list")
        return errors
    ids: set[str] = set()
    for i, sc in enumerate(scenes):
        prefix = f"scenes[{i}]"
        if not isinstance(sc, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        sid = sc.get("id")
        if not sid or not isinstance(sid, str):
            errors.append(f"{prefix}: missing id")
        elif sid in ids:
            errors.append(f"{prefix}: duplicate id {sid!r}")
        else:
            ids.add(sid)
        kit = sc.get("kit") or "room"
        if kit not in KITS:
            errors.append(f"{prefix}: kit must be one of {KITS}")
        for key in ("screen", "action", "narration"):
            if not str(sc.get(key) or "").strip():
                errors.append(f"{prefix}: missing {key}")
        action = sc.get("action")
        if action and action not in ACTIONS:
            errors.append(f"{prefix}: unknown action {action!r} (want one of {ACTIONS})")
        if action in ("click", "type", "toggle", "select", "hover") and not str(sc.get("target") or "").strip():
            errors.append(f"{prefix}: action {action!r} needs a target")
    return errors


def load_brief(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: brief must be an object")
    return data


def save_brief(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
