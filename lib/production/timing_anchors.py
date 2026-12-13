"""Symbolic TTS timing anchors (EcoVid-inspired, toolkit TTS).

Sentence markers [[s1]] … or stable scene ids map to measured intervals in
public/audio/timestamps.json. Scene plans store the same anchors per scene.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ANCHOR_RE = re.compile(r"\[\[([a-zA-Z0-9_-]+)\]\]")
SENTENCE_SPLIT = re.compile(r"(?<=[.!?。！？])\s+")


def strip_anchor_markers(text: str) -> str:
    return ANCHOR_RE.sub("", text).strip()


def extract_anchor_ids(text: str) -> list[str]:
    return ANCHOR_RE.findall(text)


def split_sentences(text: str) -> list[str]:
    clean = strip_anchor_markers(text)
    if not clean:
        return []
    parts = SENTENCE_SPLIT.split(clean)
    return [p.strip() for p in parts if p.strip()]


def build_anchors_from_duration(
    scene_id: str,
    text: str,
    duration_sec: float,
    *,
    t0: float = 0.0,
) -> list[dict[str, Any]]:
    """Proportionally place sentence anchors across a measured clip duration.

    Prefer word-boundary alignments when available; this is the deterministic
    fallback so agents never hand-edit cumulative frame offsets.
    """
    marked = extract_anchor_ids(text)
    sentences = split_sentences(text)
    if not sentences:
        return [
            {
                "id": marked[0] if marked else f"{scene_id}_a1",
                "text": strip_anchor_markers(text) or scene_id,
                "t_start": round(t0, 3),
                "t_end": round(t0 + max(duration_sec, 0.0), 3),
            }
        ]
    ids = marked if len(marked) == len(sentences) else [
        marked[i] if i < len(marked) else f"{scene_id}_a{i + 1}"
        for i in range(len(sentences))
    ]
    weights = [max(len(s.split()), 1) for s in sentences]
    total_w = sum(weights) or 1
    anchors: list[dict[str, Any]] = []
    cursor = t0
    for i, (sid, sent, w) in enumerate(zip(ids, sentences, weights)):
        span = duration_sec * (w / total_w)
        end = t0 + duration_sec if i == len(sentences) - 1 else cursor + span
        anchors.append(
            {
                "id": sid,
                "text": sent,
                "t_start": round(cursor, 3),
                "t_end": round(end, 3),
            }
        )
        cursor = end
    return anchors


def build_anchors_from_alignment(
    scene_id: str,
    text: str,
    alignment: dict[str, Any],
    *,
    t0: float = 0.0,
) -> list[dict[str, Any]]:
    """Map character alignment (starts/ends) onto sentence spans."""
    chars = alignment.get("characters") or []
    starts = alignment.get("starts") or []
    ends = alignment.get("ends") or []
    if not chars or not starts or not ends or len(chars) != len(starts):
        return []
    flat = "".join(chars)
    sentences = split_sentences(text) or [strip_anchor_markers(text)]
    marked = extract_anchor_ids(text)
    anchors: list[dict[str, Any]] = []
    search_from = 0
    for i, sent in enumerate(sentences):
        needle = sent.strip()
        idx = flat.find(needle, search_from)
        if idx < 0:
            # Fall back to whitespace-collapsed search
            compact_flat = re.sub(r"\s+", "", flat)
            compact_needle = re.sub(r"\s+", "", needle)
            idx2 = compact_flat.find(compact_needle, 0)
            if idx2 < 0:
                continue
            # Approximate: use proportional index into starts
            ratio = idx2 / max(len(compact_flat), 1)
            i0 = int(ratio * (len(starts) - 1))
            i1 = min(len(ends) - 1, i0 + max(len(needle) - 1, 0))
        else:
            i0 = idx
            i1 = min(len(ends) - 1, idx + len(needle) - 1)
            search_from = idx + len(needle)
        aid = marked[i] if i < len(marked) else f"{scene_id}_a{i + 1}"
        anchors.append(
            {
                "id": aid,
                "text": sent,
                "t_start": round(t0 + float(starts[i0]), 3),
                "t_end": round(t0 + float(ends[i1]), 3),
            }
        )
    return anchors


def timestamps_path(project: Path) -> Path:
    return project / "public" / "audio" / "timestamps.json"


def load_timestamps(project: Path) -> dict[str, Any]:
    path = timestamps_path(project)
    if not path.is_file():
        return {"version": "1.0", "scenes": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"version": "1.0", "scenes": {}}
    if not isinstance(data, dict):
        return {"version": "1.0", "scenes": {}}
    data.setdefault("version", "1.0")
    data.setdefault("scenes", {})
    return data


def write_timestamps(project: Path, data: dict[str, Any]) -> Path:
    path = timestamps_path(project)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(data)
    payload.setdefault("version", "1.0")
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def _ffprobe_duration(path: Path) -> float | None:
    import subprocess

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


def measure_scene_audio(project: Path, scene_id: str) -> tuple[Path | None, float | None]:
    """Find VO file for a scene id under public/audio or public/audio/scenes."""
    candidates = [
        project / "public" / "audio" / "scenes" / f"{scene_id}.mp3",
        project / "public" / "audio" / "scenes" / f"{scene_id}.wav",
        project / "public" / "audio" / f"{scene_id}.mp3",
        project / "public" / "audio" / f"{scene_id}.wav",
    ]
    for path in candidates:
        if path.is_file():
            return path, _ffprobe_duration(path)
    return None, None


def read_scene_text(project: Path, scene_id: str) -> str:
    for rel in (
        f"public/audio/scenes/{scene_id}.txt",
        f"public/audio/{scene_id}.txt",
    ):
        path = project / rel
        if path.is_file():
            return path.read_text(encoding="utf-8")
    return ""


def sync_project_timestamps(
    project: Path,
    plan: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build/refresh timestamps.json and return anchors_by_scene."""
    from .scene_plan_io import load_scene_plan

    plan = plan or load_scene_plan(project) or {}
    scenes_out: dict[str, Any] = {}
    anchors_by_scene: dict[str, list[dict[str, Any]]] = {}
    t_cursor = 0.0
    for scene in plan.get("scenes") or []:
        if not isinstance(scene, dict):
            continue
        sid = str(scene.get("id") or "")
        if not sid:
            continue
        text = read_scene_text(project, sid) or str(scene.get("vo") or scene.get("description") or "")
        audio_path, measured = measure_scene_audio(project, sid)
        if measured is None:
            try:
                measured = float(scene.get("duration_sec") or 0)
                if "start_sec" in scene and "end_sec" in scene:
                    measured = float(scene["end_sec"]) - float(scene["start_sec"])
            except (TypeError, ValueError):
                measured = 0.0
        # Prefer timeline position from scene_plan when present
        try:
            t0 = float(scene["start_sec"]) if "start_sec" in scene else t_cursor
        except (TypeError, ValueError):
            t0 = t_cursor
        align_path = None
        if audio_path is not None:
            cand = audio_path.with_suffix(".alignment.json")
            if cand.is_file():
                align_path = cand
        anchors: list[dict[str, Any]] = []
        if align_path is not None:
            try:
                alignment = json.loads(align_path.read_text(encoding="utf-8"))
                anchors = build_anchors_from_alignment(sid, text, alignment, t0=0.0)
            except (OSError, json.JSONDecodeError, TypeError, ValueError):
                anchors = []
        if not anchors:
            anchors = build_anchors_from_duration(sid, text, float(measured or 0), t0=0.0)
        # Store both local (clip-relative) and absolute for compose checks
        abs_anchors = [
            {
                **a,
                "t_start_abs": round(t0 + float(a["t_start"]), 3),
                "t_end_abs": round(t0 + float(a["t_end"]), 3),
            }
            for a in anchors
        ]
        scenes_out[sid] = {
            "audio": str(audio_path.relative_to(project).as_posix()) if audio_path else None,
            "duration_sec": round(float(measured or 0), 3),
            "t0": round(t0, 3),
            "anchors": abs_anchors,
        }
        anchors_by_scene[sid] = abs_anchors
        t_cursor = t0 + float(measured or 0)

    data = {"version": "1.0", "scenes": scenes_out}
    write_timestamps(project, data)
    return {"timestamps": data, "anchors_by_scene": anchors_by_scene}


def validate_anchor_coverage(
    plan: dict[str, Any],
    *,
    tolerance_sec: float = 0.35,
) -> list[str]:
    """When scenes carry anchors, each visual span must cover them (±tolerance)."""
    errors: list[str] = []
    for i, scene in enumerate(plan.get("scenes") or []):
        if not isinstance(scene, dict):
            continue
        if scene.get("exclude_from_vo_sync"):
            continue
        anchors = scene.get("anchors") or []
        if not anchors:
            continue
        prefix = f"scenes[{i}]({scene.get('id')})"
        try:
            start = float(scene["start_sec"])
            end = float(scene["end_sec"])
        except (KeyError, TypeError, ValueError):
            errors.append(f"{prefix}: has anchors but missing start_sec/end_sec")
            continue
        for j, a in enumerate(anchors):
            if not isinstance(a, dict):
                errors.append(f"{prefix}.anchors[{j}]: must be object")
                continue
            try:
                a0 = float(a.get("t_start_abs", a.get("t_start")))
                a1 = float(a.get("t_end_abs", a.get("t_end")))
            except (TypeError, ValueError):
                errors.append(f"{prefix}.anchors[{j}]: bad t_start/t_end")
                continue
            if a0 < start - tolerance_sec or a1 > end + tolerance_sec:
                errors.append(
                    f"{prefix}.anchors[{j}] ({a.get('id')}) "
                    f"[{a0:.2f},{a1:.2f}] outside scene [{start:.2f},{end:.2f}] "
                    f"(tol {tolerance_sec}s)"
                )
    return errors
