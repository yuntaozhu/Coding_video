"""Teaching / explainer scaffolding (Manim + toolkit VO), sibling to Dramatron story-film."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

_SECTION = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)


def parse_vo_sections(text: str) -> list[dict[str, str]]:
    """Split VOICEOVER-SCRIPT.md into ## sections → id + narration body."""
    matches = list(_SECTION.finditer(text))
    out: list[dict[str, str]] = []
    for i, m in enumerate(matches):
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        title = m.group(1).strip()
        body = text[start:end].strip()
        # Drop markdown noise lines
        lines = [
            ln.strip()
            for ln in body.splitlines()
            if ln.strip() and not ln.strip().startswith("_") and not ln.strip().startswith("|")
        ]
        narration = "\n".join(lines).strip()
        sid = f"s{i + 1}"
        # Prefer trailing number in "Scene 1: Foo"
        num = re.match(r"(?i)scene\s+(\d+)\s*[:.\-–—]?\s*(.*)$", title)
        if num:
            sid = f"s{int(num.group(1))}"
            if num.group(2).strip():
                title = num.group(2).strip()
        out.append({"id": sid, "title": title, "narration": narration})
    return out


def _slug_class(title: str, index: int) -> str:
    """PascalCase class name from a section title (Cache hit → CacheHit)."""
    parts = re.findall(r"[A-Za-z0-9]+", title or "")
    if not parts:
        return f"Beat{index}"
    raw = "".join(p[:1].upper() + p[1:] for p in parts)
    if raw[0].isdigit():
        raw = f"S{raw}"
    return raw


def build_teaching_scene_plan(
    sections: list[dict[str, str]],
    *,
    playbook: str = "clean-professional",
    promise: str = "data_explainer",
    runtime: str = "remotion",
    default_dur_s: float = 8.0,
    wps: float = 2.4,
) -> dict[str, Any]:
    scenes: list[dict[str, Any]] = []
    t = 0.0
    for sec in sections:
        words = len(re.findall(r"\S+", sec.get("narration") or ""))
        dur = max(4.0, min(24.0, words / wps + 1.0)) if words else default_dur_s
        dur = round(dur, 1)
        scenes.append(
            {
                "id": sec["id"],
                "type": "teaching_beat",
                "start_sec": round(t, 3),
                "end_sec": round(t + dur, 3),
                "duration_sec": dur,
                "shot_intent": sec.get("title") or sec["id"],
                "visual_mode": "code_motion",
                "look": "manim",
                "engine": "manim",
                "narrative_role": "explain",
                "on_screen": sec.get("title") or "",
                "vo": f"public/audio/scenes/{sec['id']}.mp3",
                "exclude_from_vo_sync": True,
                "description": (sec.get("narration") or "")[:200],
                "shot_language": {
                    "engine_hint": "manim",
                    "title": sec.get("title") or "",
                },
                "anchors": [],
            }
        )
        t += dur
    return {
        "version": "1.0",
        "style_playbook": playbook,
        "delivery_promise": {
            "promise_type": promise,
            "motion_required": False,
            "source_required": False,
            "tone_mode": "educational",
            "quality_floor": "presentable",
        },
        "render_runtime": runtime,
        "require_visual_mode": runtime == "remotion",
        "notes": (
            "Teaching scene_plan from VOICEOVER-SCRIPT.md via teaching_scaffold. "
            "Replace Manim stubs; clear exclude_from_vo_sync after VO."
        ),
        "scenes": scenes,
    }


def export_audio_from_sections(
    project: Path,
    sections: list[dict[str, str]],
    *,
    force: bool = False,
) -> list[Path]:
    written: list[Path] = []
    out = project / "public" / "audio" / "scenes"
    out.mkdir(parents=True, exist_ok=True)
    for sec in sections:
        path = out / f"{sec['id']}.txt"
        if path.is_file() and not force:
            written.append(path)
            continue
        text = (sec.get("narration") or sec.get("title") or "").strip() + "\n"
        path.write_text(text, encoding="utf-8")
        written.append(path)
    return written


def export_manim_stubs(
    project: Path,
    sections: list[dict[str, str]],
    *,
    brand: str = "default",
) -> list[Path]:
    """Write a ToolkitScene stub file under public/manim/ for manim_render.py."""
    written: list[Path] = []
    root = project / "public" / "manim"
    root.mkdir(parents=True, exist_ok=True)
    classes: list[str] = []
    class_names: list[str] = []
    for i, sec in enumerate(sections, 1):
        cname = _slug_class(sec.get("title") or sec["id"], i)
        class_names.append(cname)
        narr = re.sub(r"\s+", " ", (sec.get("narration") or "Add diagram"))[:120]
        narr = narr.replace("\\", "\\\\").replace('"', "'")
        title = (sec.get("title") or sec["id"]).replace("\\", "\\\\").replace('"', "'")
        classes.append(
            "\n".join(
                [
                    f"class {cname}(ToolkitScene):",
                    f'    """Stub for {sec["id"]}: {title}"""',
                    "",
                    "    def construct(self):",
                    f'        B = Brand("{brand}")',
                    '        ink, accent = B.c("textDark"), B.c("primary")',
                    '        config.background_color = B.c("bgLight")',
                    f'        heading = Text("{title}", font_size=42, color=accent)',
                    "        heading.to_edge(UP)",
                    "        self.play(FadeIn(heading))",
                    "        # Replace with diagram builds; cue on narration when captions exist:",
                    '        # V = Voice(); self.at(V.cue("key phrase"))',
                    "        # Pattern: examples/manim-lecture/word_cue.py",
                    f'        note = Text("{narr}", font_size=28, color=ink)',
                    "        note.next_to(heading, DOWN, buff=0.6)",
                    "        self.play(FadeIn(note))",
                    "        self.wait(1.5)",
                    '        self.ev("beat_end")',
                    "",
                ]
            )
        )

    first = class_names[0] if class_names else "Beat1"
    scene_py = root / "teaching_stubs.py"
    header = (
        "# Teaching Manim stubs. Render one class at a time:\n"
        f"#   uv run tools/manim_render.py render public/manim/teaching_stubs.py {first} \\\n"
        f"#       --brand {brand} --out public/manim/{first.lower()}.mp4\n"
        "# Prefer --alpha --out public/manim/<name>.webm for Remotion plates.\n"
        "# Brand colours match brands/<name>/brand.json (textDark / primary / bgLight).\n"
        "\n"
        "from toolkit_manim import *\n\n"
    )
    scene_py.write_text(header + "\n".join(classes), encoding="utf-8")
    written.append(scene_py)

    readme = root / "README.md"
    rows = [
        f"| {sec['id']} | {_slug_class(sec.get('title') or sec['id'], i)} | {(sec.get('title') or '')[:40]} |"
        for i, sec in enumerate(sections, 1)
    ]
    readme.write_text(
        "\n".join(
            [
                "# Manim teaching stubs",
                "",
                "Generated by `teaching_scaffold.py manim-stubs`.",
                "",
                "| id | class | title |",
                "|----|-------|-------|",
                *rows,
                "",
                "```bash",
                "uv run tools/manim_render.py doctor",
                f"uv run tools/manim_render.py render public/manim/teaching_stubs.py "
                f"{class_names[0] if class_names else 'Beat1'} --brand {brand} "
                f"--out public/manim/clip.mp4",
                "```",
                "",
            ]
        ),
        encoding="utf-8",
    )
    written.append(readme)

    handoff = project / "artifacts" / "engines"
    handoff.mkdir(parents=True, exist_ok=True)
    hpath = handoff / "TEACHING_HANDOFF.md"
    hpath.write_text(
        "\n".join(
            [
                "# Teaching handoff",
                "",
                "1. Edit `public/manim/teaching_stubs.py` (one ToolkitScene per beat).",
                "2. Render clips into `public/manim/` (`manim_render.py`; see `examples/manim-lecture`).",
                "3. VO: `public/audio/scenes/sN.txt` → `voiceover.py` → clear `exclude_from_vo_sync` + sync timings.",
                "4. Compose in Remotion / ffmpeg; `pipeline_gate` → `qc.py`.",
                "",
                "Optional: Topic2Manim sibling for LLM→Manim (keep outside this git tree).",
                "",
            ]
        ),
        encoding="utf-8",
    )
    written.append(hpath)
    return written


def export_teaching_motion(project: Path, sections: list[dict[str, str]], *, default_dur_s: float = 8.0) -> Path:
    lines = [
        "# MOTION: teaching explainer",
        "",
        "_Durations from word budget until VO locks._",
        "",
        "| t (s) | id | 画面 |",
        "|-------|----|------|",
    ]
    t = 0.0
    durs: list[float] = []
    for sec in sections:
        words = len(re.findall(r"\S+", sec.get("narration") or ""))
        dur = max(4.0, min(24.0, words / 2.4 + 1.0)) if words else default_dur_s
        dur = round(dur, 1)
        durs.append(dur)
        end = t + dur
        title = (sec.get("title") or "").replace("|", "/")
        lines.append(f"| {t:.1f}-{end:.1f} | {sec['id']} | Manim: {title} |")
        t = end
    lines.append("")
    for sec, dur in zip(sections, durs):
        lines += [
            f"## {sec['id']}: {sec.get('title') or 'Beat'}",
            "",
            f"- Purpose: {sec.get('title') or ''}",
            "- visual_mode: `code_motion`",
            "- engine_hint: manim",
            # Word-budget duration (not TBD) so MOTION↔scene_plan stay aligned until VO locks
            f"- Duration_s: {dur:.1f}",
            f"- On-screen: {sec.get('title') or '_(none)_'}",
            "- Transition: hard cut",
            "",
        ]
    path = project / "MOTION.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def teaching_next_steps(project: Path) -> dict[str, Any]:
    steps: list[dict[str, str]] = []
    proj = project.as_posix()

    def add(cmd: str, why: str) -> None:
        steps.append({"cmd": cmd, "why": why})

    vo = project / "VOICEOVER-SCRIPT.md"
    if not vo.is_file():
        add(
            f"Write {proj}/VOICEOVER-SCRIPT.md with ## Scene sections, then:",
            "No voiceover script yet",
        )
        add(
            f"uv run tools/teaching_scaffold.py from-vo --project {proj}",
            "Build scene_plan + Manim stubs + audio scene txt",
        )
        return {"steps": steps}

    if not (project / "pipeline.yaml").is_file():
        add(
            f"uv run tools/init_pipeline.py --project {proj} --def teaching-explainer",
            "Scaffold teaching-explainer pipeline",
        )

    if not (project / "artifacts" / "scene_plan.json").is_file():
        add(
            f"uv run tools/teaching_scaffold.py from-vo --project {proj}",
            "Parse VO into scene_plan / MOTION / manim stubs / audio scenes",
        )
        return {"steps": steps}

    if not (project / "public" / "manim" / "teaching_stubs.py").is_file():
        add(
            f"uv run tools/teaching_scaffold.py manim-stubs --project {proj}",
            "Generate ToolkitScene stubs",
        )

    scenes_dir = project / "public" / "audio" / "scenes"
    txts = list(scenes_dir.glob("s*.txt")) if scenes_dir.is_dir() else []
    if not txts:
        add(
            f"uv run tools/teaching_scaffold.py audio-scenes --project {proj}",
            "Write sN.txt for voiceover.py",
        )
    else:
        has_vo = any(
            p.suffix.lower() in (".mp3", ".wav", ".m4a") for p in scenes_dir.iterdir()
        )
        if not has_vo:
            add(
                f"uv run tools/copy_lint.py {proj}/public/audio/scenes/*.txt && "
                f"uv run tools/voiceover.py --scene-dir {proj}/public/audio/scenes --json",
                "Generate teaching VO",
            )

    add(
        f"uv run tools/manim_render.py doctor",
        "Confirm Manim is installed before rendering stubs",
    )
    add(
        f"uv run tools/pipeline_gate.py --project {proj} --stage compose",
        "Compose when Manim plates + VO are ready",
    )
    return {"steps": steps}
