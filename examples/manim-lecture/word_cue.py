"""A short diagram for a lecture pane: a spoken word becomes a cue, then a frame."""
from toolkit_manim import *

B = Brand("video-toolkit")
INK, ACCENT, PAPER = B.c("textDark"), B.c("primary"), B.c("bgLight")
FONT = "Helvetica Neue"
config.background_color = PAPER


def node(label):
    outline = RoundedRectangle(
        corner_radius=0.12,
        width=2.7,
        height=1.35,
        stroke_color=INK,
        stroke_width=3,
        fill_color=B.c("bgAlt"),
        fill_opacity=1,
    )
    text = Text(label, font=FONT, color=INK, weight=MEDIUM, font_size=30).move_to(outline)
    return VGroup(outline, text)


class WordCue(ToolkitScene):
    def construct(self):
        word, cue, frame = VGroup(node("WORD"), node("CUE"), node("FRAME")).arrange(RIGHT, buff=1.1)
        first = Arrow(word.get_right(), cue.get_left(), buff=0.12, color=INK, stroke_width=4)
        second = Arrow(cue.get_right(), frame.get_left(), buff=0.12, color=INK, stroke_width=4)
        self.play(FadeIn(VGroup(word, cue, frame), shift=UP * 0.12), run_time=0.3)
        self.play(GrowArrow(first), GrowArrow(second), run_time=0.25)

        dot = Dot(word.get_center(), color=ACCENT, radius=0.12)
        self.add(dot)
        self.play(MoveAlongPath(dot, Line(word.get_center(), cue.get_center())), run_time=0.45, rate_func=linear)
        self.play(Indicate(cue, color=ACCENT), run_time=0.25)
        self.play(MoveAlongPath(dot, Line(cue.get_center(), frame.get_center())), run_time=0.45, rate_func=linear)
        self.play(Indicate(frame, color=ACCENT), FadeOut(dot), run_time=0.25)
        self.wait(0.15)
