"""Lightweight cartoon artifact checks (no jsonschema dependency)."""

from __future__ import annotations

from typing import Any

INTERACTIONS = frozenset(
    {
        "hide_reveal",
        "bump",
        "press_wipe",
        "land",
        "fall",
        "sneeze_chain",
        "lock",
        "stick_close",
        "other",
    }
)
CAMS = frozenset({"cut", "wipe", "creep", "kick", "crane", "punch", "static"})
GROUNDS = frozenset({"desk_shelf", "sand", "rug", "none_prop_hero"})
RIG_TYPES = frozenset({"cutout_png", "svg_rig", "clay_standee", "hybrid"})


def validate_beat_plan(plan: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(plan, dict):
        return ["beat_plan must be an object"]

    for key in ("id", "fps", "duration_sec", "spine", "token", "beats"):
        if key not in plan:
            errors.append(f"beat_plan missing {key}")

    if plan.get("fps") not in (30, None) and "fps" in plan:
        errors.append("beat_plan.fps must be 30")

    spine = plan.get("spine")
    if isinstance(spine, dict):
        for part in ("setup", "turn", "payoff"):
            text = spine.get(part)
            if not isinstance(text, str) or len(text.strip()) < 8:
                errors.append(f"spine.{part} must be a string ≥8 chars")
    elif "spine" in plan:
        errors.append("spine must be an object")

    token = plan.get("token")
    if token is not None and (not isinstance(token, str) or len(token.strip()) < 2):
        errors.append("token must be a string ≥2 chars")

    beats = plan.get("beats")
    if not isinstance(beats, list):
        if "beats" in plan:
            errors.append("beats must be an array")
        return errors
    if len(beats) < 4:
        errors.append(f"beats need ≥4 rows (got {len(beats)})")
    if len(beats) > 12:
        errors.append(f"beats need ≤12 rows (got {len(beats)})")

    ids: set[str] = set()
    fps = int(plan.get("fps") or 30)
    duration_sec = plan.get("duration_sec")
    try:
        total_frames = int(float(duration_sec) * fps) if duration_sec is not None else None
    except (TypeError, ValueError):
        errors.append("duration_sec must be a number")
        total_frames = None

    prev_end = 0
    for i, beat in enumerate(beats):
        prefix = f"beats[{i}]"
        if not isinstance(beat, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        for req in ("id", "from", "dur", "see", "interaction", "hero", "ground"):
            if req not in beat:
                errors.append(f"{prefix}: missing {req}")
        bid = beat.get("id")
        if isinstance(bid, str):
            if bid in ids:
                errors.append(f"{prefix}: duplicate id {bid!r}")
            ids.add(bid)
        try:
            start = int(beat.get("from", -1))
            dur = int(beat.get("dur", -1))
        except (TypeError, ValueError):
            errors.append(f"{prefix}: from/dur must be integers")
            continue
        if start < 0:
            errors.append(f"{prefix}: from must be ≥0")
        if dur < 30:
            errors.append(f"{prefix}: dur must be ≥30 frames")
        if start < prev_end - 1:
            errors.append(
                f"{prefix}: overlaps previous beat (from {start} < prev_end {prev_end})"
            )
        if start > prev_end + 1 and i > 0:
            errors.append(
                f"{prefix}: gap after previous beat (from {start} > prev_end {prev_end})"
            )
        prev_end = max(prev_end, start + dur)
        interaction = beat.get("interaction")
        if interaction is not None and interaction not in INTERACTIONS:
            errors.append(f"{prefix}: interaction {interaction!r} not allowed")
        cam = beat.get("cam")
        if cam is not None and cam not in CAMS:
            errors.append(f"{prefix}: cam {cam!r} not allowed")
        ground = beat.get("ground")
        if ground is not None and ground not in GROUNDS:
            errors.append(f"{prefix}: ground {ground!r} not allowed")
        see = beat.get("see")
        if isinstance(see, str) and len(see.strip()) < 4:
            errors.append(f"{prefix}: see too short")

    if total_frames is not None and beats and prev_end > 0:
        # Allow ±2s slack for padding
        if abs(prev_end - total_frames) > fps * 2:
            errors.append(
                f"beats cover {prev_end}f but duration_sec implies {total_frames}f "
                f"(>2s drift)"
            )

    return errors


def validate_rig_plan(plan: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(plan, dict):
        return ["rig_plan must be an object"]
    if not plan.get("character_id"):
        errors.append("rig_plan missing character_id")
    rig_type = plan.get("rig_type")
    if rig_type is not None and rig_type not in RIG_TYPES:
        errors.append(f"rig_type {rig_type!r} not in {sorted(RIG_TYPES)}")
    parts = plan.get("parts")
    if not isinstance(parts, list) or not parts:
        errors.append("rig_plan.parts must be a non-empty array")
        return errors
    ids: set[str] = set()
    for i, part in enumerate(parts):
        prefix = f"parts[{i}]"
        if not isinstance(part, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        pid = part.get("id")
        if not pid:
            errors.append(f"{prefix}: missing id")
        elif pid in ids:
            errors.append(f"{prefix}: duplicate id {pid!r}")
        else:
            ids.add(str(pid))
        if "kind" not in part:
            errors.append(f"{prefix}: missing kind")
        if "layer" not in part:
            errors.append(f"{prefix}: missing layer")
        parent = part.get("parent")
        if parent is not None and parent not in ids and parent != pid:
            # parent may appear later; second pass
            pass
    for i, part in enumerate(parts):
        if not isinstance(part, dict):
            continue
        parent = part.get("parent")
        if parent is not None and parent not in ids:
            errors.append(f"parts[{i}]: parent {parent!r} not in parts")
    return errors


def validate_pose_library(plan: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(plan, dict):
        return ["pose_library must be an object"]
    if not plan.get("character_id"):
        errors.append("pose_library missing character_id")
    poses = plan.get("poses")
    if not isinstance(poses, list) or not poses:
        errors.append("pose_library.poses must be a non-empty array")
        return errors
    ids: set[str] = set()
    for i, pose in enumerate(poses):
        prefix = f"poses[{i}]"
        if not isinstance(pose, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        pid = pose.get("id")
        if not pid:
            errors.append(f"{prefix}: missing id")
        elif pid in ids:
            errors.append(f"{prefix}: duplicate id {pid!r}")
        else:
            ids.add(str(pid))
        if "joints" not in pose or not isinstance(pose.get("joints"), dict):
            errors.append(f"{prefix}: joints must be an object")
    for i, tr in enumerate(plan.get("transitions") or []):
        if not isinstance(tr, dict):
            errors.append(f"transitions[{i}]: must be an object")
            continue
        for key in ("from", "to", "frames"):
            if key not in tr:
                errors.append(f"transitions[{i}]: missing {key}")
        if tr.get("from") not in ids:
            errors.append(f"transitions[{i}]: from {tr.get('from')!r} unknown pose")
        if tr.get("to") not in ids:
            errors.append(f"transitions[{i}]: to {tr.get('to')!r} unknown pose")
    return errors
