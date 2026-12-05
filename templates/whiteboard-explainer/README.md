# whiteboard-explainer

After School–style **whiteboard / kinetic diagram** shorts.

YouTube pattern: https://youtu.be/g0x8YZQsgJY  
Toolkit case: `docs/reference-cases/youtube-documentary-and-whiteboard.md`

## Flow

```bash
cp -r templates/whiteboard-explainer projects/my-wb
uv run tools/init_pipeline.py --project projects/my-wb --def whiteboard-explainer

# Script + MOTION + scene_plan (promise: data_explainer)
# Optional: render Manim clips into public/manim/<scene_id>.mp4

uv run templates/whiteboard-explainer/build.py --project projects/my-wb

uv run tools/pipeline_gate.py --project projects/my-wb --stage compose
uv run tools/contact_sheet.py projects/my-wb/out/storyfilm.mp4
uv run tools/qc.py --render projects/my-wb/out/storyfilm.mp4 --fix
uv run tools/pipeline_gate.py --project projects/my-wb --stage complete
```

Default compose is PIL write-on boards (always runnable). Prefer Manim / Remotion diagrams when available — not a locked SaaS whiteboard API.

`render_runtime`: `ffmpeg` (moviepy). Delivery promise: `data_explainer`.
