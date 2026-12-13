"""Compose a 1280x720 YouTube thumbnail from a render frame + phrase + optional logo."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

YOUTUBE_W, YOUTUBE_H = 1280, 720


def extract_frame(video: Path, at_sec: float, dest: Path) -> Path:
    """Write one PNG frame at ``at_sec`` (seek before decode)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".tmp.png")
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-ss",
            f"{at_sec:.3f}",
            "-i",
            str(video),
            "-frames:v",
            "1",
            str(tmp),
        ],
        check=True,
    )
    tmp.replace(dest)
    return dest


def extract_candidate_frames(
    video: Path,
    times: list[float],
    dest_dir: Path,
    *,
    prefix: str = "frame",
) -> list[Path]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    out: list[Path] = []
    for i, t in enumerate(times):
        path = dest_dir / f"{prefix}-{i:02d}-{t:.1f}s.png"
        extract_frame(video, t, path)
        out.append(path)
    return out


def _fit_cover(im, width: int, height: int):
    from PIL import Image

    scale = max(width / im.width, height / im.height)
    nw, nh = int(im.width * scale), int(im.height * scale)
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    left = (nw - width) // 2
    top = (nh - height) // 2
    return im.crop((left, top, left + width, top + height))


def _load_font(size: int):
    from PIL import ImageFont

    for name in ("arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def compose_thumbnail(
    frame: Path,
    *,
    phrase: str,
    out: Path,
    logo: Path | None = None,
    phrase_side: str = "left",
    text_color: str = "#ffffff",
    shadow: bool = True,
    logo_corner: str = "top-right",
    logo_max: int = 160,
) -> dict[str, Any]:
    """Lay phrase (and optional logo) on a frame; write 1280x720 PNG."""
    from PIL import Image, ImageDraw, ImageFilter

    base = Image.open(frame).convert("RGBA")
    base = _fit_cover(base, YOUTUBE_W, YOUTUBE_H).convert("RGBA")

    # Soft dark wash behind text for legibility
    wash = Image.new("RGBA", base.size, (0, 0, 0, 0))
    wd = ImageDraw.Draw(wash)
    if phrase_side == "left":
        wd.rectangle([0, 0, int(YOUTUBE_W * 0.52), YOUTUBE_H], fill=(0, 0, 0, 110))
    else:
        wd.rectangle([int(YOUTUBE_W * 0.48), 0, YOUTUBE_W, YOUTUBE_H], fill=(0, 0, 0, 110))
    base = Image.alpha_composite(base, wash)

    draw = ImageDraw.Draw(base)
    # Fit phrase into ~2 lines
    words = phrase.strip().split()
    font_size = 96
    font = _load_font(font_size)
    max_w = int(YOUTUBE_W * 0.42)

    def wrap(fnt) -> list[str]:
        lines: list[str] = []
        cur: list[str] = []
        for w in words:
            trial = " ".join(cur + [w])
            bbox = fnt.getbbox(trial)
            if bbox[2] - bbox[0] > max_w and cur:
                lines.append(" ".join(cur))
                cur = [w]
            else:
                cur.append(w)
        if cur:
            lines.append(" ".join(cur))
        return lines[:3]

    lines = wrap(font)
    while font_size > 48:
        lines = wrap(font)
        heights = sum(font.getbbox(ln)[3] - font.getbbox(ln)[1] for ln in lines) + 12 * (len(lines) - 1)
        widths = [font.getbbox(ln)[2] - font.getbbox(ln)[0] for ln in lines]
        if heights <= int(YOUTUBE_H * 0.55) and (not widths or max(widths) <= max_w):
            break
        font_size -= 4
        font = _load_font(font_size)
        lines = wrap(font)

    # Prefer keeping user casing; default to as-written
    display = lines
    x0 = 64 if phrase_side == "left" else int(YOUTUBE_W * 0.52) + 40
    total_h = sum(font.getbbox(ln)[3] - font.getbbox(ln)[1] for ln in display) + 16 * (len(display) - 1)
    y = max(48, (YOUTUBE_H - total_h) // 2 - 40)
    fill = tuple(int(text_color.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4)) + (255,)

    for ln in display:
        if shadow:
            for dx, dy in ((3, 3), (2, 2), (-1, 1)):
                draw.text((x0 + dx, y + dy), ln, font=font, fill=(0, 0, 0, 180))
        draw.text((x0, y), ln, font=font, fill=fill)
        y += font.getbbox(ln)[3] - font.getbbox(ln)[1] + 16

    if logo and logo.is_file():
        mark = Image.open(logo).convert("RGBA")
        scale = min(logo_max / mark.width, logo_max / mark.height, 1.0)
        mark = mark.resize((max(1, int(mark.width * scale)), max(1, int(mark.height * scale))), Image.Resampling.LANCZOS)
        pad = 36
        # Keep clear of YouTube duration badge (bottom-right)
        corners = {
            "top-right": (YOUTUBE_W - mark.width - pad, pad),
            "top-left": (pad, pad),
            "bottom-left": (pad, YOUTUBE_H - mark.height - pad),
        }
        lx, ly = corners.get(logo_corner, corners["top-right"])
        base.alpha_composite(mark, (lx, ly))

    out.parent.mkdir(parents=True, exist_ok=True)
    rgb = base.convert("RGB")
    tmp = out.with_suffix(out.suffix + ".tmp.png")
    rgb.save(tmp, optimize=True)
    tmp.replace(out)
    return {
        "out": str(out),
        "size": [YOUTUBE_W, YOUTUBE_H],
        "phrase": phrase,
        "lines": display,
        "logo": str(logo) if logo else None,
        "frame": str(frame),
    }
