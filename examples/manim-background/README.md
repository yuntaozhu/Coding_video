# manim-background

Six-second looping backgrounds drawn with `Loop` (`phase` 0→1 so the cut does not jump). Use under a title
or as a Remotion plate. Manim is optional (`uv run tools/manim_render.py doctor`).

```bash
uv run tools/manim_render.py render examples/manim-background/loops.py Dots --brand video-toolkit \
  --out examples/manim-background/out/dots.mp4
uv run tools/manim_render.py render examples/manim-background/loops.py Rings --brand video-toolkit \
  --out examples/manim-background/out/rings.mp4
```

Keep the motion quieter than whatever text sits on it (`docs/manim.md`).
