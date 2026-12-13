#!/usr/bin/env python3
"""
Pre-render QC: catch the problems that otherwise show up in the final render.

Run it from a project directory before `npm run render` (or before build.py).
It checks, without changing anything:

  * assets    — media files referenced by the config that don't exist
                (Remotion fails the render on a 404 staticFile)
  * timing    — per-scene narration longer than its scene (cut off) or much
                shorter (dead air). Reuses sync_timing.py's config parsing.
  * pacing    — words-per-minute per scene, from the .txt next to each .mp3
                (same labels voiceover.py prints; see pacing.py)
  * loudness  — per-scene integrated LUFS + true peak via ffmpeg `loudnorm`:
                clipping risk, and scenes noticeably louder/quieter than the rest
  * render    — with --render, the finished video's loudness against the
                YouTube target (-14 LUFS integrated, -1 dBTP). Nothing in the
                Remotion templates normalises loudness, so check it here.
                A missing or silent audio track is an error.
  * frames    — with --render, what the picture does: stretches over 3s
                where nothing on screen changes (dead air for the eye), black
                gaps mid-video, and an empty first frame (the cover image on
                Shorts and Reels). Thresholds from motion-craft.md.
  * opening   — with --render, on a vertical or square video of 3 minutes or
                less: whether anything moves in the first 2s, how long the
                first shot runs, when the first sound comes, and how quiet
                the opening is against the rest. Warnings to weigh.
  * layout    — with --layout, the project is bundled and opened in a browser
                (tools/qc_layout.mjs) once a second: text off the canvas or
                clipped by its box, text that never reaches 2.6% of the short
                side (28px at 1080p), and contrast under WCAG AA, grouped by
                colour pair with a passing colour suggested. Text inside
                data-qc="product" (Stage's screen) is reported separately, as
                info: it is the product's own UI, not the video's choice.

`--fix` normalises loudness (and only loudness): out-of-range scene files are
rewritten in place with originals kept in `.qc-backup/`, and a render is
written to a new `<name>.loudnorm.mp4` with the video stream copied.

Understands Remotion projects (src/config/*-config.ts, audio in
public/audio/scenes), lecture projects (lecture.json and timeline.json),
howto projects (src/episode.ts and src/timing.json), and
concept-explainer-short projects (scenes.json, audio in audio/scenes).
For projects without a template it checks the narration, caption and cue
files it can find.

Usage:
    uv run tools/qc.py --project projects/my-video
    uv run tools/qc.py --project projects/my-video --render projects/my-video/out/video.mp4
    uv run tools/qc.py --project projects/my-video --fix
    uv run tools/qc.py --project projects/my-video --layout
    uv run tools/qc.py --project projects/my-video --json

Exit code: 0 when there are no errors (warnings allowed, unless --strict),
1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

from pacing import pace_label
from sync_timing import (
    detect_config_file,
    detect_template_type,
    get_audio_duration,
    match_audio_to_scenes,
    parse_scenes_from_config,
    scan_audio_files,
)
from win_encoding import ensure_utf8_output

MEDIA_EXTS = (
    ".mp3", ".wav", ".m4a", ".aac", ".ogg",
    ".mp4", ".mov", ".webm", ".mkv",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg",
)
# Remotion templates prefix config filenames with a folder at the call site
# (staticFile(`audio/${file}`), `demos/${videoFile}`, `images/${...}`), so a
# bare filename can legitimately live in any of these under public/.
PUBLIC_SUBDIRS = ("", "audio", "demos", "images", "videos", "video")
# Config keys the templates check with getStaticFiles() and skip when missing:
# the render succeeds, the file is just absent. Anything else 404s the render.
OPTIONAL_ASSET_KEYS = {"backgroundMusicFile", "chimeFile", "screenshotFile", "voiceoverFile"}
HOWTO_PHRASE_NAME = re.compile(r"^\d+[a-z]?_([a-z0-9-]+)$")
HOWTO_SCENE_SPEC = re.compile(
    r"\bid\s*:\s*['\"]([a-z0-9-]+)['\"]\s*,\s*kind\s*:\s*['\"]([a-z]+)['\"]"
)

DEAD_AIR_SECONDS = 3.0      # scene runs this much longer than its narration
YOUTUBE_LUFS = -14.0
YOUTUBE_TRUE_PEAK = -1.0
NORMALIZE_TRUE_PEAK = -2.0   # allow for AAC overshoot
RETRY_TRUE_PEAK = -3.0
SCENE_LUFS = -16.0          # leaves headroom for music + sfx in the mix
SCENE_TRUE_PEAK = 0.0       # stems are allowed near full scale; the render gets the -1 rule
SCENE_SPREAD_LU = 1.5       # scene this far from the median sounds uneven
FIX_TOLERANCE_LU = 1.0
MIN_LOUDNESS_SECONDS = 3.0  # loudnorm's integrated measure is unreliable below this

# Frame checks run on a small greyscale copy of the render, sampled at STILL_FPS.
FRAME_WIDTH = 320
STILL_FPS = 4
STILL_TILE = 20             # px at FRAME_WIDTH: a cursor or a talking-head PiP fills a tile
STILL_TILE_DIFF = 1.0       # mean abs change (0-255) in the busiest tile; encoder noise sits below
MAX_STILL_SECONDS = 3.0     # motion-craft.md: longer than this with nothing changing reads as a stall
STILL_END_GRACE = 3.0       # the closing card may hold
MOTION_MOVING_SECONDS = 3.0 # a region counts as moving after this much sustained change (longer than an entrance)...
MOTION_STOP_SECONDS = 2.0   # ...and as stopped dead after this much none: a clip that ended and froze
BLACK_MIN_SECONDS = 0.5     # a dip to black at a cut is a few frames; this is a gap
EMPTY_EDGE_FRACTION = 0.005 # under 0.5% edge pixels: background only, maybe a disclaimer line
# The opening of a short vertical video: a viewer in a feed decides in the first seconds.
SHORT_MAX_SECONDS = 180     # YouTube makes a vertical or square upload up to 3 minutes a Short
OPENING_SECONDS = 2.0       # something should move and something should sound inside this
OPENING_FPS = 10
OPENING_WINDOW = 12.0       # how far in to look for the first change of shot
OPENING_FIRST_SHOT = 5.0    # a first shot longer than this is a long time before the picture changes
OPENING_CUT_SHARE = 0.4     # a cut changes at least this share of the frame's tiles at once
OPENING_SILENCE_DB = -45    # below this the track is as good as silent
OPENING_QUIET_DB = 10       # an opening this far under the rest of the video is easy to miss on a phone

# --layout: text measured in the page itself (tools/qc_layout.mjs)
LAYOUT_EVERY = 1.0          # seconds between samples
TEXT_FLOOR = 0.026          # of the short side: 28px at 1080p, the smallest text a phone viewer reads
LAYOUT_PERSIST = 2          # consecutive samples before overflow counts; entrances and exits pass through
LAYOUT_EDGE_PX = 2
LAYOUT_ONE_LINE = 1.6      # a text box taller than this many times its font size has wrapped onto more lines
LAYOUT_OVERLAP = 0.25       # of the smaller line's height: two texts sharing more than this run into each other
IGNORED_REQUESTS = ("/events",)  # Remotion's studio event stream, absent from a bundle


# ─── Findings ────────────────────────────────────────────────

class Report:
    def __init__(self):
        self.findings: list[dict] = []
        self.data: dict = {}

    def add(self, level: str, check: str, message: str, **extra):
        self.findings.append({"level": level, "check": check, "message": message, **extra})

    def count(self, level: str) -> int:
        return sum(1 for f in self.findings if f["level"] == level)


# ─── Loudness ────────────────────────────────────────────────

def _num(value) -> float | None:
    try:
        v = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return v if math.isfinite(v) else None


def measure_loudness(path: Path, *, target: float = YOUTUBE_LUFS,
                     true_peak: float = NORMALIZE_TRUE_PEAK) -> dict | None:
    """Integrated LUFS, true peak and LRA via ffmpeg loudnorm's first pass."""
    try:
        r = subprocess.run(
            ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn",
             "-af", f"loudnorm=I={target}:TP={true_peak}:LRA=11:print_format=json", "-f", "null", "-"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr)
    if r.returncode or not m:
        return None
    try:
        raw = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    return {
        "lufs": _num(raw.get("input_i")),
        "true_peak": _num(raw.get("input_tp")),
        "lra": _num(raw.get("input_lra")),
        "thresh": _num(raw.get("input_thresh")),
        "offset": _num(raw.get("target_offset")),
        "_raw": raw,
    }


def measure_short_loudness(path: Path, duration: float) -> dict | None:
    """Loudness of a line too short for loudnorm's measure (a three word title): the file is read several times
    over, so the integrated measure has enough of it to work on. Marked `short`, so the fix uses one gain."""
    loops = max(1, math.ceil(2 * MIN_LOUDNESS_SECONDS / max(duration, 0.1)))
    try:
        r = subprocess.run(
            ["ffmpeg", "-hide_banner", "-nostats", "-stream_loop", str(loops), "-i", str(path), "-vn",
             "-af", "ebur128=peak=true", "-f", "null", "-"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    summary = r.stderr.rsplit("Summary:", 1)[-1] if "Summary:" in r.stderr else ""
    lufs = re.search(r"I:\s*(-?[\d.]+) LUFS", summary)
    peak = re.search(r"Peak:\s*(-?[\d.]+) dBFS", summary)
    value = _num(lufs.group(1)) if lufs else None
    if r.returncode or value is None or value <= -69:  # -70 is ebur128's reading for silence
        return None
    return {"lufs": value, "true_peak": _num(peak.group(1)) if peak else None, "short": True}


def gain_loudness(src: Path, dst: Path, target: float, true_peak: float, measured: dict) -> str | None:
    """One gain and a limiter at the ceiling, for a line measured by `measure_short_loudness`."""
    gain = target - measured["lufs"]
    af = f"volume={gain:.2f}dB,alimiter=limit={10 ** (true_peak / 20):.3f}:level=disabled"
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", af, "-ar", "48000"]
    if dst.suffix.lower() == ".mp3":
        cmd += ["-b:a", "192k"]
    try:
        r = subprocess.run(cmd + [str(dst)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=600)
    except (OSError, subprocess.TimeoutExpired) as error:
        return str(error)
    return r.stderr.strip()[-300:] or "ffmpeg failed" if r.returncode else None


def normalize_loudness(src: Path, dst: Path, target: float, true_peak: float,
                       measured: dict, video: bool = False) -> str | None:
    """Second loudnorm pass using the first pass's measurements. Returns an error or None."""
    raw = measured["_raw"]
    af = (
        f"loudnorm=I={target}:TP={true_peak}:LRA=11"
        f":measured_I={raw['input_i']}:measured_TP={raw['input_tp']}"
        f":measured_LRA={raw['input_lra']}:measured_thresh={raw['input_thresh']}"
        f":offset={raw['target_offset']}:linear=true"
    )
    # loudnorm resamples to 192 kHz internally; bring it back down.
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", af, "-ar", "48000"]
    if video:
        cmd += ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k"]
    elif dst.suffix.lower() == ".mp3":
        cmd += ["-b:a", "192k"]
    cmd.append(str(dst))
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=1200)
    except (OSError, subprocess.TimeoutExpired) as e:
        return str(e)
    if r.returncode:
        return r.stderr.strip()[-300:] or f"FFmpeg exited {r.returncode}"
    return None


# ─── Project loading ─────────────────────────────────────────

def _strip_comments(text: str) -> str:
    """Drop // and /* */ comments from TS source, leaving string contents alone."""
    out, i, n = [], 0, len(text)
    quote = None
    while i < n:
        c = text[i]
        if quote:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in "'\"`":
            quote = c
            out.append(c)
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        else:
            out.append(c)
        i += 1
    return "".join(out)


def referenced_media(ts_text: str) -> list[tuple[str | None, str]]:
    """(key, path) for every string literal in the (uncommented) source naming a media file."""
    refs = []
    for m in re.finditer(r"(?:(\w+)\s*:\s*)?['\"`]([^'\"`\n$]+)['\"`]", _strip_comments(ts_text)):
        value = m.group(2).strip()
        if value.lower().endswith(MEDIA_EXTS) and not re.match(r"^[a-z]+://", value):
            refs.append((m.group(1), value))
    return list(dict.fromkeys(refs))


def resolve_public(public_dir: Path, ref: str) -> Path | None:
    ref = ref.lstrip("/")
    for sub in PUBLIC_SUBDIRS:
        p = public_dir / sub / ref
        if p.exists():
            return p
    return None


def is_howto_project(project: Path) -> bool:
    return (project / "src" / "howto" / "timeline.ts").is_file() or (
        (project / "src" / "episode.ts").is_file()
        and (project / "src" / "howto" / "types.ts").is_file()
    )


def is_lecture_project(project: Path) -> bool:
    return (project / "lecture.json").is_file()


def _lecture_norm(text: str) -> list[str]:
    text = text.lower().replace("’", "'").replace("‘", "'")
    text = re.sub(r"[^a-z0-9']+", " ", text)
    return re.sub(r"(^| )'+|'+( |$)", r"\1\2", text).split()


def _lecture_public_path(project: Path, ref: str) -> Path | None:
    path = Path(ref)
    public = (project / "public").resolve()
    if path.is_absolute() or ".." in path.parts:
        return None
    resolved = (public / path).resolve()
    return resolved if resolved.is_relative_to(public) else None


def load_lecture_project(project: Path, report: Report) -> tuple[list[Path], dict[Path, str]]:
    """Validate lecture.json, its generated timeline, narration, captions and pane assets."""
    lecture_path = project / "lecture.json"
    timeline_path = project / "timeline.json"
    report.data["template_type"] = "lecture"
    report.data["config"] = str(lecture_path)

    try:
        lecture = json.loads(lecture_path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        report.add("error", "timing", f"lecture.json: could not read lecture data: {error}")
        return [], {}
    if not isinstance(lecture, dict):
        report.add("error", "timing", "lecture.json: expected an object")
        return [], {}

    lecture_fps = lecture.get("fps", 30)
    if type(lecture_fps) not in (int, float) or not math.isfinite(lecture_fps) or lecture_fps <= 0:
        report.add("error", "timing", "lecture.json: fps must be a positive number")
        lecture_fps = 30

    segments = lecture.get("segments")
    if not isinstance(segments, list) or not segments:
        report.add("error", "timing", "lecture.json: segments must be a non-empty array")
        segments = []
    segment_ids: list[str] = []
    for index, segment in enumerate(segments):
        if not isinstance(segment, dict):
            report.add("error", "timing", f"lecture.json: segments[{index}] must be an object")
            continue
        segment_id = segment.get("id")
        if not isinstance(segment_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", segment_id):
            report.add("error", "timing", f"lecture.json: segments[{index}].id must be a safe audio file stem")
            continue
        if segment_id in segment_ids:
            report.add("error", "timing", f"lecture.json: duplicate segment id {segment_id!r}")
            continue
        segment_ids.append(segment_id)
        for key in ("board", "acting", "windows", "closes"):
            if key in segment and not isinstance(segment[key], list):
                report.add("error", "timing", f"{segment_id}: {key} must be an array")

    try:
        timeline = json.loads(timeline_path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        report.add("error", "timing", "timeline.json: required lecture timeline not found; run tools/lecture.py timeline")
        timeline = None
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        report.add("error", "timing", f"timeline.json: could not read lecture timeline: {error}")
        timeline = None
    if not isinstance(timeline, dict):
        if timeline is not None:
            report.add("error", "timing", "timeline.json: expected an object")
        timeline = {}

    timeline_fps = timeline.get("fps")
    if type(timeline_fps) not in (int, float) or not math.isfinite(timeline_fps) or timeline_fps <= 0:
        report.add("error", "timing", "timeline.json: fps must be a positive number")
        timeline_fps = lecture_fps
    elif timeline_fps != lecture_fps:
        report.add("error", "timing", f"timeline.json: fps {timeline_fps:g} does not match lecture.json fps {lecture_fps:g}")

    timeline_segments = timeline.get("segments")
    if not isinstance(timeline_segments, list):
        report.add("error", "timing", "timeline.json: segments must be an array")
        timeline_segments = []
    timeline_by_id: dict[str, dict] = {}
    timeline_ids: list[str] = []
    for index, entry in enumerate(timeline_segments):
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            report.add("error", "timing", f"timeline.json: segments[{index}] needs a string id")
            continue
        segment_id = entry["id"]
        if segment_id in timeline_by_id:
            report.add("error", "timing", f"timeline.json: duplicate segment id {segment_id!r}")
            continue
        timeline_by_id[segment_id] = entry
        timeline_ids.append(segment_id)
    if timeline_ids != segment_ids:
        report.add("error", "timing", "timeline.json: segment ids or order do not match lecture.json")
    timeline_end = _num(timeline.get("end"))
    total_frames = timeline.get("totalFrames")
    if timeline_end is None or timeline_end <= 0 or type(total_frames) is not int or total_frames <= 0:
        report.add("error", "timing", "timeline.json: end and totalFrames must be positive")
    elif abs(total_frames - round(timeline_end * timeline_fps)) > 1:
        report.add("error", "timing", "timeline.json: totalFrames does not match end and fps")

    files: list[Path] = []
    narration: dict[Path, str] = {}
    captions_to_check: list[Path] = []
    media_durations: dict[Path, float | None] = {}
    expected_videos: set[str] = set()
    assets_checked = 0
    def check_public_ref(ref: object, context: str, *, video: bool = False) -> Path | None:
        nonlocal assets_checked
        if not isinstance(ref, str) or not ref.strip():
            report.add("error", "assets", f"{context}: expected a path under public/")
            return None
        path = _lecture_public_path(project, ref)
        if path is None:
            report.add("error", "assets", f"{context}: invalid public asset path {ref!r}")
            return None
        assets_checked += 1
        if not path.is_file():
            report.add("error", "assets", f"{ref}: referenced by {context}, not found under public/", file=ref)
            return None
        if video:
            expected_videos.add(ref)
            media_durations[path] = get_audio_duration(str(path))
            if media_durations[path] is None:
                report.add("error", "timing", f"{ref}: ffprobe could not read referenced pane video duration", file=ref)
        return path

    def check_board(items: object, context: str) -> None:
        if not isinstance(items, list):
            report.add("error", "assets", f"{context}: board must be an array")
            return
        for index, item in enumerate(items):
            if not isinstance(item, dict):
                report.add("error", "assets", f"{context}: board[{index}] must be an object")
                continue
            pane = item.get("pane")
            if pane is None:
                continue
            if not isinstance(pane, dict):
                report.add("error", "assets", f"{context}: board[{index}].pane must be an object")
                continue
            for kind in ("image", "video"):
                if kind in pane:
                    check_public_ref(pane[kind], f"{context} pane {kind}", video=kind == "video")

    audio_root = project / "public" / "audio" / "scenes"
    audio_ids = list(segment_ids)
    opening = lecture.get("opening")
    opening_voice_id = None
    if isinstance(opening, dict) and "voice" in opening:
        voice = opening["voice"]
        voice_id = voice.get("id") if isinstance(voice, dict) else None
        if not isinstance(voice_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", voice_id):
            report.add("error", "timing", 'lecture.json: opening.voice needs an audio file stem in "id"')
        else:
            opening_voice_id = voice_id
            if voice_id not in audio_ids:
                audio_ids.append(voice_id)
        if isinstance(voice, dict) and (
            type(voice.get("at", 0)) not in (int, float) or _num(voice.get("at", 0)) is None
        ):
            report.add("error", "timing", "lecture.json: opening.voice.at must be a number of seconds")
    elif opening is not None and opening is not False and opening is not True and not isinstance(opening, dict):
        report.add("error", "timing", 'lecture.json: opening must be an object, true, false or null')

    for segment in segments:
        if not isinstance(segment, dict):
            continue
        segment_id = segment.get("id")
        if isinstance(segment_id, str) and segment_id in segment_ids and "board" in segment:
            check_board(segment["board"], f"{segment_id}")

    shorts = lecture.get("shorts", [])
    if not isinstance(shorts, list):
        report.add("error", "timing", "lecture.json: shorts must be an array")
        shorts = []
    known_segments = set(segment_ids)
    for index, short in enumerate(shorts):
        if not isinstance(short, dict):
            report.add("error", "timing", f"lecture.json: shorts[{index}] must be an object")
            continue
        short_id = short.get("id")
        if not isinstance(short_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", short_id):
            report.add("error", "timing", f"lecture.json: shorts[{index}].id must be a safe identifier")
        short_segments = short.get("segments")
        if not isinstance(short_segments, list) or not short_segments:
            report.add("error", "timing", f"lecture.json: shorts[{index}].segments must be a non-empty array")
            continue
        if any(not isinstance(segment_id, str) or segment_id not in known_segments for segment_id in short_segments):
            report.add("error", "timing", f"lecture.json: shorts[{index}] references a segment not in lecture.json")
        board_overrides = short.get("board", {})
        if not isinstance(board_overrides, dict):
            report.add("error", "assets", f"lecture.json: shorts[{index}].board must be an object")
            continue
        for segment_id, items in board_overrides.items():
            if segment_id not in short_segments:
                report.add("error", "timing", f"shorts[{index}].board.{segment_id}: segment is not in this Short")
            check_board(items, f"shorts[{index}].board.{segment_id}")

    presenter = lecture.get("presenter")
    cast_ref = presenter.get("cast") if isinstance(presenter, dict) else None
    if not isinstance(cast_ref, str) or not cast_ref:
        report.add("warn", "assets", "lecture.json: presenter cast unavailable; optional Blender presenter checks skipped")
    else:
        assets_checked += 1
        cast_path = Path(cast_ref)
        cast_path = (project / cast_path).resolve() if not cast_path.is_absolute() and ".." not in cast_path.parts else None
        if cast_path is None or not cast_path.is_relative_to(project.resolve()) or not cast_path.is_file():
            report.add("warn", "assets", f"{cast_ref}: optional presenter cast not found; Blender clips cannot be generated")
        else:
            try:
                cast = json.loads(cast_path.read_text(encoding="utf-8-sig"))
                model = cast.get("model") if isinstance(cast, dict) else None
                if isinstance(model, str) and model:
                    assets_checked += 1
                    model_path = cast_path.parent / model
                    if not model_path.is_file():
                        report.add("warn", "assets", f"{model}: optional fitted presenter model not found beside {cast_ref}")
            except (OSError, UnicodeError, json.JSONDecodeError):
                report.add("warn", "assets", f"{cast_ref}: optional presenter cast is unreadable; Blender checks skipped")

    previous_segment_end = None
    for audio_id in audio_ids:
        audio = audio_root / f"{audio_id}.mp3"
        captions = audio_root / f"{audio_id}.captions.json"
        script = audio_root / f"{audio_id}.txt"
        if not audio.is_file():
            report.add("error", "assets", f"{audio.relative_to(project).as_posix()}: required lecture audio not found")
        else:
            files.append(audio)
        if not captions.is_file():
            report.add("error", "timing", f"{captions.relative_to(project).as_posix()}: required lecture captions not found")
        else:
            captions_to_check.append(captions)
        if not script.is_file():
            report.add("warn", "pacing", f"{script.relative_to(project).as_posix()}: narration text missing; pacing cannot be checked")
        else:
            try:
                script_text = script.read_text(encoding="utf-8-sig")
                if audio.is_file():
                    narration[audio] = script_text
            except (OSError, UnicodeError) as error:
                report.add("warn", "pacing", f"{script.relative_to(project).as_posix()}: could not read narration text: {error}")

        entry = timeline_by_id.get(audio_id)
        if audio_id == opening_voice_id and audio_id not in segment_ids:
            if captions.is_file() and audio in narration:
                try:
                    caption_data = json.loads(captions.read_text(encoding="utf-8-sig"))
                    if not isinstance(caption_data, list) or any(
                        not isinstance(caption, dict) or not isinstance(caption.get("text"), str)
                        for caption in caption_data
                    ):
                        raise ValueError("caption words need text")
                    if _lecture_norm(narration[audio]) != _lecture_norm(
                        " ".join(caption["text"] for caption in caption_data)
                    ):
                        report.add("error", "timing", f"{audio_id}: captions differ from narration text")
                except (OSError, UnicodeError, json.JSONDecodeError, TypeError, ValueError) as error:
                    report.add("error", "timing", f"{captions.relative_to(project).as_posix()}: {error}")
            continue
        if entry is None:
            continue
        start = _num(entry.get("start"))
        start_frame = entry.get("startFrame")
        duration = _num(entry.get("dur"))
        frames = entry.get("frames")
        if start is None or start < 0 or duration is None or duration <= 0:
            report.add("error", "timing", f"{audio_id}: timeline start must be nonnegative and dur must be positive")
            continue
        if type(start_frame) is not int or start_frame < 0 or type(frames) is not int or frames <= 0:
            report.add("error", "timing", f"{audio_id}: timeline startFrame and frames must be nonnegative/positive integers")
            continue
        if start_frame != round(start * timeline_fps):
            report.add("error", "timing", f"{audio_id}: startFrame does not match start and timeline fps")
        if abs(frames - math.ceil(duration * timeline_fps)) > 1:
            report.add("error", "timing", f"{audio_id}: frames do not match dur and timeline fps")
        if audio_id in segment_ids:
            if previous_segment_end is not None and start_frame < previous_segment_end:
                report.add("error", "timing", f"{audio_id}: timeline overlaps the preceding lecture segment")
            previous_segment_end = start_frame + frames
        if audio.is_file():
            measured = get_audio_duration(str(audio))
            if measured is None:
                report.add("error", "timing", f"{audio_id}.mp3: ffprobe could not read narration duration")
            else:
                if abs(duration - measured) > 1 / timeline_fps:
                    report.add("error", "timing", f"{audio_id}: timeline duration differs from narration audio")
                if abs(frames - math.ceil(measured * timeline_fps)) > 1:
                    report.add("error", "timing", f"{audio_id}: timeline frames differ from narration audio")

        words = entry.get("words")
        if not isinstance(words, list):
            report.add("error", "timing", f"{audio_id}: timeline words must be an array")
            continue
        if not captions.is_file():
            continue
        try:
            caption_data = json.loads(captions.read_text(encoding="utf-8-sig"))
            if not isinstance(caption_data, list):
                raise ValueError("expected an array of caption words")
            expected_words = []
            caption_text = []
            for caption in caption_data:
                if not isinstance(caption, dict) or not isinstance(caption.get("text"), str):
                    raise ValueError("caption words need text, startMs and endMs")
                start_ms, end_ms = caption.get("startMs"), caption.get("endMs")
                if type(start_ms) not in (int, float) or type(end_ms) not in (int, float) or not math.isfinite(start_ms) or not math.isfinite(end_ms):
                    raise ValueError("caption startMs and endMs must be finite numbers")
                if start_ms < 0 or end_ms < start_ms:
                    raise ValueError("caption times must be nonnegative and ordered")
                caption_text.append(caption["text"])
                for word in _lecture_norm(caption["text"]):
                    expected_words.append({
                        "w": word,
                        "f": start_frame + round(start_ms * timeline_fps / 1000),
                        "e": start_frame + round(end_ms * timeline_fps / 1000),
                    })
            if words != expected_words:
                report.add("error", "timing", f"{audio_id}: timeline words differ from captions; rerun tools/lecture.py timeline")
            script_text = narration.get(audio)
            if script_text is not None and _lecture_norm(script_text) != _lecture_norm(" ".join(caption_text)):
                report.add("error", "timing", f"{audio_id}: captions differ from narration text")
        except (OSError, UnicodeError, json.JSONDecodeError, TypeError, ValueError) as error:
            report.add("error", "timing", f"{captions.relative_to(project).as_posix()}: {error}")

    if opening_voice_id:
        opening_timeline = timeline.get("opening")
        voice_timeline = opening_timeline.get("voice") if isinstance(opening_timeline, dict) else None
        if not isinstance(voice_timeline, dict) or voice_timeline.get("id") != opening_voice_id:
            report.add("error", "timing", "timeline.json: opening voice does not match lecture.json")
        else:
            voice_at = _num(voice_timeline.get("at"))
            voice_start = voice_timeline.get("startFrame")
            voice_dur = _num(voice_timeline.get("dur"))
            voice_frames = voice_timeline.get("frames")
            source_voice = opening["voice"]
            configured_at = _num(source_voice.get("at")) if "at" in source_voice else None
            if configured_at is not None and voice_at != configured_at:
                report.add("error", "timing", "timeline.json: opening voice start does not match lecture.json")
            if (voice_at is None or voice_at < 0 or type(voice_start) is not int or voice_start < 0
                    or type(voice_frames) is not int or voice_frames <= 0):
                report.add("error", "timing", "timeline.json: opening voice needs valid at, startFrame and frames")
            elif voice_start != round(voice_at * timeline_fps):
                report.add("error", "timing", "timeline.json: opening voice startFrame does not match its start")
            voice_audio = audio_root / f"{opening_voice_id}.mp3"
            measured_voice = get_audio_duration(str(voice_audio)) if voice_audio.is_file() else None
            if voice_audio.is_file() and measured_voice is None:
                report.add("error", "timing", "timeline.json: ffprobe could not read opening voice duration")
            elif measured_voice is not None:
                if voice_dur is None or voice_dur <= 0 or abs(voice_dur - measured_voice) > 1 / timeline_fps:
                    report.add("error", "timing", "timeline.json: opening voice duration differs from narration audio")
                if type(voice_frames) is int and abs(voice_frames - math.ceil(measured_voice * timeline_fps)) > 1:
                    report.add("error", "timing", "timeline.json: opening voice frames differ from narration audio")
                first_segment = timeline_by_id.get(segment_ids[0]) if segment_ids else None
                first_start = _num(first_segment.get("start")) if isinstance(first_segment, dict) else None
                if voice_at is not None and first_start is not None and voice_at + measured_voice > first_start - 0.2:
                    report.add("error", "timing", "timeline.json: opening voice does not finish before the first segment")

    timeline_videos = timeline.get("videos", {})
    if not isinstance(timeline_videos, dict):
        report.add("error", "timing", "timeline.json: videos must be an object")
        timeline_videos = {}
    for ref in sorted(expected_videos):
        path = _lecture_public_path(project, ref)
        if path is None or not path.is_file():
            continue
        video_frames = timeline_videos.get(ref)
        if type(video_frames) is not int or video_frames <= 0:
            report.add("error", "timing", f"{ref}: referenced pane video is missing a positive timeline.videos entry")
            continue
        duration = media_durations.get(path)
        if duration is not None and math.floor(duration * timeline_fps) != video_frames:
            report.add("error", "timing", f"{ref}: timeline video frames differ from the referenced clip duration")

    timing_files = [path for path in [timeline_path, *captions_to_check] if path.is_file()]
    for ref in sorted(expected_videos):
        video_path = _lecture_public_path(project, ref)
        if video_path is None or not video_path.is_file():
            continue
        events_path = video_path.with_suffix(".events.json")
        if events_path.is_file():
            timing_files.append(events_path)
            duration = media_durations.get(video_path)
            if duration is not None:
                try:
                    events = json.loads(events_path.read_text(encoding="utf-8-sig"))
                    if isinstance(events, list):
                        for event in events:
                            at = _num(event.get("at")) if isinstance(event, dict) else None
                            if at is not None and at > duration + 0.1:
                                report.add("error", "timing", f"{events_path.relative_to(project).as_posix()}: event at {at:g}s exceeds the clip duration")
                except (OSError, UnicodeError, json.JSONDecodeError):
                    pass
    check_standalone_timings(timing_files, files, project, report)
    report.data["lecture_segments_checked"] = len(segment_ids)
    report.data["scenes_timed"] = sum(1 for segment_id in segment_ids if segment_id in timeline_by_id)
    report.data["audio_files_checked"] = len(set(files))
    report.data["assets_checked"] = assets_checked
    return sorted(set(files)), narration


def _ts_object_end(source: str, opening: int) -> int | None:
    depth = 0
    quote = None
    i = opening
    while i < len(source):
        char = source[i]
        if quote:
            if char == "\\":
                i += 2
                continue
            if char == quote:
                quote = None
        elif char in "'\"`":
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return None


def _ts_top_level_string(source: str, name: str) -> str | None:
    depth = 0
    quote = None
    i = 0
    while i < len(source):
        char = source[i]
        if quote:
            if char == "\\":
                i += 2
                continue
            if char == quote:
                quote = None
        elif char in "'\"`":
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        elif depth == 1:
            match = re.match(r"\b" + re.escape(name) + r"\s*:\s*['\"]([^'\"]+)['\"]", source[i:])
            if match:
                return match.group(1)
        i += 1
    return None


def _howto_episode_specs(source: str) -> list[tuple[str, str | None, dict[str, str]]]:
    """Extract static Episode objects and their scene ids without evaluating TypeScript."""
    clean = _strip_comments(source)
    declared: dict[str, tuple[str | None, dict[str, str]]] = {}
    declaration = re.compile(r"(?:export\s+)?const\s+(\w+)\s*:\s*Episode\s*=\s*\{")
    for match in declaration.finditer(clean):
        start = match.end() - 1
        end = _ts_object_end(clean, start)
        if end is None:
            continue
        body = clean[start:end]
        declared[match.group(1)] = (
            _ts_top_level_string(body, "id"),
            dict(HOWTO_SCENE_SPEC.findall(body)),
        )

    active = re.search(r"\bEPISODES\s*:\s*Episode\[\]\s*=\s*\[([^\]]*)\]", clean)
    names = re.findall(r"\b[A-Za-z_$][\w$]*\b", active.group(1)) if active else (
        ["EPISODE"] if "EPISODE" in declared else list(declared)
    )
    episodes = []
    for name in names:
        if name not in declared:
            continue
        episode_id, scenes = declared[name]
        episodes.append((name, episode_id, scenes))
    return episodes


def _howto_media_refs(source: str) -> list[tuple[str | None, str]]:
    """Include numeric-array template paths such as `images/img-${i}.jpg`."""
    refs = referenced_media(source)
    clean = _strip_comments(source)
    mapped = re.compile(
        r"\[([\d,\s]+)\]\s*\.map\(\s*\(?\s*(\w+)\s*\)?\s*=>\s*`([^`]+)`"
    )
    for match in mapped.finditer(clean):
        variable = match.group(2)
        template = match.group(3)
        for value in re.findall(r"\d+", match.group(1)):
            ref = re.sub(r"\$\{\s*" + re.escape(variable) + r"\s*\}", value, template)
            if ref != template and ref.lower().endswith(MEDIA_EXTS):
                refs.append((None, ref))
    return list(dict.fromkeys(refs))


def load_howto_project(project: Path, report: Report) -> list[Path]:
    """Validate howto's episode, frame timing, phrase files, captions and referenced assets."""
    episode_path = project / "src" / "episode.ts"
    timing_path = project / "src" / "timing.json"
    audio_root = project / "public" / "audio" / "scenes"
    report.data["template_type"] = "howto"
    report.data["config"] = str(episode_path)

    if not episode_path.is_file():
        report.add("error", "assets", "src/episode.ts: required howto episode source not found")
        episode_text = ""
    else:
        episode_text = episode_path.read_text(encoding="utf-8-sig")

    source_episodes = _howto_episode_specs(episode_text)
    if not source_episodes:
        report.add("error", "timing", "src/episode.ts: no static Episode objects found")
    scene_kinds = {
        scene_id: kind
        for _, _, episode_scenes in source_episodes
        for scene_id, kind in episode_scenes.items()
    }
    expected_scenes = set(scene_kinds)
    if not expected_scenes:
        report.add("error", "timing", "src/episode.ts: no static scene ids found to compare with timing.json")

    asset_sources = sorted(
        (p for p in (project / "src").rglob("*") if p.suffix in (".ts", ".tsx")),
        key=lambda path: path.as_posix(),
    )
    asset_sources += [project / "src" / "ident.json"]
    refs: dict[str, tuple[str | None, Path]] = {}
    assets_checked = 0
    for source in asset_sources:
        if not source.is_file():
            continue
        text = source.read_text(encoding="utf-8-sig")
        found = _howto_media_refs(text)
        if source.name == "theme.ts":
            found += [
                (None, match.group(1))
                for match in re.finditer(
                    r"staticFile\(\s*['\"`]([^'\"`]+\.woff2)['\"`]\s*\)", _strip_comments(text)
                )
            ]
        for key, ref in found:
            refs.setdefault(ref, (key, source))

    public_dir = project / "public"
    for ref, (_, source) in refs.items():
        assets_checked += 1
        if resolve_public(public_dir, ref):
            continue
        level = "warn" if ref.lower().endswith(".woff2") else "error"
        detail = "font loading falls back when a bundled font is unavailable" if level == "warn" else (
            f"referenced in {source.relative_to(project).as_posix()}, not found under public/"
        )
        report.add(level, "assets", f"{ref}: {detail}", file=ref)

    if re.search(r"\bsounds\s*:\s*false\b", _strip_comments(episode_text)) is None:
        used_sfx = set()
        if any(kind in ("ledger", "bars", "split") for kind in scene_kinds.values()):
            used_sfx.add("tick")
        if "figure" in scene_kinds.values() or re.search(
            r"\b(?:ask|limit|countAt)\s*:", _strip_comments(episode_text)
        ):
            used_sfx.add("land")
        if "screen" in scene_kinds.values():
            used_sfx.add("click")
        for name in sorted(used_sfx):
            assets_checked += 1
            ref = f"audio/sfx/{name}.wav"
            if not (public_dir / ref).is_file():
                report.add("error", "assets", f"{ref}: required by howto scene sounds, not found under public/",
                           file=ref)
    report.data["assets_checked"] = assets_checked

    timing_loaded = False
    try:
        timing = json.loads(timing_path.read_text(encoding="utf-8-sig"))
        timing_loaded = True
    except FileNotFoundError:
        report.add("error", "timing", "src/timing.json: required howto word timing not found")
        timing = None
    except (OSError, json.JSONDecodeError) as error:
        report.add("error", "timing", f"src/timing.json: could not read timing data: {error}")
        timing = None

    files: list[Path] = []
    caption_paths: list[Path] = []
    expected_audio: set[Path] = set()
    checked_scenes = 0
    if not isinstance(timing, dict):
        timing = {}
    fps = timing.get("fps")
    valid_fps = type(fps) in (int, float) and math.isfinite(fps) and fps > 0
    if not valid_fps:
        report.add("error", "timing", "src/timing.json: fps must be a positive number")
        fps = 30
    elif fps != 30:
        report.add("error", "timing", f"src/timing.json: howto timing must use 30 fps, got {fps:g}")

    scenes = timing.get("scenes")
    episodes = timing.get("episodes", {})
    if not isinstance(scenes, dict):
        report.add("error", "timing", "src/timing.json: scenes must be an object")
        scenes = {}
    if not isinstance(episodes, dict):
        report.add("error", "timing", "src/timing.json: episodes must be an object")
        episodes = {}

    timing_groups: dict[str, dict] = {"": scenes}
    groups: list[tuple[str, Path, dict]] = [("default episode", audio_root, scenes)]
    for episode_id, episode_data in episodes.items():
        if not isinstance(episode_id, str) or not re.fullmatch(r"[a-z0-9-]+", episode_id):
            report.add("error", "timing", f"src/timing.json: invalid episode id {episode_id!r}")
            continue
        episode_scenes = episode_data.get("scenes") if isinstance(episode_data, dict) else None
        if not isinstance(episode_scenes, dict):
            report.add("error", "timing", f"src/timing.json: episodes.{episode_id}.scenes must be an object")
            continue
        timing_groups[episode_id] = episode_scenes
        groups.append((f"episode {episode_id}", audio_root / episode_id, episode_scenes))

    source_groups: dict[str, dict[str, str]] = {}
    for name, episode_id, episode_scenes in source_episodes:
        group_id = episode_id or ""
        if group_id in source_groups:
            report.add("error", "timing", f"src/episode.ts: duplicate episode id {episode_id!r}")
        source_groups[group_id] = episode_scenes
        if not episode_id and len(source_episodes) > 1:
            report.add("error", "timing", f"{name}: multi-episode projects need an id for each Episode")
    for episode_id, episode_scenes in source_groups.items():
        if episode_id not in timing_groups:
            report.add("error", "timing", f"{episode_id or 'default episode'}: no matching timing scene group")
            timing_scene_ids = set()
        else:
            timing_scene_ids = set(timing_groups[episode_id])
        for scene_id in sorted(set(episode_scenes) - timing_scene_ids):
            report.add("error", "timing", f"{episode_id or 'default episode'} {scene_id}: episode scene has no timing entry")
        for scene_id in sorted(timing_scene_ids - set(episode_scenes) - {"open", "close"}):
            report.add("error", "timing", f"{episode_id or 'default episode'} {scene_id}: timing scene is not declared in src/episode.ts")
    for episode_id, timing_scene_map in timing_groups.items():
        if episode_id not in source_groups and timing_scene_map:
            report.add("error", "timing",
                       f"{episode_id or 'default episode'}: timing data has no matching Episode in src/episode.ts")

    for group_name, phrase_dir, scene_map in groups:
        if not isinstance(scene_map, dict):
            report.add("error", "timing", f"{group_name}: scene timings must be an object")
            continue
        for scene_id, scene_data in scene_map.items():
            if not isinstance(scene_id, str) or not re.fullmatch(r"[a-z0-9-]+", scene_id):
                report.add("error", "timing", f"{group_name}: invalid scene id {scene_id!r}")
                continue
            if not isinstance(scene_data, dict):
                report.add("error", "timing", f"{scene_id}: timing entry must be an object")
                continue
            scene_frames = scene_data.get("frames")
            phrases = scene_data.get("phrases")
            if type(scene_frames) is not int or scene_frames <= 0:
                report.add("error", "timing", f"{scene_id}: frames must be a positive integer")
                continue
            if not isinstance(phrases, list) or not phrases:
                report.add("error", "timing", f"{scene_id}: timing entry needs at least one phrase")
                continue
            checked_scenes += 1
            previous_end = -1
            last_end = 0
            seen_names: set[str] = set()
            ordered_names: list[str] = []
            for phrase in phrases:
                if not isinstance(phrase, dict):
                    report.add("error", "timing", f"{scene_id}: phrase entry must be an object")
                    continue
                name = phrase.get("file")
                name_match = HOWTO_PHRASE_NAME.fullmatch(name) if isinstance(name, str) else None
                if not name_match:
                    report.add("error", "timing", f"{scene_id}: invalid phrase filename {name!r}")
                    continue
                if name in seen_names:
                    report.add("error", "timing", f"{scene_id}: duplicate phrase {name}")
                    continue
                seen_names.add(name)
                ordered_names.append(name)
                if name_match.group(1) != scene_id:
                    report.add("error", "timing", f"{name}: phrase filename does not match scene {scene_id}")
                at, phrase_frames = phrase.get("at"), phrase.get("frames")
                if type(at) is not int or at < 0 or type(phrase_frames) is not int or phrase_frames <= 0:
                    report.add("error", "timing", f"{name}: at and frames must be nonnegative/positive integers")
                    continue
                if at < previous_end:
                    report.add("error", "timing", f"{name}: phrase overlaps the preceding phrase in {scene_id}")
                previous_end = at + phrase_frames
                last_end = max(last_end, previous_end)

                audio = phrase_dir / f"{name}.mp3"
                captions = phrase_dir / f"{name}.captions.json"
                script = phrase_dir / f"{name}.txt"
                expected_audio.add(audio)
                if not audio.is_file():
                    report.add("error", "assets", f"{audio.relative_to(project).as_posix()}: required phrase audio not found")
                else:
                    files.append(audio)
                    duration = get_audio_duration(str(audio))
                    if duration is None:
                        report.add("error", "timing", f"{name}.mp3: could not read phrase audio duration")
                    elif abs(round(duration * fps) - phrase_frames) > 1:
                        report.add("error", "timing",
                                   f"{name}.mp3: audio is {round(duration * fps)} frames but timing.json says {phrase_frames}",
                                   file=name)
                if not captions.is_file():
                    report.add("error", "timing", f"{captions.relative_to(project).as_posix()}: required phrase captions not found")
                else:
                    caption_paths.append(captions)
                    caption_data = None
                    try:
                        caption_data = json.loads(captions.read_text(encoding="utf-8-sig"))
                        timing_words = phrase.get("words")
                        if not isinstance(caption_data, list) or not isinstance(timing_words, list):
                            raise ValueError("captions and timing words must be arrays")
                        caption_words = []
                        for word in caption_data:
                            if not isinstance(word, dict) or not isinstance(word.get("text"), str):
                                raise ValueError("caption words need text, startMs and endMs")
                            caption_words.append({key: word[key] for key in ("text", "startMs", "endMs")})
                        if caption_words != timing_words:
                            report.add("error", "timing", f"{name}: captions differ from src/timing.json; rerun scripts/timing.py",
                                       file=name)
                    except (OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
                        report.add("error", "timing", f"{captions.name}: {error}", file=captions.name)
                    if script.is_file():
                        try:
                            script_text = script.read_text(encoding="utf-8-sig")
                        except (OSError, UnicodeError) as error:
                            report.add("warn", "pacing", f"{script.name}: could not read narration text: {error}",
                                       file=name)
                        else:
                            if isinstance(caption_data, list):
                                script_text_flat = "".join(char.casefold() for char in script_text if char.isalnum())
                                caption_text_flat = "".join(
                                    char.casefold()
                                    for word in caption_data
                                    if isinstance(word, dict) and isinstance(word.get("text"), str)
                                    for char in word["text"]
                                    if char.isalnum()
                                )
                                if script_text_flat != caption_text_flat:
                                    report.add("error", "timing",
                                               f"{name}: caption words differ from phrase narration text",
                                               file=name)
                if not script.is_file():
                    report.add("warn", "pacing", f"{name}.txt: narration text missing; phrase pacing cannot be checked",
                               file=name)
            if ordered_names != sorted(ordered_names):
                report.add("error", "timing", f"{scene_id}: phrases are not in filename order")
            if last_end > scene_frames:
                report.add("error", "timing",
                           f"{scene_id}: phrases end at frame {last_end}, after the scene's {scene_frames} frames")

    actual_audio = set(audio_root.rglob("*.mp3")) if audio_root.is_dir() else set()
    for audio in sorted(actual_audio - expected_audio):
        report.add("error", "timing",
                   f"{audio.relative_to(project).as_posix()}: phrase audio is not listed in src/timing.json",
                   file=audio.name)
    actual_captions = set(audio_root.rglob("*.captions.json")) if audio_root.is_dir() else set()
    for captions in sorted(actual_captions):
        matching_audio = Path(str(captions)[:-len(".captions.json")] + ".mp3")
        if matching_audio not in actual_audio:
            report.add("error", "timing",
                       f"{captions.relative_to(project).as_posix()}: captions have no matching phrase audio",
                       file=captions.name)
    checked_captions = 0
    if caption_paths:
        check_standalone_timings(caption_paths, files, project, report)
        checked_captions = report.data.get("timing_files_checked", 0)
    report.data["timing_files_checked"] = checked_captions + int(timing_loaded)
    report.data["scenes_timed"] = checked_scenes
    report.data["howto_phrases_checked"] = len(expected_audio)
    report.data["audio_files_checked"] = len(files)
    return sorted(set(files))


def load_remotion(project: Path, report: Report, config_override: str | None):
    """Returns (audio_dir, [{label, audio_path, config_seconds}]) for a Remotion project."""
    config_path = Path(config_override) if config_override else detect_config_file(project)
    if not config_path or not config_path.exists():
        return None
    config_text = config_path.read_text(encoding="utf-8")
    template_type = detect_template_type(config_text, config_path)
    report.data["config"] = str(config_path)
    report.data["template_type"] = template_type

    # Assets: the scene config plus brand.ts (logos)
    public_dir = project / "public"
    sources = [config_path] + [p for p in [config_path.parent / "brand.ts"] if p.exists()]
    checked = 0
    for src in sources:
        for key, ref in referenced_media(src.read_text(encoding="utf-8")):
            checked += 1
            if resolve_public(public_dir, ref):
                continue
            if key in OPTIONAL_ASSET_KEYS:
                report.add("warn", "assets", f"{ref} ({key}): not found under public/; the template "
                           "skips it, so the render will be without it", file=ref)
            else:
                report.add("error", "assets", f"{ref}: referenced in {src.name}, not found under public/",
                           file=ref)
    report.data["assets_checked"] = checked

    audio_dir = public_dir / "audio" / "scenes"
    scenes = parse_scenes_from_config(config_text, template_type)
    if not audio_dir.is_dir() or not scenes:
        return audio_dir, []

    matches = match_audio_to_scenes(scan_audio_files(audio_dir), scenes)
    # When the config names its audio, trust only those pairings — index/name
    # guessing pairs a silent credits scene with whatever file shares its number.
    explicit = any(s.get("audioFile") for s in scenes)
    timed = []
    for m in matches:
        if not m["audio"] or (explicit and m["match_method"] != "audioFile"):
            continue
        timed.append({
            "label": f"{m['scene_index'] + 1:02d} {m['scene'].get('type', 'scene')}",
            "audio_path": Path(m["audio"]["path"]),
            "audio_seconds": m["audio"]["duration_seconds"],
            "config_seconds": m["scene"].get("durationSeconds"),
        })
    return audio_dir, timed


def load_scenes_json(project: Path, report: Report):
    """concept-explainer-short: scenes.json + config.json, audio-anchored (no timing check).

    Returns (audio_dir, timed, narration) where narration maps each scene's mp3 to its text.
    """
    data = json.loads((project / "scenes.json").read_text(encoding="utf-8"))
    report.data["config"] = str(project / "scenes.json")
    report.data["template_type"] = "concept-explainer-short"
    refs = [s["asset"] for s in data.get("scenes", []) if s.get("asset")]
    cfg_path = project / "config.json"
    if cfg_path.exists():
        music = json.loads(cfg_path.read_text(encoding="utf-8")).get("music", {}).get("file")
        if music:
            refs.append(music)
    for ref in refs:
        if not (project / ref).exists():
            # build.py renders a placeholder card for a missing visual, so it won't crash
            report.add("warn", "assets", f"{ref}: not found (build.py will render a placeholder)", file=ref)
    report.data["assets_checked"] = len(refs)
    # gen_vo.py passes the narration inline, so the text lives here, not in .txt files
    audio_dir = project / "audio" / "scenes"
    narration = {audio_dir / f"{s['id']}_{s['slug']}.mp3": s.get("text", "")
                 for s in data.get("scenes", []) if s.get("id") and s.get("slug")}
    return audio_dir, [], narration


def _project_runtime(project: Path) -> str | None:
    pj = project / "project.json"
    if not pj.is_file():
        return None
    try:
        return json.loads(pj.read_text(encoding="utf-8-sig")).get("render_runtime")
    except (OSError, ValueError):
        return None


def _script_sections(project: Path) -> list[tuple[str, str]]:
    """Extract (heading, body) pairs from VOICEOVER-SCRIPT.md for scene pacing."""
    path = project / "VOICEOVER-SCRIPT.md"
    if not path.is_file():
        return []
    sections: list[tuple[str, str]] = []
    heading: str | None = None
    buf: list[str] = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("## "):
            if heading is not None:
                sections.append((heading, "\n".join(buf).strip()))
            heading = line[3:].strip()
            buf = []
        elif heading is not None and not line.startswith("#"):
            buf.append(line)
    if heading is not None:
        sections.append((heading, "\n".join(buf).strip()))
    return sections


def load_scene_plan(project: Path, report: Report):
    """artifacts/scene_plan.json projects (ffmpeg / documentary / whiteboard)."""
    plan_path = project / "artifacts" / "scene_plan.json"
    data = json.loads(plan_path.read_text(encoding="utf-8-sig"))
    report.data["config"] = str(plan_path)
    report.data["template_type"] = "scene_plan"

    pj_path = project / "project.json"
    vo_deferred = False
    if pj_path.is_file():
        try:
            pj = json.loads(pj_path.read_text(encoding="utf-8-sig"))
            vo_deferred = str(((pj.get("audio") or {}).get("voiceover") or {}).get("status") or "").lower() == "deferred"
        except (OSError, ValueError):
            pass

    scenes = data.get("scenes") or []
    sections = _script_sections(project)
    audio_dir = project / "public" / "audio"
    checked = 0
    timed: list[dict] = []
    files: list[Path] = []
    seen_files: set[Path] = set()
    narration: dict[Path, str] = {}

    for idx, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            continue
        sid = str(scene.get("id") or f"s{idx + 1}")
        is_end = sid in ("end", "end_card") or scene.get("type") == "end_card"

        for key in ("visual", "overlay", "vo"):
            ref = scene.get(key)
            if not ref or not isinstance(ref, str):
                continue
            if is_end and key == "visual" and "/" not in ref and "." not in ref:
                continue
            checked += 1
            if not (project / ref).exists():
                report.add("error", "assets", f"{ref}: referenced in scene_plan.json ({sid}), not found", file=ref)

        vo_path: Path | None = None
        if isinstance(scene.get("vo"), str) and (project / scene["vo"]).is_file():
            vo_path = project / scene["vo"]
        else:
            for base in (audio_dir, audio_dir / "scenes"):
                for ext in (".mp3", ".wav", ".m4a"):
                    cand = base / f"{sid}{ext}"
                    if cand.is_file():
                        vo_path = cand
                        break
                if vo_path is not None:
                    break

        if vo_path is not None and not is_end:
            if vo_path not in seen_files:
                seen_files.add(vo_path)
                files.append(vo_path)
            dur = scene.get("duration_sec") or scene.get("duration")
            if dur is None and "start_sec" in scene and "end_sec" in scene:
                dur = float(scene["end_sec"]) - float(scene["start_sec"])
            if not vo_deferred and dur is not None:
                timed.append({
                    "label": f"{idx + 1:02d} {sid}",
                    "audio_path": vo_path,
                    "audio_seconds": get_audio_duration(str(vo_path)),
                    "config_seconds": float(dur),
                })
            if not vo_path.with_suffix(".txt").is_file() and idx < len(sections):
                # Match VO script section by index when sections align with scenes
                body = sections[idx][1]
                if body:
                    narration[vo_path] = body

    report.data["assets_checked"] = checked
    if vo_deferred:
        report.add("info", "timing", "scene_plan VO timing check skipped (voiceover deferred)")
    return audio_dir, timed, narration, files


# ─── Checks ──────────────────────────────────────────────────

def check_timing(timed: list[dict], report: Report):
    for t in timed:
        audio, scene = t["audio_seconds"], t["config_seconds"]
        if audio is None or scene is None:
            continue
        if audio > scene:
            report.add("error", "timing",
                       f"{t['label']}: narration {audio:.1f}s > scene {scene:.1f}s, will be cut off",
                       file=t["audio_path"].name)
        elif scene - audio > DEAD_AIR_SECONDS:
            report.add("warn", "timing",
                       f"{t['label']}: scene {scene:.1f}s, narration {audio:.1f}s, "
                       f"{scene - audio:.1f}s of trailing silence",
                       file=t["audio_path"].name)
    report.data["scenes_timed"] = len(timed)


def scene_audio_files(audio_dir: Path, timed: list[dict]) -> list[Path]:
    """The scene VO files in play: the config's own when known, else everything in the dir."""
    if timed:
        return [t["audio_path"] for t in timed]
    if not audio_dir.is_dir():
        return []
    return sorted(p for p in audio_dir.iterdir() if p.is_file() and p.suffix.lower() in (".mp3", ".wav", ".m4a"))


def standalone_files(project: Path) -> tuple[list[Path], list[Path]]:
    """Look in common media locations without walking dependencies or build caches."""
    audio_dirs = [project, project / "audio", project / "public/audio", project / "narration"]
    audio_dirs += [p for root in audio_dirs[1:] for folder in ("scenes", "phrases", "narration")
                   if (p := root / folder).is_dir()]
    # Phrase packs can group audio by scene.
    audio_dirs += [p for root in audio_dirs if root.name in ("scenes", "phrases", "narration")
                   for p in root.glob("**/*") if p.is_dir() and not p.name.startswith(".")
                   and not any(part.startswith(".") for part in p.relative_to(root).parts)]
    audio = sorted({p for d in audio_dirs for p in scene_audio_files(d, []) if p.resolve().is_relative_to(project)})
    timing_dirs = set(audio_dirs) | {project / d for d in ("captions", "events", "out")}
    timing = sorted({p for d in timing_dirs for pattern in ("*.captions.json", "*.events.json", "sync-cues.json",
                                                           "cues.json", "timeline.json")
                     for p in d.glob(pattern) if p.is_file() and p.resolve().is_relative_to(project)})
    return audio, timing


def time_value(value) -> float:
    seconds = _num(value) if type(value) in (int, float) else None
    if seconds is None or seconds < 0:
        raise ValueError("expected a finite, nonnegative time")
    return seconds


def check_standalone_timings(timing: list[Path], audio: list[Path], project: Path, report: Report) -> None:
    caption_audio: dict[str, list[Path]] = defaultdict(list)
    for clip in audio:
        caption_audio[clip.with_suffix(".captions.json").name].append(clip)
    checked = 0
    for path in timing:
        name = path.relative_to(project).as_posix()
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if path.name == "timeline.json":
                if not isinstance(data, dict) or not isinstance(data.get("segments"), list):
                    report.add("info", "timing", f"{name}: skipped an unrecognised timeline format", file=name)
                    continue
                end = time_value(data["end"]) if "end" in data else None
                for segment in data["segments"]:
                    start, duration = time_value(segment["start"]), time_value(segment["dur"])
                    if end is not None and start + duration > end + 0.002:
                        raise ValueError("a segment extends past the timeline end")
            elif path.name.endswith(".captions.json"):
                if not isinstance(data, list):
                    raise ValueError("expected an array of caption words")
                matches = caption_audio[path.name]
                matches = [clip for clip in matches if clip.parent == path.parent] or matches
                duration = get_audio_duration(str(matches[0])) if len(matches) == 1 else None
                previous = -1.0
                for word in data:
                    start, end = time_value(word["startMs"]), time_value(word["endMs"])
                    if start < previous or end < start:
                        raise ValueError("caption times are out of order")
                    if duration is not None and end / 1000 > duration + 0.1:
                        raise ValueError(f"caption ends after the {duration:.2f}s audio")
                    previous = start
                if duration is None:
                    report.add("info", "timing", f"{name}: audio length check skipped (needs a readable, unambiguous audio match)", file=name)
            else:
                if not isinstance(data, list):
                    raise ValueError("expected an array of cues with 'at' in seconds")
                for cue in data:
                    time_value(cue["at"])
        except (OSError, ValueError, TypeError, KeyError) as error:
            report.add("error", "timing", f"{name}: {error}", file=name)
        else:
            checked += 1
    report.data["timing_files_checked"] = checked
    if not timing:
        report.add("info", "timing", "Caption and cue checks skipped (no recognised timing files found)")


def check_pacing(files: list[Path], narration: dict[Path, str], report: Report, names: dict[Path, str]):
    """wpm per scene from its narration text: scenes.json, else the .txt voiceover.py read."""
    measured = 0
    for f in files:
        text = narration.get(f)
        if text is None:
            txt = f.with_suffix(".txt")
            if not txt.exists():
                continue
            try:
                text = txt.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeError) as error:
                report.add("warn", "pacing", f"{txt.name}: could not read the narration text: {error}", file=txt.name)
                continue
        wpm, label = pace_label(text, get_audio_duration(str(f)))
        if wpm is None:
            continue
        measured += 1
        if label in ("fast", "slow"):
            report.add("warn", "pacing", f"{names[f]}: {wpm:.0f} wpm ({label}; comfortable is 140-160)",
                       file=names[f], wpm=wpm)
    report.data["pacing_measured"] = measured


def check_scene_loudness(files: list[Path], report: Report, names: dict[Path, str], *,
                         target: float = SCENE_LUFS) -> dict[Path, dict]:
    levels: dict[Path, dict] = {}
    for f in files:
        dur = get_audio_duration(str(f))
        if dur is not None and dur < MIN_LOUDNESS_SECONDS:
            # A short line (a title, a sign-off) used to be left out, and a fix then left it several LU under
            # the scenes it had just raised.
            m = measure_short_loudness(f, dur)
        else:
            m = measure_loudness(f, target=target)
        if m and m["lufs"] is not None:
            levels[f] = m
    report.data["scene_loudness"] = {
        names[f]: {"lufs": m["lufs"], "true_peak": m["true_peak"]} for f, m in levels.items()
    }
    if not levels:
        return levels

    for f, m in levels.items():
        if m["true_peak"] is not None and m["true_peak"] > SCENE_TRUE_PEAK:
            report.add("warn", "loudness", f"{names[f]}: true peak {m['true_peak']:+.1f} dBTP, clipped",
                       file=names[f])
    if len(levels) >= 3:
        median = statistics.median(m["lufs"] for m in levels.values())
        report.data["scene_loudness_median"] = median
        for f, m in levels.items():
            delta = m["lufs"] - median
            if abs(delta) > SCENE_SPREAD_LU:
                word = "louder" if delta > 0 else "quieter"
                report.add("warn", "loudness",
                           f"{names[f]}: {m['lufs']:.1f} LUFS, {abs(delta):.1f} LU {word} than the other scenes "
                           f"({median:.1f})", file=names[f])
    return levels


def probe_video(path: Path) -> dict | None:
    """width, height, duration and whether there is an audio stream."""
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
             "-of", "json", str(path)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
        )
        data = json.loads(r.stdout)
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        return None
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not video:
        return None
    return {
        "width": int(video["width"]),
        "height": int(video["height"]),
        "duration": _num(data.get("format", {}).get("duration")),
        "has_audio": any(s.get("codec_type") == "audio" for s in streams),
    }


def check_render(render: Path, report: Report, target: float, info: dict | None, *, allow_silent: bool = False) -> dict | None:
    if not render.exists():
        report.add("error", "render", f"{render} not found")
        return None
    if info and not info["has_audio"]:
        report.add("info" if allow_silent else "error", "render", f"{render.name}: no audio track" + (' (intentional silent output)' if allow_silent else ''))
        return None
    m = measure_loudness(render, target=target)
    if not m:
        report.add("error", "render", f"{render.name}: could not measure loudness")
        return None
    if m["lufs"] is None:
        # loudnorm reports -inf for digital silence
        report.add("info" if allow_silent else "error", "render", f"{render.name}: the audio track is silent")
        return None
    report_render_loudness(render, m, target, report)
    return m


def render_levels(render: Path, m: dict) -> dict:
    return {"file": str(render), "lufs": m["lufs"], "true_peak": m["true_peak"], "lra": m["lra"]}


def report_render_loudness(render: Path, m: dict, target: float, report: Report) -> None:
    report.data["render"] = render_levels(render, m)
    if m["lufs"] < target - 2:
        # Platforms turn loud content down but never turn quiet content up.
        report.add("warn", "render", f"{render.name}: {m['lufs']:.1f} LUFS, quieter than the {target:.0f} target, "
                   "and YouTube won't raise it")
    elif m["lufs"] > target + 1:
        report.add("warn", "render", f"{render.name}: {m['lufs']:.1f} LUFS, YouTube will turn it down "
                   f"{m['lufs'] - target:.1f} dB")
    if m["true_peak"] is not None and m["true_peak"] > YOUTUBE_TRUE_PEAK:
        report.add("warn", "render", f"{render.name}: true peak {m['true_peak']:+.2f} dBTP exceeds "
                   f"the {YOUTUBE_TRUE_PEAK:g} dBTP limit")


def _fmt_t(seconds: float) -> str:
    m, s = divmod(seconds, 60)
    return f"{int(m)}:{s:04.1f}"


def _region_name(r: int, rg_r: int, rg_c: int) -> str:
    row = ("top", "middle", "bottom")[min(2, r // rg_c * 3 // rg_r)]
    col = ("left", "centre", "right")[min(2, r % rg_c * 3 // rg_c)]
    return f"{row}-{col}"


def consolidate_region_motion_stops(
    stops: list[tuple[float, float, int]],
    *,
    rg_r: int,
    rg_c: int,
    min_seconds: float = MOTION_STOP_SECONDS,
    join_gap: float = 0.25,
) -> list[dict]:
    """One finding per region hold that clears ``min_seconds``.

    Earlier versions unioned overlapping holds across regions into one span, so a
    slide that changed every second beside a talking circle read as ~14s of stopped
    motion when each region's real hold was under 2s. Keep regions separate; only
    join nearly-adjacent spans of the *same* region.
    """
    by_region: dict[int, list[list[float]]] = {}
    for t0, t1, r in stops:
        by_region.setdefault(r, []).append([t0, t1])
    findings: list[dict] = []
    for r, spans in by_region.items():
        spans.sort()
        merged: list[list[float]] = []
        for t0, t1 in spans:
            if merged and t0 <= merged[-1][1] + join_gap:
                merged[-1][1] = max(merged[-1][1], t1)
            else:
                merged.append([t0, t1])
        name = _region_name(r, rg_r, rg_c)
        for t0, t1 in merged:
            dur = t1 - t0
            if dur < min_seconds:
                continue
            findings.append(
                {
                    "start": round(t0, 2),
                    "end": round(t1, 2),
                    "duration": round(dur, 2),
                    "region": r,
                    "where": name,
                }
            )
    findings.sort(key=lambda row: (row["start"], row["region"]))
    return findings


def _edge_fraction(frame) -> float:
    """Share of pixels on a sharp edge: text, UI and images have them, gradients and blurs don't."""
    import numpy as np
    gx = np.abs(np.diff(frame, axis=1))[:-1, :]
    gy = np.abs(np.diff(frame, axis=0))[:, :-1]
    return float((np.maximum(gx, gy) > 24).mean())


def check_frames(render: Path, info: dict, report: Report, max_still: float):
    """Still stretches, black gaps and an empty first frame, from a small greyscale copy."""
    import numpy as np

    w = FRAME_WIDTH
    h = max(STILL_TILE, round(w * info["height"] / info["width"] / 2) * 2)
    rows, cols = h // STILL_TILE, w // STILL_TILE
    frame_bytes = w * h
    try:
        proc = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-i", str(render), "-map", "0:v:0",
             "-vf", f"fps={STILL_FPS},scale={w}:{h}:flags=area,format=gray", "-f", "rawvideo", "-"],
            stdout=subprocess.PIPE,
        )
    except OSError as e:
        report.add("error", "frames", f"{render.name}: could not decode frames: {e}")
        return

    busiest: list[float] = []   # per sample pair: mean change in the busiest tile
    regions: list[list[float]] = []  # per sample pair: busiest tile in each region of the frame
    rg_r, rg_c = (4, 3) if h > w else (3, 4)
    dark: list[bool] = []
    prev = None
    while True:
        buf = proc.stdout.read(frame_bytes)
        if len(buf) < frame_bytes:
            break
        frame = np.frombuffer(buf, np.uint8).reshape(h, w).astype(np.int16)
        if prev is not None:
            diff = np.abs(frame - prev)[: rows * STILL_TILE, : cols * STILL_TILE]
            tiles = diff.reshape(rows, STILL_TILE, cols, STILL_TILE).mean(axis=(1, 3))
            busiest.append(float(tiles.max()))
            regions.append([float(b.max()) for band in np.array_split(tiles, rg_r, axis=0)
                            for b in np.array_split(band, rg_c, axis=1)])
        # blackdetect's defaults: 98% of pixels under ~10% luma
        dark.append(float((frame >= 26).mean()) < 0.02)
        prev = frame
    proc.wait()
    if prev is None:
        report.add("error", "frames", f"{render.name}: no video frames decoded")
        return

    duration = info["duration"] or len(dark) / STILL_FPS
    report.data["frames"] = {"sampled": len(dark), "fps": STILL_FPS}

    # Runs of samples where nothing changed. Sample i pairs frames i and i+1.
    stills = []
    start = None
    for i, change in enumerate(busiest + [float("inf")]):
        if change < STILL_TILE_DIFF:
            start = i if start is None else start
        elif start is not None:
            t0, t1 = start / STILL_FPS, min(i / STILL_FPS, duration - STILL_END_GRACE)
            if t1 - t0 > max_still:
                stills.append((t0, t1))
            start = None
    for t0, t1 in stills:
        report.add("warn", "frames",
                   f"{_fmt_t(t0)}-{_fmt_t(t1)}: {t1 - t0:.1f}s with nothing on screen changing. Give the hold "
                   "a next action (the cursor moving on, the camera's next move) or cut it shorter",
                   start=round(t0, 2), end=round(t1, 2), kind="still")
    report.data["frames"]["still_stretches"] = len(stills)

    # Motion that stops dead: a region moving for a while, then frozen while the rest of the frame goes on (an
    # image-to-video clip that ran out and held its last frame). The whole-frame check above misses it, because
    # something else is always moving.
    moving_n = round(MOTION_MOVING_SECONDS * STILL_FPS)
    # A cut or a dissolve changes even the quietest regions at once, as a spike; motion that is only a cut doesn't
    # count. Footage that moves all over the frame all the time isn't a cut.
    quiet = [sorted(s)[len(s) // 6] for s in regions]
    cut = [q >= 4 * STILL_TILE_DIFF and max(quiet[max(0, i - 2)], quiet[min(len(quiet) - 1, i + 2)]) < q / 3
           for i, q in enumerate(quiet)]
    stops = []
    for r in range(rg_r * rg_c):
        series = [s[r] for s in regions]
        i = moving_n
        while i < len(series):
            recent = series[i - moving_n:i]
            if (series[i] < STILL_TILE_DIFF and not any(cut[i - moving_n:i + 1])
                    and sum(c >= STILL_TILE_DIFF for c in recent) >= 0.75 * moving_n):
                j = i
                while j < len(series) and series[j] < STILL_TILE_DIFF and not cut[j]:
                    j += 1
                t0, t1 = i / STILL_FPS, min(j / STILL_FPS, duration - STILL_END_GRACE)
                # only while the rest of the video goes on: a whole-frame hold is the still check's
                others = sum(any(c >= STILL_TILE_DIFF for k, c in enumerate(regions[x]) if k != r) for x in range(i, j))
                if t1 - t0 >= MOTION_STOP_SECONDS and others >= 0.5 * (j - i):
                    stops.append((t0, t1, r))
                i = j
            i += 1
    per_region = consolidate_region_motion_stops(stops, rg_r=rg_r, rg_c=rg_c)
    for row in per_region:
        t0, t1, where = row["start"], row["end"], row["where"]
        report.add(
            "warn",
            "frames",
            f"{_fmt_t(t0)}-{_fmt_t(t1)}: motion stops dead for {t1 - t0:.1f}s ({where}) while the video "
            "goes on. A clip that ran out and held its last frame? Extend it (tools/ltx_extend.py), slow it "
            "(LivingPhoto fit), or cut the shot shorter",
            start=t0,
            end=t1,
            kind="motion_stop",
            region=where,
        )
    report.data["frames"]["motion_stops"] = len(per_region)
    if per_region:
        report.data["frames"]["motion_stop_regions"] = [
            {"where": r["where"], "start": r["start"], "end": r["end"], "duration": r["duration"]}
            for r in per_region
        ]
        report.data["frames"]["motion_stop_longest_s"] = max(r["duration"] for r in per_region)

    # Black gaps away from the opening fade-in and the closing fade-out.
    start = None
    for i, is_dark in enumerate(dark + [False]):
        if is_dark:
            start = i if start is None else start
        elif start is not None:
            t0, t1 = start / STILL_FPS, i / STILL_FPS
            if t1 - t0 >= BLACK_MIN_SECONDS and start > 0 and i < len(dark):
                report.add("warn", "frames", f"{_fmt_t(t0)}-{_fmt_t(t1)}: black for {t1 - t0:.1f}s "
                           "(a gap between sequences, or media that failed to load?)",
                           start=round(t0, 2), end=round(t1, 2), kind="black")
            start = None

    # Frame 0 is the cover on Shorts and Reels, where a vertical or square upload can't
    # take a custom thumbnail; a landscape upload usually gets one from /thumbnail.
    # Decoded on its own: the fps filter's first sample can land a few frames in.
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(render), "-map", "0:v:0", "-frames:v", "1",
         "-vf", f"scale={w}:{h}:flags=area,format=gray", "-f", "rawvideo", "-"],
        capture_output=True, timeout=120,
    )
    if len(r.stdout) < frame_bytes:
        return
    edges = _edge_fraction(np.frombuffer(r.stdout[:frame_bytes], np.uint8).reshape(h, w).astype(np.int16))
    report.data["frames"]["first_frame_edges"] = round(edges, 4)
    if edges < EMPTY_EDGE_FRACTION:
        vertical = info["height"] >= info["width"]
        report.add("warn" if vertical else "info", "frames",
                   "first frame is background only" + (
                       ", and it is the cover on Shorts and Reels. Start with the title already on screen"
                       if vertical else " (fine with a custom thumbnail; it is what autoplay shows first)"),
                   kind="first_frame_empty")


def _mean_volume(render: Path, start: float | None = None, length: float | None = None) -> float | None:
    """Mean level in dB of the whole track, or of `length` seconds from `start`."""
    cmd = ["ffmpeg", "-hide_banner", "-nostats"]
    if start is not None:
        cmd += ["-ss", f"{start}", "-t", f"{length}"]
    cmd += ["-i", str(render), "-map", "0:a:0", "-af", "volumedetect", "-f", "null", "-"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"mean_volume:\s*(-?[\d.]+|-inf) dB", r.stderr)
    return None if not m or m.group(1) == "-inf" else float(m.group(1))


def check_opening(render: Path, info: dict, report: Report):
    """The first seconds of a short vertical or square video, measured: when the picture first moves, how long
    the first shot runs, when the first sound comes and how loud the opening is against the rest. A viewer in a
    feed stays or swipes on these seconds. Each finding is a warning to weigh: a slow, quiet opening can be the
    point, but it should be chosen."""
    import numpy as np

    duration = info["duration"] or 0
    if info["height"] < info["width"] or not 0 < duration <= SHORT_MAX_SECONDS:
        return
    w = 120
    h = max(STILL_TILE, round(w * info["height"] / info["width"] / STILL_TILE) * STILL_TILE)
    tile = 10
    window = min(OPENING_WINDOW, duration)
    try:
        r = subprocess.run(
            ["ffmpeg", "-v", "error", "-t", f"{window}", "-i", str(render), "-map", "0:v:0",
             "-vf", f"fps={OPENING_FPS},scale={w}:{h}:flags=area,format=gray", "-f", "rawvideo", "-"],
            capture_output=True, timeout=300,
        )
    except (OSError, subprocess.TimeoutExpired):
        return
    n = len(r.stdout) // (w * h)
    if n < 2:
        return
    frames = np.frombuffer(r.stdout[: n * w * h], np.uint8).reshape(n, h, w).astype(np.int16)
    tiles = np.abs(np.diff(frames, axis=0)).reshape(n - 1, h // tile, tile, w // tile, tile).mean(axis=(2, 4))
    busiest = tiles.reshape(n - 1, -1).max(axis=1)              # the most any part of the frame changed
    share = (tiles >= 8).reshape(n - 1, -1).mean(axis=1)        # how much of the frame changed a lot
    opening = {}

    # 1. Does anything move? Pair i is the change from sample i to i+1, seen at (i+1)/fps.
    moving = [i for i, c in enumerate(busiest) if c >= STILL_TILE_DIFF]
    moves_at = (moving[0] + 1) / OPENING_FPS if moving else None
    opening["moves_at"] = moves_at
    if moves_at is None or moves_at > OPENING_SECONDS:
        report.add("warn", "opening",
                   f"nothing on screen moves in the first {OPENING_SECONDS:.0f}s"
                   + ("" if moves_at is None else f" (the first movement is at {moves_at:.1f}s)")
                   + ". Start on the action: trim the lead-in, or open on a later shot",
                   kind="opening_still")

    # 2. How long before the picture changes? A cut changes much of the frame at once, and only for one sample.
    cuts = [i for i, c in enumerate(share)
            if c >= OPENING_CUT_SHARE and c >= 3 * max(share[i - 1] if i else 0.0, share[i + 1] if i + 1 < len(share) else 0.0, 0.02)]
    first_cut = (cuts[0] + 1) / OPENING_FPS if cuts else None
    opening["first_cut"] = first_cut
    held = first_cut if first_cut is not None else window
    if held > OPENING_FIRST_SHOT:
        report.add("warn", "opening",
                   f"the first shot runs {'over ' if first_cut is None else ''}{held:.1f}s before the picture changes. "
                   f"In a feed, give the eye something new every few seconds: cut sooner, push in, or change "
                   f"the text on screen (a move inside the shot or new text is not counted here)",
                   kind="opening_long_shot", seconds=round(held, 1))

    # 3. When does it sound, and how loud is the opening against the rest?
    if info["has_audio"]:
        first_sound = None
        try:
            s = subprocess.run(
                ["ffmpeg", "-hide_banner", "-nostats", "-t", f"{window}", "-i", str(render), "-map", "0:a:0",
                 "-af", f"silencedetect=noise={OPENING_SILENCE_DB}dB:d=0.2", "-f", "null", "-"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
            starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", s.stderr)]
            ends = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", s.stderr)]
            if starts and starts[0] <= 0.05:
                first_sound = ends[0] if ends else None   # None: silent for the whole window
                silent_open = True
            else:
                first_sound, silent_open = 0.0, False
        except (OSError, subprocess.TimeoutExpired):
            silent_open = False
        opening["first_sound"] = first_sound
        if silent_open and (first_sound is None or first_sound > OPENING_SECONDS / 2):
            report.add("warn", "opening",
                       ("no sound in the first " + f"{window:.0f}s" if first_sound is None
                        else f"the first sound is at {first_sound:.1f}s") +
                       ". Most of a feed plays with sound on: open on a voice, a hit or the music",
                       kind="opening_silent")
        else:
            head, whole = _mean_volume(render, 0, OPENING_SECONDS), _mean_volume(render)
            if head is not None and whole is not None:
                opening["level_vs_rest_db"] = round(head - whole, 1)
                if whole - head >= OPENING_QUIET_DB:
                    report.add("warn", "opening",
                               f"the first {OPENING_SECONDS:.0f}s are {whole - head:.0f} dB quieter than the video "
                               "as a whole. Fine if the quiet is the point; otherwise bring a line or the music forward",
                               kind="opening_quiet", db=round(whole - head, 1))
    report.data["opening"] = opening
    parts = ["nothing moves" if moves_at is None else f"movement from {moves_at:.1f}s",
             f"no cut in the first {window:.0f}s" if first_cut is None else f"first cut at {first_cut:.1f}s"]
    if info["has_audio"]:
        heard = opening.get("first_sound")
        parts.append("no sound" if heard is None else f"first sound at {heard:.1f}s")
        if "level_vs_rest_db" in opening:
            d = opening["level_vs_rest_db"]
            parts.append(f"first {OPENING_SECONDS:.0f}s {abs(d):.0f} dB {'under' if d < 0 else 'over'} the whole")
    report.add("info", "opening", ", ".join(parts))


def composition_id(project: Path) -> str | None:
    """The composition `npm run render` renders, from package.json."""
    try:
        scripts = json.loads((project / "package.json").read_text(encoding="utf-8")).get("scripts", {})
    except (OSError, json.JSONDecodeError):
        return None
    m = re.search(r"remotion render\s+(?:\S+\.[jt]sx?\s+)?([A-Za-z][\w-]*)", scripts.get("render", ""))
    return m.group(1) if m else None


def run_layout_audit(project: Path, composition: str | None, every: float, report: Report) -> dict | None:
    """Bundle the project and run tools/qc_layout.mjs on it. Returns its raw JSON."""
    node, npx = shutil.which("node"), shutil.which("npx")
    if not node or not npx:
        report.add("error", "layout", "--layout needs Node.js (node and npx on PATH)")
        return None
    if not (project / "package.json").exists():
        report.add("error", "layout", f"--layout needs a Remotion project; no package.json in {project}")
        return None
    toolkit = Path(__file__).resolve().parent.parent
    if not (toolkit / "playwright" / "node_modules" / "playwright").exists():
        report.add("error", "layout", "--layout needs Playwright: cd playwright && npm install")
        return None
    bundle = Path(tempfile.mkdtemp(prefix="qc-layout-"))
    try:
        r = subprocess.run([npx, "remotion", "bundle", "--out-dir", str(bundle)], cwd=project,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
        if r.returncode != 0:
            report.add("error", "layout", f"remotion bundle failed: {(r.stderr or r.stdout).strip()[-300:]}")
            return None
        cmd = [node, str(toolkit / "tools" / "qc_layout.mjs"), "--bundle", str(bundle), "--every", str(every)]
        if composition:
            cmd += ["--composition", composition]
        elif composition_id(project):
            cmd += ["--prefer", composition_id(project)]
        # qc_layout.mjs prints the page's own text as UTF-8; without an explicit encoding Windows
        # decodes it with the ANSI codepage and curly quotes kill the reader thread.
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=1800)
        if r.returncode != 0:
            report.add("error", "layout", f"layout audit failed: {(r.stderr or '').strip()[-300:]}")
            return None
        if not r.stdout:
            report.add("error", "layout", "layout audit printed nothing on stdout "
                       f"(stderr: {(r.stderr or '').strip()[-300:] or 'empty'})")
            return None
        try:
            return json.loads(r.stdout)
        except json.JSONDecodeError as e:
            report.add("error", "layout", f"layout audit output is not JSON ({e}): {r.stdout.strip()[:200]}")
            return None
    except subprocess.TimeoutExpired as e:
        report.add("error", "layout", f"layout audit timed out ({e.cmd[1]})")
        return None
    finally:
        shutil.rmtree(bundle, ignore_errors=True)


def _contrast(a: list[int], b: list[int]) -> float:
    def lum(c):
        c = [x / 255 for x in c]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _suggest(fg: list[int], bg: list[int], need: float) -> str | None:
    """The nearest colour in the same direction (darker on light, lighter on dark) that passes."""
    toward = 0 if sum(bg) > sum(fg) else 255
    for i in range(1, 101):
        c = [round(x + (toward - x) * i / 100) for x in fg]
        if _contrast(c, bg) >= need + 0.05:
            return "#{:02x}{:02x}{:02x}".format(*c)
    return None


def _runs(frames: list[int], samples: list[int]) -> list[tuple[int, int]]:
    """Runs of consecutive samples, as (first frame, last frame), at least LAYOUT_PERSIST long."""
    position = {f: i for i, f in enumerate(samples)}
    idx = sorted(position[f] for f in set(frames))
    runs, i = [], 0
    while i < len(idx):
        j = i
        while j + 1 < len(idx) and idx[j + 1] == idx[j] + 1:
            j += 1
        if j - i + 1 >= LAYOUT_PERSIST:
            runs.append((samples[idx[i]], samples[idx[j]]))
        i = j + 1
    return runs


def _overlap(a: list[int], b: list[int]) -> tuple[float, int]:
    """How far two text boxes share their height (a fraction of the smaller one) and their width (px)"""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= LAYOUT_EDGE_PX or h <= 0:
        return 0.0, 0
    return h / max(1, min(a[3] - a[1], b[3] - b[1])), w


def check_overlaps(texts: list[dict], samples: list[int], fps: float, report: Report) -> None:
    """Text that runs into other text and stays there (a line under a list landing on its last row). Entrances that
    pass over each other for one sample are not counted. A template that sets each word in its own element gives
    one finding per collision, its words joined in reading order."""
    by_frame: dict[int, list[dict]] = {}
    for t in texts:
        # A text that wraps has one box round all its lines ("ACE-" at a line's end, "Step," under it), which
        # covers the words beside it: only single lines are compared
        if not t["product"] and t["bbox"][3] - t["bbox"][1] <= LAYOUT_ONE_LINE * max(1.0, t["fontPx"]):
            by_frame.setdefault(t["frame"], []).append(t)
    pairs: dict[tuple, list[tuple[int, int]]] = {}
    for frame, items in by_frame.items():
        for i, a in enumerate(items):
            for b in items[i + 1:]:
                if a["text"] == b["text"] and a["bbox"] == b["bbox"]:
                    continue
                share, _ = _overlap(a["bbox"], b["bbox"])
                if share > LAYOUT_OVERLAP:
                    upper, lower = sorted((a, b), key=lambda t: (t["bbox"][1], t["bbox"][0]))
                    key = ((upper["text"], tuple(upper["bbox"][:2])), (lower["text"], tuple(lower["bbox"][:2])))
                    pairs.setdefault(key, []).append((frame, round(share * 100)))
    # One finding per stretch of time: every pair colliding over the same samples is the same collision
    found: dict[tuple[int, int], dict] = {}
    for (upper, lower), hits in pairs.items():
        for f0, f1 in _runs([f for f, _ in hits], samples):
            g = found.setdefault((f0, f1), {"upper": {}, "lower": {}, "most": 0})
            g["upper"][upper[1][::-1]] = upper[0]
            g["lower"][lower[1][::-1]] = lower[0]
            g["most"] = max(g["most"], *(pc for f, pc in hits if f0 <= f <= f1))
    for (f0, f1), g in sorted(found.items()):
        words = lambda d: " ".join(d[k] for k in sorted(d))
        lower, upper = words(g["lower"]), words(g["upper"])
        report.add("warn", "layout", f"{_fmt_t(f0 / fps)}-{_fmt_t(f1 / fps)} \"{lower[:50]}\" runs into "
                   f"\"{upper[:50]}\" ({g['most']}% of a line's height)", kind="overlap", text=lower, other=upper)


def check_layout(data: dict, report: Report):
    comp = data.get("composition")
    if not comp:
        return
    fps, samples = comp["fps"], data["samples"]
    floor = round(TEXT_FLOOR * min(comp["width"], comp["height"]))
    report.data["layout"] = {"composition": comp["id"], "samples": len(samples), "texts": len(data["texts"])}
    for note in data.get("notes", []):
        report.add("info", "layout", note)

    for req in {(r["url"], r["status"]) for r in data["failedRequests"] if r["url"] not in IGNORED_REQUESTS}:
        report.add("warn", "layout", f"the page requested {req[0]} and got {req[1]}")
    for err in dict.fromkeys(data["pageErrors"]):
        report.add("warn", "layout", f"page error: {err}")

    by_text: dict[tuple[str, bool], list[dict]] = {}
    for t in data["texts"]:
        by_text.setdefault((t["text"], t["product"]), []).append(t)

    # A vertical video is watched in a feed, often with the sound off: text in the opening says what it is.
    if comp["height"] >= comp["width"] and samples and \
            not any(t["frame"] < OPENING_SECONDS * fps and not t["product"] for t in data["texts"]):
        report.add("warn", "layout", f"no text on screen in the first {OPENING_SECONDS:.0f}s of a vertical video. "
                   "A line that says what the viewer will get, up from the first frame, also makes the cover",
                   kind="opening_no_text")

    check_overlaps(data["texts"], samples, fps, report)

    for product in (False, True):
        level = "info" if product else "warn"
        where = "product UI: " if product else ""
        texts = {k[0]: v for k, v in by_text.items() if k[1] == product}

        # Overflow and clipping that persists (a moving element passes through the edge). Not for
        # product UI: Stage's camera crops it on purpose.
        for text, obs in ({} if product else texts).items():
            for key, what in (("offCanvas", "off the canvas"), ("clipped", "clipped by its box")):
                hits = [o for o in obs if o[key] > LAYOUT_EDGE_PX]
                for f0, f1 in _runs([o["frame"] for o in hits], samples):
                    px = max(o[key] for o in hits if f0 <= o["frame"] <= f1)
                    report.add(level, "layout", f"{where}{_fmt_t(f0 / fps)}-{_fmt_t(f1 / fps)} \"{text[:50]}\" "
                               f"{px}px {what}", kind=key, product=product, text=text)

        # Contrast: a text fails when its typical sample is under WCAG AA for the size it is shown at.
        # Grouped by colour pair, because one style usually fails everywhere it's used.
        pairs: dict[tuple, list] = {}
        for text, obs in texts.items():
            measured = [o for o in obs if o.get("ratio")]
            if not measured:
                continue
            for o in measured:
                large = o["fontPx"] >= 24 or (o["bold"] and o["fontPx"] >= 18.66)
                o["need"] = 3.0 if large else 4.5
            typical = sorted(measured, key=lambda o: o["ratio"] / o["need"])[len(measured) // 2]
            if typical["ratio"] >= typical["need"]:
                continue
            key = (tuple(round(x / 8) for x in typical["fg"]), tuple(round(x / 8) for x in typical["bg"]))
            pairs.setdefault(key, []).append((text, typical, min(o["frame"] for o in measured)))
        for items in sorted(pairs.values(), key=lambda v: min(x[1]["ratio"] for x in v)):
            text, o, first = min(items, key=lambda x: x[1]["ratio"])
            fg, bg = "#{:02x}{:02x}{:02x}".format(*o["fg"]), "#{:02x}{:02x}{:02x}".format(*o["bg"])
            fix = _suggest(o["fg"], o["bg"], o["need"])
            names = ", ".join(f'"{x[0][:30]}"' for x in items[:3]) + (f" +{len(items) - 3}" if len(items) > 3 else "")
            report.add(level, "layout", f"{where}contrast {o['ratio']:.2f}:1 (needs {o['need']:.1f}) {fg} on {bg}: "
                       f"{names}, from {_fmt_t(first / fps)}" + (f". {fix} would pass" if fix else ""),
                       kind="contrast", product=product, ratio=o["ratio"], need=o["need"], fg=fg, bg=bg,
                       texts=[x[0] for x in items])

        # Size: text that never reaches the floor, at any zoom, in any sample
        small = sorted(((max(o["fontPx"] for o in obs), text) for text, obs in texts.items()
                        if max(o["fontPx"] for o in obs) < floor - 0.5))
        if small:
            names = ", ".join(f'"{t[:30]}" {px:.0f}px' for px, t in small[:5])
            more = f" +{len(small) - 5}" if len(small) > 5 else ""
            report.add(level, "layout", f"{where}{len(small)} of {len(texts)} texts never reach {floor}px "
                       f"({TEXT_FLOOR:.1%} of the short side, the phone floor): {names}{more}",
                       kind="size", product=product, count=len(small))
        if product and texts:
            report.data["layout"]["product_texts"] = len(texts)

    # Say what was measured when nothing was found, so a clean run is not mistaken for one that did not happen
    if not any(f["check"] == "layout" and f["level"] in ("warn", "error") for f in report.findings):
        report.add("info", "layout", f"{len(samples)} samples of {comp['id']}, {len(data['texts'])} texts measured: "
                   "nothing off the canvas, clipped, overlapping, too small or under AA contrast", kind="clean")


# ─── Fix ─────────────────────────────────────────────────────

def fix_scenes(levels: dict[Path, dict], target: float, report: Report, names: dict[Path, str]) -> list[str]:
    fixed = []
    for f, m in levels.items():
        off_target = abs(m["lufs"] - target) > FIX_TOLERANCE_LU
        clipping = m["true_peak"] is not None and m["true_peak"] > SCENE_TRUE_PEAK
        if not (off_target or clipping):
            continue
        backup_dir = f.parent / ".qc-backup"
        backup_dir.mkdir(exist_ok=True)
        backup = backup_dir / f.name
        if not backup.exists():  # never overwrite the true original on a re-run
            shutil.copy2(f, backup)
        tmp = f.with_name(f".qc-tmp-{f.name}")
        level = gain_loudness if m.get("short") else normalize_loudness
        err = level(f, tmp, target, NORMALIZE_TRUE_PEAK, m)
        if err:
            tmp.unlink(missing_ok=True)
            report.add("error", "fix", f"{names[f]}: normalisation failed: {err}", file=names[f])
            continue
        shutil.move(str(tmp), str(f))
        fixed.append(names[f])
        # The file's loudness warnings no longer describe it
        report.findings = [x for x in report.findings
                           if not (x["check"] == "loudness" and x.get("file") == names[f])]
        how = "one gain, a short line; " if m.get("short") else ""
        report.add("info", "fix", f"{names[f]}: {m['lufs']:.1f} → {target:.0f} LUFS "
                   f"({how}original in {backup_dir.name}/)", file=names[f])
    return fixed


def fix_render(render: Path, m: dict, target: float, report: Report) -> Path | None:
    out = render.with_name(f"{render.stem}.loudnorm{render.suffix}")
    try:
        with tempfile.TemporaryDirectory(prefix=".qc-", dir=out.parent) as tmp_dir:
            candidate = Path(tmp_dir) / out.name
            for ceiling in (NORMALIZE_TRUE_PEAK, RETRY_TRUE_PEAK):
                measured = m if ceiling == NORMALIZE_TRUE_PEAK else measure_loudness(
                    render, target=target, true_peak=ceiling)
                if not measured or measured["lufs"] is None:
                    raise ValueError("could not measure the input for normalisation")
                error = normalize_loudness(render, candidate, target, ceiling, measured, video=True)
                if error:
                    raise ValueError(error)
                verified = measure_loudness(candidate, target=target)
                if not verified or verified["lufs"] is None or verified["true_peak"] is None:
                    raise ValueError("could not verify the encoded audio")
                peak = verified["true_peak"]
                if peak <= YOUTUBE_TRUE_PEAK:
                    candidate.replace(out)
                    break
            else:
                raise ValueError(f"encoded true peak {peak:+.2f} dBTP exceeds {YOUTUBE_TRUE_PEAK:g} dBTP")
    except (OSError, ValueError) as error:
        report.add("error", "fix", f"{render.name}: normalisation failed: {error}")
        return None
    report.data["source_render"] = render_levels(render, m)
    report.findings = [f for f in report.findings if f["check"] != "render"]
    report_render_loudness(out, verified, target, report)
    report.add("info", "fix", f"wrote {out.name} at {verified['lufs']:.1f} LUFS and {peak:+.2f} dBTP")
    return out


# ─── Output ──────────────────────────────────────────────────

ICONS = {"error": "✗", "warn": "!", "info": "·"}


def print_report(report: Report, project: Path):
    d = report.data
    print(f"QC: {project} ({d.get('template_type', 'unknown')})", file=sys.stderr)
    print(f"  assets checked: {d.get('assets_checked', 0)} | scenes timed: {d.get('scenes_timed', 0)} | "
          + (f"caption and cue files: {d['timing_files_checked']} | " if 'timing_files_checked' in d else "")
          + f"pacing measured: {d.get('pacing_measured', 0)} | "
          f"loudness measured: {len(d.get('scene_loudness', {}))}", file=sys.stderr)
    if "scene_loudness_median" in d:
        print(f"  scene loudness median: {d['scene_loudness_median']:.1f} LUFS", file=sys.stderr)
    if "render" in d:
        r = d["render"]
        tp = f"{r['true_peak']:+.1f} dBTP" if r["true_peak"] is not None else "n/a"
        print(f"  render: {r['lufs']:.1f} LUFS, {tp}", file=sys.stderr)
    print(file=sys.stderr)
    for check in ("assets", "timing", "pacing", "loudness", "render", "frames", "opening", "layout", "fix"):
        items = [f for f in report.findings if f["check"] == check]
        if not items:
            continue
        print(f"{check}:", file=sys.stderr)
        for f in items:
            print(f"  {ICONS[f['level']]} {f['message']}", file=sys.stderr)
    errors, warns = report.count("error"), report.count("warn")
    verdict = "FAIL" if errors else ("PASS with warnings" if warns else "PASS")
    print(f"\n{verdict}: {errors} error(s), {warns} warning(s)", file=sys.stderr)


# ─── Main ────────────────────────────────────────────────────

def main():
    ensure_utf8_output()  # Windows: piped stdout defaults to cp1252
    parser = argparse.ArgumentParser(
        description="Pre-render QC: missing assets, scene timing, pacing, loudness; with --render, "
                    "the render's loudness and frames",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  uv run tools/qc.py --project projects/my-video                  # check before rendering
  uv run tools/qc.py --project projects/my-video --render projects/my-video/out/video.mp4
  uv run tools/qc.py --project projects/my-video --fix            # normalise scene VO loudness
  uv run tools/qc.py --render out/video.mp4 --fix                 # write video.loudnorm.mp4
  uv run tools/qc.py --project projects/my-video --layout         # text size, overflow, contrast
  uv run tools/qc.py --project projects/my-video --json           # machine-readable
""",
    )
    parser.add_argument("--project", help="Project directory (default: current directory)")
    parser.add_argument("--config", help="Remotion config file (auto-detected if omitted)")
    parser.add_argument("--render", help="Finished video to check against the loudness target")
    parser.add_argument("--target-lufs", type=float, default=YOUTUBE_LUFS,
                        help=f"Integrated loudness target for the render (default: {YOUTUBE_LUFS:.0f}, YouTube)")
    parser.add_argument("--scene-lufs", type=float, default=SCENE_LUFS,
                        help=f"Target for per-scene VO when fixing (default: {SCENE_LUFS:.0f}, leaves "
                             "headroom for music)")
    parser.add_argument("--fix", action="store_true",
                        help="Normalise loudness: scene files in place (originals in .qc-backup/), "
                             "render to <name>.loudnorm.mp4")
    parser.add_argument("--skip-loudness", action="store_true", help="Skip the (slower) loudness pass")
    parser.add_argument("--skip-frames", action="store_true", help="Skip the render's frame checks")
    parser.add_argument('--allow-silent', action='store_true', help='Explicitly accept intentional silent video; picture checks still run')
    parser.add_argument("--max-still", type=float, default=MAX_STILL_SECONDS,
                        help=f"Seconds with nothing changing before a render warns "
                             f"(default: {MAX_STILL_SECONDS:.0f})")
    parser.add_argument("--layout", action="store_true",
                        help="Bundle the project and measure its text in the browser: off canvas, clipped, "
                             "too small for a phone, contrast below WCAG AA (needs Node and playwright/)")
    parser.add_argument("--composition", help="Composition for --layout (default: the one `npm run render` uses)")
    parser.add_argument("--layout-every", type=float, default=LAYOUT_EVERY,
                        help=f"Seconds between --layout samples (default: {LAYOUT_EVERY:.0f})")
    parser.add_argument("--strict", action="store_true", help="Exit 1 on warnings too")
    parser.add_argument("--json", action="store_true", help="Output JSON for scripting")
    parser.add_argument(
        "--pipeline-gate",
        choices=("compose", "qc", "complete"),
        nargs="?",
        const="compose",
        help="Also run OpenMontage-style pipeline_gate for this project "
             "(default stage: compose). Requires --project.",
    )
    args = parser.parse_args()

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        print("Error: ffmpeg and ffprobe are required (see the ffmpeg skill for install).", file=sys.stderr)
        sys.exit(1)

    project = Path(args.project or ".").resolve()
    report = Report()

    narration: dict[Path, str] = {}
    timed, files = [], []
    standalone = False
    howto = False
    lecture = False
    try:
        if not project.is_dir():
            report.add("error", "assets", f"{project}: project directory not found")
        elif not args.config and is_lecture_project(project):
            lecture = True
            files, narration = load_lecture_project(project, report)
        elif (project / "scenes.json").is_file() and not args.config:
            audio_dir, timed, narration = load_scenes_json(project, report)
            files = scene_audio_files(audio_dir, timed)
        elif not args.config and (project / "artifacts" / "scene_plan.json").is_file() and _project_runtime(project) not in (None, "remotion"):
            audio_dir, timed, narration, files = load_scene_plan(project, report)
        elif not args.config and is_howto_project(project):
            howto = True
            files = load_howto_project(project, report)
        elif (loaded := load_remotion(project, report, args.config)) is not None:
            audio_dir, timed = loaded
            files = scene_audio_files(audio_dir, timed)
        elif (project / "artifacts" / "scene_plan.json").is_file() and not args.config:
            audio_dir, timed, narration, files = load_scene_plan(project, report)
        elif args.config:
            report.add("error", "assets", f"{args.config}: config file not found")
        elif args.project or not (args.render or args.layout):
            standalone = True
            report.data["template_type"] = "standalone"
            report.add("info", "assets", "Template asset and scene length checks skipped (no src/config/sprint-config.ts, demo-config.ts or scenes.json); narration, caption files, pace and loudness are checked")
            files, timing_files = standalone_files(project)
            check_standalone_timings(timing_files, files, project, report)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        report.add("error", "assets", f"Could not load project: {error}")

    names = {p: p.relative_to(project).as_posix() if standalone or howto or lecture else p.name for p in files}
    if not howto and not lecture:
        check_timing(timed, report)
    check_pacing(files, narration, report, names)

    levels = {} if args.skip_loudness else check_scene_loudness(files, report, names, target=args.scene_lufs)
    if howto and args.skip_loudness:
        report.add("info", "loudness", "Scene loudness skipped (--skip-loudness)")
    if standalone:
        report.data["audio_files_checked"] = len(files)
        if not files:
            report.add("info", "pacing", "Pacing and scene loudness skipped (no narration audio found)")
        elif report.data["pacing_measured"] < len(files):
            report.add("info", "pacing", "Some pacing checks were skipped (need readable audio and matching .txt narration)")
        if args.skip_loudness:
            report.add("info", "loudness", "Scene loudness skipped (--skip-loudness)")
        elif files and len(levels) < len(files):
            report.add("info", "loudness", "Some scene loudness checks were skipped (audio is silent or unreadable)")
    if args.fix:
        report.data["fixed_scenes"] = fix_scenes(levels, args.scene_lufs, report, names)

    if args.render:
        render = Path(args.render)
        info = probe_video(render) if render.exists() else None
        render_m = check_render(render, report, args.target_lufs, info, allow_silent=args.allow_silent)
        if args.fix and render_m:
            out = fix_render(render, render_m, args.target_lufs, report)
            report.data["fixed_render"] = str(out) if out else None
            if out:
                render, info = out, probe_video(out)
        if info and not args.skip_frames:
            check_frames(render, info, report, args.max_still)
            check_opening(render, info, report)

    if args.layout:
        layout = run_layout_audit(project, args.composition, args.layout_every, report)
        if layout:
            check_layout(layout, report)

    if args.pipeline_gate is not None:
        if not args.project:
            report.add("error", "pipeline", "--pipeline-gate requires --project")
        else:
            try:
                from pipeline_gate import check_project as run_pipeline_gate

                gate_errors, gate_warnings, gate_report = run_pipeline_gate(
                    project, args.pipeline_gate
                )
                report.data["pipeline_gate"] = gate_report
                for w in gate_warnings:
                    report.add("warn", "pipeline", w)
                for e in gate_errors:
                    report.add("error", "pipeline", e)
            except Exception as error:  # noqa: BLE001 — surface gate import/runtime issues
                report.add("error", "pipeline", f"pipeline_gate failed: {error}")

    failed = report.count("error") > 0 or (args.strict and report.count("warn") > 0)
    if args.json:
        print(json.dumps({**report.data, "findings": report.findings,
                          "errors": report.count("error"), "warnings": report.count("warn"),
                          "passed": not failed}, indent=2))
    else:
        print_report(report, project)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
