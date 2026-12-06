# Manim inside a lecture

This small, optional example renders a roughly two-second Manim diagram and places it in a lecture pane. The
lecture's own narration cues control when the pane appears; the clip is silent and uses only `Text` and shapes, so
it does not need LaTeX or a generated voiceover.

Start from the lecture template so its narration, captions, and Remotion project are present:

```powershell
Copy-Item -Recurse templates\lecture projects\manim-lecture
New-Item -ItemType Directory -Force projects\manim-lecture\public\manim | Out-Null
uv run tools\manim_render.py render examples\manim-lecture\word_cue.py WordCue --brand video-toolkit `
  --size 960x540 --out projects\manim-lecture\public\manim\word-cue.mp4
```

In `projects\manim-lecture\lecture.json`, replace the existing `03_one_file` board item whose `at` is
`"Here is a piece"` with this item. It moves the pane to the line about checking a camera against the acting and
avoids overlapping the original spec pane:

```json
{
  "at": "the toolkit checks",
  "pane": {
    "x": 60,
    "y": 330,
    "w": 1080,
    "h": 420,
    "title": "Words become frames",
    "video": "manim/word-cue.mp4",
    "out": {
      "cue": "against the acting",
      "edge": "end"
    }
  }
}
```

Regenerate the timeline so it records the clip's frame count, then run the template-aware project QC:

```powershell
uv run tools\lecture.py timeline projects\manim-lecture
uv run tools\qc.py --project projects\manim-lecture --skip-loudness
```

Continue with the lecture template's Remotion render steps in [`templates/lecture/README.md`](../../templates/lecture/README.md).
Render and QC the finished composition:

```powershell
Push-Location projects\manim-lecture
npm run render
Pop-Location
uv run tools\qc.py --project projects\manim-lecture --render projects\manim-lecture\out\lecture.mp4 --fix
uv run tools\contact_sheet.py projects\manim-lecture\out\lecture.loudnorm.mp4
```

For a project using the shared production pipeline, run its compose gate before rendering; review the contact sheet
and exact loudnorm master, record the SHA-256-bound `render_review.json`, then run the complete gate as described in
[`docs/project-pipeline.md`](../../docs/project-pipeline.md). The lecture template alone does not scaffold those
pipeline artifacts.

Manim stays an optional machine-level tool. If it is unavailable, the rest of the toolkit and lecture render path
remain usable without this clip.
