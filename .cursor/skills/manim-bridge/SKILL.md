---
name: manim-bridge
description: Toolkit Manim path under Cursor: ToolkitScene, manim_render, cues, Remotion alpha, layout boxes. Read .claude/skills/manim for the full contract. Use for diagrams, idents, teaching stubs.
---

# Manim bridge (Cursor)

Full skill: `.claude/skills/manim/SKILL.md`. Notes: `docs/manim.md`.

```bash
uv run tools/manim_render.py doctor
uv run tools/manim_render.py render scene.py Scene --brand NAME --captions x.captions.json --out out/clip.mp4
uv run tools/manim_render.py render scene.py Scene --alpha --out public/manim/clip.webm
```

Teaching: `teaching-video-bridge` → `teaching_scaffold.py` → edit stubs → render here.
Generic Manim CE pack (optional): `.agents/skills/manim` or `npx skills add iart-ai/manim-skills`. Prefer toolkit `ToolkitScene` + TTS/captions/qc.
