"""Bridge cartoon beat_plan / action_timeline → toolkit scene_plan stub."""

from __future__ import annotations

from typing import Any


def timeline_to_scene_plan(
    timeline: dict[str, Any],
    *,
    project_id: str | None = None,
) -> dict[str, Any]:
    fps = int(timeline.get("fps") or 30)
    scenes: list[dict[str, Any]] = []
    for beat in timeline.get("beats") or []:
        start_f = int(beat["from"])
        dur_f = int(beat["dur"])
        start_sec = round(start_f / fps, 3)
        end_sec = round((start_f + dur_f) / fps, 3)
        scenes.append(
            {
                "id": beat.get("id"),
                "type": "cartoon_beat",
                "shot_intent": beat.get("see") or beat.get("interaction"),
                "visual_mode": "hybrid",
                "look": "remotion_2d",
                "engine": "remotion",
                "start_sec": start_sec,
                "end_sec": end_sec,
                "duration_sec": round(dur_f / fps, 3),
                "anchors": [],
                "interaction": beat.get("interaction"),
                "hero": beat.get("hero"),
                "ground": beat.get("ground"),
                "cam": beat.get("cam"),
                "caption": beat.get("caption") or "",
                "exclude_from_vo_sync": True,
            }
        )

    return {
        "delivery_promise": "motion_led",
        "require_visual_mode": True,
        "fps": fps,
        "id": project_id or timeline.get("id"),
        "token": timeline.get("token"),
        "spine": timeline.get("spine"),
        "source": "cartoon_action_timeline",
        "film_regen_allowed": False,
        "scenes": scenes,
    }
