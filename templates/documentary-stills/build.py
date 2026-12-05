#!/usr/bin/env python3
"""Documentary stills compose — Ken Burns + VO (YouTube ref P3foBOgR3EQ).

Reads artifacts/scene_plan.json + artifacts/asset_manifest.json (or public/props).
Missing stills → gradient placeholder so the pipeline always renders.

Run from this project directory (or pass --project):

    uv run build.py
    uv run build.py --project projects/my-doc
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
    from PIL import Image, ImageDraw, ImageFont
    from moviepy import (
        AudioFileClip,
        CompositeVideoClip,
        ImageClip,
        concatenate_videoclips,
        vfx,
    )
except ImportError as e:
    print(f"Missing dependency: {e}")
    print("    uv sync   (from toolkit root)")
    sys.exit(1)

W, H, FPS = 1920, 1080, 30
PALETTE = {"bg": "#1A1410", "ink": "#F2E8D5", "accent": "#C45C26"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def _rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


_CJK_CHAR = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\u3040-\u30ff\uac00-\ud7af]")

_FONT_CANDIDATES = {
    "Darwin": ["/System/Library/Fonts/Supplemental/Arial Bold.ttf"],
    "Linux": ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "Windows": ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf"],
}

_CJK_FONT_CANDIDATES = {
    "Darwin": [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
    ],
    "Linux": [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    ],
    "Windows": [
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
    ],
}


def _font(size: int, text: str = ""):
    sys_name = platform.system()
    latin = _FONT_CANDIDATES.get(sys_name, [])
    cjk = _CJK_FONT_CANDIDATES.get(sys_name, [])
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


def _placeholder(label: str, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (W, H), _rgb(PALETTE["bg"]))
    draw = ImageDraw.Draw(img)
    draw.rectangle((80, H // 2 - 40, W - 80, H // 2 + 40), outline=_rgb(PALETTE["accent"]), width=3)
    text = label[:80]
    draw.text((100, H // 2 - 20), text, font=_font(36, text), fill=_rgb(PALETTE["ink"]))
    img.save(path, quality=90)
    return path


def _ken_burns(img_path: Path, duration: float, zoom_in: bool):
    import numpy as np
    from moviepy import VideoClip

    start_scale, end_scale = (1.0, 1.08) if zoom_in else (1.08, 1.0)
    max_scale = max(start_scale, end_scale)
    target_w = math.ceil(W * max_scale)
    target_h = math.ceil(H * max_scale)

    # Decode and cover-fit once per clip instead of re-opening the image every frame.
    with Image.open(img_path) as src:
        img = src.convert("RGB")
    src_ratio = img.width / max(1, img.height)
    dst_ratio = target_w / target_h
    if src_ratio >= dst_ratio:
        fit_h = target_h
        fit_w = max(target_w, round(target_h * src_ratio))
    else:
        fit_w = target_w
        fit_h = max(target_h, round(target_w / src_ratio))
    base = img.resize((fit_w, fit_h), Image.Resampling.LANCZOS)
    left0 = (fit_w - target_w) // 2
    top0 = (fit_h - target_h) // 2
    base = base.crop((left0, top0, left0 + target_w, top0 + target_h))

    def make_frame(t):
        progress = 0.0 if duration <= 0 else min(1.0, max(0.0, t / duration))
        scale = start_scale + (end_scale - start_scale) * progress
        crop_w = round(target_w / scale)
        crop_h = round(target_h / scale)
        cx = (target_w - crop_w) // 2
        cy = (target_h - crop_h) // 2
        frame = base.crop((cx, cy, cx + crop_w, cy + crop_h)).resize(
            (W, H), Image.Resampling.BILINEAR
        )
        return np.array(frame)

    return VideoClip(make_frame, duration=duration)


def _resolve_still(project: Path, scene: dict, manifest: dict | None, idx: int) -> Path:
    props = project / "public" / "props"
    if manifest:
        for a in manifest.get("assets") or []:
            scenes = a.get("scene_ids") or []
            if scene.get("id") in scenes or (not scenes and idx == 0):
                rel = a.get("path") or f"public/props/{a.get('filename')}"
                full = project / rel
                if full.is_file():
                    return full
                return _placeholder(str(a.get("filename") or scene.get("id")), props / f"_ph_{scene.get('id')}.jpg")
    # Fall back: first image in props matching scene id
    for ext in IMAGE_EXTS:
        cand = props / f"{scene.get('id')}{ext}"
        if cand.is_file():
            return cand
    files = sorted(p for p in props.glob("*") if p.suffix.lower() in IMAGE_EXTS)
    if idx < len(files):
        return files[idx]
    return _placeholder(str(scene.get("title") or scene.get("id") or f"scene {idx+1}"), props / f"_ph_{idx}.jpg")


def _vo_for_scene(project: Path, scene: dict) -> Path | None:
    audio = project / "public" / "audio"
    sid = scene.get("id") or ""
    for name in (f"{sid}.mp3", f"{sid}.wav", "voiceover.mp3", "narration.mp3"):
        p = audio / name
        if p.is_file():
            return p
    scenes_dir = audio / "scenes"
    if scenes_dir.is_dir():
        for p in scenes_dir.glob(f"{sid}.*"):
            if p.suffix.lower() in {".mp3", ".wav", ".m4a"}:
                return p
    return None


def _load_captions(vo_path: Path | None) -> list[dict]:
    """Remotion Caption shape: text, startMs, endMs."""
    if vo_path is None:
        return []
    cap = vo_path.parent / f"{vo_path.stem}.captions.json"
    if not cap.is_file():
        return []
    try:
        data = json.loads(cap.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def _join_phrase(tokens: list[str]) -> str:
    out = ""
    for tok in tokens:
        t = tok.strip()
        if not t:
            continue
        if not out:
            out = t
        elif _CJK_CHAR.search(out) or _CJK_CHAR.search(t):
            need_sp = (out[-1].isascii() and out[-1].isalnum()) or (t[0].isascii() and t[0].isalnum())
            out = f"{out} {t}" if need_sp else f"{out}{t}"
        else:
            out = f"{out} {t}"
    return out


def _phrase_at(captions: list[dict], t: float, window: int = 4) -> str:
    ms = t * 1000
    words = []
    for i, c in enumerate(captions):
        start = float(c.get("startMs") or 0)
        end = float(c.get("endMs") or start)
        if start <= ms <= end + 80:
            chunk = captions[max(0, i - 1) : i + window]
            words = [str(w.get("text") or "").strip() for w in chunk if w.get("text")]
            break
        if start > ms:
            break
    return _join_phrase(words)


def _caption_overlay(captions: list[dict], duration: float, cache_dir: Path):
    """Word-timed lower-third from whisper/scribe captions.json."""
    import numpy as np
    from moviepy import VideoClip

    cache_dir.mkdir(parents=True, exist_ok=True)
    sample = " ".join(str(c.get("text") or "") for c in captions[:8])
    font = _font(40, sample)

    def make_frame(t):
        phrase = _phrase_at(captions, t)
        img = Image.new("RGBA", (W, 140), (0, 0, 0, 0))
        if phrase:
            draw = ImageDraw.Draw(img)
            bbox = draw.textbbox((0, 0), phrase, font=font)
            tw = bbox[2] - bbox[0]
            pad = 28
            x0 = max(40, (W - tw) // 2 - pad)
            x1 = min(W - 40, x0 + tw + pad * 2)
            draw.rounded_rectangle((x0, 30, x1, 110), radius=16, fill=(*_rgb(PALETTE["bg"]), 200))
            draw.text(((W - tw) // 2, 48), phrase, font=font, fill=_rgb(PALETTE["ink"]))
        return np.array(img)

    return VideoClip(make_frame, duration=duration).with_position((0, H - 180))


def _scene_duration(scene: dict, default: float = 4.0) -> float:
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
    scenes = plan.get("scenes") or plan.get("shots") or []
    if not scenes:
        raise SystemExit("scene_plan has no scenes")

    manifest = None
    am = project / "artifacts" / "asset_manifest.json"
    if am.exists():
        manifest = json.loads(am.read_text(encoding="utf-8"))

    clips = []
    for i, scene in enumerate(scenes):
        if scene.get("id") in ("end", "end_card") or scene.get("type") == "end_card":
            continue
        dur = _scene_duration(scene, default=4.0)
        still = _resolve_still(project, scene, manifest, i)
        vo_path = _vo_for_scene(project, scene)
        captions = _load_captions(vo_path)
        audio = None
        if vo_path:
            audio = AudioFileClip(str(vo_path))
            # Prefer VO length when present before building Ken Burns clip.
            if audio.duration > 0.5:
                dur = max(dur, float(audio.duration) + 0.3)
        visual = _ken_burns(still, dur, zoom_in=(i % 2 == 0))
        if audio is not None and audio.duration > 0.5:
            visual = visual.with_audio(audio)
        elif audio is not None:
            audio.close()
        layers = [visual]
        # Lower-third title (static) when no word captions
        title = scene.get("title") or scene.get("on_screen") or ""
        if title and not captions:
            title_text = str(title)[:60]
            title_font = _font(42, title_text)
            title_png = project / "public" / "props" / f"_title_{i}.png"
            img = Image.new("RGBA", (W, 120), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            bbox = draw.textbbox((0, 0), title_text, font=title_font)
            tw = bbox[2] - bbox[0]
            draw.rectangle((60, 20, min(W - 60, 80 + tw + 20), 100), fill=(*_rgb(PALETTE["bg"]), 180))
            draw.text((80, 36), title_text, font=title_font, fill=_rgb(PALETTE["ink"]))
            img.save(title_png)
            layers.append(ImageClip(str(title_png)).with_duration(dur).with_position((0, H - 160)))
        if captions:
            layers.append(
                _caption_overlay(captions, dur, project / "public" / "props" / ".cap_cache")
            )
        if len(layers) > 1:
            visual = CompositeVideoClip(layers, size=(W, H))
        clips.append(visual.with_effects([vfx.FadeIn(0.25), vfx.FadeOut(0.25)]))

    final = concatenate_videoclips(clips, method="compose")
    out.parent.mkdir(parents=True, exist_ok=True)
    final.write_videofile(
        str(out),
        fps=FPS,
        codec="libx264",
        audio_codec="aac",
        logger=None,
    )
    print(f"wrote {out}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default=".", help="Project root")
    parser.add_argument("--out", default=None, help="Output mp4")
    args = parser.parse_args()
    project = Path(args.project).resolve()
    out = Path(args.out) if args.out else project / "out" / "storyfilm.mp4"
    build(project, out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
