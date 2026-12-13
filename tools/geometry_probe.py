#!/usr/bin/env python3
"""Build artifacts/geometry_report.json from structured layout boxes + engine hits.

Usage:
  uv run tools/geometry_probe.py --project projects/<name>
  uv run tools/geometry_probe.py --project projects/<name> --layout artifacts/layout_boxes.json
  uv run tools/geometry_probe.py --project projects/<name> --json

Layout file shape:
  { "scenes": { "s1": { "engine": "remotion", "canvas": [1,1], "boxes": [
      {"id": "title", "x": 0.1, "y": 0.1, "w": 0.8, "h": 0.12, "role": "title"},
      {"id": "body", "x": 0.1, "y": 0.15, "w": 0.8, "h": 0.2, "role": "text"}
  ]}}}

Also merges:
  - artifacts/ltx_geometry.json (or storyboard validate export)
  - artifacts/blender_camera_hits.json
  - cartoon placement via lib.cartoon.delivery_checks when available
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.production.geometry_report import (  # noqa: E402
    compose_blocking_errors,
    empty_report,
    load_report,
    merge_engine_hits,
    probe_layout_boxes,
    write_report,
)
from lib.production.scene_plan_io import load_scene_plan  # noqa: E402


def _load_json(path: Path) -> dict | list | None:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _merge_layout(project: Path, layout_path: Path | None, residuals: list) -> None:
    path = layout_path or (project / "artifacts" / "layout_boxes.json")
    data = _load_json(path)
    if not isinstance(data, dict):
        return
    scenes = data.get("scenes") or {}
    if isinstance(scenes, list):
        # allow [{id, boxes, ...}]
        scenes = {str(s.get("id")): s for s in scenes if isinstance(s, dict) and s.get("id")}
    for sid, entry in scenes.items():
        if not isinstance(entry, dict):
            continue
        boxes = entry.get("boxes") or []
        engine = str(entry.get("engine") or "remotion")
        canvas = entry.get("canvas") or [1.0, 1.0]
        try:
            cw, ch = float(canvas[0]), float(canvas[1])
        except (TypeError, ValueError, IndexError):
            cw, ch = 1.0, 1.0
        residuals.extend(
            probe_layout_boxes(str(sid), boxes, engine=engine, canvas=(cw, ch))
        )


def _merge_named(project: Path, rel: str, engine: str, residuals: list) -> None:
    data = _load_json(project / rel)
    if data is None:
        return
    if isinstance(data, list):
        residuals.extend(merge_engine_hits("project", data, engine=engine))
        return
    if not isinstance(data, dict):
        return
    if "residuals" in data:
        for r in data.get("residuals") or []:
            if isinstance(r, dict):
                residuals.append(r)
        return
    hits = data.get("hits") or data.get("errors") or data.get("findings") or []
    scene_id = str(data.get("scene_id") or data.get("id") or "project")
    if isinstance(hits, list):
        residuals.extend(merge_engine_hits(scene_id, hits, engine=engine))
    # per-scene map
    scenes = data.get("scenes")
    if isinstance(scenes, dict):
        for sid, entry in scenes.items():
            if isinstance(entry, list):
                residuals.extend(merge_engine_hits(str(sid), entry, engine=engine))
            elif isinstance(entry, dict):
                h = entry.get("hits") or entry.get("errors") or []
                if isinstance(h, list):
                    residuals.extend(merge_engine_hits(str(sid), h, engine=engine))


def _merge_cartoon(project: Path, residuals: list) -> None:
    try:
        from lib.cartoon.delivery_checks import check_placement_anchors
    except ImportError:
        return
    try:
        result = check_placement_anchors(project)
    except Exception:  # noqa: BLE001
        return
    if not isinstance(result, dict):
        return
    if result.get("ok"):
        return
    residuals.extend(
        merge_engine_hits(
            "cartoon",
            [
                {
                    "kind": "placement",
                    "level": "error" if not result.get("ok") else "info",
                    "message": result.get("detail") or result.get("message") or "placement anchors failed",
                    "check_id": result.get("id") or "geom:cartoon:placement",
                }
            ],
            engine="cartoon",
        )
    )


def build_report(project: Path, layout: Path | None = None) -> dict:
    report = empty_report(project.name)
    residuals: list = []
    _merge_layout(project, layout, residuals)
    _merge_named(project, "artifacts/ltx_geometry.json", "ltx", residuals)
    _merge_named(project, "artifacts/blender_camera_hits.json", "blender", residuals)
    _merge_named(project, "artifacts/manim_geometry.json", "manim", residuals)
    _merge_cartoon(project, residuals)
    report["residuals"] = residuals
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", required=True)
    ap.add_argument("--layout", type=Path, default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--check-compose", action="store_true", help="exit 1 if code_motion blocking residuals")
    args = ap.parse_args()

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    if not project.is_dir():
        print(f"error: not a directory: {project}", file=sys.stderr)
        return 1

    report = build_report(project, args.layout)
    path = write_report(project, report)
    plan = load_scene_plan(project)
    blocking = compose_blocking_errors(report, plan) if args.check_compose else []

    summary = {
        "ok": not blocking,
        "path": str(path),
        "summary": report.get("summary"),
        "blocking": blocking,
        "residual_count": len(report.get("residuals") or []),
    }
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(f"wrote {path} ({summary['residual_count']} residuals)")
        s = report.get("summary") or {}
        print(f"  errors={s.get('errors')} warnings={s.get('warnings')} info={s.get('info')}")
        for b in blocking:
            print(f"  !! {b}")
    return 1 if blocking else 0


if __name__ == "__main__":
    raise SystemExit(main())
