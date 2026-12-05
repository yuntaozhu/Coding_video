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

Reference write-up: `docs/reference-cases/youtube-documentary-and-whiteboard.md`.
