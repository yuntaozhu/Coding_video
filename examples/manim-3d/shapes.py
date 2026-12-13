"""Flat-shaded 3D shapes that turn (not Blender: no lights, materials, or shadows).

    uv run tools/manim_render.py render examples/manim-3d/shapes.py WireSpin --brand video-toolkit \
      --out examples/manim-3d/out/wire.mp4

For a product or character, use Blender. For a shape behind a title, this is enough.
"""
from toolkit_manim import *

B = Brand()
NAVY, ACCENT, MUTED = B.c("bgDark", "#101820"), B.c("primary"), B.c("textLight", "#9aa3b5")


class WireSpin(ToolkitScene3D):
    """Wire icosahedron turning; closes after one turn."""

    def construct(self):
        config.background_color = NAVY
        self.set_camera_orientation(phi=70 * DEGREES, theta=-45 * DEGREES)
        outer = Dodecahedron(
            edge_length=2.2,
            faces_config={"fill_opacity": 0.05, "fill_color": MUTED, "stroke_width": 0},
            graph_config={"vertex_config": {"radius": 0.02, "color": MUTED},
                          "edge_config": {"stroke_color": MUTED, "stroke_width": 1.5}},
        )
        inner = Icosahedron(
            edge_length=1.4,
            faces_config={"fill_opacity": 0.15, "fill_color": ACCENT, "stroke_width": 0},
            graph_config={"vertex_config": {"radius": 0.025, "color": ACCENT},
                          "edge_config": {"stroke_color": ACCENT, "stroke_width": 2}},
        )
        self.add(outer, inner)
        self.play(
            Rotate(outer, angle=TAU, axis=OUT, rate_func=linear),
            Rotate(inner, angle=-TAU, axis=UP, rate_func=linear),
            run_time=6,
        )
