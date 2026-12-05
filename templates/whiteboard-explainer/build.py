#!/usr/bin/env python3
"""Whiteboard / kinetic diagram explainer (YouTube ref g0x8YZQsgJY).

Draws progressive diagram frames with PIL (no SaaS whiteboard API).
Optional Manim clips under public/manim/<scene_id>.mp4 override drawings.

    uv run build.py
    uv run build.py --project projects/my-wb
"""
from __future__ import annotations

import argparse
import json
import math
import platform
import re
import sys
from pathlib import Path

try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    from moviepy import (
        AudioFileClip,
        VideoFileClip,
        concatenate_videoclips,
        vfx,
    )
except ImportError as e:
    print(f"Missing dependency: {e}")
    print("    uv sync   (from toolkit root)")
    sys.exit(1)

W, H, FPS = 1920, 1080, 30
BOARD = "#F7F4EE"
INK = "#1C1A16"
ACCENT = "#2F6FED"
MUTED = "#6B6560"


_CJK_CHAR = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\u3040-\u30ff\uac00-\ud7af]")

_FONT_CANDIDATES = {
    "Darwin": ["/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"],
    "Linux": ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
    "Windows": ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"],
}

_CJK_FONT_CANDIDATES = {
    "Darwin": [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
    ],
    "Linux": [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    ],
    "Windows": [
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/simhei.ttf",
    ],
}


def _font(size: int, bold: bool = False, text: str = ""):
    sys_name = platform.system()
    latin = list(_FONT_CANDIDATES.get(sys_name, []))
    cjk = list(_CJK_FONT_CANDIDATES.get(sys_name, []))
    if bold and len(latin) > 1:
        latin = [latin[-1]] + latin[:-1]
    if bold and len(cjk) > 1 and sys_name == "Windows":
        cjk = [cjk[1], cjk[0], *cjk[2:]]
    ordered = (cjk + latin) if _CJK_CHAR.search(text) else (latin + cjk)
    for path in ordered:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def draw_board(title: str, bullets: list[str], progress: float) -> Image.Image:
    """progress 0..1 reveals title then bullets like a whiteboard write-on."""
    img = Image.new("RGB", (W, H), _rgb(BOARD))
    draw = ImageDraw.Draw(img)
    # faint ruled lines
    for y in range(120, H - 80, 64):
        draw.line((80, y, W - 80, y), fill=(230, 226, 218), width=1)

    title_text = title[:70]
    draw.text((100, 80), title_text, font=_font(56, bold=True, text=title_text), fill=_rgb(INK))
    # accent underline grows with progress
    ul = int(min(W - 200, 40 + progress * 900))
    draw.rectangle((100, 150, 100 + ul, 156), fill=_rgb(ACCENT))

    n = max(1, len(bullets))
    for i, b in enumerate(bullets):
        reveal_at = (i + 1) / (n + 1)
        if progress < reveal_at:
            continue
        local = min(1.0, (progress - reveal_at) / max(0.08, 1 / (n + 2)))
        y = 220 + i * 100
        # circle marker
        draw.ellipse((100, y + 8, 128, y + 36), outline=_rgb(ACCENT), width=3)
        if local > 0.3:
            draw.ellipse((108, y + 16, 120, y + 28), fill=_rgb(ACCENT))
        text = b[:90]
        # type-on: show prefix of characters
        shown = text[: max(1, int(len(text) * local))]
        draw.text((150, y), shown, font=_font(40, text=text), fill=_rgb(INK))

    # small corner diagram (token / box metaphor)
    cx, cy = W - 320, H - 280
    steps = int(progress * 4)
    for s in range(steps):
        x0 = cx + (s % 2) * 90
        y0 = cy + (s // 2) * 90
        draw.rounded_rectangle((x0, y0, x0 + 70, y0 + 70), radius=12, outline=_rgb(ACCENT), width=3)
        draw.text((x0 + 22, y0 + 18), str(s + 1), font=_font(28, bold=True), fill=_rgb(MUTED))
    return img


def _board_clip(title: str, bullets: list[str], duration: float):
    from moviepy import VideoClip

    def make_frame(t):
        p = 0 if duration <= 0 else min(1.0, t / duration)
        # ease
        p = p * p * (3 - 2 * p)
        return np.array(draw_board(title, bullets, p))

    return VideoClip(make_frame, duration=duration)


def _vo(project: Path, scene: dict) -> Path | None:
    audio = project / "public" / "audio"
    sid = scene.get("id") or ""
    for name in (f"{sid}.mp3", f"{sid}.wav", "voiceover.mp3"):
        p = audio / name
        if p.is_file():
            return p
    scenes = audio / "scenes"
    if scenes.is_dir():
        for p in scenes.glob(f"{sid}.*"):
            return p
    return None


def _scene_duration(scene: dict, default: float = 5.0) -> float:
    dur = scene.get("duration_sec") or scene.get("duration")
    if dur is not None:
        return float(dur)
    if "start_sec" in scene and "end_sec" in scene:
        return max(0.5, float(scene["end_sec"]) - float(scene["start_sec"]))
    return default


def build(project: Path, out: Path) -> Path:
    plan_path = project / "artifacts" / "scene_plan.json"
    if not plan_path.exists():
        raise SystemExit(f"missing {plan_path}")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    scenes = [
        s for s in (plan.get("scenes") or [])
        if s.get("id") not in ("end", "end_card") and s.get("type") != "end_card"
    ]
    if not scenes:
        raise SystemExit("scene_plan has no scenes")

    clips = []
    for scene in scenes:
        sid = scene.get("id") or "s"
        dur = _scene_duration(scene, default=5.0)
        manim = project / "public" / "manim" / f"{sid}.mp4"
        title = str(scene.get("title") or scene.get("on_screen") or sid)
        bullets = scene.get("bullets") or scene.get("points") or [
            str(scene.get("shot_intent") or "Explain the idea"),
            "Show the mechanism",
            "Land the payoff",
        ]
        if isinstance(bullets, str):
            bullets = [bullets]

        vo_path = _vo(project, scene)
        audio = None
        if vo_path:
            audio = AudioFileClip(str(vo_path))
            if audio.duration > 0.5:
                dur = max(dur, float(audio.duration) + 0.25)
            else:
                audio.close()
                audio = None

        if manim.is_file():
            visual = VideoFileClip(str(manim)).resized((W, H))
            if visual.duration > dur:
                visual = visual.subclipped(0, dur)
            else:
                visual = visual.with_duration(dur)
        else:
            visual = _board_clip(title, list(bullets)[:4], dur)

        if audio is not None:
            visual = visual.with_audio(audio)
        clips.append(visual.with_effects([vfx.FadeIn(0.2), vfx.FadeOut(0.2)]))

    final = concatenate_videoclips(clips, method="compose")
    out.parent.mkdir(parents=True, exist_ok=True)
    final.write_videofile(str(out), fps=FPS, codec="libx264", audio_codec="aac", logger=None)
    print(f"wrote {out}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default=".")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()
    project = Path(args.project).resolve()
    out = Path(args.out) if args.out else project / "out" / "storyfilm.mp4"
    build(project, out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
