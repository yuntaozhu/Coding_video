"""Single write path for artifacts/scene_plan.json.

Writers (Dramatron, teaching, LTX, cartoon, motion_to_scene_plan) build the
plan dict; this module normalizes optional collaboration fields and writes
the file so every lane shares anchors / engine / recipe_id / cache_key.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

SCENE_ENGINES = frozenset(
    {"remotion", "manim", "hyperframes", "blender", "ltx", "ffmpeg", "openmotion"}
)

_ENGINE_FROM_HINT = (
    ("manim", "manim"),
    ("hyperframes", "hyperframes"),
    ("blender", "blender"),
    ("ltx", "ltx"),
    ("openmotion", "openmotion"),
    ("ffmpeg", "ffmpeg"),
    ("remotion", "remotion"),
)


def file_cache_key(path: Path) -> str | None:
    """Stable short hash of a source file for per-shot skip."""
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()[:16]


def _infer_engine(scene: dict[str, Any], runtime: str | None) -> str | None:
    if scene.get("engine"):
        return str(scene["engine"])
    if scene.get("type") == "ltx_shot" or scene.get("ltx"):
        return "ltx"
    if scene.get("type") == "cartoon_beat":
        return "remotion"
    if scene.get("type") == "teaching_beat":
        return "manim"
    hint = ""
    lang = scene.get("shot_language")
    if isinstance(lang, dict):
        hint = str(lang.get("engine_hint") or "").lower()
    for needle, eng in _ENGINE_FROM_HINT:
        if needle in hint:
            return eng
    look = str(scene.get("look") or "")
    if look == "offline_clip" and "manim" in hint:
        return "manim"
    if look.startswith("remotion"):
        return "remotion"
    if runtime in SCENE_ENGINES:
        return runtime
    return None


def normalize_scene(
    scene: dict[str, Any],
    *,
    runtime: str | None = None,
) -> dict[str, Any]:
    """Copy a scene and fill optional collaboration fields when missing."""
    out = dict(scene)
    eng = _infer_engine(out, runtime)
    if eng and not out.get("engine"):
        out["engine"] = eng
    anchors = out.get("anchors")
    if anchors is None:
        out["anchors"] = []
    elif not isinstance(anchors, list):
        out["anchors"] = []
    return out


def normalize_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """Normalize top-level plan + each scene for shared writers."""
    out = dict(plan)
    if "version" not in out:
        out["version"] = "1.0"
    runtime = out.get("render_runtime")
    if isinstance(runtime, str):
        runtime_s: str | None = runtime
    else:
        runtime_s = None
    scenes_in = out.get("scenes")
    if not isinstance(scenes_in, list):
        return out
    scenes: list[dict[str, Any]] = []
    for raw in scenes_in:
        if isinstance(raw, dict):
            scenes.append(normalize_scene(raw, runtime=runtime_s))
        else:
            scenes.append(raw)  # type: ignore[arg-type]
    out["scenes"] = scenes
    return out


def write_scene_plan(
    project: Path,
    plan: dict[str, Any],
    *,
    path: Path | None = None,
) -> Path:
    """Normalize and write scene_plan.json. Returns the path written."""
    dest = path or (project / "artifacts" / "scene_plan.json")
    dest.parent.mkdir(parents=True, exist_ok=True)
    payload = normalize_plan(plan)
    dest.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return dest


def load_scene_plan(project: Path) -> dict[str, Any] | None:
    path = project / "artifacts" / "scene_plan.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def apply_anchors_to_plan(
    plan: dict[str, Any],
    anchors_by_scene: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    """Merge measured sentence anchors into matching scenes by id."""
    out = normalize_plan(plan)
    scenes = out.get("scenes") or []
    for scene in scenes:
        if not isinstance(scene, dict):
            continue
        sid = str(scene.get("id") or "")
        if sid in anchors_by_scene:
            scene["anchors"] = list(anchors_by_scene[sid])
    out["scenes"] = scenes
    return out


def beat_dir(project: Path, scene_id: str) -> Path:
    return project / "artifacts" / "beats" / scene_id


def write_beat_contract(
    project: Path,
    scene: dict[str, Any],
    *,
    source_paths: list[Path] | None = None,
    qc: dict[str, Any] | None = None,
) -> Path:
    """Write artifacts/beats/<id>/contract.json for parallel sub-agent handoff."""
    sid = str(scene.get("id") or "unknown")
    folder = beat_dir(project, sid)
    folder.mkdir(parents=True, exist_ok=True)
    keys: list[str] = []
    sources: list[str] = []
    for p in source_paths or []:
        if not p:
            continue
        sources.append(str(p.as_posix() if p.is_absolute() else p))
        key = file_cache_key(p if p.is_absolute() else project / p)
        if key:
            keys.append(key)
    cache_key = scene.get("cache_key")
    if not cache_key and keys:
        cache_key = hashlib.sha256("|".join(keys).encode("utf-8")).hexdigest()[:16]
        scene["cache_key"] = cache_key
    contract = {
        "version": "1.0",
        "id": sid,
        "shot_intent": scene.get("shot_intent"),
        "visual_mode": scene.get("visual_mode"),
        "engine": scene.get("engine"),
        "look": scene.get("look"),
        "recipe_id": scene.get("recipe_id"),
        "cache_key": cache_key,
        "anchors": scene.get("anchors") or [],
        "sources": sources,
        "start_sec": scene.get("start_sec"),
        "end_sec": scene.get("end_sec"),
        "duration_sec": scene.get("duration_sec"),
        "qc": qc or {},
        "succ_rendered": bool((qc or {}).get("ok")),
    }
    path = folder / "contract.json"
    path.write_text(json.dumps(contract, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def should_skip_beat(project: Path, scene_id: str, cache_key: str | None) -> bool:
    """True when a prior beat contract succeeded with the same cache_key."""
    if not cache_key:
        return False
    path = beat_dir(project, scene_id) / "contract.json"
    if not path.is_file():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return bool(data.get("succ_rendered")) and data.get("cache_key") == cache_key


def sync_beats_from_plan(
    project: Path,
    plan: dict[str, Any] | None = None,
) -> list[Path]:
    """Ensure each scene has a beat contract folder (sources inferred lightly)."""
    plan = plan or load_scene_plan(project) or {}
    written: list[Path] = []
    for scene in plan.get("scenes") or []:
        if not isinstance(scene, dict) or not scene.get("id"):
            continue
        sources: list[Path] = []
        vo = scene.get("vo")
        if isinstance(vo, str) and vo:
            sources.append(Path(vo))
        visual = scene.get("visual")
        if isinstance(visual, str) and visual and not visual.startswith("brand"):
            sources.append(Path(visual))
        written.append(write_beat_contract(project, scene, source_paths=sources))
    return written
