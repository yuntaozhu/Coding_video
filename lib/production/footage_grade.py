"""Per-clip grade + HDR→SDR helpers for footage reels.

Adapted from browser-use/video-use helpers/grade.py and render.py (MIT).
Do not vendor that tree; keep logic here for tools/vibe_edit.py.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

HDR_TRANSFERS = frozenset({"smpte2084", "arib-std-b67"})  # PQ, HLG

TONEMAP_CHAIN = (
    "zscale=t=linear:npl=100,"
    "format=gbrpf32le,"
    "zscale=p=bt709,"
    "tonemap=tonemap=hable:desat=0,"
    "zscale=t=bt709:m=bt709:r=tv,"
    "format=yuv420p"
)

# Preset filter strings. Default path is "auto" (data-driven), not creative looks.
PRESETS: dict[str, str] = {
    "subtle": "eq=contrast=1.03:saturation=0.98",
    "neutral_punch": (
        "eq=contrast=1.06:brightness=0.0:saturation=1.0,"
        "curves=master='0/0 0.25/0.23 0.75/0.77 1/1'"
    ),
    "warm_cinematic": (
        "eq=contrast=1.12:brightness=-0.02:saturation=0.88,"
        "colorbalance="
        "rs=0.02:gs=0.0:bs=-0.03:"
        "rm=0.04:gm=0.01:bm=-0.02:"
        "rh=0.08:gh=0.02:bh=-0.05,"
        "curves=master='0/0 0.25/0.22 0.75/0.78 1/1'"
    ),
    "none": "",
}

_HAS_TONEMAP: bool | None = None


def ffmpeg_has_tonemap() -> bool:
    """True when this FFmpeg build exposes zscale + tonemap filters."""
    global _HAS_TONEMAP
    if _HAS_TONEMAP is not None:
        return _HAS_TONEMAP
    try:
        out = subprocess.run(
            ["ffmpeg", "-hide_banner", "-filters"],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        text = (out.stdout or "") + (out.stderr or "")
        _HAS_TONEMAP = ("tonemap" in text) and ("zscale" in text)
    except (OSError, subprocess.TimeoutExpired):
        _HAS_TONEMAP = False
    return _HAS_TONEMAP


def is_hdr_source(video: Path) -> bool:
    try:
        out = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=color_transfer",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(video),
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
        return out.stdout.strip() in HDR_TRANSFERS
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return False


def get_preset(name: str) -> str:
    if name not in PRESETS:
        raise KeyError(f"unknown grade preset {name!r}; want {sorted(PRESETS)}")
    return PRESETS[name]


def _sample_frame_stats(
    video: Path,
    start: float,
    duration: float,
    n_samples: int = 8,
) -> dict[str, float]:
    fps = max(0.5, min(n_samples / max(duration, 0.1), 10.0))
    with tempfile.NamedTemporaryFile(mode="w+", suffix=".txt", delete=False) as fh:
        metadata_path = fh.name
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-nostats",
                "-ss",
                f"{start:.3f}",
                "-i",
                str(video),
                "-t",
                f"{duration:.3f}",
                "-vf",
                f"fps={fps:.2f},signalstats,metadata=print:file={metadata_path}",
                "-f",
                "null",
                "-",
            ],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=120,
        )
        y_avgs: list[float] = []
        y_mins: list[float] = []
        y_maxs: list[float] = []
        sat_avgs: list[float] = []
        bit_depth = 8

        def _parse(line: str) -> float | None:
            try:
                return float(line.rsplit("=", 1)[1])
            except (ValueError, IndexError):
                return None

        meta = Path(metadata_path)
        if meta.is_file():
            for line in meta.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if "lavfi.signalstats.YBITDEPTH" in line:
                    v = _parse(line)
                    if v is not None:
                        bit_depth = int(v)
                elif "lavfi.signalstats.YAVG" in line:
                    v = _parse(line)
                    if v is not None:
                        y_avgs.append(v)
                elif "lavfi.signalstats.YMIN" in line:
                    v = _parse(line)
                    if v is not None:
                        y_mins.append(v)
                elif "lavfi.signalstats.YMAX" in line:
                    v = _parse(line)
                    if v is not None:
                        y_maxs.append(v)
                elif "lavfi.signalstats.SATAVG" in line:
                    v = _parse(line)
                    if v is not None:
                        sat_avgs.append(v)
        if not y_avgs:
            return {"y_mean": 0.5, "y_std": 0.18, "sat_mean": 0.25}
        max_val = (2**bit_depth) - 1
        y_mean = (sum(y_avgs) / len(y_avgs)) / max_val
        y_range = (
            ((sum(y_maxs) / len(y_maxs)) - (sum(y_mins) / len(y_mins))) / max_val
            if y_maxs and y_mins
            else 0.7
        )
        sat_mean = (sum(sat_avgs) / len(sat_avgs) / max_val) if sat_avgs else 0.25
        return {"y_mean": y_mean, "y_std": y_range / 4.0, "sat_mean": sat_mean}
    finally:
        Path(metadata_path).unlink(missing_ok=True)


def auto_grade_filter(
    video: Path,
    start: float = 0.0,
    duration: float = 1.0,
) -> str:
    """Subtle ±8% eq correction; empty string if already balanced."""
    stats = _sample_frame_stats(video, start, max(0.1, duration))
    y_mean = stats["y_mean"]
    y_range = stats["y_std"] * 4.0
    sat_mean = stats["sat_mean"]

    if y_range < 0.65:
        t = max(0.0, min(1.0, (y_range - 0.50) / 0.15))
        contrast_adj = 1.08 - 0.05 * t
    else:
        contrast_adj = 1.03

    if y_mean < 0.42:
        t = max(0.0, min(1.0, (y_mean - 0.30) / 0.12))
        gamma_adj = 1.10 - 0.08 * t
    elif y_mean > 0.60:
        gamma_adj = 0.97
    else:
        gamma_adj = 1.0

    sat_adj = 0.98
    if sat_mean < 0.18:
        sat_adj = 1.04
    elif sat_mean > 0.38:
        sat_adj = 0.96

    contrast_adj = max(0.94, min(1.08, contrast_adj))
    gamma_adj = max(0.94, min(1.10, gamma_adj))
    sat_adj = max(0.94, min(1.06, sat_adj))

    parts: list[str] = []
    if abs(contrast_adj - 1.0) > 0.005:
        parts.append(f"contrast={contrast_adj:.3f}")
    if abs(gamma_adj - 1.0) > 0.005:
        parts.append(f"gamma={gamma_adj:.3f}")
    if abs(sat_adj - 1.0) > 0.005:
        parts.append(f"saturation={sat_adj:.3f}")
    return ("eq=" + ":".join(parts)) if parts else ""


def resolve_grade_filter(
    grade: str,
    *,
    video: Path,
    start: float,
    duration: float,
) -> str:
    """grade: auto | none | subtle | neutral_punch | warm_cinematic | raw filter."""
    name = (grade or "auto").strip().lower()
    if name == "auto":
        return auto_grade_filter(video, start, duration)
    if name in PRESETS:
        return get_preset(name)
    # Pass-through custom ffmpeg filter fragment
    return grade


def build_extract_vf(
    *,
    width: int,
    height: int,
    fps: int,
    pad_color: str,
    video: Path,
    start: float,
    duration: float,
    grade: str = "auto",
    hdr: str = "auto",
) -> tuple[str, list[str]]:
    """Return (vf_chain, warning_messages)."""
    warnings: list[str] = []
    parts: list[str] = []

    do_hdr = False
    if hdr == "force":
        do_hdr = True
    elif hdr == "off":
        do_hdr = False
    else:
        do_hdr = is_hdr_source(video)

    if do_hdr:
        if ffmpeg_has_tonemap():
            parts.append(TONEMAP_CHAIN)
        else:
            warnings.append(
                f"HDR detected on {video.name} but this FFmpeg lacks zscale/tonemap; "
                "export may look blown on social re-encodes"
            )

    parts.append(
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color={pad_color},"
        f"fps={fps},setsar=1,setpts=PTS-STARTPTS"
    )

    grade_f = resolve_grade_filter(grade, video=video, start=start, duration=duration)
    if grade_f:
        parts.append(grade_f)

    return ",".join(parts), warnings
