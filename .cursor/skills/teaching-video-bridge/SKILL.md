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
| Agent writes Manim scenes | `manim` | [manim-skills](https://github.com/iart-ai/manim-skills) MIT |
| Toolkit Manim render | `tools/manim_render.py` + `docs/manim.md` | Local Manim Community |
| Whiteboard explainer template | `whiteboard-bridge` | moviepy/PIL boards + optional Manim plates |
| Topic → Manim app (optional) | Topic2Manim sibling | [topic2manim](https://github.com/mateolafalce/topic2manim) MIT; Flask + LLM keys; keep outside git tree |
| Molecular niche (optional) | Molecular Animation sibling | narrow domain; Apache-2.0 |

## Default order

1. Brief + word budget (`docs/timing.md`) → `VOICEOVER-SCRIPT.md` / Dramatron only if narrative-led.
2. `design.md` + `init_pipeline --def teaching-explainer` (or `clean-explainer` / `whiteboard-explainer` / `teacher-explainer`).
3. Diagrams: write Manim with `manim` skill → `uv run tools/manim_render.py … --out public/manim/…`.
4. Voice: toolkit `voiceover.py` (not a second TTS stack unless asked).
5. Captions / assemble via toolkit tools or Remotion; finish `qc.py --render --fix`.
6. Gates: `pipeline_gate` compose → complete.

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
