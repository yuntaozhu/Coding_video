"""Unified geometry residuals (EcoVid GAF-inspired, text-only for agents).

Engines emit the same residual shape; compose fails on open overlap/overflow
for code_motion scenes without sending screenshots back to the model.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SEVERITIES = frozenset({"error", "warning", "info"})
KINDS = frozenset(
    {
        "overlap",
        "overflow",
        "occlusion",
        "low_contrast",
        "small_text",
        "camera_block",
        "placement",
        "other",
    }
)


def report_path(project: Path) -> Path:
    return project / "artifacts" / "geometry_report.json"


def empty_report(project_id: str | None = None) -> dict[str, Any]:
    return {
        "version": "1.0",
        "id": project_id,
        "residuals": [],
        "summary": {"errors": 0, "warnings": 0, "info": 0},
    }


def residual(
    *,
    scene_id: str,
    kind: str,
    message: str,
    severity: str = "error",
    engine: str | None = None,
    box_a: list[float] | None = None,
    box_b: list[float] | None = None,
    check_id: str | None = None,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    kind_s = kind if kind in KINDS else "other"
    sev = severity if severity in SEVERITIES else "error"
    cid = check_id or f"geom:{scene_id}:{kind_s}"
    out: dict[str, Any] = {
        "check_id": cid,
        "scene_id": scene_id,
        "kind": kind_s,
        "severity": sev,
        "message": message,
        "engine": engine,
    }
    if box_a is not None:
        out["box_a"] = box_a
    if box_b is not None:
        out["box_b"] = box_b
    if meta:
        out["meta"] = meta
    return out


def summarize(residuals: list[dict[str, Any]]) -> dict[str, int]:
    counts = {"errors": 0, "warnings": 0, "info": 0}
    for r in residuals:
        sev = r.get("severity") or "error"
        if sev == "warning":
            counts["warnings"] += 1
        elif sev == "info":
            counts["info"] += 1
        else:
            counts["errors"] += 1
    return counts


def write_report(project: Path, report: dict[str, Any]) -> Path:
    path = report_path(project)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(report)
    payload.setdefault("version", "1.0")
    residuals = list(payload.get("residuals") or [])
    payload["residuals"] = residuals
    payload["summary"] = summarize(residuals)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def load_report(project: Path) -> dict[str, Any] | None:
    path = report_path(project)
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def boxes_overlap(a: list[float], b: list[float], *, min_iou: float = 0.05) -> bool:
    """Axis-aligned boxes as [x, y, w, h] in normalized 0–1 or pixel space."""
    if len(a) < 4 or len(b) < 4:
        return False
    ax0, ay0, aw, ah = a[:4]
    bx0, by0, bw, bh = b[:4]
    ax1, ay1 = ax0 + aw, ay0 + ah
    bx1, by1 = bx0 + bw, by0 + bh
    ix0, iy0 = max(ax0, bx0), max(ay0, by0)
    ix1, iy1 = min(ax1, bx1), min(ay1, by1)
    iw, ih = max(0.0, ix1 - ix0), max(0.0, iy1 - iy0)
    inter = iw * ih
    if inter <= 0:
        return False
    union = aw * ah + bw * bh - inter
    if union <= 0:
        return inter > 0
    return (inter / union) >= min_iou


def box_overflow(box: list[float], canvas: tuple[float, float] = (1.0, 1.0)) -> bool:
    if len(box) < 4:
        return False
    x, y, w, h = box[:4]
    cw, ch = canvas
    return x < 0 or y < 0 or x + w > cw + 1e-6 or y + h > ch + 1e-6


def probe_layout_boxes(
    scene_id: str,
    boxes: list[dict[str, Any]],
    *,
    engine: str = "remotion",
    canvas: tuple[float, float] = (1.0, 1.0),
) -> list[dict[str, Any]]:
    """Deterministic overlap / overflow checks on structured layout boxes.

    Each box: {id, x, y, w, h, label?, role?} with normalized or pixel coords.
    """
    residuals: list[dict[str, Any]] = []
    parsed: list[tuple[str, list[float]]] = []
    for i, b in enumerate(boxes):
        if not isinstance(b, dict):
            continue
        try:
            rect = [float(b["x"]), float(b["y"]), float(b["w"]), float(b["h"])]
        except (KeyError, TypeError, ValueError):
            continue
        bid = str(b.get("id") or f"box{i}")
        parsed.append((bid, rect))
        if box_overflow(rect, canvas):
            residuals.append(
                residual(
                    scene_id=scene_id,
                    kind="overflow",
                    severity="error",
                    engine=engine,
                    message=f"{bid} overflows canvas {canvas}",
                    box_a=rect,
                    check_id=f"geom:{scene_id}:overflow:{bid}",
                )
            )
        # Small text heuristic: height < 2% of canvas when role is text
        role = str(b.get("role") or "")
        if role in ("text", "title", "caption") and canvas[1] > 0:
            if rect[3] / canvas[1] < 0.02:
                residuals.append(
                    residual(
                        scene_id=scene_id,
                        kind="small_text",
                        severity="warning",
                        engine=engine,
                        message=f"{bid} text height < 2% of canvas",
                        box_a=rect,
                        check_id=f"geom:{scene_id}:small_text:{bid}",
                    )
                )
    for i in range(len(parsed)):
        for j in range(i + 1, len(parsed)):
            id_a, a = parsed[i]
            id_b, b = parsed[j]
            if boxes_overlap(a, b):
                residuals.append(
                    residual(
                        scene_id=scene_id,
                        kind="overlap",
                        severity="error",
                        engine=engine,
                        message=f"{id_a} overlaps {id_b}",
                        box_a=a,
                        box_b=b,
                        check_id=f"geom:{scene_id}:overlap:{id_a}:{id_b}",
                    )
                )
    return residuals


def merge_engine_hits(
    scene_id: str,
    hits: list[dict[str, Any]],
    *,
    engine: str,
) -> list[dict[str, Any]]:
    """Map LTX / Blender / cartoon probe hits into unified residuals."""
    out: list[dict[str, Any]] = []
    for i, h in enumerate(hits):
        if not isinstance(h, dict):
            continue
        kind = str(h.get("kind") or h.get("rule") or "other")
        if "overlap" in kind or kind == "collision":
            kind = "overlap"
        elif "overflow" in kind or "out_of" in kind:
            kind = "overflow"
        elif "contrast" in kind:
            kind = "low_contrast"
        elif "camera" in kind or "block" in kind:
            kind = "camera_block"
        elif "place" in kind or "anchor" in kind:
            kind = "placement"
        level = str(h.get("level") or h.get("severity") or "error")
        if level in ("error", "fail", "critical"):
            sev = "error"
        elif level in ("warn", "warning"):
            sev = "warning"
        else:
            sev = "info"
        msg = str(h.get("message") or h.get("msg") or kind)
        out.append(
            residual(
                scene_id=scene_id,
                kind=kind,
                severity=sev,
                engine=engine,
                message=msg,
                check_id=str(h.get("check_id") or f"geom:{scene_id}:{engine}:{i}"),
                meta={k: v for k, v in h.items() if k not in ("message", "msg", "level", "severity")},
            )
        )
    return out


def compose_blocking_errors(
    report: dict[str, Any] | None,
    plan: dict[str, Any] | None,
) -> list[str]:
    """Errors for code_motion scenes with open overlap/overflow residuals."""
    if not report:
        return []
    code_scenes = set()
    if plan:
        for s in plan.get("scenes") or []:
            if isinstance(s, dict) and s.get("visual_mode") == "code_motion":
                code_scenes.add(str(s.get("id") or ""))
    errors: list[str] = []
    for r in report.get("residuals") or []:
        if not isinstance(r, dict):
            continue
        if r.get("severity") != "error":
            continue
        if r.get("kind") not in ("overlap", "overflow", "occlusion", "camera_block"):
            continue
        sid = str(r.get("scene_id") or "")
        if code_scenes and sid not in code_scenes:
            continue
        errors.append(
            f"geometry {r.get('check_id')}: {r.get('message')} "
            f"(scene={sid} kind={r.get('kind')})"
        )
    return errors


def check_ids_passed(report: dict[str, Any] | None) -> set[str]:
    """check_ids that currently have no error residual (for repair gate)."""
    if not report:
        return set()
    failed = {
        str(r.get("check_id"))
        for r in (report.get("residuals") or [])
        if isinstance(r, dict) and r.get("severity") == "error" and r.get("check_id")
    }
    all_ids = {
        str(r.get("check_id"))
        for r in (report.get("residuals") or [])
        if isinstance(r, dict) and r.get("check_id")
    }
    return all_ids - failed
