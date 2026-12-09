"""Draft a pose_library from a rig_plan (first-pass, editable)."""

from __future__ import annotations

from typing import Any

# Default joint deltas by emotion / action name
_BASE_POSES: dict[str, dict[str, Any]] = {
    "idle": {"emotion": "calm", "hold_frames_min": 12, "joints": {}},
    "blink": {
        "emotion": "blink",
        "hold_frames_min": 3,
        "joints": {"lid_l": {"scaleY": 0.08}, "lid_r": {"scaleY": 0.08}},
    },
    "look_left": {
        "emotion": "curious",
        "hold_frames_min": 8,
        "joints": {"head": {"rot": -8, "x": -3}},
    },
    "look_right": {
        "emotion": "curious",
        "hold_frames_min": 8,
        "joints": {"head": {"rot": 8, "x": 3}},
    },
    "notice": {
        "emotion": "curious",
        "hold_frames_min": 8,
        "joints": {"head": {"rot": -10, "x": 4}},
    },
    "surprise": {
        "emotion": "surprise",
        "hold_frames_min": 8,
        "joints": {"head": {"rot": -6, "y": -4}, "body": {"scaleY": 1.04, "scaleX": 0.97}},
    },
    "windup": {
        "emotion": "windup",
        "hold_frames_min": 6,
        "joints": {"body": {"scaleY": 0.94, "scaleX": 1.05}, "head": {"rot": 6}},
    },
    "sneeze_wind": {
        "emotion": "windup",
        "hold_frames_min": 6,
        "joints": {"head": {"rot": 10}, "body": {"scaleY": 0.92, "scaleX": 1.06}},
    },
    "proud": {
        "emotion": "proud",
        "hold_frames_min": 10,
        "joints": {"head": {"rot": -4, "y": -2}, "body": {"scaleY": 1.02}},
    },
    "home": {
        "emotion": "calm",
        "hold_frames_min": 14,
        "joints": {"head": {"rot": 0}, "body": {"scaleY": 1}},
    },
}


def draft_pose_library(
    rig: dict[str, Any],
    *,
    extra_pose_ids: list[str] | None = None,
) -> dict[str, Any]:
    cid = str(rig.get("character_id") or "character")
    part_ids = {
        str(p.get("id"))
        for p in (rig.get("parts") or [])
        if isinstance(p, dict) and p.get("id")
    }

    poses: list[dict[str, Any]] = []
    wanted = list(_BASE_POSES.keys())
    for pid in extra_pose_ids or []:
        if pid not in wanted:
            wanted.append(pid)

    for pose_id in wanted:
        base = _BASE_POSES.get(
            pose_id,
            {
                "emotion": pose_id,
                "hold_frames_min": 8,
                "joints": {},
                "notes": f"First-pass stub for {pose_id}",
            },
        )
        joints = {}
        for joint_id, vals in (base.get("joints") or {}).items():
            # Keep only joints that exist on the rig, or head/body always if present
            if joint_id in part_ids or not part_ids:
                joints[joint_id] = dict(vals)
        # Ensure idle always has at least head/body keys when those parts exist
        if pose_id == "idle":
            for jid in ("head", "body"):
                if jid in part_ids and jid not in joints:
                    joints[jid] = {"rot": 0}
        poses.append(
            {
                "id": pose_id,
                "emotion": base.get("emotion", pose_id),
                "hold_frames_min": base.get("hold_frames_min", 8),
                "joints": joints,
                **(
                    {"notes": base["notes"]}
                    if "notes" in base
                    else {}
                ),
            }
        )

    transitions = [
        {"from": "idle", "to": "notice", "frames": 10, "anticipation_frames": 3},
        {"from": "notice", "to": "windup", "frames": 8, "anticipation_frames": 4},
        {"from": "windup", "to": "surprise", "frames": 6, "anticipation_frames": 0},
        {"from": "surprise", "to": "idle", "frames": 12, "anticipation_frames": 0},
    ]

    return {
        "character_id": cid,
        "fps": 30,
        "mouth_shapes": {
            "closed": {"description": "rest"},
            "small_o": {"description": "surprise vowel"},
            "wide": {"description": "laugh or yell"},
            "smile": {"description": "closed smile"},
        },
        "expressions": {
            "calm": {"brows": 0, "mouth": "closed"},
            "curious": {"brows": 0.4, "mouth": "closed"},
            "surprise": {"brows": 1, "mouth": "small_o"},
            "windup": {"brows": 0.2, "mouth": "closed"},
            "proud": {"brows": 0.1, "mouth": "smile"},
            "blink": {"brows": 0, "mouth": "closed"},
        },
        "action_cycles": {
            "breathe": ["idle"],
            "sneeze": ["sneeze_wind", "surprise", "idle"],
        },
        "poses": poses,
        "transitions": transitions,
        "metadata": {"source": "lib.cartoon.pose_draft", "editable": True},
    }


def poses_needed_by_timeline(timeline: dict[str, Any]) -> list[str]:
    needed: set[str] = {"idle", "blink"}
    for beat in timeline.get("beats") or []:
        for action in beat.get("actions") or []:
            pose = action.get("pose")
            if isinstance(pose, str) and pose.strip():
                needed.add(pose.strip())
    return sorted(needed)
