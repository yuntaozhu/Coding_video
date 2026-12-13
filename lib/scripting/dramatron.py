"""Dramatron-inspired hierarchical story state for toolkit projects.

Method (not a port of DeepMind Colab code): logline → title → characters →
scenes (place + plot element + beat) → place descriptions → per-scene dialog.
See https://github.com/google-deepmind/dramatron (Apache-2.0) and
Mirowski et al., arXiv:2209.14958.

The agent (or a user-supplied LLM) fills each level interactively. This module
only stores, validates, and exports toolkit artifacts.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LEVELS: tuple[str, ...] = (
    "logline",
    "title",
    "characters",
    "scenes",
    "places",
    "dialogs",
)

STORY_REL = Path("artifacts") / "dramatron" / "story.json"


@dataclass
class SceneBeat:
    place: str = ""
    plot_element: str = ""  # e.g. Beginning / Middle / Conclusion / Midpoint
    beat: str = ""


@dataclass
class DramatronStory:
    logline: str = ""
    title: str = ""
    characters: dict[str, str] = field(default_factory=dict)  # name → description
    scenes: list[SceneBeat] = field(default_factory=list)
    places: dict[str, str] = field(default_factory=dict)  # place name → description
    dialogs: list[str] = field(default_factory=list)  # one block per scene
    source: str = "dramatron-hierarchy"
    paper: str = "https://arxiv.org/abs/2209.14958"
    upstream: str = "https://github.com/google-deepmind/dramatron"
    updated_at: str = ""

    def touch(self) -> None:
        self.updated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    def to_dict(self) -> dict[str, Any]:
        self.touch()
        payload = asdict(self)
        payload["scenes"] = [asdict(s) if isinstance(s, SceneBeat) else s for s in self.scenes]
        payload["levels"] = list(LEVELS)
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DramatronStory:
        scenes_raw = data.get("scenes") or []
        scenes: list[SceneBeat] = []
        for item in scenes_raw:
            if isinstance(item, SceneBeat):
                scenes.append(item)
            elif isinstance(item, dict):
                scenes.append(
                    SceneBeat(
                        place=str(item.get("place") or ""),
                        plot_element=str(item.get("plot_element") or ""),
                        beat=str(item.get("beat") or ""),
                    )
                )
        return cls(
            logline=str(data.get("logline") or ""),
            title=str(data.get("title") or ""),
            characters={str(k): str(v) for k, v in (data.get("characters") or {}).items()},
            scenes=scenes,
            places={str(k): str(v) for k, v in (data.get("places") or {}).items()},
            dialogs=[str(d) for d in (data.get("dialogs") or [])],
            source=str(data.get("source") or "dramatron-hierarchy"),
            paper=str(data.get("paper") or "https://arxiv.org/abs/2209.14958"),
            upstream=str(data.get("upstream") or "https://github.com/google-deepmind/dramatron"),
            updated_at=str(data.get("updated_at") or ""),
        )


def story_path(project: Path) -> Path:
    return project / STORY_REL


def load_story(project: Path) -> DramatronStory | None:
    path = story_path(project)
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return DramatronStory.from_dict(data)


def save_story(project: Path, story: DramatronStory) -> Path:
    path = story_path(project)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(story.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _write_stage_markdown(project, story)
    return path


def _write_stage_markdown(project: Path, story: DramatronStory) -> None:
    root = project / "artifacts" / "dramatron"
    root.mkdir(parents=True, exist_ok=True)
    (root / "00_logline.md").write_text(
        f"# Logline\n\n{story.logline.strip() or '_(empty)_'}\n",
        encoding="utf-8",
    )
    (root / "01_title.md").write_text(
        f"# Title\n\n{story.title.strip() or '_(empty)_'}\n",
        encoding="utf-8",
    )
    chars = "\n".join(f"- **{n}**: {d}" for n, d in story.characters.items()) or "- _(none)_"
    (root / "02_characters.md").write_text(f"# Characters\n\n{chars}\n", encoding="utf-8")
    scene_lines: list[str] = []
    for i, sc in enumerate(story.scenes, 1):
        scene_lines.append(
            f"## Scene {i}\n\n"
            f"- Place: {sc.place or '_'}\n"
            f"- Plot element: {sc.plot_element or '_'}\n"
            f"- Beat: {sc.beat or '_'}\n"
        )
    (root / "03_scenes.md").write_text(
        "# Scenes\n\n" + ("\n".join(scene_lines) if scene_lines else "_(none)_\n"),
        encoding="utf-8",
    )
    places = "\n\n".join(f"## {n}\n\n{d}" for n, d in story.places.items()) or "_(none)_"
    (root / "04_places.md").write_text(f"# Places\n\n{places}\n", encoding="utf-8")
    dialog_blocks: list[str] = []
    for i, block in enumerate(story.dialogs, 1):
        dialog_blocks.append(f"## Scene {i} dialog\n\n{block.strip() or '_(empty)_'}\n")
    (root / "05_dialogs.md").write_text(
        "# Dialogs\n\n" + ("\n".join(dialog_blocks) if dialog_blocks else "_(none)_\n"),
        encoding="utf-8",
    )


_STUB_MARKERS = (
    "stub: refine",
    "until directed",
    "screen direction TBD",
    "Duration_s: TBD",
)


def shot_is_stub(sh: dict[str, Any]) -> bool:
    """True when shot language still carries director-stub markers."""
    blob = " | ".join(
        str(sh.get(k) or "").lower()
        for k in ("size_angle_lens", "move", "holds", "start_end")
    )
    if "stub: refine" in blob or "until directed" in blob:
        return True
    return bool(re.search(r"\btbd\b", blob))


def validate_fountain_text(text: str) -> list[str]:
    """Lightweight Fountain checks (no fountain-py dependency)."""
    errors: list[str] = []
    if not text.strip():
        return ["fountain is empty"]
    if not re.search(r"(?im)^Title:\s*\S", text):
        errors.append("missing Title: line")
    headings = re.findall(r"(?im)^(INT\.|EXT\.|INT\./EXT\.|I/E\.)\s+\S", text)
    if not headings:
        errors.append("no INT./EXT. scene headings")
    return errors


def story_film_readiness(project: Path) -> dict[str, Any]:
    """Pre-compose readiness for story-film / motion_led projects."""
    errors: list[str] = []
    warnings: list[str] = []
    checks: dict[str, Any] = {}

    story = load_story(project)
    if story is None:
        errors.append("missing artifacts/dramatron/story.json")
        checks["hierarchy"] = {"ok": False, "detail": "missing story.json"}
    else:
        status = story_status(story)
        checks["hierarchy"] = status
        if not status["complete"]:
            errors.append(f"Dramatron hierarchy incomplete; next={status['next_level']}")

    fountain = project / "artifacts" / "dramatron" / "screenplay.fountain"
    if fountain.is_file():
        f_errs = validate_fountain_text(fountain.read_text(encoding="utf-8"))
        checks["fountain"] = {"ok": not f_errs, "errors": f_errs, "path": str(fountain)}
        errors.extend(f"fountain: {e}" for e in f_errs)
    else:
        warnings.append("missing artifacts/dramatron/screenplay.fountain (run export)")
        checks["fountain"] = {"ok": False, "missing": True}

    motion = project / "MOTION.md"
    if not motion.is_file():
        errors.append("missing MOTION.md")
        checks["motion"] = {"ok": False}
    else:
        text = motion.read_text(encoding="utf-8")
        sections = parse_motion_shot_sections(text)
        has_table = bool(re.search(r"\|\s*t\s*\(s\)\s*\|", text, re.I))
        # Prefer shot_list stub status; MOTION Duration_s: TBD alone is not a craft stub
        craft_markers = ("stub: refine", "until directed", "screen direction TBD")
        stub_hits = sum(1 for m in craft_markers if m.lower() in text.lower())
        checks["motion"] = {
            "ok": bool(sections),
            "sections": len(sections),
            "has_beats_table": has_table,
            "stub_marker_hits": stub_hits,
        }
        if not sections:
            errors.append("MOTION.md has no ## SH-… sections")
        if stub_hits:
            warnings.append(
                f"MOTION.md still has {stub_hits} shot-director stub marker(s); "
                "refine before complete"
            )

    shot_list = project / "artifacts" / "dramatron" / "shot_list.json"
    if not shot_list.is_file():
        errors.append("missing artifacts/dramatron/shot_list.json")
        checks["shot_list"] = {"ok": False}
    else:
        try:
            shots = load_shot_list(project)
            stub_shots = [s["id"] for s in shots if shot_is_stub(s)]
            undecided = [
                str(s.get("id"))
                for s in shots
                if _primary_engine(str(s.get("engine_hint") or "")) == "undecided"
            ]
            checks["shot_list"] = {
                "ok": True,
                "count": len(shots),
                "stub_shot_ids": stub_shots,
                "undecided_engine_ids": undecided,
            }
            if stub_shots:
                warnings.append(
                    f"{len(stub_shots)}/{len(shots)} shots still stubbed "
                    f"({', '.join(stub_shots[:5])})"
                )
            if undecided:
                warnings.append(
                    f"{len(undecided)}/{len(shots)} shots have undecided engine_hint "
                    f"({', '.join(undecided[:5])}); run set-engine"
                )
        except (ValueError, json.JSONDecodeError) as exc:
            errors.append(f"shot_list.json: {exc}")
            checks["shot_list"] = {"ok": False}

    plan_path = project / "artifacts" / "scene_plan.json"
    if not plan_path.is_file():
        errors.append("missing artifacts/scene_plan.json")
        checks["scene_plan"] = {"ok": False}
    else:
        try:
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
            scenes = plan.get("scenes") or []
            checks["scene_plan"] = {
                "ok": bool(scenes),
                "count": len(scenes),
                "promise": plan.get("delivery_promise"),
            }
            if not scenes:
                errors.append("scene_plan.scenes is empty")
        except json.JSONDecodeError as exc:
            errors.append(f"scene_plan.json: {exc}")
            checks["scene_plan"] = {"ok": False}

    plan_md = project / "PLAN.md"
    if not plan_md.is_file():
        warnings.append("missing PLAN.md")
    checks["plan_md"] = {"ok": plan_md.is_file()}

    engines = project / "artifacts" / "engines" / "HANDOFF.md"
    checks["engines"] = {"ok": engines.is_file(), "path": str(engines) if engines.is_file() else None}
    if not engines.is_file():
        warnings.append("missing artifacts/engines/HANDOFF.md (run engines after directing)")

    scenes_dir = project / "public" / "audio" / "scenes"
    txts = sorted(scenes_dir.glob("s*.txt")) if scenes_dir.is_dir() else []
    word_total = 0
    for p in txts:
        word_total += len(re.findall(r"\S+", p.read_text(encoding="utf-8")))
    checks["audio_scenes"] = {
        "ok": bool(txts),
        "count": len(txts),
        "words": word_total,
        "budget_sec_at_2_4_wps": round(word_total / 2.4, 1) if word_total else 0,
    }
    if not txts:
        warnings.append(
            "missing public/audio/scenes/s*.txt (run audio-scenes before voiceover)"
        )

    return {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "checks": checks,
    }


def suggest_next_steps(project: Path) -> dict[str, Any]:
    """Ordered next actions for story-film from current disk state."""
    steps: list[dict[str, str]] = []
    proj = project.as_posix()

    def add(cmd: str, why: str) -> None:
        steps.append({"cmd": cmd, "why": why})

    story = load_story(project)
    if story is None:
        add(
            f'uv run tools/dramatron_scaffold.py init --project {proj} --logline "…"',
            "No story.json yet",
        )
        return {"steps": steps, "ready": story_film_readiness(project)}

    status = story_status(story)
    if not status["complete"]:
        nxt = status["next_level"]
        hints = {
            "title": f'uv run tools/dramatron_scaffold.py set --project {proj} --title "…"',
            "characters": (
                f'uv run tools/dramatron_scaffold.py set-character --project {proj} '
                f'--name "…" --description "…"'
            ),
            "scenes": (
                f'uv run tools/dramatron_scaffold.py add-scene --project {proj} '
                f'--place "…" --plot Beginning --beat "…"'
            ),
            "places": (
                f'uv run tools/dramatron_scaffold.py set-place --project {proj} '
                f'--name "…" --description "…"'
            ),
            "dialogs": (
                f'uv run tools/dramatron_scaffold.py set-dialog --project {proj} '
                f'--scene 1 --text "…"'
            ),
            "logline": (
                f'uv run tools/dramatron_scaffold.py set --project {proj} --logline "…"'
            ),
        }
        add(hints.get(nxt, f"Fill Dramatron level: {nxt}"), f"Hierarchy next={nxt}")
        return {"steps": steps, "ready": story_film_readiness(project)}

    if not (project / "pipeline.yaml").is_file():
        add(
            f"uv run tools/init_pipeline.py --project {proj} --def story-film",
            "No pipeline.yaml for story-film gates",
        )

    need_export = not (project / "MOTION.md").is_file() or not (
        project / "artifacts" / "scene_plan.json"
    ).is_file()
    if need_export or not (project / "artifacts" / "dramatron" / "shot_list.json").is_file():
        add(
            f"uv run tools/dramatron_scaffold.py export --project {proj} "
            f"--voiceover --motion --scene-plan",
            "Missing MOTION / scene_plan / shot_list export",
        )
        return {"steps": steps, "ready": story_film_readiness(project)}

    ready = story_film_readiness(project)
    shot_check = (ready.get("checks") or {}).get("shot_list") or {}
    stub_ids = shot_check.get("stub_shot_ids") or []
    undecided = shot_check.get("undecided_engine_ids") or []

    lens_path = project / "artifacts" / "engines" / "DIRECTOR_LENS.md"
    if stub_ids and not lens_path.is_file():
        add(
            f"uv run tools/dramatron_scaffold.py set-lens --project {proj} "
            f"--lens wong_kar_wai",
            "No DIRECTOR_LENS.md yet — optional method overlay before sealing craft "
            "(list-lenses for ids; director-lens-bridge)",
        )
    elif stub_ids and lens_path.is_file():
        add(
            f"uv run tools/dramatron_scaffold.py apply-lens --project {proj}",
            "Active lens — merge craft into stub shots (lens-hints to preview)",
        )

    if stub_ids:
        sid = stub_ids[0]
        add(
            f'uv run tools/dramatron_scaffold.py set-shot --project {proj} '
            f'--shot {sid} --size "…" --move "…" --dur 8 --purpose "…"',
            f"Seal craft on {sid} (and remaining stubs)",
        )

    if undecided:
        sid = undecided[0]
        add(
            f"uv run tools/dramatron_scaffold.py set-engine --project {proj} "
            f"--shot {sid} --engine blender",
            f"Narrow engine_hint for {sid} (and remaining undecided)",
        )

    if not (project / "artifacts" / "engines" / "HANDOFF.md").is_file():
        add(
            f"uv run tools/dramatron_scaffold.py engines --project {proj}",
            "Generate Blender/Remotion/handdrawn handoff stubs",
        )

    audio = ready.get("checks", {}).get("audio_scenes") or {}
    if not audio.get("ok"):
        add(
            f"uv run tools/dramatron_scaffold.py audio-scenes --project {proj}",
            "Write public/audio/scenes/sN.txt for TTS",
        )
    else:
        scenes_dir = project / "public" / "audio" / "scenes"
        has_vo = False
        if scenes_dir.is_dir():
            has_vo = any(
                p.suffix.lower() in (".mp3", ".wav", ".m4a") and re.fullmatch(r"s\d+", p.stem, re.I)
                for p in scenes_dir.iterdir()
            )
        if not has_vo:
            add(
                f"uv run tools/copy_lint.py {proj}/public/audio/scenes/*.txt && "
                f"uv run tools/voiceover.py --scene-dir {proj}/public/audio/scenes --json",
                "Generate per-scene VO (sN.mp3)",
            )
        else:
            plan_path = project / "artifacts" / "scene_plan.json"
            deferred = True
            if plan_path.is_file():
                try:
                    plan = json.loads(plan_path.read_text(encoding="utf-8"))
                    scenes = plan.get("scenes") or []
                    deferred = any(
                        isinstance(s, dict) and s.get("exclude_from_vo_sync", True) for s in scenes
                    )
                except json.JSONDecodeError:
                    deferred = True
            if deferred:
                add(
                    f"uv run tools/dramatron_scaffold.py sync-vo --project {proj}",
                    "Apply measured VO durations into scene_plan",
                )

    if stub_ids or undecided:
        add(
            f"uv run tools/dramatron_scaffold.py ready --project {proj}",
            "Re-check after directing / engine choices",
        )
    else:
        add(
            f"uv run tools/pipeline_gate.py --project {proj} --stage compose",
            "Compose gate when picture stubs + VO path are in place",
        )
        add(
            "Picture: blender-skills-bridge / remotion-bridge / handdrawn-bridge per HANDOFF.md",
            "Render plates, then qc.py --render --loudnorm and pipeline_gate --stage complete",
        )

    return {"steps": steps, "ready": ready}


def story_status(story: DramatronStory) -> dict[str, Any]:
    """Per-level readiness for hierarchical co-writing."""
    levels: dict[str, dict[str, Any]] = {}
    levels["logline"] = {
        "ok": bool(story.logline.strip()),
        "detail": f"{len(story.logline.strip())} chars" if story.logline.strip() else "missing",
    }
    levels["title"] = {
        "ok": bool(story.title.strip()),
        "detail": story.title.strip() or "missing",
    }
    levels["characters"] = {
        "ok": len(story.characters) >= 1
        and all(n.strip() and d.strip() for n, d in story.characters.items()),
        "detail": f"{len(story.characters)} characters",
    }
    levels["scenes"] = {
        "ok": len(story.scenes) >= 1
        and all(s.place.strip() and s.beat.strip() for s in story.scenes),
        "detail": f"{len(story.scenes)} scenes",
    }
    place_names = {s.place.strip() for s in story.scenes if s.place.strip()}
    places_ok = bool(place_names) and all(
        p in story.places and story.places[p].strip() for p in place_names
    )
    levels["places"] = {
        "ok": places_ok,
        "detail": f"{len(story.places)} places / {len(place_names)} referenced",
    }
    dialogs_ok = len(story.dialogs) >= len(story.scenes) and all(
        (story.dialogs[i] if i < len(story.dialogs) else "").strip()
        for i in range(len(story.scenes))
    )
    levels["dialogs"] = {
        "ok": dialogs_ok if story.scenes else False,
        "detail": f"{len(story.dialogs)} dialog blocks / {len(story.scenes)} scenes",
    }
    complete = all(v["ok"] for v in levels.values())
    next_level = next((name for name in LEVELS if not levels[name]["ok"]), None)
    return {"complete": complete, "next_level": next_level, "levels": levels}


def _fountain_slug(place: str, index: int) -> str:
    name = (place or f"SCENE {index}").upper().strip()
    if name.startswith(("INT.", "EXT.", "INT./EXT.", "I/E.")):
        return name
    return f"INT. {name} - DAY"


_DEFAULT_ENGINE_HINT = "blender|handdrawn|remotion|still-to-film"
_CRAFT_FIELDS = frozenset(
    {
        "size_angle_lens",
        "move",
        "start_end",
        "holds",
        "dur_s",
        "visual_mode",
        "engine_hint",
        "on_screen",
        "sound_cut_cue",
        "in_tc",
        "transition",
        "subject_action",
    }
)


def build_shot_list(story: DramatronStory) -> list[dict]:
    """One stub shot per Dramatron scene for shot-director to refine."""
    shots: list[dict] = []
    for i, sc in enumerate(story.scenes, 1):
        shots.append(
            {
                "id": f"SH-{i:03d}",
                "scene_index": i,
                "in_tc": "",
                "beat_purpose": sc.beat or "",
                "plot_element": sc.plot_element or "",
                "place": sc.place or "",
                "size_angle_lens": "MS, eye-level, 35-50mm (stub: refine with shot-director)",
                "subject_action": sc.beat or "",
                "move": "static lock-off until directed (type, direction, speed)",
                "start_end": "start: establishing composition; end: same frame unless moved",
                "holds": "scale reference + screen direction TBD",
                "sound_cut_cue": "",
                "dur_s": None,
                "visual_mode": "code_motion",
                "engine_hint": _DEFAULT_ENGINE_HINT,
            }
        )
    return shots


def merge_shots_with_existing(
    fresh: list[dict[str, Any]],
    existing: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Keep directing craft on re-export; refresh narrative place/plot from story stubs."""
    by_id = {str(s.get("id", "")).upper(): s for s in existing}
    merged: list[dict[str, Any]] = []
    for sh in fresh:
        old = by_id.get(str(sh.get("id", "")).upper())
        if not old:
            merged.append(dict(sh))
            continue
        row = dict(sh)
        for key in _CRAFT_FIELDS:
            if old.get(key) not in (None, ""):
                row[key] = old[key]
        # Keep directed purpose when the shot was already worked
        preserve_purpose = (
            old.get("dur_s") is not None
            or _primary_engine(str(old.get("engine_hint") or "")) != "undecided"
            or not shot_is_stub(old)
        )
        if preserve_purpose and old.get("beat_purpose"):
            row["beat_purpose"] = old["beat_purpose"]
        # place/plot_element stay from fresh story hierarchy
        merged.append(row)
    return merged


def _look_from_hint(hint: str) -> str:
    h = (hint or "").lower()
    if "remotion" in h and "blender" not in h and "handdrawn" not in h:
        return "remotion_2d"
    return "offline_clip"


def scene_plan_from_shots(
    shots: list[dict[str, Any]],
    *,
    playbook: str = "clean-professional",
    promise: str = "motion_led",
    runtime: str = "remotion",
    default_dur_s: float = 8.0,
    notes: str | None = None,
) -> dict[str, Any]:
    """Map shot-director rows (stub or refined) to artifacts/scene_plan.json."""
    scenes: list[dict[str, Any]] = []
    t = 0.0
    for sh in shots:
        dur = float(sh["dur_s"]) if sh.get("dur_s") is not None else default_dur_s
        start = t
        end = t + dur
        t = end
        sid = str(sh.get("id") or f"SH-{len(scenes)+1:03d}").lower().replace("_", "-")
        scenes.append(
            {
                "id": sid,
                "type": "story_beat",
                "start_sec": round(start, 3),
                "end_sec": round(end, 3),
                "duration_sec": round(dur, 3),
                "shot_intent": sh.get("beat_purpose")
                or sh.get("subject_action")
                or sid,
                "visual_mode": sh.get("visual_mode") or "code_motion",
                "look": _look_from_hint(str(sh.get("engine_hint") or "")),
                "narrative_role": sh.get("plot_element") or "",
                "on_screen": sh.get("on_screen") or "",
                "vo": sh.get("vo") or "",
                "exclude_from_vo_sync": bool(sh.get("exclude_from_vo_sync", True)),
                "shot_language": {
                    "place": sh.get("place") or "",
                    "size_angle_lens": sh.get("size_angle_lens") or "",
                    "move": sh.get("move") or "",
                    "start_end": sh.get("start_end") or "",
                    "holds": sh.get("holds") or "",
                    "engine_hint": sh.get("engine_hint") or "",
                },
                "description": sh.get("beat_purpose") or "",
            }
        )
    return {
        "version": "1.0",
        "style_playbook": playbook,
        "delivery_promise": {
            "promise_type": promise,
            "motion_required": promise in ("motion_led", "avatar_presenter"),
            "source_required": False,
            "tone_mode": "narrative",
            "quality_floor": "presentable",
        },
        "render_runtime": runtime,
        "require_visual_mode": runtime == "remotion",
        "notes": notes
        or (
            "From shot list via dramatron_scaffold. "
            "Refine shot_language with shot-director; set real durations after VO; "
            "clear exclude_from_vo_sync when audio is locked."
        ),
        "scenes": scenes,
    }


def build_scene_plan(
    story: DramatronStory,
    *,
    playbook: str = "clean-professional",
    promise: str = "motion_led",
    runtime: str = "remotion",
    default_dur_s: float = 8.0,
) -> dict[str, Any]:
    """Map Dramatron scenes to artifacts/scene_plan.json stubs for pipeline_gate."""
    return scene_plan_from_shots(
        build_shot_list(story),
        playbook=playbook,
        promise=promise,
        runtime=runtime,
        default_dur_s=default_dur_s,
        notes=(
            "Stub from Dramatron via dramatron_scaffold. "
            "Refine shot_language with shot-director; set real durations after VO; "
            "clear exclude_from_vo_sync when audio is locked."
        ),
    )


def load_shot_list(project: Path) -> list[dict[str, Any]]:
    """Load refined or stub shots from artifacts/dramatron/shot_list.json."""
    path = project / "artifacts" / "dramatron" / "shot_list.json"
    if not path.is_file():
        raise FileNotFoundError(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ValueError(f"No shots in {path}")
    return shots


_MOTION_SECTION = re.compile(
    r"^##\s+(SH-\d+)(?:\s*:\s*(.+))?\s*$",
    re.MULTILINE | re.IGNORECASE,
)
_MOTION_FIELD = re.compile(
    r"^-\s*(Purpose|Plot element|Size, angle, lens|Move|Start to end|Holds|"
    r"visual_mode|engine_hint|Duration_s|On-screen|Transition)\s*:\s*(.+?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)


def parse_motion_shot_sections(motion_text: str) -> list[dict[str, Any]]:
    """Parse Dramatron-style ## SH-00N MOTION.md sections into shot-like dicts."""
    matches = list(_MOTION_SECTION.finditer(motion_text))
    out: list[dict[str, Any]] = []
    for i, m in enumerate(matches):
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(motion_text)
        body = motion_text[start:end]
        fields: dict[str, str] = {}
        for fm in _MOTION_FIELD.finditer(body):
            fields[fm.group(1).strip().lower()] = fm.group(2).strip()
        dur_raw = fields.get("duration_s", "")
        dur_s: float | None
        if not dur_raw or dur_raw.upper() == "TBD":
            dur_s = None
        else:
            try:
                dur_s = float(dur_raw)
            except ValueError:
                dur_s = None
        vm = fields.get("visual_mode", "code_motion").strip("`").strip() or "code_motion"
        on_screen = fields.get("on-screen", "")
        if on_screen in ("_(none)_", "(none)", "_none_"):
            on_screen = ""
        out.append(
            {
                "id": m.group(1).upper(),
                "place": (m.group(2) or "").strip(),
                "beat_purpose": fields.get("purpose", ""),
                "plot_element": fields.get("plot element", ""),
                "size_angle_lens": fields.get("size, angle, lens", ""),
                "move": fields.get("move", ""),
                "start_end": fields.get("start to end", ""),
                "holds": fields.get("holds", ""),
                "visual_mode": vm,
                "engine_hint": fields.get("engine_hint", ""),
                "dur_s": dur_s,
                "on_screen": on_screen,
                "subject_action": fields.get("purpose", ""),
                "transition": fields.get("transition", "hard cut"),
            }
        )
    return out


def merge_shots_from_motion(
    shots: list[dict[str, Any]],
    motion_shots: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Overlay MOTION.md section fields onto shot_list rows (match by id)."""
    by_id = {str(s.get("id", "")).upper(): s for s in motion_shots}
    merged: list[dict[str, Any]] = []
    for sh in shots:
        sid = str(sh.get("id", "")).upper()
        overlay = by_id.get(sid)
        if not overlay:
            merged.append(dict(sh))
            continue
        row = dict(sh)
        for key in (
            "place",
            "beat_purpose",
            "plot_element",
            "size_angle_lens",
            "move",
            "start_end",
            "holds",
            "visual_mode",
            "engine_hint",
            "on_screen",
            "subject_action",
        ):
            val = overlay.get(key)
            if val:
                row[key] = val
        if overlay.get("dur_s") is not None:
            row["dur_s"] = overlay["dur_s"]
        if overlay.get("transition"):
            row["transition"] = overlay["transition"]
        merged.append(row)
    # Append MOTION-only shots not in list
    known = {str(s.get("id", "")).upper() for s in merged}
    for overlay in motion_shots:
        if str(overlay.get("id", "")).upper() not in known:
            merged.append(dict(overlay))
    return merged


def save_shot_list(
    project: Path,
    shots: list[dict[str, Any]],
    *,
    title: str = "",
    logline: str = "",
) -> Path:
    root = project / "artifacts" / "dramatron"
    root.mkdir(parents=True, exist_ok=True)
    path = root / "shot_list.json"
    existing: dict[str, Any] = {}
    if path.is_file():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            existing = {}
    payload = {
        "title": title or existing.get("title") or "",
        "logline": logline or existing.get("logline") or "",
        "source": existing.get("source") or "dramatron to shot-director stub",
        "shots": shots,
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _camera_type_from_size(size_angle_lens: str) -> str:
    s = (size_angle_lens or "").lower()
    if re.search(r"\b(ecu|extreme\s*close|ecu)\b", s) or "ecu" in s:
        return "closeup"
    if re.search(r"\b(cu|close[\s-]*up|closeup)\b", s):
        return "closeup"
    if re.search(r"\b(ws|wide|establishing|full)\b", s):
        return "wide"
    if re.search(r"\b(os|over[\s-]*shoulder)\b", s):
        return "over_shoulder"
    if re.search(r"\b(insert|detail)\b", s):
        return "insert"
    return "medium"


def _primary_engine(hint: str) -> str:
    h = (hint or "").lower().strip()
    known = ("blender", "handdrawn", "remotion", "still-to-film", "opentoonz")
    parts = [p.strip() for p in h.split("|") if p.strip()]
    if len(parts) == 1 and parts[0] in known:
        return parts[0]
    if h in known:
        return h
    # Multiple options still undecided until directing narrows engine_hint
    if len(parts) > 1:
        return "undecided"
    for name in known:
        if name in h:
            return name
    return "undecided"


def suggest_dur_from_dialog(dialog: str, *, wps: float = 2.4, floor: float = 4.0, ceil: float = 20.0) -> float:
    """Rough duration from dialog word count (~2.4 words/s narration)."""
    words = len(re.findall(r"\S+", dialog or ""))
    if words <= 0:
        return floor
    return round(min(ceil, max(floor, words / wps + 1.0)), 1)


def apply_dialog_durations(
    story: DramatronStory,
    shots: list[dict[str, Any]],
    *,
    only_missing: bool = True,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for sh in shots:
        row = dict(sh)
        idx = int(sh.get("scene_index") or 0) - 1
        if only_missing and row.get("dur_s") is not None:
            out.append(row)
            continue
        dialog = ""
        if 0 <= idx < len(story.dialogs):
            dialog = story.dialogs[idx]
        row["dur_s"] = suggest_dur_from_dialog(dialog)
        out.append(row)
    return out


def set_shot_engine(
    project: Path,
    shot_id: str,
    engine: str,
    *,
    title: str = "",
    logline: str = "",
) -> list[dict[str, Any]]:
    """Narrow engine_hint on one shot (blender|handdrawn|remotion|still-to-film|opentoonz)."""
    allowed = {"blender", "handdrawn", "remotion", "still-to-film", "opentoonz"}
    eng = engine.strip().lower()
    if eng not in allowed:
        raise ValueError(f"engine must be one of {sorted(allowed)}, got {engine!r}")
    return update_shot_fields(
        project,
        shot_id,
        {"engine_hint": eng},
        title=title,
        logline=logline,
    )


def update_shot_fields(
    project: Path,
    shot_id: str,
    fields: dict[str, Any],
    *,
    title: str = "",
    logline: str = "",
) -> list[dict[str, Any]]:
    """Patch selected fields on one shot_list row."""
    allowed = {
        "engine_hint",
        "size_angle_lens",
        "move",
        "start_end",
        "holds",
        "beat_purpose",
        "subject_action",
        "visual_mode",
        "dur_s",
        "on_screen",
        "place",
        "plot_element",
        "sound_cut_cue",
        "transition",
        "in_tc",
    }
    unknown = sorted(k for k in fields if k not in allowed)
    if unknown:
        raise ValueError(f"unsupported shot fields: {unknown}")
    shots = load_shot_list(project)
    sid = shot_id.strip().upper()
    found = False
    for sh in shots:
        if str(sh.get("id", "")).upper() == sid:
            for key, value in fields.items():
                if key == "dur_s" and value is not None:
                    sh[key] = float(value)
                elif key == "visual_mode" and value:
                    mode = str(value).strip()
                    if mode not in (
                        "code_motion",
                        "generated_plate",
                        "hybrid",
                        "live_action",
                        "static_graphic",
                    ):
                        raise ValueError(f"invalid visual_mode: {mode!r}")
                    sh[key] = mode
                else:
                    sh[key] = value
            # Directing refine often seals size/move; clear leftover stub hold text
            if any(k in fields for k in ("size_angle_lens", "move", "start_end")):
                holds = str(sh.get("holds") or "")
                if "tbd" in holds.lower() or "stub" in holds.lower():
                    sh["holds"] = "locked with sealed move"
            found = True
            break
    if not found:
        raise KeyError(f"shot {shot_id!r} not in shot_list.json")
    save_shot_list(project, shots, title=title, logline=logline)
    return shots


def _is_character_cue(line: str) -> bool:
    s = line.strip()
    if not s or len(s) > 40:
        return False
    # Fountain-style character cue: short, mostly caps / digits
    letters = re.sub(r"[^A-Za-z0-9]", "", s)
    if not letters:
        return False
    upper = sum(1 for c in letters if c.isupper() or c.isdigit())
    return upper / len(letters) >= 0.85 and len(s.split()) <= 4


def dialog_to_narration(dialog: str, beat: str = "") -> str:
    """Turn a Dramatron dialog block into TTS-friendly narration (no character cues)."""
    spoken: list[str] = []
    for raw in (dialog or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        if _is_character_cue(line):
            continue
        if line.startswith("(") and line.endswith(")"):
            continue
        # ellipsis / special punctuation normalize lightly for copy_lint later
        spoken.append(line.replace("…", "..."))
    body = "\n".join(spoken).strip()
    beat = (beat or "").strip()
    if body and beat and beat not in body:
        return f"{beat}\n\n{body}".strip()
    return body or beat


def list_shots_table(project: Path) -> dict[str, Any]:
    """Machine + human summary of shot_list for agents."""
    shots = load_shot_list(project)
    rows = []
    for sh in shots:
        eng = _primary_engine(str(sh.get("engine_hint") or ""))
        rows.append(
            {
                "id": sh.get("id"),
                "engine": eng,
                "dur_s": sh.get("dur_s"),
                "visual_mode": sh.get("visual_mode") or "",
                "stub": shot_is_stub(sh),
                "purpose": (sh.get("beat_purpose") or "")[:80],
                "size": (sh.get("size_angle_lens") or "")[:40],
                "move": (sh.get("move") or "")[:40],
            }
        )
    return {
        "count": len(rows),
        "stub_count": sum(1 for r in rows if r["stub"]),
        "undecided_count": sum(1 for r in rows if r["engine"] == "undecided"),
        "shots": rows,
    }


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


def apply_vo_sync(project: Path, *, default_dur_s: float = 8.0) -> dict[str, Any]:
    """Align scene_plan + shot_list dur_s from public/audio/scenes/sN.mp3|.wav."""
    audio = project / "public" / "audio" / "scenes"
    measured: list[tuple[int, float, Path]] = []
    if audio.is_dir():
        for p in sorted(audio.iterdir()):
            if p.suffix.lower() not in (".mp3", ".wav", ".m4a"):
                continue
            m = re.fullmatch(r"s(\d+)", p.stem, re.I)
            if not m:
                continue
            dur = _ffprobe_duration(p)
            if dur is not None:
                measured.append((int(m.group(1)), dur, p))

    plan_path = project / "artifacts" / "scene_plan.json"
    plan: dict[str, Any] = {}
    if plan_path.is_file():
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
    scenes = list(plan.get("scenes") or [])

    updated_shots = False
    try:
        shots = load_shot_list(project)
    except (FileNotFoundError, ValueError, json.JSONDecodeError):
        shots = []

    t = 0.0
    synced: list[str] = []
    for i, scene in enumerate(scenes):
        n = i + 1
        match = next((m for m in measured if m[0] == n), None)
        if match:
            _, dur, _ = match
            scene["start_sec"] = round(t, 3)
            scene["end_sec"] = round(t + dur, 3)
            scene["duration_sec"] = round(dur, 3)
            scene["exclude_from_vo_sync"] = False
            scene["vo"] = f"public/audio/scenes/s{n}.mp3"
            t += dur
            synced.append(str(scene.get("id") or f"s{n}"))
            if i < len(shots):
                shots[i]["dur_s"] = round(dur, 3)
                updated_shots = True
        else:
            # keep existing span or fall back
            dur = float(scene.get("duration_sec") or default_dur_s)
            if "start_sec" in scene and "end_sec" in scene:
                try:
                    dur = float(scene["end_sec"]) - float(scene["start_sec"])
                except (TypeError, ValueError):
                    pass
            scene["start_sec"] = round(t, 3)
            scene["end_sec"] = round(t + dur, 3)
            scene["duration_sec"] = round(dur, 3)
            t += dur

    if scenes:
        plan["scenes"] = scenes
        from lib.production.scene_plan_io import write_scene_plan
        from lib.production.timing_anchors import sync_project_timestamps
        from lib.production.scene_plan_io import apply_anchors_to_plan

        write_scene_plan(project, plan, path=plan_path)
        try:
            synced_ts = sync_project_timestamps(project, plan)
            plan = apply_anchors_to_plan(plan, synced_ts.get("anchors_by_scene") or {})
            write_scene_plan(project, plan, path=plan_path)
        except Exception:  # noqa: BLE001 — VO sync still succeeds without anchors
            pass

    if updated_shots and shots:
        save_shot_list(project, shots)

    return {
        "measured": len(measured),
        "synced_ids": synced,
        "span_sec": round(t, 3),
        "scene_plan": str(plan_path) if scenes else None,
    }


def export_audio_scenes(
    project: Path,
    story: DramatronStory,
    *,
    force: bool = False,
) -> list[Path]:
    """Write public/audio/scenes/sNN.txt for voiceover.py (s1.mp3 naming for VO sync)."""
    written: list[Path] = []
    out = project / "public" / "audio" / "scenes"
    out.mkdir(parents=True, exist_ok=True)
    # Prefer shot_list order when present
    try:
        shots = load_shot_list(project)
    except (FileNotFoundError, ValueError, json.JSONDecodeError):
        shots = build_shot_list(story)

    manifest_rows: list[str] = []
    for i, sh in enumerate(shots, 1):
        idx = int(sh.get("scene_index") or i) - 1
        dialog = story.dialogs[idx] if 0 <= idx < len(story.dialogs) else ""
        beat = sh.get("beat_purpose") or ""
        if not beat and 0 <= idx < len(story.scenes):
            beat = story.scenes[idx].beat
        text = dialog_to_narration(dialog, beat)
        words = len(re.findall(r"\S+", text))
        stem = f"s{i}"
        path = out / f"{stem}.txt"
        if path.is_file() and not force:
            # Keep human edits unless forced
            written.append(path)
            manifest_rows.append(f"| {stem} | {words} | keep existing | {path.name} |")
            continue
        path.write_text(text.strip() + "\n", encoding="utf-8")
        written.append(path)
        manifest_rows.append(f"| {stem} | {words} | wrote | {(text[:50] + '…') if len(text) > 50 else text} |")

    readme = out / "README.md"
    readme.write_text(
        "\n".join(
            [
                "# Per-scene narration (Dramatron)",
                "",
                "Generated by `dramatron_scaffold.py audio-scenes`. Edit for ear, then:",
                "",
                "```bash",
                "uv run tools/copy_lint.py public/audio/scenes/*.txt",
                "uv run tools/voiceover.py --scene-dir public/audio/scenes --json",
                "```",
                "",
                "MP3 stems `s1.mp3`, `s2.mp3`, … feed `motion_to_scene_plan.py` VO sync.",
                "",
                "| file | words | status | preview |",
                "|------|-------|--------|---------|",
                *manifest_rows,
                "",
            ]
        ),
        encoding="utf-8",
    )
    written.append(readme)
    return written


def export_storyboard_prompts(
    project: Path,
    story: DramatronStory,
    shots: list[dict[str, Any]],
) -> Path:
    """Text-only keyframe prompts (no image API). Prefer toolkit Ideogram/FLUX when generating."""
    root = project / "artifacts" / "engines"
    root.mkdir(parents=True, exist_ok=True)
    path = root / "storyboard_prompts.md"
    cast_bits = ", ".join(f"{n}: {d[:80]}" for n, d in list(story.characters.items())[:6])
    lines = [
        f"# Storyboard prompts: {story.title or project.name}",
        "",
        "_Text prompts only. Do not call Beatra/Gemini unless the user OK spend._",
        "_For brand stills prefer toolkit Ideogram 4 (text) / FLUX.2 (backgrounds)._",
        "",
        f"Logline: {story.logline or '_(none)_'}",
        f"Cast: {cast_bits or '_(none)_'}",
        "",
    ]
    for sh in shots:
        sid = sh.get("id") or "SH"
        place = sh.get("place") or "unspecified place"
        purpose = sh.get("beat_purpose") or sh.get("subject_action") or ""
        size = sh.get("size_angle_lens") or "MS, eye-level"
        move = sh.get("move") or "static"
        lines += [
            f"## {sid}",
            "",
            f"- Place: {place}",
            f"- Lens / framing: {size}",
            f"- Move: {move}",
            f"- Action: {purpose}",
            f"- Engine: {_primary_engine(str(sh.get('engine_hint') or ''))}",
            "",
            "Prompt:",
            "",
            (
                f"Cinematic still, {size}. Location: {place}. "
                f"Action: {purpose}. Consistent cast. No watermark, no readable UI chrome "
                f"unless the beat needs it. Mood matches the logline."
            ),
            "",
        ]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _tsx_ident(shot_id: str) -> str:
    raw = re.sub(r"[^A-Za-z0-9]+", "", shot_id)
    if not raw:
        raw = "Shot"
    if raw[0].isdigit():
        raw = f"S{raw}"
    return raw[0].upper() + raw[1:] if len(raw) > 1 else raw.upper()


def export_remotion_tsx(
    project: Path,
    story: DramatronStory,
    scenes: list[dict[str, Any]],
    *,
    composition_id: str,
    fps: int = 30,
    width: int = 1920,
    height: int = 1080,
) -> list[Path]:
    """Write copy-paste Remotion placeholder components under artifacts/engines/remotion/."""
    written: list[Path] = []
    out = project / "artifacts" / "engines" / "remotion"
    out.mkdir(parents=True, exist_ok=True)
    comps: list[str] = []
    imports: list[str] = []
    seq_blocks: list[str] = []
    from_frame = 0
    for sc in scenes:
        sid = str(sc.get("id") or "shot")
        ident = _tsx_ident(sid)
        dur = int(sc.get("durationInFrames") or fps * 8)

        def _jsx_text(value: str) -> str:
            return (
                (value or "")
                .replace("\\", "\\\\")
                .replace("`", "'")
                .replace("${", "")
                .replace("{", "(")
                .replace("}", ")")
                .replace("<", "(")
                .replace(">", ")")
            )

        intent = _jsx_text(str(sc.get("shot_intent") or ""))
        on_screen = _jsx_text(str(sc.get("on_screen") or ""))
        mode = _jsx_text(str(sc.get("visual_mode") or "code_motion"))
        path = out / f"{ident}.tsx"
        path.write_text(
            "\n".join(
                [
                    'import React from "react";',
                    'import { AbsoluteFill, useCurrentFrame, interpolate } from "remotion";',
                    "",
                    f"/** Stub for {sid}: {intent[:80]} */",
                    f"export const {ident}: React.FC = () => {{",
                    "  const frame = useCurrentFrame();",
                    "  const opacity = interpolate(frame, [0, 12], [0, 1], {",
                    "    extrapolateRight: \"clamp\",",
                    "  });",
                    "  return (",
                    "    <AbsoluteFill",
                    "      style={{",
                    "        backgroundColor: \"#0f1218\",",
                    "        color: \"#f2f0ea\",",
                    "        fontFamily: \"Georgia, serif\",",
                    "        justifyContent: \"center\",",
                    "        alignItems: \"center\",",
                    "        opacity,",
                    "        padding: 80,",
                    "      }}",
                    "    >",
                    "      <div style={{ maxWidth: 1100, textAlign: \"center\" }}>",
                    f"        <div style={{{{ fontSize: 28, opacity: 0.55, marginBottom: 16 }}}}>{sid}</div>",
                    f"        <div style={{{{ fontSize: 48, lineHeight: 1.2 }}}}>{intent or 'Shot intent'}</div>",
                    (
                        f'        <div style={{{{ fontSize: 24, marginTop: 28, opacity: 0.8 }}}}>{on_screen}</div>'
                        if on_screen
                        else "        {/* on-screen line */}"
                    ),
                    f"        <div style={{{{ fontSize: 18, marginTop: 40, opacity: 0.4 }}}}>visual_mode: {mode}</div>",
                    "      </div>",
                    "    </AbsoluteFill>",
                    "  );",
                    "};",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        written.append(path)
        imports.append(f'import {{ {ident} }} from "./{ident}";')
        comps.append(ident)
        seq_blocks.append(
            "\n".join(
                [
                    f'      <Sequence from={{{from_frame}}} durationInFrames={{{dur}}} name="{sid}">',
                    f"        <{ident} />",
                    "      </Sequence>",
                ]
            )
        )
        from_frame += dur

    total = from_frame or fps
    root = out / f"{composition_id}.tsx"
    root.write_text(
        "\n".join(
            [
                'import React from "react";',
                'import { AbsoluteFill, Sequence } from "remotion";',
                *imports,
                "",
                f"/** Story-film composition stub ({composition_id}). Copy into a Remotion src/ and register in Root. */",
                f"export const {composition_id}: React.FC = () => {{",
                "  return (",
                "    <AbsoluteFill style={{ backgroundColor: \"#0f1218\" }}>",
                *seq_blocks,
                "    </AbsoluteFill>",
                "  );",
                "};",
                "",
                f"export const {composition_id}Meta = {{",
                f'  id: "{composition_id}",',
                f"  fps: {fps},",
                f"  width: {width},",
                f"  height: {height},",
                f"  durationInFrames: {total},",
                "};",
                "",
            ]
        ),
        encoding="utf-8",
    )
    written.append(root)

    reg = out / "register.snippet.tsx"
    reg.write_text(
        "\n".join(
            [
                "// Paste into Root.tsx after copying this folder into your Remotion src/",
                f'import {{ {composition_id}, {composition_id}Meta }} from "./engines/remotion/{composition_id}";',
                "",
                "<Composition",
                f"  id={{{composition_id}Meta.id}}",
                f"  component={{{composition_id}}}",
                f"  durationInFrames={{{composition_id}Meta.durationInFrames}}",
                f"  fps={{{composition_id}Meta.fps}}",
                f"  width={{{composition_id}Meta.width}}",
                f"  height={{{composition_id}Meta.height}}",
                "/>",
                "",
            ]
        ),
        encoding="utf-8",
    )
    written.append(reg)

    readme = out / "README.md"
    readme.write_text(
        "\n".join(
            [
                f"# Remotion stubs: {story.title or composition_id}",
                "",
                "Generated by `dramatron_scaffold.py engines`. Placeholder AbsoluteFill cards only.",
                "",
                "1. Copy this folder into a Remotion project `src/engines/remotion/`.",
                f"2. Register `{composition_id}` using `register.snippet.tsx`.",
                "3. Replace each shot component with real motion (`remotion-bridge` / motion-craft).",
                "4. Prefer toolkit `OffthreadVideo` / `Audio` for plates and VO.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    written.append(readme)
    return written


def export_engine_stubs(
    project: Path,
    story: DramatronStory,
    *,
    default_dur_s: float = 8.0,
    apply_dialog_durs: bool = True,
    write_remotion_tsx: bool = True,
) -> list[Path]:
    """Write Blender / Remotion / handoff stubs from shot_list for picture engines."""
    written: list[Path] = []
    try:
        shots = load_shot_list(project)
    except (FileNotFoundError, ValueError, json.JSONDecodeError):
        shots = build_shot_list(story)
    if apply_dialog_durs:
        shots = apply_dialog_durations(story, shots, only_missing=True)
        save_shot_list(project, shots, title=story.title, logline=story.logline)

    root = project / "artifacts" / "engines"
    root.mkdir(parents=True, exist_ok=True)

    cast = []
    for i, (name, desc) in enumerate(story.characters.items()):
        cast.append(
            {
                "id": re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or f"char{i+1}",
                "kind": "clay_person",
                "label": name,
                "notes": (desc or "")[:200],
            }
        )
    if not cast:
        cast = [{"id": "lead", "kind": "clay_person", "label": "Lead", "notes": "Fill from Dramatron cast"}]

    blender_shots = []
    remotion_scenes = []
    handdrawn_rows: list[str] = []
    undecided: list[str] = []
    rows: list[str] = []
    for sh in shots:
        dur = float(sh["dur_s"]) if sh.get("dur_s") is not None else default_dur_s
        cam = _camera_type_from_size(str(sh.get("size_angle_lens") or ""))
        engine = _primary_engine(str(sh.get("engine_hint") or ""))
        sid = str(sh.get("id") or "SH")
        row = {
            "id": sid.replace("-", "_"),
            "dur": dur,
            "type": cam,
            "notes": sh.get("beat_purpose") or "",
            "place": sh.get("place") or "",
            "dramatron_shot": sid,
        }
        # Blender stub: blender shots, or undecided (planning default)
        if engine in ("blender", "undecided"):
            blender_shots.append(row)
        # Remotion TSX: remotion shots, or undecided so Studio can still animatic
        if engine in ("remotion", "undecided"):
            remotion_scenes.append(
                {
                    "id": sid.lower(),
                    "durationInFrames": int(round(dur * 30)),
                    "fps": 30,
                    "shot_intent": sh.get("beat_purpose") or "",
                    "visual_mode": sh.get("visual_mode") or "code_motion",
                    "engine": engine,
                    "on_screen": sh.get("on_screen") or "",
                }
            )
        if engine in ("handdrawn", "still-to-film", "opentoonz"):
            place = sh.get("place") or "n/a"
            handdrawn_rows.append(
                f"| {sid} | {engine} | {place} | {(sh.get('beat_purpose') or '')[:80]} |"
            )
        if engine == "undecided":
            undecided.append(sid)
        rows.append(
            f"| {sid} | {engine} | {cam} | {dur} | {(sh.get('beat_purpose') or '')[:60]} |"
        )

    blender_spec = {
        "_stub": True,
        "_source": "dramatron_scaffold engines",
        "_includes": "blender + undecided shots (narrow with set-engine)",
        "title": story.title or project.name,
        "fps": 24,
        "resolution": "1920x1080",
        "engine": "cycles",
        "set": {
            "kind": "desk_room",
            "notes": "Replace with the place that matches the first beat; see docs/blender.md",
        },
        "cast": cast,
        "shots": blender_shots,
        "beats": (
            [
                {
                    "at": blender_shots[0]["id"],
                    "do": "hold",
                    "notes": "Replace with real acting verbs after directing",
                }
            ]
            if blender_shots
            else []
        ),
    }
    bpath = root / "blender_spec.stub.json"
    bpath.write_text(json.dumps(blender_spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    written.append(bpath)

    composition_id = re.sub(r"[^A-Za-z0-9]+", "", story.title or "StoryFilm") or "StoryFilm"
    if composition_id[0].isdigit():
        composition_id = f"Film{composition_id}"
    rpath = root / "remotion_scenes.stub.json"
    rpath.write_text(
        json.dumps(
            {
                "_stub": True,
                "_source": "dramatron_scaffold engines",
                "compositionId": composition_id,
                "fps": 30,
                "width": 1920,
                "height": 1080,
                "scenes": remotion_scenes,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    written.append(rpath)

    if write_remotion_tsx and remotion_scenes:
        written.extend(
            export_remotion_tsx(
                project,
                story,
                remotion_scenes,
                composition_id=composition_id,
                fps=30,
                width=1920,
                height=1080,
            )
        )
    elif write_remotion_tsx and not remotion_scenes:
        # Clear stale Remotion folder note via handoff only
        remotion_dir = root / "remotion"
        if remotion_dir.is_dir():
            readme = remotion_dir / "README.md"
            readme.write_text(
                "# Remotion stubs\n\nNo remotion/undecided shots in shot_list. "
                "Use `set-engine --engine remotion` then re-run `engines`.\n",
                encoding="utf-8",
            )
            written.append(readme)

    if handdrawn_rows:
        hpath = root / "handdrawn_shots.md"
        hpath.write_text(
            "\n".join(
                [
                    f"# Handdrawn / still-to-film / OpenToonz: {story.title or project.name}",
                    "",
                    "| shot | engine | place | intent |",
                    "|------|--------|-------|--------|",
                    *handdrawn_rows,
                    "",
                    "Route via `handdrawn-bridge` or `still-to-film`. OpenToonz is local-only.",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        written.append(hpath)

    sb = export_storyboard_prompts(project, story, shots)
    written.append(sb)

    handoff_extra = []
    if undecided:
        handoff_extra += [
            "",
            f"_Undecided engines ({len(undecided)}): {', '.join(undecided)}. "
            "Run `set-engine` before picture spend._",
        ]
    from lib.scripting.director_lens import load_director_lens

    lens_info = load_director_lens(project)
    lens_block: list[str] = []
    if lens_info and lens_info.get("id"):
        lens_block = [
            "",
            "## Director lens",
            "",
            f"- Active: `{lens_info['id']}`"
            + (f" — {lens_info['label']}" if lens_info.get("label") else ""),
            "- Apply grammar via `director-lens-bridge` + `shot-director` / `set-shot`.",
            "- Methods only; do not copy real-film shots or plots.",
            "- Files: `DIRECTOR_LENS.md` + `director_lens.json` "
            "(`dramatron_scaffold.py lens-hints`).",
        ]
    else:
        lens_block = [
            "",
            "## Director lens",
            "",
            "- None set. Optional: "
            "`dramatron_scaffold.py set-lens --project <path> --lens <id>` "
            "then `list-lenses`.",
        ]
    handoff = root / "HANDOFF.md"
    handoff.write_text(
        "\n".join(
            [
                f"# Engine handoff: {story.title or project.name}",
                "",
                "Stubs only. Narrow `engine_hint` per shot "
                "(`dramatron_scaffold.py set-engine --shot SH-001 --engine blender`), "
                "then refine in the matching bridge.",
                "",
                "| shot | engine | camera | dur_s | intent |",
                "|------|--------|--------|-------|--------|",
                *rows,
                *handoff_extra,
                *lens_block,
                "",
                "## Next",
                "",
                "1. Blender: edit `blender_spec.stub.json` → `uv run tools/blender_render.py check …`",
                "   (see `blender-skills-bridge`).",
                "2. Remotion: copy `remotion/` into a Remotion `src/`, use `register.snippet.tsx`",
                "   (`remotion-bridge`).",
                "3. Handdrawn / still-to-film: `handdrawn_shots.md` + `handdrawn-bridge`.",
                "4. Still boards: `storyboard_prompts.md` (text only; Ideogram/FLUX with user OK).",
                "5. OpenToonz: local install only; not vendored.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    written.append(handoff)

    design = project / "design.md"
    if not design.is_file():
        design.write_text(
            "\n".join(
                [
                    f"# Design: {story.title or project.name}",
                    "",
                    "Source: story-film / Dramatron pre-production.",
                    "",
                    "## Direction",
                    "",
                    f"- Logline: {story.logline or '_(fill)_'}",
                    "- Palette: lock via brand + `/design` before compose.",
                    "- Type: five sizes max; titles two lines.",
                    "- Motion: hard wipe between acts; one sealed camera move per shot.",
                    "",
                    "## Engines",
                    "",
                    "- Picture stubs: `artifacts/engines/HANDOFF.md`",
                    "- Refine with `directing-bridge` then Blender / handdrawn / Remotion.",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        written.append(design)

    # Refresh scene_plan durations after dialog-based fills
    plan_path = project / "artifacts" / "scene_plan.json"
    payload = scene_plan_from_shots(shots, default_dur_s=default_dur_s)
    if plan_path.is_file():
        try:
            old = json.loads(plan_path.read_text(encoding="utf-8"))
            for key in (
                "style_playbook",
                "delivery_promise",
                "render_runtime",
                "require_visual_mode",
                "notes",
            ):
                if key in old:
                    payload[key] = old[key]
        except json.JSONDecodeError:
            pass
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    plan_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    written.append(plan_path)

    return written


def export_shot_artifacts(
    project: Path,
    story: DramatronStory,
    *,
    write_shots_json: bool = True,
    write_shots_md: bool = True,
    write_motion: bool = False,
    write_scene_plan: bool = False,
    playbook: str = "clean-professional",
    promise: str = "motion_led",
    runtime: str = "remotion",
    default_dur_s: float = 8.0,
    force_shots: bool = False,
) -> list[Path]:
    """Write shot-director stubs from Dramatron scenes.

    Re-export merges craft fields from an existing shot_list.json unless force_shots.
    """
    written: list[Path] = []
    shots = build_shot_list(story)
    if not force_shots:
        try:
            shots = merge_shots_with_existing(shots, load_shot_list(project))
        except (FileNotFoundError, ValueError, json.JSONDecodeError):
            pass
    root = project / "artifacts" / "dramatron"
    root.mkdir(parents=True, exist_ok=True)

    if write_shots_json:
        path = root / "shot_list.json"
        payload = {
            "title": story.title,
            "logline": story.logline,
            "source": "dramatron to shot-director stub",
            "shots": shots,
        }
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        written.append(path)

    if write_shots_md:
        path = root / "SHOT_LIST.md"
        lines = [
            f"# Shot list: {story.title.strip() or 'Untitled'}",
            "",
            "_Stub from Dramatron scenes. Refine with `shot-director` "
            "(start, end, holds, one main move)._",
            "",
            "| # | Beat / purpose | Size, angle, lens | Subject action | "
            "Move | Start to end | Holds | Sound / cut | Dur |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for sh in shots:
            lines.append(
                "| {id} | {beat} | {size} | {subj} | {move} | {se} | {holds} | {sound} | {dur} |".format(
                    id=sh["id"],
                    beat=(sh["beat_purpose"] or "").replace("|", "/"),
                    size=sh["size_angle_lens"].replace("|", "/"),
                    subj=(sh["subject_action"] or "").replace("|", "/"),
                    move=sh["move"].replace("|", "/"),
                    se=sh["start_end"].replace("|", "/"),
                    holds=sh["holds"].replace("|", "/"),
                    sound=(sh["sound_cut_cue"] or "n/a").replace("|", "/"),
                    dur=sh["dur_s"] if sh["dur_s"] is not None else "TBD",
                )
            )
        lines += [
            "",
            "## Next",
            "",
            "1. Open `.agents/skills/shot-director/SKILL.md` (via `directing-bridge`).",
            "2. Replace stubs with sealed moves; fill Dur and In (tc).",
            "3. Copy refined beats into `MOTION.md` / `artifacts/scene_plan.json`.",
            "",
        ]
        path.write_text("\n".join(lines), encoding="utf-8")
        written.append(path)

    if write_motion:
        motion = project / "MOTION.md"
        # shots already merged; after write_shots_json disk matches `shots`
        motion_shots = shots
        lines = [
            f"# MOTION: {story.title.strip() or 'Untitled'}",
            "",
            f"Logline: {story.logline.strip() or '_(none)_'}",
            "",
            "_Durations are placeholders. Lock after VO / animatic._",
            "",
            "| t (s) | id | 画面 |",
            "|-------|----|------|",
        ]
        t = 0.0
        for sh in motion_shots:
            dur = float(sh["dur_s"]) if sh.get("dur_s") is not None else default_dur_s
            end = t + dur
            intent = (sh.get("beat_purpose") or sh.get("subject_action") or "").replace("|", "/")
            place = (sh.get("place") or "").replace("|", "/")
            lines.append(
                f"| {t:.1f}-{end:.1f} | {sh['id']} | {place}: {intent} |"
            )
            t = end
        lines.append("")
        for sh in motion_shots:
            dur_label = (
                f"{sh['dur_s']}" if sh.get("dur_s") is not None else "TBD"
            )
            on_screen = sh.get("on_screen") or "_(none)_"
            lines += [
                f"## {sh['id']}: {sh.get('place') or 'Scene'}",
                "",
                f"- Purpose: {sh.get('beat_purpose') or ''}",
                f"- Plot element: {sh.get('plot_element') or 'n/a'}",
                f"- Size, angle, lens: {sh.get('size_angle_lens') or ''}",
                f"- Move: {sh.get('move') or ''}",
                f"- Start to end: {sh.get('start_end') or ''}",
                f"- Holds: {sh.get('holds') or ''}",
                f"- visual_mode: `{sh.get('visual_mode') or 'code_motion'}`",
                f"- engine_hint: {sh.get('engine_hint') or ''}",
                f"- Duration_s: {dur_label}",
                f"- On-screen: {on_screen}",
                f"- Transition: {sh.get('transition') or 'hard cut'}",
                "",
            ]
        motion.write_text("\n".join(lines), encoding="utf-8")
        written.append(motion)

    if write_scene_plan:
        from lib.production.scene_plan_io import write_scene_plan as _write_scene_plan

        # Prefer on-disk shot_list when present so directing edits survive re-export
        try:
            shots_for_plan = load_shot_list(project)
        except (FileNotFoundError, ValueError, json.JSONDecodeError):
            shots_for_plan = shots
        payload = scene_plan_from_shots(
            shots_for_plan,
            playbook=playbook,
            promise=promise,
            runtime=runtime,
            default_dur_s=default_dur_s,
        )
        plan_path = _write_scene_plan(project, payload)
        written.append(plan_path)

    return written


def export_toolkit_artifacts(
    project: Path,
    story: DramatronStory,
    *,
    write_plan: bool = True,
    write_fountain: bool = True,
    write_voiceover: bool = False,
    write_shots: bool = False,
    write_motion: bool = False,
    write_scene_plan: bool = False,
    playbook: str = "clean-professional",
    promise: str = "motion_led",
    runtime: str = "remotion",
    default_dur_s: float = 8.0,
    force_shots: bool = False,
) -> list[Path]:
    """Export hierarchical story into toolkit-facing files."""
    written: list[Path] = []
    status = story_status(story)

    if write_plan:
        plan = project / "PLAN.md"
        lines = [
            f"# {story.title.strip() or 'Untitled'}",
            "",
            "## Logline",
            "",
            story.logline.strip() or "_(set logline)_",
            "",
            "## Characters",
            "",
        ]
        for name, desc in story.characters.items():
            lines.append(f"- **{name}**: {desc}")
        if not story.characters:
            lines.append("- _(none)_")
        lines += ["", "## Scenes", ""]
        for i, sc in enumerate(story.scenes, 1):
            lines.append(
                f"{i}. **{sc.place or 'Place'}** ({sc.plot_element or 'beat'}): {sc.beat}"
            )
        if not story.scenes:
            lines.append("_(none)_")
        lines += ["", "## Places", ""]
        for name, desc in story.places.items():
            lines.append(f"### {name}")
            lines.append("")
            lines.append(desc)
            lines.append("")
        lines += [
            "## Dramatron status",
            "",
            f"- Complete: `{status['complete']}`",
            f"- Next level: `{status['next_level']}`",
            f"- Upstream method: {story.upstream}",
            "",
        ]
        plan.write_text("\n".join(lines), encoding="utf-8")
        written.append(plan)

    if write_fountain:
        fountain = project / "artifacts" / "dramatron" / "screenplay.fountain"
        fountain.parent.mkdir(parents=True, exist_ok=True)
        parts = [
            f"Title: {story.title.strip() or 'Untitled'}",
            f"Logline: {story.logline.strip()}",
            "",
        ]
        for i, sc in enumerate(story.scenes):
            parts.append(_fountain_slug(sc.place, i + 1))
            parts.append("")
            place_desc = story.places.get(sc.place.strip(), "")
            if place_desc:
                parts.append(place_desc.strip())
                parts.append("")
            if sc.beat:
                parts.append(f"({sc.plot_element}) {sc.beat}".strip())
                parts.append("")
            dialog = story.dialogs[i].strip() if i < len(story.dialogs) else ""
            if dialog:
                parts.append(dialog)
                parts.append("")
        parts.append("FADE OUT.")
        parts.append("")
        fountain.write_text("\n".join(parts), encoding="utf-8")
        written.append(fountain)

    if write_voiceover:
        vo = project / "VOICEOVER-SCRIPT.md"
        blocks = [f"# {story.title.strip() or 'Untitled'}: narration draft", ""]
        blocks.append(
            "_Narration cut-down from Dramatron dialogs. Edit for ear; run copy_lint._"
        )
        blocks.append("")
        for i, sc in enumerate(story.scenes, 1):
            blocks.append(f"## Scene {i}: {sc.place or 'Beat'}")
            blocks.append("")
            blocks.append(sc.beat or "")
            blocks.append("")
            if i - 1 < len(story.dialogs) and story.dialogs[i - 1].strip():
                blocks.append(story.dialogs[i - 1].strip())
                blocks.append("")
        vo.write_text("\n".join(blocks), encoding="utf-8")
        written.append(vo)

    if write_shots or write_motion or write_scene_plan:
        written.extend(
            export_shot_artifacts(
                project,
                story,
                write_shots_json=write_shots or write_motion or write_scene_plan,
                write_shots_md=write_shots or write_motion or write_scene_plan,
                write_motion=write_motion,
                write_scene_plan=write_scene_plan,
                playbook=playbook,
                promise=promise,
                runtime=runtime,
                default_dur_s=default_dur_s,
                force_shots=force_shots,
            )
        )

    return written
