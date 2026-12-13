"""Convert measured Remotion / Manim boxes into artifacts/layout_boxes.json shape."""

from __future__ import annotations

import re
from typing import Any


def _slug(text: str, index: int) -> str:
    base = re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")[:40]
    return base or f"text{index}"


def boxes_from_qc_layout(
    audit: dict[str, Any],
    *,
    scene_id: str | None = None,
    frame: int | None = None,
    normalize: bool = True,
) -> dict[str, Any]:
    """Build one scene entry from tools/qc_layout.mjs JSON.

    Picks texts from a single sample frame (mid composition by default) so the
    geometry report sees a stable set rather than every fade intermediate.
    """
    comp = audit.get("composition") or {}
    cw = float(comp.get("width") or 1)
    ch = float(comp.get("height") or 1)
    sid = scene_id or str(comp.get("id") or "composition")
    samples = list(audit.get("samples") or [])
    if frame is None and samples:
        frame = samples[len(samples) // 2]
    texts = [
        t
        for t in (audit.get("texts") or [])
        if isinstance(t, dict) and (frame is None or t.get("frame") == frame)
    ]
    boxes: list[dict[str, Any]] = []
    seen: set[str] = set()
    for i, t in enumerate(texts):
        bb = t.get("bbox")
        if not isinstance(bb, (list, tuple)) or len(bb) < 4:
            continue
        x0, y0, x1, y1 = map(float, bb[:4])
        w, h = max(0.0, x1 - x0), max(0.0, y1 - y0)
        if w <= 0 or h <= 0:
            continue
        if normalize and cw > 0 and ch > 0:
            x0, y0, w, h = x0 / cw, y0 / ch, w / cw, h / ch
        role = "caption" if t.get("product") else "text"
        bid = _slug(str(t.get("text") or ""), i)
        if bid in seen:
            bid = f"{bid}_{i}"
        seen.add(bid)
        boxes.append(
            {
                "id": bid,
                "x": round(x0, 6),
                "y": round(y0, 6),
                "w": round(w, 6),
                "h": round(h, 6),
                "role": role,
                "label": str(t.get("text") or "")[:80],
            }
        )
    canvas = [1.0, 1.0] if normalize else [cw, ch]
    return {
        "engine": "remotion",
        "canvas": canvas,
        "boxes": boxes,
        "meta": {
            "composition": comp.get("id"),
            "frame": frame,
            "width": comp.get("width"),
            "height": comp.get("height"),
        },
    }


def layout_doc_from_qc(
    audit: dict[str, Any],
    *,
    scene_id: str | None = None,
    frame: int | None = None,
) -> dict[str, Any]:
    entry = boxes_from_qc_layout(audit, scene_id=scene_id, frame=frame)
    sid = scene_id or str((audit.get("composition") or {}).get("id") or "composition")
    return {"version": "1.0", "scenes": {sid: entry}, "source": "qc_layout"}


def manim_box_from_corners(
    *,
    xmin: float,
    ymin: float,
    xmax: float,
    ymax: float,
    frame_width: float,
    frame_height: float,
    box_id: str,
    role: str = "other",
) -> dict[str, float | str]:
    """Manim scene coords (origin centre, y up) → normalized top-left layout box."""
    fw = max(frame_width, 1e-6)
    fh = max(frame_height, 1e-6)
    x = (xmin + fw / 2.0) / fw
    w = (xmax - xmin) / fw
    # y up in Manim; layout_boxes y grows downward
    y = (fh / 2.0 - ymax) / fh
    h = (ymax - ymin) / fh
    return {
        "id": box_id,
        "x": round(x, 6),
        "y": round(y, 6),
        "w": round(max(0.0, w), 6),
        "h": round(max(0.0, h), 6),
        "role": role,
    }


def layout_doc_from_manim(
    boxes: list[dict[str, Any]],
    *,
    scene_id: str,
    frame_width: float,
    frame_height: float,
) -> dict[str, Any]:
    normalized: list[dict[str, Any]] = []
    for i, b in enumerate(boxes):
        if not isinstance(b, dict):
            continue
        if all(k in b for k in ("x", "y", "w", "h")):
            normalized.append(b)
            continue
        if all(k in b for k in ("xmin", "ymin", "xmax", "ymax")):
            normalized.append(
                manim_box_from_corners(
                    xmin=float(b["xmin"]),
                    ymin=float(b["ymin"]),
                    xmax=float(b["xmax"]),
                    ymax=float(b["ymax"]),
                    frame_width=frame_width,
                    frame_height=frame_height,
                    box_id=str(b.get("id") or f"mobj{i}"),
                    role=str(b.get("role") or "other"),
                )
            )
    return {
        "version": "1.0",
        "scenes": {
            scene_id: {
                "engine": "manim",
                "canvas": [1.0, 1.0],
                "boxes": normalized,
                "meta": {"frame_width": frame_width, "frame_height": frame_height},
            }
        },
        "source": "manim",
    }
