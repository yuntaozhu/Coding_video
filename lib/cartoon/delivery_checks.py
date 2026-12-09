"""Grounding + same-world delivery checks for cartoon readiness."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

# Ideogram / flat stickers that must not share a delivery composition with clay.
FORBIDDEN_FLAT_CAST = (
    "handdrawn/tanbao.png",
    "public/handdrawn/tanbao.png",
)

DELIVERY_COMPOSITION_MARKERS = (
    "CartoonFilmDelivery",
    "CartoonFilm",
    'composition": "CartoonFilm',
    "composition: 'CartoonFilm",
    'composition": "CartoonFilmDelivery',
)


def _load_json(path: Path) -> dict[str, Any] | list[Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None


def check_beat_grounds(project: Path) -> dict[str, Any]:
    """Every compiled / scene beat should name a ground line."""
    cartoon = project / "artifacts" / "cartoon"
    timeline = _load_json(cartoon / "action_timeline.json")
    scene_plan = _load_json(project / "artifacts" / "scene_plan.json")
    missing: list[str] = []

    beats: list[dict[str, Any]] = []
    if isinstance(timeline, dict):
        beats = list(timeline.get("beats") or [])
    elif isinstance(timeline, list):
        beats = timeline

    if not beats and isinstance(scene_plan, dict):
        beats = list(scene_plan.get("scenes") or [])

    for b in beats:
        if not isinstance(b, dict):
            continue
        bid = str(b.get("id") or b.get("beat_id") or "?")
        ground = b.get("ground")
        if not ground:
            missing.append(bid)

    ok = len(missing) == 0 and len(beats) > 0
    return {
        "id": "beat_grounds",
        "ok": ok,
        "blocker": True,
        "detail": (
            "every beat has ground"
            if ok
            else f"beats missing ground: {', '.join(missing[:8]) or 'no beats'}"
        ),
    }


def check_placement_anchors(project: Path) -> dict[str, Any]:
    cartoon = project / "artifacts" / "cartoon"
    data = _load_json(cartoon / "placement.json")
    if not isinstance(data, dict):
        return {
            "id": "placement_anchors",
            "ok": False,
            "blocker": True,
            "detail": "placement.json missing or invalid",
        }
    beats = data.get("beats") or []
    bad = 0
    for b in beats:
        if not isinstance(b, dict):
            bad += 1
            continue
        for key in ("hero_xy", "buddy_xy", "prop_xy"):
            xy = b.get(key)
            if not (isinstance(xy, list) and len(xy) == 2):
                bad += 1
                break
    ok = bad == 0 and len(beats) > 0
    grounds = data.get("grounds") if isinstance(data.get("grounds"), dict) else {}
    has_seat = bool(grounds.get("tableTop") or grounds.get("sandY"))
    return {
        "id": "placement_anchors",
        "ok": ok,
        "blocker": True,
        "detail": (
            f"{len(beats)} beat anchors"
            + ("; grounds.tableTop/sandY set" if has_seat else "; add grounds.tableTop/sandY")
            if ok
            else f"{bad} beat(s) missing hero/buddy/prop xy"
        ),
    }


def check_no_flat_tanbao_in_delivery(project: Path) -> dict[str, Any]:
    """Scan delivery Remotion sources for forbidden flat cast stickers.

    Only files that mount CartoonFilm / CartoonFilmDelivery (or Root that
    registers them). Look samples and archived collage may still reference
    tanbao.png for experiments.
    """
    src = project / "src"
    hits: list[str] = []
    if src.is_dir():
        for path in src.rglob("*"):
            if path.suffix.lower() not in {".tsx", ".ts", ".jsx", ".js"}:
                continue
            if "oneMin" in path.parts or "archive" in path.parts:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except OSError:
                continue
            is_delivery = (
                path.name.startswith("CartoonFilm")
                or "CartoonFilmDelivery" in text
                or (
                    path.name == "Root.tsx"
                    and ("CartoonFilm" in text or "CartoonFilmDelivery" in text)
                )
            )
            if not is_delivery:
                continue
            for needle in FORBIDDEN_FLAT_CAST:
                if needle in text:
                    hits.append(f"{path.relative_to(project)}:{needle}")
    ok = len(hits) == 0
    return {
        "id": "no_flat_tanbao_delivery",
        "ok": ok,
        "blocker": True,
        "detail": (
            "delivery src free of handdrawn/tanbao.png"
            if ok
            else f"forbidden flat cast: {'; '.join(hits[:4])}"
        ),
    }


def check_look_still_delivery_composition(project: Path) -> dict[str, Any]:
    """look_still_capture should target CartoonFilm / CartoonFilmDelivery."""
    cartoon = project / "artifacts" / "cartoon"
    meta = _load_json(cartoon / "look_still_capture.json")
    project_json = _load_json(project / "project.json")
    composition = None
    if isinstance(meta, dict):
        composition = meta.get("composition") or meta.get("comp")
        cmd = str(meta.get("command") or meta.get("cmd") or "")
    else:
        cmd = ""
    if isinstance(project_json, dict) and not composition:
        composition = project_json.get("composition")

    blob = f"{composition or ''} {cmd}"
    ok = any(m.lower() in blob.lower() for m in ("cartoonfilm", "cartoonfilmdelivery"))
    # Also accept if capture script mentions delivery bridge
    for name in ("look_still_capture.sh", "look_still_capture.json"):
        p = cartoon / name
        if p.is_file():
            try:
                text = p.read_text(encoding="utf-8")
            except OSError:
                text = ""
            if re.search(r"CartoonFilm(Delivery)?", text):
                ok = True
                break

    return {
        "id": "look_still_delivery_comp",
        "ok": ok,
        "blocker": True,
        "detail": (
            f"look-still composition={composition or 'CartoonFilm*'}"
            if ok
            else "look-still must use CartoonFilm / CartoonFilmDelivery (not StoryFilm1Min/oneMin)"
        ),
    }


def delivery_checks(project: Path) -> list[dict[str, Any]]:
    return [
        check_beat_grounds(project),
        check_placement_anchors(project),
        check_no_flat_tanbao_in_delivery(project),
        check_look_still_delivery_composition(project),
    ]
