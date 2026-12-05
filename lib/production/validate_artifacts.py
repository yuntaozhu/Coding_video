"""Lightweight artifact checks against schemas/artifacts (no jsonschema required)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = ROOT / "schemas" / "artifacts"

# Hybrid Remotion/media split (Medium Remotion+agent practice)
VISUAL_MODES = frozenset(
    {
        "code_motion",
        "generated_plate",
        "hybrid",
        "live_action",
        "static_graphic",
    }
)

# Picture stack for a shot. visual_mode stays the plate/code split.
LOOKS = frozenset(
    {
        "remotion_2d",
        "remotion_3d",
        "babylon_3d",
        "pixi_2d",
        "sim_bake",
        "offline_clip",
        "shader_bg",
    }
)

IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".webp", ".exr"})
SIM_FRAME_DIRS = ("artifacts/sim_frames", "public/sim")


def validate_scene_plan(plan: dict[str, Any]) -> list[str]:
    """Return error strings; empty means structurally OK for compose."""
    errors: list[str] = []
    if not isinstance(plan, dict):
        return ["scene_plan must be an object"]

    scenes = plan.get("scenes")
    if not isinstance(scenes, list):
        return ["scene_plan.scenes must be an array"]
    if not scenes:
        errors.append("scene_plan.scenes is empty")
        return errors

    if "delivery_promise" not in plan:
        errors.append("scene_plan missing delivery_promise")

    ids: set[str] = set()
    labeled_modes = 0
    for i, scene in enumerate(scenes):
        prefix = f"scenes[{i}]"
        if not isinstance(scene, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        sid = scene.get("id")
        if not sid:
            errors.append(f"{prefix}: missing id")
        elif sid in ids:
            errors.append(f"{prefix}: duplicate id {sid!r}")
        else:
            ids.add(str(sid))
        if not scene.get("type"):
            errors.append(f"{prefix}: missing type")
        if not scene.get("shot_intent"):
            errors.append(f"{prefix}: missing shot_intent")
        mode = scene.get("visual_mode")
        if mode is not None and mode != "":
            labeled_modes += 1
            if str(mode) not in VISUAL_MODES:
                errors.append(
                    f"{prefix}: visual_mode {mode!r} not in {sorted(VISUAL_MODES)}"
                )
        look = scene.get("look")
        if look is not None and look != "":
            if str(look) not in LOOKS:
                errors.append(f"{prefix}: look {look!r} not in {sorted(LOOKS)}")
        has_span = ("start_sec" in scene and "end_sec" in scene) or "duration_sec" in scene
        if not has_span and not scene.get("exclude_from_vo_sync"):
            errors.append(f"{prefix}: need start_sec/end_sec or duration_sec")
        if "start_sec" in scene and "end_sec" in scene:
            try:
                if float(scene["end_sec"]) < float(scene["start_sec"]):
                    errors.append(f"{prefix}: end_sec < start_sec")
            except (TypeError, ValueError):
                errors.append(f"{prefix}: start_sec/end_sec must be numbers")

    # Opt-in: set require_visual_mode true (init_pipeline does for new Remotion defs)
    if plan.get("require_visual_mode") and scenes and labeled_modes < len(scenes):
        missing = len(scenes) - labeled_modes
        errors.append(
            f"visual_mode missing on {missing}/{len(scenes)} scenes "
            "(set code_motion | generated_plate | hybrid | live_action | static_graphic)"
        )

    return errors


def sim_bake_present(project: Path) -> bool:
    """True when a sim_bake shot has a pose file or at least one baked frame."""
    if (project / "artifacts" / "sim.json").is_file():
        return True
    for rel in SIM_FRAME_DIRS:
        folder = project / rel
        if not folder.is_dir():
            continue
        for child in folder.iterdir():
            if child.is_file() and child.suffix.lower() in IMAGE_SUFFIXES:
                return True
    return False


def load_schema_doc(name: str) -> dict[str, Any] | None:
    path = SCHEMAS / f"{name}.schema.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def validate_research_brief(brief: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(brief, dict):
        return ["research_brief must be an object"]
    if not brief.get("topic"):
        errors.append("research_brief missing topic")
    claims = brief.get("claims")
    sources = brief.get("sources")
    if not isinstance(claims, list) or not claims:
        errors.append("research_brief.claims must be a non-empty array")
        return errors
    if not isinstance(sources, list) or not sources:
        errors.append("research_brief.sources must be a non-empty array")
        return errors
    source_ids = {s.get("id") for s in sources if isinstance(s, dict)}
    for i, claim in enumerate(claims):
        if not isinstance(claim, dict):
            errors.append(f"claims[{i}] must be an object")
            continue
        if not claim.get("text"):
            errors.append(f"claims[{i}] missing text")
        ids = claim.get("source_ids") or []
        if not ids:
            errors.append(f"claims[{i}] missing source_ids")
        for sid in ids:
            if sid not in source_ids:
                errors.append(f"claims[{i}] cites unknown source_id {sid!r}")
    for i, src in enumerate(sources):
        if not isinstance(src, dict) or not src.get("id") or not src.get("title"):
            errors.append(f"sources[{i}] needs id and title")
    return errors


def validate_asset_manifest(manifest: dict[str, Any], project: Path | None = None) -> list[str]:
    errors: list[str] = []
    assets = manifest.get("assets") if isinstance(manifest, dict) else None
    if not isinstance(assets, list) or not assets:
        return ["asset_manifest.assets must be a non-empty array"]
    for i, a in enumerate(assets):
        if not isinstance(a, dict):
            errors.append(f"assets[{i}] must be an object")
            continue
        if not a.get("id") or not a.get("filename") or not a.get("role"):
            errors.append(f"assets[{i}] needs id, filename, role")
        if project is not None:
            rel = a.get("path") or f"public/props/{a.get('filename')}"
            full = project / rel
            if not full.is_file():
                errors.append(f"assets[{i}] file missing: {rel}")
    return errors
