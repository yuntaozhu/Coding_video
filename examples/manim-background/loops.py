"""Quiet looping backgrounds in a brand's colours (phase 0→1, no jump).

    uv run tools/manim_render.py render examples/manim-background/loops.py Dots --brand video-toolkit \
      --out examples/manim-background/out/dots.mp4
    uv run tools/manim_render.py render examples/manim-background/loops.py Rings --brand video-toolkit \
      --out examples/manim-background/out/rings.mp4

Keep motion quieter than any title you lay on top (docs/manim.md § Looping backgrounds).
"""
from toolkit_manim import *
import numpy as np

B = Brand()
NAVY, ACCENT, PAPER = B.c("bgDark", "#101820"), B.c("primary"), B.c("bgLight", "#f4f5f7")
MUTED = B.c("textLight", "#8a93a6")


class Dots(Loop):
    """Navy field of dots with a soft wave; good under light text."""
    seconds = 6.0

    def construct(self):
        config.background_color = NAVY

        def build(p):
            g = VGroup()
            for i in range(-9, 10):
                for j in range(-5, 6):
                    x, y = i * 0.55, j * 0.55
                    phase = (x + y) * 0.35 + p * TAU
                    r = 0.04 + 0.02 * np.sin(phase)
                    g.add(Dot(point=[x, y, 0], radius=r, color=MUTED, fill_opacity=0.55))
            return g

        self.run(build)


class Rings(Loop):
    """Thin rings around an off-centre point; one accent arc."""
    seconds = 6.0

    def construct(self):
        config.background_color = PAPER

        def build(p):
            origin = np.array([-1.2, 0.4, 0.0])
            g = VGroup()
            for k, rad in enumerate((1.2, 2.0, 2.8, 3.6)):
                circ = Circle(radius=rad, stroke_color=MUTED, stroke_width=1.5, stroke_opacity=0.45)
                circ.move_to(origin)
                circ.rotate(p * TAU * (1 + k * 0.25), about_point=origin)
                g.add(circ)
            arc = Arc(radius=2.4, start_angle=p * TAU, angle=PI * 0.55, color=ACCENT, stroke_width=4)
            arc.move_to(origin)
            g.add(arc)
            return g

        self.run(build)
