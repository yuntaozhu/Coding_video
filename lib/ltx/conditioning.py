"""Client-side helpers for LTX guide keyframes / layout conditioning payloads."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any


def encode_file_b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode("utf-8")


def guide_keyframe_payload(
    path: Path,
    frame_idx: int,
    strength: float = 0.8,
) -> dict[str, Any]:
    """One guide_keyframes[] entry for the Modal generate endpoint."""
    return {
        "image_base64": encode_file_b64(path),
        "frame_idx": int(frame_idx),
        "strength": float(strength),
    }


def parse_guide_cli(spec: str) -> tuple[Path, int, float]:
    """Parse ``path:frame_idx[:strength]`` CLI tokens."""
    parts = spec.rsplit(":", 2)
    if len(parts) == 2:
        path_s, frame_s = parts
        strength = 0.8
    elif len(parts) == 3:
        path_s, frame_s, strength_s = parts
        # Windows drives: C:\foo.png:40:0.8 → path may contain ':'
        # Prefer last two segments as frame/strength when path exists.
        cand = Path(path_s)
        if not cand.exists() and ":" in path_s:
            # Re-split from the right more carefully: file:frame:strength
            # e.g. G:\a\b.png:40:0.8
            idx = spec.rfind(":")
            strength_s = spec[idx + 1 :]
            rest = spec[:idx]
            idx2 = rest.rfind(":")
            frame_s = rest[idx2 + 1 :]
            path_s = rest[:idx2]
            strength = float(strength_s)
            return Path(path_s), int(frame_s), strength
        strength = float(strength_s)
    else:
        raise ValueError(
            f"guide spec must be path:frame_idx[:strength], got {spec!r}"
        )
    return Path(path_s), int(frame_s), float(strength)


def video_conditioning_payload(path: Path, strength: float = 1.0) -> dict[str, Any]:
    return {"video_base64": encode_file_b64(path), "strength": float(strength)}


def retake_payload(
    video_path: Path,
    start_time: float,
    end_time: float,
    *,
    regenerate_audio: bool = True,
) -> dict[str, Any]:
    return {
        "video_base64": encode_file_b64(video_path),
        "start_time": float(start_time),
        "end_time": float(end_time),
        "regenerate_audio": bool(regenerate_audio),
    }
