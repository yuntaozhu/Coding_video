---
name: youtube-longform
description: Chaptered 16:9 YouTube long-form (8-60 min) via templates/youtube-longform , outline, scenes.json, chapter cache build, SRT, -14 LUFS master. Use for long explainers, video essays, faceless channel videos.
---

# youtube-longform (Cursor)

Editorial method lives in `.claude/skills/youtube-longform/SKILL.md`. Template:
`templates/youtube-longform/` (sibling of `concept-explainer-short`).

```bash
cp -r templates/youtube-longform projects/<name>
uv run tools/init_pipeline.py --project projects/<name> --def chaptered-longform
cd projects/<name>
uv run build.py --preview          # placeholders + chapter list
uv run gen_vo.py && uv run gen_captions.py && uv run build.py
uv run tools/qc.py --render out/video.mp4
```

Chapter cache: `uv run build.py --chapter N` re-renders one chapter; full rebuild remuxes audio + loudnorm. Do not vendor third-party long-form trees; this template is the toolkit path.
