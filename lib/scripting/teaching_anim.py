"""OpenMAIC classroom document compiled into a teaching-animation timeline.

Scene kinds follow ``@openmaic/dsl`` ``SceneType`` (slide, quiz, interactive, pbl).
Playback verbs follow that package's ``Action`` union. This module does not
start OpenMAIC. A script already in the project becomes the same document an
exported classroom would, and ``import_openmaic`` accepts a classroom JSON
pulled from a running server.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from lib.scripting.teaching import parse_vo_sections

SCENE_TYPES = ("slide", "quiz", "interactive", "pbl")
HOLD_SEC = 8.0
FPS = 30

# Bay gag beats. Living-room hook lines have no bay picture, so they stay
# in the classroom and are not forced onto the shore. The obstacle scene
# carries the arrival and the broken sign.
BAY_PICTURES = {
    "hook": [],
    "obstacle": ["b1-meet", "b2-bump", "b3-wag", "b4-fall"],
    "gag": ["b5-sneeze"],
    "verify": ["b6-lock", "b7-close"],
}

_ROLE_RULES: list[tuple[str, str, str]] = [
    ("pause", "quiz", r"暂停|提问|quiz"),
    ("verify", "interactive", r"验证|恢复|动手"),
    ("gag", "slide", r"笑点|gag"),
    ("obstacle", "slide", r"受阻|障碍"),
    ("hook", "slide", r"开场|相遇|hook"),
    ("stamp", "slide", r"图记|收束"),
]
_SKIP_TITLE = re.compile(r"字数|核对|附录")


def classify_title(title: str) -> tuple[str, str]:
    """Return (anim_role, OpenMAIC scene type) for a section heading."""
    for role, scene_type, pat in _ROLE_RULES:
        if re.search(pat, title, re.IGNORECASE):
            return role, scene_type
    return "explain", "slide"


def _lines(narration: str) -> list[str]:
    out: list[str] = []
    for raw in (narration or "").splitlines():
        line = raw.strip()
        if not line or line.startswith(">") or line.startswith("（") or line.startswith("("):
            continue
        if line.startswith("#"):
            continue
        out.append(line)
    return out


def _question(lines: list[str], title: str) -> str:
    for line in lines:
        body = re.sub(r"^[^：:]{1,8}[：:]\s*", "", line)
        if "？" in body or "?" in body:
            return body
    for line in lines:
        if line.startswith("旁白"):
            return re.sub(r"^旁白[：:]\s*", "", line)
    return title


def _build_goal(narration: str) -> str:
    for raw in (narration or "").splitlines():
        line = raw.strip().lstrip("> ").strip()
        matched = re.search(r"完成[：:]\s*(.+)$", line)
        if matched:
            return matched.group(1).strip()
    return ""


def _try_line(lines: list[str]) -> str:
    for line in lines:
        if "试一试" in line:
            return re.sub(r"^[^：:]{1,8}[：:]\s*", "", line)
    return ""


def _chars(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def _speech_sec(text: str) -> float:
    n = _chars(text)
    if n <= 0:
        return 4.0
    return round(max(4.0, min(24.0, n / 4.0 + 1.0)), 1)


def load_cue_beats(project: Path) -> list[dict[str, Any]]:
    """Read the JSON beat array embedded in cartoonCues.ts, if present."""
    path = project / "src" / "generated" / "cartoonCues.ts"
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8")
    marker = text.find("export const BEATS")
    if marker < 0:
        return []
    eq = text.find("=", marker)
    if eq < 0:
        return []
    start = text.find("[", eq)
    if start < 0:
        return []
    try:
        data, _end = json.JSONDecoder().raw_decode(text[start:])
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def fountain_pause_see(project: Path) -> str:
    path = project / "02_screenplay" / "screenplay.fountain"
    if not path.is_file():
        return ""
    lines = path.read_text(encoding="utf-8").splitlines()
    slug = re.compile(r"^(TITLE:|INT\.|EXT\.|INT/EXT)")
    for i, line in enumerate(lines):
        if "课堂暂停" not in line:
            continue
        window: list[str] = []
        for prev in reversed(lines[max(0, i - 12) : i]):
            prev = prev.strip()
            if not prev or prev.startswith("(") or prev.startswith("（") or slug.match(prev):
                continue
            window.append(prev)
        for prev in window:
            if "特写" in prev or "接点" in prev or "鱼尾" in prev:
                return prev
        return window[0] if window else ""
    return ""


def _speech_actions(scene_id: str, lines: list[str]) -> list[dict[str, Any]]:
    return [
        {"id": f"{scene_id}-speech-{i}", "type": "speech", "text": line}
        for i, line in enumerate(lines, 1)
    ]


def _apply_pictures(scenes: list[dict[str, Any]], cues: list[dict[str, Any]]) -> None:
    ids = {str(b.get("id")) for b in cues}
    if "b5-sneeze" not in ids:
        return
    durs = {str(b.get("id")): int(b.get("dur") or 0) for b in cues}
    for scene in scenes:
        role = str(scene.get("anim_role") or "")
        pics = [p for p in (BAY_PICTURES.get(role) or []) if p in ids]
        if not pics:
            continue
        scene["playback"]["picture_beats"] = pics
        frames = sum(durs.get(p, 0) for p in pics)
        if frames:
            scene["duration_sec"] = round(frames / FPS, 1)


def compile_script(project: Path, vo_text: str | None = None) -> dict[str, Any]:
    """Build an OpenMAIC-shaped classroom from VOICEOVER-SCRIPT.md."""
    if vo_text is None:
        vo_path = project / "VOICEOVER-SCRIPT.md"
        if not vo_path.is_file():
            raise FileNotFoundError(f"Missing {vo_path}")
        vo_text = vo_path.read_text(encoding="utf-8")
    sections = parse_vo_sections(vo_text)
    title = project.name
    head = vo_text.splitlines()[0].strip("# ").strip() if vo_text.splitlines() else ""
    if head:
        title = head

    scenes: list[dict[str, Any]] = []
    order = 0
    for sec in sections:
        if _SKIP_TITLE.search(sec.get("title") or ""):
            continue
        order += 1
        role, scene_type = classify_title(sec.get("title") or "")
        sid = sec["id"]
        lines = _lines(sec.get("narration") or "")
        narration = "\n".join(lines)
        question = _question(lines, sec.get("title") or sid) if role == "pause" else ""
        goal = _build_goal(sec.get("narration") or "")
        try_line = _try_line(lines)
        actions = _speech_actions(sid, lines)
        if role == "pause":
            actions.insert(
                0,
                {
                    "id": f"{sid}-spot",
                    "type": "spotlight",
                    "elementId": "hinge",
                    "dimOpacity": 0.45,
                },
            )
        if role == "verify":
            actions.append(
                {
                    "id": f"{sid}-try",
                    "type": "widget_setState",
                    "state": {"hinge": "lock", "pose": "try"},
                    "content": try_line,
                }
            )
        playback: dict[str, Any] = {
            "engine": "manim" if role == "explain" else "remotion",
            "anim_role": role,
            "picture_beats": [],
            "question": question,
            "build_goal": goal,
            "try_line": try_line,
            "see": "",
        }
        dur = HOLD_SEC if role == "pause" else _speech_sec(narration)
        scenes.append(
            {
                "id": sid,
                "stageId": project.name,
                "type": scene_type,
                "title": sec.get("title") or sid,
                "order": order,
                "anim_role": role,
                "duration_sec": dur,
                "content": _content(scene_type, sec.get("title") or sid, narration, question, goal),
                "actions": actions,
                "playback": playback,
            }
        )

    see = fountain_pause_see(project)
    if see:
        for scene in scenes:
            if scene["anim_role"] == "pause":
                scene["playback"]["see"] = see

    _apply_pictures(scenes, load_cue_beats(project))
    return {
        "version": "openmaic-teaching-anim-1",
        "source": "script",
        "upstream": "https://github.com/THU-MAIC/OpenMAIC",
        "stage": {
            "id": project.name,
            "name": title,
            "languageDirective": "zh",
            "style": "teaching-animation",
            "description": "Compiled from VOICEOVER-SCRIPT.md into OpenMAIC scene types.",
        },
        "scenes": scenes,
    }


def _content(
    scene_type: str,
    title: str,
    narration: str,
    question: str,
    goal: str,
) -> dict[str, Any]:
    if scene_type == "quiz":
        return {
            "type": "quiz",
            "questions": [
                {
                    "id": "q1",
                    "type": "short_answer",
                    "question": question or title,
                    "hasAnswer": False,
                    "commentPrompt": goal,
                }
            ],
        }
    if scene_type == "interactive":
        return {
            "type": "interactive",
            "url": "",
            "html": "",
            "widgetType": "simulation",
            "widgetConfig": {"type": "simulation", "goal": goal, "narration": narration},
        }
    if scene_type == "pbl":
        return {"type": "pbl", "project": {"title": title, "goal": goal or narration}}
    return {"type": "slide", "canvas": {"title": title, "notes": narration}}


def _as_scene_list(doc: dict[str, Any]) -> list[dict[str, Any]]:
    if isinstance(doc.get("scenes"), list):
        return [s for s in doc["scenes"] if isinstance(s, dict)]
    classroom = doc.get("classroom")
    if isinstance(classroom, dict) and isinstance(classroom.get("scenes"), list):
        return [s for s in classroom["scenes"] if isinstance(s, dict)]
    stage = doc.get("stage")
    if isinstance(stage, dict) and isinstance(stage.get("scenes"), list):
        return [s for s in stage["scenes"] if isinstance(s, dict)]
    return []


def _narration_from_actions(actions: list[Any]) -> list[str]:
    lines: list[str] = []
    for act in actions:
        if not isinstance(act, dict):
            continue
        if act.get("type") == "speech" and act.get("text"):
            lines.append(str(act["text"]).strip())
        elif act.get("type") == "discussion" and act.get("topic"):
            lines.append(str(act["topic"]).strip())
    return [ln for ln in lines if ln]


def import_openmaic(doc: dict[str, Any], *, stage_id: str = "imported") -> dict[str, Any]:
    """Normalize an OpenMAIC classroom export into the teaching-animation document."""
    raw_scenes = _as_scene_list(doc)
    if not raw_scenes:
        raise ValueError("OpenMAIC classroom has no scenes")
    stage_in = doc.get("stage") if isinstance(doc.get("stage"), dict) else {}
    scenes: list[dict[str, Any]] = []
    for i, raw in enumerate(raw_scenes, 1):
        content = raw.get("content") if isinstance(raw.get("content"), dict) else {}
        scene_type = str(raw.get("type") or content.get("type") or "slide")
        if scene_type not in SCENE_TYPES:
            scene_type = "slide"
        actions = raw.get("actions") if isinstance(raw.get("actions"), list) else []
        lines = _narration_from_actions(actions)
        question = ""
        goal = ""
        role = "explain"
        if scene_type == "quiz":
            role = "pause"
            questions = content.get("questions") if isinstance(content.get("questions"), list) else []
            if questions and isinstance(questions[0], dict):
                question = str(questions[0].get("question") or "")
                goal = str(questions[0].get("commentPrompt") or questions[0].get("analysis") or "")
        elif scene_type == "interactive":
            role = "verify"
            cfg = content.get("widgetConfig") if isinstance(content.get("widgetConfig"), dict) else {}
            goal = str(cfg.get("goal") or "")
        elif scene_type == "pbl":
            role = "pause"
            project = content.get("project") if isinstance(content.get("project"), dict) else {}
            goal = str(project.get("goal") or project.get("title") or "")
            question = goal
        sid = str(raw.get("id") or f"s{i}")
        title = str(raw.get("title") or sid)
        narration = "\n".join(lines)
        try_line = _try_line(lines)
        playback = {
            "engine": "remotion" if role in ("pause", "verify") else "manim",
            "anim_role": role,
            "picture_beats": [],
            "question": question,
            "build_goal": goal,
            "try_line": try_line,
            "see": "",
        }
        dur = HOLD_SEC if role == "pause" else _speech_sec(narration or title)
        scenes.append(
            {
                "id": sid,
                "stageId": stage_id,
                "type": scene_type,
                "title": title,
                "order": int(raw.get("order") or i),
                "anim_role": role,
                "duration_sec": dur,
                "content": content or _content(scene_type, title, narration, question, goal),
                "actions": actions,
                "playback": playback,
            }
        )
    return {
        "version": "openmaic-teaching-anim-1",
        "source": "openmaic",
        "upstream": "https://github.com/THU-MAIC/OpenMAIC",
        "stage": {
            "id": str(stage_in.get("id") or stage_id),
            "name": str(stage_in.get("name") or doc.get("name") or stage_id),
            "languageDirective": stage_in.get("languageDirective") or "",
            "style": "teaching-animation",
        },
        "scenes": scenes,
    }


def fetch_openmaic_classroom(url: str, classroom_id: str, *, timeout: float = 20.0) -> dict[str, Any]:
    """GET a classroom from a running OpenMAIC. Tries the public persistence paths."""
    base = url.rstrip("/")
    paths = [
        f"/api/classrooms/{classroom_id}",
        f"/api/persistence/classrooms/{classroom_id}",
        f"/api/courses/{classroom_id}",
    ]
    errors: list[str] = []
    for path in paths:
        target = base + path
        req = urllib.request.Request(target, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
                body = resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            errors.append(f"{path} -> {exc.code}")
            continue
        except urllib.error.URLError as exc:
            errors.append(f"{path} -> {exc.reason}")
            continue
        try:
            data = json.loads(body)
        except json.JSONDecodeError as exc:
            errors.append(f"{path} -> invalid json ({exc})")
            continue
        if isinstance(data, dict) and (_as_scene_list(data) or isinstance(data.get("classroom"), dict)):
            return data
        errors.append(f"{path} -> no scenes")
    raise RuntimeError("OpenMAIC classroom was not found. " + "; ".join(errors))


def outline_from_classroom(classroom: dict[str, Any]) -> dict[str, Any]:
    scenes = []
    t = 0.0
    for scene in classroom.get("scenes") or []:
        dur = float(scene.get("duration_sec") or 0)
        scenes.append(
            {
                "id": scene.get("id"),
                "type": scene.get("type"),
                "anim_role": scene.get("anim_role"),
                "title": scene.get("title"),
                "start_sec": round(t, 3),
                "duration_sec": dur,
                "engine": (scene.get("playback") or {}).get("engine"),
            }
        )
        t += dur
    return {"version": "1.0", "duration_sec": round(t, 3), "scenes": scenes}


def _pause_beat(start: int, dur: int, question: str, see: str, note: str) -> dict[str, Any]:
    return {
        "id": "b-pause",
        "from": start,
        "dur": dur,
        "interaction": "other",
        "cam": "hold",
        "hero": "qiqi",
        "ground": "sand",
        "see": see or "Empty hinge holds.",
        "caption": question,
        "note": note,
        "plate": "bay",
        "actions": [
            {"at": 0, "dur": dur, "kind": "perform", "target": "prop", "pose": "settled"},
            {
                "at": 0,
                "dur": dur,
                "kind": "living_idle",
                "target": "hero",
                "pose": "idle",
                "helpers": ["blinkLid", "breathScale", "movingHold"],
            },
            {"at": 0, "dur": dur, "kind": "spotlight", "target": "hinge"},
        ],
    }


def build_timeline(classroom: dict[str, Any], cues: list[dict[str, Any]]) -> dict[str, Any]:
    """Rebase picture beats and insert the quiz hold."""
    by_id = {str(b.get("id")): b for b in cues}
    out: list[dict[str, Any]] = []
    cursor = 0
    for scene in classroom.get("scenes") or []:
        playback = scene.get("playback") or {}
        role = scene.get("anim_role")
        if role == "pause" or scene.get("type") == "quiz":
            frames = int(round(float(scene.get("duration_sec") or HOLD_SEC) * FPS))
            beat = _pause_beat(
                cursor,
                frames,
                str(playback.get("question") or ""),
                str(playback.get("see") or ""),
                str(playback.get("build_goal") or ""),
            )
            beat["scene_id"] = scene.get("id")
            beat["scene_type"] = scene.get("type")
            out.append(beat)
            cursor += frames
            continue
        pics = list(playback.get("picture_beats") or [])
        if not pics:
            continue
        try_line = str(playback.get("try_line") or "")
        for index, pid in enumerate(pics):
            src = by_id.get(pid)
            if not src:
                continue
            beat = json.loads(json.dumps(src))
            beat["from"] = cursor
            beat["scene_id"] = scene.get("id")
            beat["scene_type"] = scene.get("type")
            if index == 0 and try_line:
                beat["caption"] = try_line
            out.append(beat)
            cursor += int(beat.get("dur") or 0)
    return {"fps": FPS, "duration_frames": cursor, "beats": out}


def write_classroom(
    project: Path,
    classroom: dict[str, Any],
    cues: list[dict[str, Any]] | None = None,
) -> list[Path]:
    """Write classroom, outline, timeline, and missing narration txt files."""
    root = project / "artifacts" / "teaching"
    root.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    classroom_path = root / "classroom.json"
    classroom_path.write_text(json.dumps(classroom, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    written.append(classroom_path)
    outline_path = root / "outline.json"
    outline_path.write_text(
        json.dumps(outline_from_classroom(classroom), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    written.append(outline_path)
    if cues is None:
        cues = load_cue_beats(project)
    timeline = build_timeline(classroom, cues)
    timeline_path = root / "timeline.json"
    timeline_path.write_text(json.dumps(timeline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    written.append(timeline_path)

    audio = project / "public" / "audio" / "scenes"
    audio.mkdir(parents=True, exist_ok=True)
    for scene in classroom.get("scenes") or []:
        path = audio / f"{scene['id']}.txt"
        if path.is_file():
            continue
        lines = _narration_from_actions(scene.get("actions") or [])
        if not lines and scene.get("anim_role") == "pause":
            question = (scene.get("playback") or {}).get("question") or ""
            lines = [question] if question else []
        if not lines:
            continue
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        written.append(path)
    return written
