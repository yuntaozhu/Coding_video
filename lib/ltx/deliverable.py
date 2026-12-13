"""Verify LTX (or hosted) video deliverables before claiming success.

Inspired by RunAPI skill discipline: a completed task is not the deliverable;
the on-disk file must be non-empty and look like video.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any


VIDEO_MIME_PREFIXES = ("video/",)
# Common containers we accept when MIME is missing / generic
VIDEO_SUFFIXES = {".mp4", ".webm", ".mov", ".mkv", ".m4v"}


def _ffprobe(path: Path) -> dict[str, Any] | None:
    try:
        r = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration,format_name,size:stream=codec_type,codec_name",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0 or not r.stdout.strip():
        return None
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        return None


def verify_video_file(
    path: Path | str,
    *,
    min_bytes: int = 1024,
    require_video_stream: bool = True,
) -> dict[str, Any]:
    """Return {ok, path, bytes, duration, errors[], mime_family}.

    Prefer ffprobe when available; otherwise size + suffix heuristics.
    """
    p = Path(path)
    errors: list[str] = []
    out: dict[str, Any] = {
        "ok": False,
        "path": str(p),
        "bytes": 0,
        "duration": None,
        "mime_family": None,
        "errors": errors,
    }
    if not p.is_file():
        errors.append("file missing")
        return out
    size = p.stat().st_size
    out["bytes"] = size
    if size < min_bytes:
        errors.append(f"file too small ({size} < {min_bytes} bytes)")

    probe = _ffprobe(p)
    if probe:
        fmt = probe.get("format") or {}
        try:
            out["duration"] = float(fmt.get("duration")) if fmt.get("duration") is not None else None
        except (TypeError, ValueError):
            out["duration"] = None
        streams = probe.get("streams") or []
        has_video = any(s.get("codec_type") == "video" for s in streams if isinstance(s, dict))
        if require_video_stream and not has_video:
            errors.append("no video stream in ffprobe output")
        else:
            out["mime_family"] = "video/*"
        if out["duration"] is not None and out["duration"] <= 0.05:
            errors.append(f"duration too short ({out['duration']}s)")
    else:
        # No ffprobe: accept known suffixes only
        if p.suffix.lower() not in VIDEO_SUFFIXES:
            errors.append(f"unknown suffix {p.suffix!r} and ffprobe unavailable")
        else:
            out["mime_family"] = "video/*"

    out["ok"] = not errors
    out["errors"] = errors
    return out


def assert_video_deliverable(path: Path | str, **kwargs: Any) -> dict[str, Any]:
    """Like verify_video_file but raises ValueError when not ok."""
    result = verify_video_file(path, **kwargs)
    if not result["ok"]:
        raise ValueError(
            f"video deliverable failed for {result['path']}: " + "; ".join(result["errors"])
        )
    return result
