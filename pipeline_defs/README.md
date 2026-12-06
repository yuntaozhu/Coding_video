# Pipeline defs

OpenMontage-style pipeline templates for this toolkit. Scaffold a project with:

```bash
uv run tools/init_pipeline.py --project projects/<name> \
  --runtime ffmpeg --playbook teacher-explainer --def teacher-explainer
```

| Def | Default runtime | Playbook | Best for |
|-----|-----------------|----------|----------|
| `teacher-explainer` | ffmpeg | teacher-explainer | Clay desk / education stories |
| `clean-explainer` | remotion | clean-professional | Sprint review / SaaS / charts |
| `screen-demo` | remotion | clean-professional | Product walkthrough / synthetic UI |
| `hybrid` | ffmpeg | clean-professional | Source footage + generated support |
| `documentary-stills` | ffmpeg | documentary-stills | Researched history / essay stills + VO (`documentary_pack.py`) |
| `whiteboard-explainer` | ffmpeg | whiteboard-explainer | After School–style concept diagrams (PIL / Manim) |
| `story-film` | remotion | clean-professional | Feature / animation short: Dramatron → directing → Blender\|handdrawn\|Remotion (`motion_led`) |
| `teaching-explainer` | remotion | clean-professional | Lesson / concept: `teaching-video-bridge` + Manim + toolkit VO (`data_explainer`) |

Teaching scaffold:

```bash
uv run tools/init_pipeline.py --project projects/<name> --def teaching-explainer
# author VOICEOVER-SCRIPT.md with ## sections, then:
uv run tools/teaching_scaffold.py from-vo --project projects/<name>
uv run tools/teaching_scaffold.py next --project projects/<name>
```

Story / animation scaffold:

```bash
uv run tools/init_pipeline.py --project projects/<name> --def story-film
uv run tools/dramatron_scaffold.py init --project projects/<name> --logline "…"
# fill hierarchy via dramatron-bridge, then:
uv run tools/dramatron_scaffold.py export --project projects/<name> \
  --voiceover --motion --scene-plan
```

Reference write-up: `docs/reference-cases/youtube-documentary-and-whiteboard.md`.
