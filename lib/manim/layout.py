"""Manim bbox → layout_boxes.json helpers (no Manim import; safe for unit tests)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

# Allow import when manim_render puts lib/manim on sys.path as a flat folder.
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from lib.production.layout_boxes_io import layout_doc_from_manim  # noqa: E402


def layout_payload(
    boxes: list[dict[str, Any]],
    *,
    scene_id: str,
    frame_width: float,
    frame_height: float,
) -> dict[str, Any]:
    return layout_doc_from_manim(
        boxes,
        scene_id=scene_id,
        frame_width=frame_width,
        frame_height=frame_height,
    )
