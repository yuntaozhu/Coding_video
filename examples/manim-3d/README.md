# manim-3d

Flat-shaded Manim 3D (wire solids that turn). Not a substitute for Blender: no real lights, materials, or
depth of field. Useful behind a title. Needs Manim (`uv run tools/manim_render.py doctor`).

```bash
uv run tools/manim_render.py render examples/manim-3d/shapes.py WireSpin --brand video-toolkit \
  --out examples/manim-3d/out/wire.mp4
```

Notes from the first spike: `docs/manim.md` § 3D geometry.
