"""Compile beat_plan → action_timeline + per-beat x-sheets (deterministic)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# Interaction recipes: local-frame actions inside a beat.
# kind values map to remotion-anim helpers / staging notes.
_RECIPES: dict[str, list[dict[str, Any]]] = {
    "hide_reveal": [
        {"at": 0, "dur": 12, "kind": "creep", "target": "hero", "pose": "hidden"},
        {"at": 40, "dur": 10, "kind": "anticipate", "target": "hero", "pose": "peek_wind"},
        {"at": 55, "dur": 18, "kind": "perform", "target": "hero", "pose": "reveal"},
        {"at": 80, "dur": 20, "kind": "settle", "target": "hero", "pose": "idle"},
        {"at": 90, "dur": 1, "kind": "caption_cue"},
    ],
    "bump": [
        {"at": 0, "dur": 8, "kind": "look", "target": "secondary", "pose": "notice"},
        {"at": 20, "dur": 8, "kind": "anticipate", "target": "hero", "pose": "windup"},
        {"at": 30, "dur": 6, "kind": "perform", "target": "hero", "pose": "bump"},
        {"at": 36, "dur": 1, "kind": "impact", "fx": ["kick", "flash", "shake"]},
        {"at": 42, "dur": 16, "kind": "react", "target": "secondary", "pose": "surprise"},
        {"at": 58, "dur": 18, "kind": "settle", "target": "hero", "pose": "idle"},
        {"at": 50, "dur": 1, "kind": "caption_cue"},
    ],
    "press_wipe": [
        {"at": 0, "dur": 10, "kind": "anticipate", "target": "hero", "pose": "press_wind"},
        {"at": 14, "dur": 20, "kind": "perform", "target": "prop", "pose": "wipe"},
        {"at": 40, "dur": 16, "kind": "settle", "target": "hero", "pose": "idle"},
        {"at": 36, "dur": 1, "kind": "caption_cue"},
    ],
    "land": [
        {"at": 0, "dur": 6, "kind": "anticipate", "target": "hero", "pose": "air"},
        {"at": 10, "dur": 8, "kind": "perform", "target": "hero", "pose": "land"},
        {"at": 18, "dur": 1, "kind": "impact", "fx": ["squash", "shadow_lift0", "shake"]},
        {"at": 22, "dur": 14, "kind": "overshoot", "target": "hero", "pose": "settle"},
        {"at": 40, "dur": 1, "kind": "caption_cue"},
    ],
    "fall": [
        {"at": 0, "dur": 20, "kind": "perform", "target": "prop", "pose": "wag_ok"},
        {"at": 50, "dur": 10, "kind": "anticipate", "target": "prop", "pose": "fail_wind"},
        {"at": 70, "dur": 24, "kind": "perform", "target": "prop", "pose": "fall"},
        {"at": 94, "dur": 1, "kind": "impact", "fx": ["kick", "flash", "shake"]},
        {"at": 100, "dur": 20, "kind": "react", "target": "hero", "pose": "surprise"},
        {"at": 130, "dur": 24, "kind": "settle", "target": "prop", "pose": "empty_wobble"},
        {"at": 110, "dur": 1, "kind": "caption_cue"},
    ],
    "sneeze_chain": [
        {"at": 0, "dur": 12, "kind": "anticipate", "target": "hero", "pose": "sneeze_wind"},
        {"at": 14, "dur": 8, "kind": "perform", "target": "hero", "pose": "sneeze"},
        {"at": 22, "dur": 1, "kind": "impact", "fx": ["punch", "flash"]},
        {"at": 28, "dur": 10, "kind": "perform", "target": "prop", "pose": "chain_1"},
        {"at": 42, "dur": 10, "kind": "perform", "target": "prop", "pose": "chain_2"},
        {"at": 56, "dur": 1, "kind": "impact", "fx": ["kick", "shake"]},
        {"at": 62, "dur": 18, "kind": "settle", "target": "hero", "pose": "idle"},
        {"at": 48, "dur": 1, "kind": "caption_cue"},
    ],
    "lock": [
        {"at": 0, "dur": 10, "kind": "look", "target": "hero", "pose": "notice_joint"},
        {"at": 16, "dur": 12, "kind": "anticipate", "target": "hero", "pose": "push_wind"},
        {"at": 32, "dur": 16, "kind": "perform", "target": "prop", "pose": "lock"},
        {"at": 48, "dur": 1, "kind": "impact", "fx": ["flash"]},
        {"at": 54, "dur": 22, "kind": "settle", "target": "hero", "pose": "proud"},
        {"at": 60, "dur": 1, "kind": "caption_cue"},
    ],
    "stick_close": [
        {"at": 0, "dur": 14, "kind": "perform", "target": "token", "pose": "stick"},
        {"at": 20, "dur": 24, "kind": "settle", "target": "hero", "pose": "home"},
        {"at": 28, "dur": 1, "kind": "caption_cue"},
    ],
    "other": [
        {"at": 0, "dur": 12, "kind": "anticipate", "target": "hero", "pose": "windup"},
        {"at": 16, "dur": 20, "kind": "perform", "target": "hero", "pose": "action"},
        {"at": 40, "dur": 16, "kind": "settle", "target": "hero", "pose": "idle"},
        {"at": 36, "dur": 1, "kind": "caption_cue"},
    ],
}


def _scale_actions(
    recipe: list[dict[str, Any]], beat_dur: int
) -> list[dict[str, Any]]:
    """Fit recipe into beat duration; keep relative spacing."""
    if not recipe:
        return []
    max_at = max(int(a.get("at", 0)) + int(a.get("dur", 1)) for a in recipe)
    # Leave 12% tail for living idle
    usable = max(36, int(beat_dur * 0.88))
    scale = usable / max(max_at, 1)
    out: list[dict[str, Any]] = []
    for a in recipe:
        item = dict(a)
        item["at"] = int(round(int(a.get("at", 0)) * scale))
        item["dur"] = max(1, int(round(int(a.get("dur", 1)) * scale)))
        if item["at"] + item["dur"] > beat_dur:
            item["dur"] = max(1, beat_dur - item["at"])
        out.append(item)
    # Always append living idle covering the rest
    last_end = max((a["at"] + a["dur"] for a in out), default=0)
    if last_end < beat_dur - 4:
        out.append(
            {
                "at": last_end,
                "dur": beat_dur - last_end,
                "kind": "living_idle",
                "target": "hero",
                "pose": "idle",
                "helpers": ["blinkLid", "breathScale", "movingHold"],
            }
        )
    return out


def _xsheet_rows(actions: list[dict[str, Any]], caption: str | None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for a in actions:
        row: dict[str, Any] = {"f": a["at"], "keys": a.get("kind"), "notes": a.get("pose")}
        target = a.get("target")
        if target == "prop" or target == "token":
            row["prop"] = a.get("pose") or a.get("kind")
        elif target in ("hero", "secondary"):
            row["face"] = a.get("pose")
        if a.get("kind") == "impact":
            row["prop"] = "impact"
            row["notes"] = ",".join(a.get("fx") or [])
        if a.get("kind") == "caption_cue" and caption:
            row["caption"] = caption
            row["f"] = a["at"]
        rows.append(row)
    # caption_cue / living_idle may land mid-beat; keep exposure sheet ordered
    rows.sort(key=lambda r: (int(r.get("f") or 0), str(r.get("keys") or "")))
    return rows


def compile_beat_plan(
    plan: dict[str, Any],
    recipes: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    fps = int(plan.get("fps") or 30)
    beats_out: list[dict[str, Any]] = []
    xsheets: dict[str, Any] = {}
    recipe_book = recipes if recipes is not None else _RECIPES

    # Inline overrides on the plan itself
    if recipes is None and isinstance(plan.get("recipes"), dict):
        recipe_book = {k: [dict(a) for a in v] for k, v in _RECIPES.items()}
        for name, actions in plan["recipes"].items():
            if isinstance(actions, list) and actions:
                recipe_book[str(name)] = actions

    for beat in plan.get("beats") or []:
        bid = str(beat["id"])
        start = int(beat["from"])
        dur = int(beat["dur"])
        interaction = str(beat.get("interaction") or "other")
        # Per-beat recipe wins
        if isinstance(beat.get("recipe"), list) and beat["recipe"]:
            recipe = beat["recipe"]
        else:
            recipe = recipe_book.get(interaction, recipe_book.get("other", _RECIPES["other"]))
        actions = _scale_actions(recipe, dur)
        # Stagger secondary react if present
        for a in actions:
            if a.get("target") == "secondary" and a.get("kind") in (
                "react",
                "look",
            ):
                a["at"] = min(dur - 2, a["at"] + 6)

        caption = beat.get("caption")
        # Caption lag: push caption_cue +12f after nearest impact if any
        impacts = [a for a in actions if a.get("kind") == "impact"]
        for a in actions:
            if a.get("kind") == "caption_cue" and impacts:
                a["at"] = min(dur - 1, impacts[0]["at"] + 12)

        cam = beat.get("cam") or "cut"
        compiled = {
            "id": bid,
            "from": start,
            "dur": dur,
            "see": beat.get("see"),
            "interaction": interaction,
            "cam": cam,
            "hero": beat.get("hero"),
            "ground": beat.get("ground"),
            "plate": beat.get("plate"),
            "caption": caption,
            "actions": actions,
            "camera_notes": {
                "kick": cam in ("kick", "punch"),
                "creep": cam in ("creep", "crane"),
                "wipe": cam == "wipe",
            },
        }
        beats_out.append(compiled)
        xsheets[bid] = {
            "fps": fps,
            "shot_id": bid,
            "from": start,
            "dur": dur,
            "columns": ["keys", "breakdowns", "prop", "face", "caption", "notes"],
            "rows": _xsheet_rows(actions, caption if isinstance(caption, str) else None),
            "audio_sync_offset_frames": -2,
        }

    duration_frames = 0
    if beats_out:
        last = beats_out[-1]
        duration_frames = int(last["from"]) + int(last["dur"])
    elif plan.get("duration_sec") is not None:
        duration_frames = int(float(plan["duration_sec"]) * fps)

    return {
        "version": "1.0",
        "fps": fps,
        "duration_frames": duration_frames,
        "id": plan.get("id"),
        "token": plan.get("token"),
        "spine": plan.get("spine"),
        "beats": beats_out,
        "xsheets": xsheets,
        "metadata": {
            "source": "lib.cartoon.compile_timeline",
            "film_regen_allowed": False,
        },
    }


def write_cues_ts(timeline: dict[str, Any], out_path: Path) -> None:
    """Emit a Remotion-friendly TypeScript cues module (no film render)."""
    lines = [
        "/** Generated by tools/cartoon_compile.py. Do not edit by hand. */",
        "export const CARTOON_FPS = 30 as const;",
        f"export const CARTOON_DURATION_FRAMES = {int(timeline.get('duration_frames') or 0)};",
        f"export const CARTOON_TOKEN = {json.dumps(timeline.get('token') or '')};",
        "",
        "export type CartoonAction = {",
        "  at: number;",
        "  dur: number;",
        "  kind: string;",
        "  target?: string;",
        "  pose?: string;",
        "  fx?: string[];",
        "  helpers?: string[];",
        "};",
        "",
        "export type CartoonBeat = {",
        "  id: string;",
        "  from: number;",
        "  dur: number;",
        "  interaction: string;",
        "  cam: string;",
        "  hero: string;",
        "  ground: string;",
        "  see?: string;",
        "  caption?: string;",
        "  plate?: string;",
        "  actions: CartoonAction[];",
        "};",
        "",
        "export const BEATS: CartoonBeat[] = ",
        json.dumps(
            [
                {
                    "id": b["id"],
                    "from": b["from"],
                    "dur": b["dur"],
                    "interaction": b["interaction"],
                    "cam": b["cam"],
                    "hero": b["hero"],
                    "ground": b["ground"],
                    "see": b.get("see"),
                    "caption": b.get("caption"),
                    "plate": b.get("plate"),
                    "actions": b.get("actions") or [],
                }
                for b in timeline.get("beats") or []
            ],
            indent=2,
            ensure_ascii=False,
        ),
        ";",
        "",
        "export function beatAtFrame(frame: number): CartoonBeat | undefined {",
        "  return BEATS.find((b) => frame >= b.from && frame < b.from + b.dur);",
        "}",
        "",
        "export function localFrame(frame: number, beat: CartoonBeat): number {",
        "  return frame - beat.from;",
        "}",
        "",
        f"export const LOOK_STILL_FRAME = {int((timeline.get('look_still') or {}).get('frame') or 0)};",
        "",
    ]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
