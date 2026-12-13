"""Allowed RunAPI LTX-2.5 Fast/Pro parameter sets (from public API docs).

Used to fail storyboard / CLI early instead of silent clamp on the host.
"""

from __future__ import annotations

from typing import Any

# duration_seconds allowed values by operation + tier
DURATION = {
    ("text_to_video", "fast"): (6, 8, 10, 12, 14, 16, 18, 20),
    ("text_to_video", "pro"): (6, 8, 10),
    ("image_to_video", "fast"): (6, 8, 10, 12, 14, 16, 18, 20),
    ("image_to_video", "pro"): (6, 8, 10),
    # A2V accepts a float range; we still snap storyboard ints to the fast table.
    ("audio_to_video", "fast"): (6, 8, 10, 12, 14, 16, 18, 20),
}

RESOLUTION = {
    "fast": ("720p", "1080p", "1440p"),
    "pro": ("720p", "1080p"),
}

FPS = (24, 25, 48, 50)
ASPECT = ("16:9", "9:16", "1:1", "3:2", "2:3")


def nearest_duration(seconds: float, *, operation: str, tier: str = "fast") -> int:
    allowed = DURATION.get((operation, tier)) or DURATION[("text_to_video", "fast")]
    return min(allowed, key=lambda d: abs(d - seconds))


def check_runapi_shot(
    shot: dict[str, Any],
    *,
    operation: str | None = None,
) -> list[str]:
    """Return human problems for a storyboard shot targeting RunAPI."""
    problems: list[str] = []
    mode = shot.get("mode") or "t2v"
    if operation is None:
        operation = {
            "t2v": "text_to_video",
            "i2v": "image_to_video",
            "a2v": "audio_to_video",
        }.get(str(mode), "text_to_video")
    tier = str(shot.get("runapi_tier") or shot.get("tier") or "fast").lower()
    if operation == "audio_to_video" and tier != "fast":
        problems.append("a2v is fast-tier only on RunAPI")
        tier = "fast"

    fps = int(shot.get("fps") or 24)
    if fps not in FPS:
        problems.append(f"fps {fps} not in {FPS}")

    res = str(shot.get("output_resolution") or shot.get("resolution") or "1080p")
    allowed_res = RESOLUTION.get(tier, RESOLUTION["fast"])
    if res not in allowed_res:
        problems.append(f"resolution {res!r} not allowed for {tier}: {allowed_res}")

    # Duration from frames or explicit
    if shot.get("duration_seconds") is not None:
        dur = float(shot["duration_seconds"])
    else:
        n = int(shot.get("num_frames") or 0)
        dur = n / max(fps, 1) if n else 10.0
    allowed_dur = DURATION.get((operation, tier), ())
    # High fps / 1440p limited to 10s on Fast per docs
    if tier == "fast" and (fps in (48, 50) or res == "1440p") and dur > 10:
        problems.append("fast 1440p or 48/50fps is limited to 10s on RunAPI")
    if allowed_dur and int(round(dur)) not in allowed_dur:
        near = nearest_duration(dur, operation=operation, tier=tier)
        problems.append(
            f"duration ~{dur:.1f}s not in {allowed_dur} for {operation}/{tier} "
            f"(nearest {near})"
        )

    if operation == "image_to_video" and not (
        shot.get("image_url") or shot.get("source_image_url") or shot.get("input")
    ):
        problems.append("i2v needs image_url (HTTPS) or input still for local Modal path")
    if operation == "audio_to_video" and not (
        shot.get("audio_url") or shot.get("source_audio_url") or shot.get("audio")
    ):
        problems.append("a2v needs audio_url (HTTPS)")

    ar = shot.get("aspect_ratio")
    if ar and ar not in ASPECT:
        problems.append(f"aspect_ratio {ar!r} not in {ASPECT}")

    return problems
