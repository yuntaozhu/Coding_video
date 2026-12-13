"""Bridge LTX storyboard.json → toolkit artifacts/scene_plan.json."""

from __future__ import annotations

from typing import Any

from .compile import compile_shot_prompt


def _intent(shot: dict[str, Any]) -> str:
    brief = shot.get("brief") or {}
    if isinstance(brief, dict):
        for key in ("action", "shot", "scene"):
            if brief.get(key):
                return str(brief[key]).strip()
        cuts = brief.get("cuts")
        if isinstance(cuts, list) and cuts:
            first = cuts[0]
            if isinstance(first, dict):
                return str(first.get("action") or first.get("shot") or first.get("prose") or "LTX multishot").strip()
    if shot.get("action"):
        return str(shot["action"]).strip()
    prompt = shot.get("prompt") or shot.get("prompt_en")
    if prompt:
        text = str(prompt).strip()
        return text[:160] + ("…" if len(text) > 160 else "")
    try:
        return compile_shot_prompt(shot)[:160]
    except ValueError:
        return f"LTX shot {shot.get('id', '?')}"


def _visual_mode(shot: dict[str, Any]) -> str:
    mode = shot.get("visual_mode")
    if mode:
        return str(mode)
    if shot.get("mode") == "i2v" or shot.get("input") or shot.get("still"):
        return "generated_plate"
    if shot.get("mode") == "multishot":
        return "hybrid"
    return "generated_plate"


def storyboard_to_scene_plan(
    board: dict[str, Any],
    *,
    project_id: str | None = None,
    delivery_promise: str = "motion_led",
    render_runtime: str = "ffmpeg",
) -> dict[str, Any]:
    """Convert storyboard shots into a compose-ready scene_plan stub."""
    scenes: list[dict[str, Any]] = []
    t = 0.0
    default_stage = board.get("stage") or "draft"
    for shot in board.get("shots") or []:
        if not isinstance(shot, dict):
            continue
        fps = int(shot.get("fps") or 24)
        n = int(shot.get("num_frames") or 73)
        dur = round(n / max(fps, 1), 3)
        start = round(t, 3)
        end = round(t + dur, 3)
        t = end
        stage = shot.get("stage") or default_stage
        quality = shot.get("quality") or ("standard" if stage == "final" else "fast")
        scenes.append(
            {
                "id": shot.get("id"),
                "type": "ltx_shot",
                "shot_intent": _intent(shot),
                "visual_mode": _visual_mode(shot),
                "look": shot.get("look") or "offline_clip",
                "engine": "ltx",
                "start_sec": start,
                "end_sec": end,
                "duration_sec": dur,
                "anchors": [],
                "ltx": {
                    "mode": shot.get("mode"),
                    "stage": stage,
                    "quality": quality,
                    "width": shot.get("width"),
                    "height": shot.get("height"),
                    "num_frames": n,
                    "fps": fps,
                    "seed": shot.get("seed"),
                    "input": shot.get("input") or shot.get("still"),
                    "output": shot.get("output"),
                },
                "exclude_from_vo_sync": True,
            }
        )

    return {
        "version": "1.0",
        "delivery_promise": delivery_promise,
        "require_visual_mode": True,
        "render_runtime": render_runtime,
        "source": "ltx_storyboard",
        "id": project_id or board.get("title") or board.get("id"),
        "stage": default_stage,
        "design_system": board.get("design_system"),
        "scenes": scenes,
        "notes": (
            "Exported from LTX storyboard. LTX clips are generated_plate/offline_clip; "
            "titles/captions stay in Remotion/FFmpeg compose."
        ),
    }
