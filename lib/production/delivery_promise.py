"""Delivery promise (adapted from OpenMontage lib/delivery_promise.py).

Locks what the production promises to deliver so compose cannot silently
downgrade motion-led work into still-led slideshows.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any


class PromiseType(Enum):
    MOTION_LED = "motion_led"
    SOURCE_LED = "source_led"
    DATA_EXPLAINER = "data_explainer"
    TEACHER_EXPLAINER = "teacher_explainer"
    SCREEN_DEMO = "screen_demo"
    AVATAR_PRESENTER = "avatar_presenter"
    HYBRID = "hybrid"
    LOCALIZATION = "localization"


PROMISE_RULES: dict[str, dict[str, Any]] = {
    "motion_led": {
        "still_fallback_allowed": False,
        "requires_video_generation": True,
        "min_motion_ratio": 0.7,
        "description": "Quality depends on real motion clips, footage, or animation.",
    },
    "source_led": {
        "still_fallback_allowed": True,
        "requires_video_generation": False,
        "min_motion_ratio": 0.3,
        "description": "User footage is primary; generated assets fill gaps.",
    },
    "data_explainer": {
        "still_fallback_allowed": True,
        "requires_video_generation": False,
        "min_motion_ratio": 0.0,
        "description": "Data visualization. Motion graphics preferred, stills OK.",
    },
    "teacher_explainer": {
        "still_fallback_allowed": True,
        "requires_video_generation": False,
        "min_motion_ratio": 0.0,
        "description": "Educational content. Clarity over spectacle.",
    },
    "screen_demo": {
        "still_fallback_allowed": True,
        "requires_video_generation": False,
        "min_motion_ratio": 0.0,
        "description": "Screen recording or product demo.",
    },
    "avatar_presenter": {
        "still_fallback_allowed": False,
        "requires_video_generation": True,
        "min_motion_ratio": 0.3,
        "description": "Avatar or talking-head presentation.",
    },
    "hybrid": {
        "still_fallback_allowed": True,
        "requires_video_generation": False,
        "min_motion_ratio": 0.2,
        "description": "Mix of source footage, generated content, and graphics.",
    },
    "localization": {
        "still_fallback_allowed": True,
        "requires_video_generation": False,
        "min_motion_ratio": 0.0,
        "description": "Translation or dub of existing video.",
    },
}

_SLIDE_GRAMMAR_TYPES = frozenset(
    {
        "text_card",
        "stat_card",
        "chart",
        "bar_chart",
        "line_chart",
        "pie_chart",
        "kpi_grid",
        "comparison",
        "progress",
        "callout",
    }
)
_REAL_MOTION_TYPES = frozenset(
    {
        "video",
        "animation",
        "avatar",
        "blender",
        "footage",
        "footage_beat",  # vibe_edit / footage-reel EDL beats
        "story_beat",  # Dramatron / story-film intentional motion shots
        "teaching_beat",  # Manim / teaching-explainer diagram beats
        "cartoon_beat",  # Remotion cartoon / kids-short intentional motion shots
        "ltx_shot",
    }
)

_LIVE_MOTION_MODES = frozenset(
    {"live_action", "hybrid", "code_motion"}
)


@dataclass
class DeliveryPromise:
    promise_type: PromiseType
    motion_required: bool
    source_required: bool
    tone_mode: str
    quality_floor: str
    approved_fallback: str | None = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["promise_type"] = self.promise_type.value
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DeliveryPromise":
        return cls(
            promise_type=PromiseType(data["promise_type"]),
            motion_required=data.get("motion_required", False),
            source_required=data.get("source_required", False),
            tone_mode=data.get("tone_mode", "corporate"),
            quality_floor=data.get("quality_floor", "presentable"),
            approved_fallback=data.get("approved_fallback"),
        )

    def get_rules(self) -> dict[str, Any]:
        return PROMISE_RULES.get(self.promise_type.value, {})

    def validate_cuts(self, cuts: list[dict]) -> dict[str, Any]:
        rules = self.get_rules()
        violations: list[str] = []

        if not cuts:
            return {"valid": False, "violations": ["No cuts provided"], "motion_ratio": 0.0}

        motion_cuts = 0
        slide_cuts = 0
        still_cuts = 0
        for cut in cuts:
            source = cut.get("source") or cut.get("visual") or ""
            cut_type = cut.get("type", "")

            is_motion = False
            is_slide = False

            if source:
                ext = source.rsplit(".", 1)[-1].lower() if "." in str(source) else ""
                if ext in ("mp4", "mov", "webm", "avi", "mkv"):
                    is_motion = True
            if cut_type in _REAL_MOTION_TYPES:
                is_motion = True
            elif cut_type in _SLIDE_GRAMMAR_TYPES:
                is_slide = True

            if is_motion:
                motion_cuts += 1
            elif is_slide:
                slide_cuts += 1
            else:
                still_cuts += 1

        total = motion_cuts + slide_cuts + still_cuts
        motion_ratio = motion_cuts / total if total > 0 else 0.0

        min_ratio = rules.get("min_motion_ratio", 0.0)
        # Enforce min_motion_ratio whenever set, not only when motion_required flag is true.
        if motion_ratio < min_ratio:
            violations.append(
                f"Motion ratio {motion_ratio:.0%} is below minimum {min_ratio:.0%} "
                f"for {self.promise_type.value}. "
                f"{motion_cuts}/{total} cuts have real motion "
                f"({slide_cuts} are animated slides which do not count as motion)."
            )

        non_motion = slide_cuts + still_cuts
        if not rules.get("still_fallback_allowed", True) and non_motion > total * 0.5:
            if self.approved_fallback != "still_led":
                violations.append(
                    f"{self.promise_type.value} does not allow still-led fallback, "
                    f"but {non_motion}/{total} cuts are non-motion "
                    "(stills + animated slides)."
                )

        return {
            "valid": len(violations) == 0,
            "violations": violations,
            "motion_ratio": motion_ratio,
            "motion_cuts": motion_cuts,
            "slide_cuts": slide_cuts,
            "still_cuts": still_cuts,
        }


def classify_from_brief(
    pipeline_type: str,
    user_intent: dict[str, Any],
) -> DeliveryPromise:
    pipeline_defaults: dict[str, PromiseType] = {
        "cinematic": PromiseType.MOTION_LED,
        "animated-explainer": PromiseType.DATA_EXPLAINER,
        "animation": PromiseType.MOTION_LED,
        "talking-head": PromiseType.AVATAR_PRESENTER,
        "avatar-spokesperson": PromiseType.AVATAR_PRESENTER,
        "screen-demo": PromiseType.SCREEN_DEMO,
        "hybrid": PromiseType.HYBRID,
        "localization-dub": PromiseType.LOCALIZATION,
        "podcast-repurpose": PromiseType.SOURCE_LED,
        "clip-factory": PromiseType.SOURCE_LED,
        "blender-in-remotion": PromiseType.TEACHER_EXPLAINER,
        "teacher_explainer": PromiseType.TEACHER_EXPLAINER,
    }

    promise_type = pipeline_defaults.get(pipeline_type, PromiseType.HYBRID)

    if user_intent.get("motion_required") is False and promise_type == PromiseType.MOTION_LED:
        promise_type = PromiseType.HYBRID

    source_required = user_intent.get("has_footage", False)
    if source_required and promise_type not in (PromiseType.SOURCE_LED, PromiseType.LOCALIZATION):
        promise_type = PromiseType.SOURCE_LED

    motion_required = user_intent.get(
        "motion_required",
        promise_type in (PromiseType.MOTION_LED, PromiseType.AVATAR_PRESENTER),
    )

    return DeliveryPromise(
        promise_type=promise_type,
        motion_required=motion_required,
        source_required=source_required,
        tone_mode=user_intent.get("tone", "corporate"),
        quality_floor=user_intent.get("quality", "presentable"),
        approved_fallback=user_intent.get("approved_fallback"),
    )


def cuts_from_scenes(scenes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map scene_plan scenes into cut dicts for validate_cuts."""
    cuts: list[dict[str, Any]] = []
    for scene in scenes:
        visual = scene.get("visual") or ""
        source = visual if isinstance(visual, str) else ""
        if isinstance(visual, dict):
            source = visual.get("path") or visual.get("source") or ""
        cut_type = str(scene.get("type") or "")
        mode = str(scene.get("visual_mode") or "").lower()
        # Live / hybrid footage without a typed motion grammar still counts as motion
        if (
            cut_type not in _REAL_MOTION_TYPES
            and cut_type not in _SLIDE_GRAMMAR_TYPES
            and mode in _LIVE_MOTION_MODES
        ):
            cut_type = "footage"
        cuts.append(
            {
                "type": cut_type,
                "source": source,
                "id": scene.get("id"),
            }
        )
    return cuts
