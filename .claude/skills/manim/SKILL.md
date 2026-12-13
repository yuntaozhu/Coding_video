---
name: manim
description: Write and render Manim Community scenes through the toolkit (ToolkitScene, Voice cues, Brand, manim_render, Remotion alpha clips, layout boxes). Use for diagrams on narration words, code morphs, SVG idents, looping backgrounds, simple 3D. Prefer Text over MathTex unless LaTeX is installed. Not for product UI walkthroughs (Remotion Stage) or AI video clips (LTX).
---

# Manim in this toolkit

Optional and experimental. Nothing else depends on Manim. Method notes: `docs/manim.md`.
Generic Manim CE recipes may live under `.agents/skills/manim`; **this skill is the toolkit path**.

## When to use

| Job | Use Manim | Prefer something else |
|-----|-----------|------------------------|
| Diagram / code / SVG that lands on spoken words | yes | |
| Brand ident from `mark.svg` | yes (`examples/manim-ident`) | |
| Transparent plate inside Remotion | yes (`--alpha` → `.webm`) | |
| Maths with `MathTex` | only if `doctor` reports LaTeX | Text labels, or Remotion |
| Product screens / cursor | | Remotion `Stage` / howto `screen` |
| Generative b-roll | | LTX / `ltx-coding` |

## Doctor first

```bash
uv run tools/manim_render.py doctor
# --json for agents
```

Exit 0 means a `manim` binary is usable. Formulas need system LaTeX; most toolkit scenes use `Text` only.

## Scene contract

```python
from toolkit_manim import *   # put on path by manim_render

B = Brand()                   # --brand NAME
V = Voice()                   # --captions path.captions.json
INK, ACCENT = B.c("textDark"), B.c("primary")

class Flow(ToolkitScene):
    def construct(self):
        title = Text("Cache", font="Helvetica Neue", color=INK).scale(0.7)
        self.at(V.cue("cache", lead=0.3))
        self.play(FadeIn(title), run_time=0.4)
        self.ev("land")
        self.record_box(title, "title", role="title")
        self.at(V.end + 0.4)
```

| API | Role |
|-----|------|
| `self.at(seconds)` | Wait for a narration cue; **fails** if the scene is already past it |
| `V.cue("words", nth=1, lead=0.3)` | Seconds from captions (force-aligned script) |
| `self.ev("key")` | Sound placement → `<clip>.events.json` |
| `self.record_box(m, id, role=…)` | Geometry → `<clip>.layout.json` → `layout_boxes_export from-manim` |
| `Brand()` / `B.c` / `B.mark()` | Colours and SVG mark |
| `Loop` | Background that joins its last frame to its first (`phase` 0→1) |
| `PORTRAIT` | True when `--size` is taller than wide (9×16 frame units) |

## Render

Always from the **toolkit root**:

```bash
# Opaque clip
uv run tools/manim_render.py render scene.py Flow --brand video-toolkit \
  --captions audio/flow.captions.json --out out/flow.mp4

# Transparent for Remotion (OffthreadVideo, never raw <video>)
uv run tools/manim_render.py render scene.py Flow --alpha --out public/manim/flow.webm

# Vertical
uv run tools/manim_render.py render scene.py Fix --size 1080x1920 --out out/fix.mp4
```

Then: `layout_boxes_export from-manim --project … --input out/flow.layout.json --merge --probe` when the scene recorded boxes; Remotion assemble; `qc.py --render --fix`.

## Production order

1. Word budget (`docs/timing.md`, ~2.4 words/s). Write narration first.
2. `voiceover.py` → captions (`captions.py` / whisper) so `Voice()` has cues.
3. Sketch with placeholders; `self.at(V.cue(...))` before each beat that must not slip.
4. `doctor` → render → look at frames (or Remotion Studio with the WebM).
5. Sound from `events.json` when needed (`examples/manim-ident/sound.py` pattern).
6. Teaching pipeline: `teaching-video-bridge` / `teaching_scaffold.py` stubs → edit → render into `public/manim/`.

## Examples

| Path | What |
|------|------|
| `examples/manim-diagram` | Architecture diagram on VO words, `--alpha` for Remotion |
| `examples/manim-ident` | Mark morph + SFX from events |
| `examples/manim-lecture` | Opaque clip in a lecture pane |

## Hard rules

- Run `manim_render` from the toolkit root (`uv run tools/…`), not from a nested cwd that breaks `tools/`.
- Prefer `Text` over `MathTex` until LaTeX is confirmed.
- Do not use raw HTML `<video>` in Remotion; use `OffthreadVideo` / `Audio`.
- Keep toolkit TTS, brands, and `qc.py`; do not invent a parallel voice path.
- Public copy through `copy_lint.py` (no em dashes, no stock AI phrasing).
- Install notes (Homebrew ffmpeg gotcha, Windows wheels): `docs/manim.md`.

## Do not

- Vendor Manim upstream trees or Topic2Manim into this repo.
- Ask LTX for readable titles or UI (use Manim/Remotion for text).
- Stretch a scene past its cue and hope; `at()` will fail on purpose.
