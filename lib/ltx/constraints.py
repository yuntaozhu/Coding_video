"""Hard geometric / temporal constraints for LTX-2.x."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ParamHit:
    level: str  # error | warn
    field: str
    message: str


def adjust_frames(num_frames: int) -> int:
    """LTX requires (n - 1) % 8 == 0."""
    if (num_frames - 1) % 8 == 0:
        return num_frames
    return ((num_frames - 1 + 4) // 8) * 8 + 1


def adjust_size(width: int, height: int, *, multiple: int = 64) -> tuple[int, int]:
    """Modal LTX worker uses 64; official 2.5 docs sometimes say 32 — keep 64 for this toolkit."""
    return (width // multiple) * multiple, (height // multiple) * multiple


def lint_shot_params(
    *,
    width: int,
    height: int,
    num_frames: int,
    fps: int = 24,
    max_sec: float = 10.0,
    megapixel_warn: float = 1.0,
) -> list[ParamHit]:
    hits: list[ParamHit] = []
    if width % 64 or height % 64:
        hits.append(
            ParamHit(
                "error",
                "size",
                f"{width}x{height} must be divisible by 64 (got remainders {width % 64},{height % 64})",
            )
        )
    if (num_frames - 1) % 8 != 0:
        hits.append(
            ParamHit(
                "error",
                "num_frames",
                f"{num_frames} must satisfy (n-1)%8==0; try {adjust_frames(num_frames)}",
            )
        )
    dur = num_frames / max(fps, 1)
    if dur > max_sec:
        hits.append(
            ParamHit(
                "warn",
                "duration",
                f"{dur:.1f}s exceeds the ~{max_sec:.0f}s local/stability ceiling; prefer segment + stitch",
            )
        )
    mp = (width * height) / 1_000_000
    if mp > megapixel_warn:
        hits.append(
            ParamHit(
                "warn",
                "resolution",
                f"{mp:.2f} MP above ~{megapixel_warn:.1f} MP draft comfort zone; use upscale stage later",
            )
        )
    return hits
