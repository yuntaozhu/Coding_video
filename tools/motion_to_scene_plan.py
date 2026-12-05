#!/usr/bin/env python3
"""Build or refresh artifacts/scene_plan.json from MOTION.md + measured VO.

Usage:
    uv run tools/motion_to_scene_plan.py --project projects/shixing
    uv run tools/motion_to_scene_plan.py --project projects/shixing --apply
    uv run tools/motion_to_scene_plan.py --project projects/shixing --apply --promise teacher_explainer
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

BEAT_ROW = re.compile(
    r"\|\s*([\d.]+)\s*[–—-]\s*([\d.]+)\s*\|\s*([^\|]+?)\s*\|\s*([^\|]+?)\s*\|"
)
BEAT_ROW_NO_ID = re.compile(
    r"\|\s*([\d.]+)\s*[–—-]\s*([\d.]+)\s*\|\s*([^\|]+?)\s*\|"
)


def _ffprobe(path: Path) -> float | None:
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            text=True,
        ).strip()
        return float(out)
    except (subprocess.CalledProcessError, ValueError, FileNotFoundError):
        return None


def measure_vo_segments(project: Path) -> list[tuple[str, float]]:
    audio = project / "public" / "audio"
    if not audio.is_dir():
        return []
    segs: dict[str, Path] = {}
    for p in audio.iterdir():
        if p.suffix.lower() in (".mp3", ".wav", ".m4a") and re.fullmatch(r"s\d+", p.stem):
            prev = segs.get(p.stem)
            if prev is None or p.suffix.lower() == ".mp3":
                segs[p.stem] = p
    out: list[tuple[str, float]] = []
    for stem in sorted(segs, key=lambda s: int(s[1:])):
        d = _ffprobe(segs[stem])
        if d is not None:
            out.append((stem, d))
    return out


def parse_motion_beats(motion_text: str) -> list[dict]:
    beats: list[dict] = []
    for line in motion_text.splitlines():
        m = BEAT_ROW.search(line)
        if m:
            start, end, mid, visual = m.groups()
            mid = mid.strip()
            # mid may be id or visual depending on table shape
            if re.fullmatch(
                r"s\d+|SH-\d+|end|end_card", mid, re.I
            ) or mid.lower() == "end":
                sid = mid.lower().replace("end_card", "end")
                desc = visual.strip()
            else:
                sid = f"beat{len(beats)+1}"
                desc = f"{mid} · {visual.strip()}"
            beats.append(
                {
                    "id": sid,
                    "start_sec": float(start),
                    "end_sec": float(end),
                    "description": desc,
                }
            )
            continue
        m2 = BEAT_ROW_NO_ID.search(line)
        if m2 and "t" not in line.lower()[:12]:
            start, end, visual = m2.groups()
            if "画面" in visual or visual.strip().lower() in ("画面", "id"):
                continue
            beats.append(
                {
                    "id": f"beat{len(beats)+1}",
                    "start_sec": float(start),
                    "end_sec": float(end),
                    "description": visual.strip(),
                }
            )
    if beats:
        return beats

    # Fallback: Dramatron ## SH-00N sections (no table yet)
    try:
        from lib.scripting.dramatron import parse_motion_shot_sections

        sections = parse_motion_shot_sections(motion_text)
    except Exception:
        sections = []
    t = 0.0
    default_dur = 8.0
    for sh in sections:
        dur = float(sh["dur_s"]) if sh.get("dur_s") is not None else default_dur
        end = t + dur
        beats.append(
            {
                "id": str(sh.get("id", "")).lower(),
                "start_sec": t,
                "end_sec": end,
                "description": sh.get("beat_purpose") or sh.get("place") or sh.get("id"),
                "visual_mode": sh.get("visual_mode") or "code_motion",
                "engine_hint": sh.get("engine_hint") or "",
            }
        )
        t = end
    return beats


def scenes_from_vo(segments: list[tuple[str, float]], motion_by_id: dict[str, dict]) -> list[dict]:
    scenes: list[dict] = []
    t = 0.0
    for sid, dur in segments:
        end = t + dur
        mot = motion_by_id.get(sid, {})
        desc = mot.get("description") or f"Scene {sid}"
        stype = "blender" if "林导" in desc or "desk" in desc.lower() or "屏" in desc else "video"
        scenes.append(
            {
                "id": sid,
                "type": stype,
                "start_sec": round(t, 3),
                "end_sec": round(end, 3),
                "shot_intent": desc[:200],
                "visual_mode": "hybrid" if stype == "blender" else "code_motion",
                "narrative_role": "beat",
                "information_role": "narration",
                "visual": "public/blender/room.mp4",
                "description": desc,
                "vo": f"public/audio/{sid}.mp3",
                "shot_language": {
                    "shot_size": "medium",
                    "camera_movement": "static",
                },
            }
        )
        t = end
    return scenes


def build_plan(project: Path, promise: str, playbook: str, runtime: str) -> dict:
    motion_path = project / "MOTION.md"
    motion_text = motion_path.read_text(encoding="utf-8") if motion_path.exists() else ""
    beats = parse_motion_beats(motion_text)
    by_id = {b["id"]: b for b in beats}
    segments = measure_vo_segments(project)

    if segments:
        scenes = scenes_from_vo(segments, by_id)
        # Attach end card from motion if present
        end = by_id.get("end") or next((b for b in beats if b["id"].startswith("end")), None)
        if end:
            last_end = scenes[-1]["end_sec"] if scenes else end["start_sec"]
            scenes.append(
                {
                    "id": "end",
                    "type": "end_card",
                    "start_sec": last_end,
                    "end_sec": end.get("end_sec", last_end + 3),
                    "exclude_from_vo_sync": True,
                    "shot_intent": end.get("description") or "Brand end card",
                    "visual_mode": "static_graphic",
                    "narrative_role": "brand",
                    "information_role": "ident",
                    "visual": "brand",
                    "description": end.get("description") or "end card",
                    "shot_language": {"shot_size": "title", "camera_movement": "static"},
                }
            )
    elif beats:
        scenes = []
        for b in beats:
            is_end = b["id"] == "end" or "片尾" in (b.get("description") or "")
            is_story = bool(re.match(r"sh-\d+", b["id"], re.I))
            scenes.append(
                {
                    "id": b["id"],
                    "type": "end_card" if is_end else ("story_beat" if is_story else "video"),
                    "start_sec": b["start_sec"],
                    "end_sec": b["end_sec"],
                    "duration_sec": round(b["end_sec"] - b["start_sec"], 3),
                    "exclude_from_vo_sync": bool(is_end) or is_story,
                    "shot_intent": b.get("description") or b["id"],
                    "visual_mode": (
                        "static_graphic"
                        if is_end
                        else (b.get("visual_mode") or "code_motion")
                    ),
                    "look": "offline_clip" if is_story else None,
                    "narrative_role": "brand" if is_end else "beat",
                    "information_role": "ident" if is_end else "narration",
                    "visual": "brand" if is_end else ("public/blender/room.mp4" if not is_story else ""),
                    "description": b.get("description"),
                    "shot_language": {
                        "shot_size": "title" if is_end else "medium",
                        "camera_movement": "static",
                        "engine_hint": b.get("engine_hint") or "",
                    },
                }
            )
        # Drop null look keys for non-story rows
        for sc in scenes:
            if sc.get("look") is None:
                sc.pop("look", None)
    else:
        scenes = []

    pj = {}
    pj_path = project / "project.json"
    if pj_path.exists():
        pj = json.loads(pj_path.read_text(encoding="utf-8"))

    promise_type = promise or pj.get("delivery_promise") or "teacher_explainer"
    if isinstance(promise_type, dict):
        promise_type = promise_type.get("promise_type") or "teacher_explainer"
    is_story = promise_type == "motion_led" or any(
        str(s.get("id", "")).lower().startswith("sh-") for s in scenes
    )
    return {
        "version": "1.0",
        "style_playbook": playbook or pj.get("style_playbook") or "teacher-explainer",
        "delivery_promise": {
            "promise_type": promise_type,
            "motion_required": promise_type in ("motion_led", "avatar_presenter"),
            "source_required": False,
            "tone_mode": "narrative" if is_story else "educational",
            "quality_floor": "presentable",
        },
        "render_runtime": runtime or pj.get("render_runtime") or "ffmpeg",
        "require_visual_mode": (runtime or pj.get("render_runtime") or "ffmpeg") == "remotion",
        "notes": "Generated by tools/motion_to_scene_plan.py. Refine shot_intent before compose.",
        "scenes": scenes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--apply", action="store_true", help="Write artifacts/scene_plan.json")
    parser.add_argument("--promise", default=None)
    parser.add_argument("--playbook", default=None)
    parser.add_argument("--runtime", default=None)
    args = parser.parse_args()

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    if not project.is_dir():
        print(f"error: not a directory: {project}", file=sys.stderr)
        return 1

    plan = build_plan(project, args.promise, args.playbook, args.runtime)
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    print(f"# scenes={len(plan['scenes'])}", file=sys.stderr)

    if args.apply:
        dest = project / "artifacts"
        dest.mkdir(parents=True, exist_ok=True)
        path = dest / "scene_plan.json"
        path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
