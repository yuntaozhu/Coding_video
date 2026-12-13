---
name: "teaching-video-bridge"
description: "Teaching / explainer pipeline: video-production skill + Manim skills + toolkit TTS/captions/qc; optional Topic2Manim sibling."
---

# Teaching video bridge

Lane **1 — Generate** for **lesson / concept explainers** (not feature character films). Prefer toolkit voice, brands, and `qc.py`.

## Pack map

| Need | Skill / tool | Notes |
|------|--------------|-------|
| Script → slides → VO → captions → assemble | `video-production` | [video-production-skill](https://github.com/speechlab0210/video-production-skill) MIT; external TTS/services optional — **prefer toolkit `voiceover.py`** |
| Agent writes Manim scenes | `.claude/skills/manim` + `manim-bridge` | ToolkitScene, cues, Brand; optional CE pack `.agents/skills/manim` |
| Toolkit Manim render | `tools/manim_render.py` + `docs/manim.md` | Local Manim Community |
| Whiteboard explainer template | `whiteboard-bridge` | moviepy/PIL boards + optional Manim plates |
| Topic → Manim app (optional) | Topic2Manim sibling | [topic2manim](https://github.com/mateolafalce/topic2manim) MIT; Flask + LLM keys; keep outside git tree |
| Molecular niche (optional) | Molecular Animation sibling | narrow domain; Apache-2.0 |

## Teaching animation (OpenMAIC)

[OpenMAIC](https://github.com/THU-MAIC/OpenMAIC) owns the classroom document: scene types `slide`, `quiz`, `interactive`, `pbl`, and playback actions such as `speech`, `spotlight`, and `widget_setState`. This toolkit plays that document as a teaching animation. It does not vendor the OpenMAIC app.

```bash
uv run tools/teaching_anim.py compile --project projects/<name>
uv run tools/teaching_anim.py import --project projects/<name> --classroom classroom.json
uv run tools/teaching_anim.py pull --project projects/<name> --url http://localhost:3000 --classroom-id <id>
```

`compile` reads `VOICEOVER-SCRIPT.md`. A pause heading becomes a `quiz` hold. A verify heading becomes an `interactive` try. Concept sections stay `slide` and still use Manim stubs from `teaching_scaffold.py`. `pull` reads a classroom only when OpenMAIC is already running.

Character films that already have cartoon cues get `artifacts/teaching/timeline.json`. Each beat carries `scene_id`. `activeOpenMaicCue` shows one speech action at a time. A `quiz` scene is its own lesson picture (the question, the spotlighted element), not a banner over the previous gag.

## Default order

1. Brief + word budget (`docs/timing.md`) → `VOICEOVER-SCRIPT.md` with `##` beat sections.
2. `uv run tools/teaching_anim.py compile --project projects/<name>`
3. `uv run tools/init_pipeline.py --project projects/<name> --def teaching-explainer`
4. `uv run tools/teaching_scaffold.py from-vo --project projects/<name>`
   → `scene_plan.json`, `MOTION.md`, `public/audio/scenes/sN.txt`, `public/manim/teaching_stubs.py`
5. `uv run tools/teaching_scaffold.py next --project projects/<name>` (or `dramatron_scaffold.py next --teaching`)
6. Diagrams: edit Manim stubs / `.claude/skills/manim` → `uv run tools/manim_render.py render … --out public/manim/…`
7. Voice: `copy_lint` + toolkit `voiceover.py --scene-dir public/audio/scenes`
8. Captions / assemble via toolkit tools or Remotion; `qc.py --render --fix`
9. Gates: `pipeline_gate` compose → complete

Narrative character films use `story-film` + `dramatron-bridge` instead.

## Install

```bash
npx skills add iart-ai/manim-skills -y --agent cursor
npx skills add speechlab0210/video-production-skill -y --agent cursor
# optional sibling:
# git clone --depth 1 https://github.com/mateolafalce/topic2manim.git ../topic2manim
```

## Do not

- Do not use Manim skills for feature character acting (that is Blender).
- Do not replace toolkit TTS/brands without user ask.
- Do not vendor Topic2Manim or GPL whiteboard SaaS into this tree.
- GPL Storyboard AI (Gemini whiteboard) stays optional sibling only if user accepts GPL + Gemini.
