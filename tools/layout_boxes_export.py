#!/usr/bin/env python3
"""Export / normalize artifacts/layout_boxes.json for geometry_probe.

Richer Remotion DirectProbe / Manim live bbox exporters stay optional; this
tool is the stable handoff shape so compose can block overlap/overflow when a
report exists.

  uv run tools/layout_boxes_export.py stub --project projects/<name>
  uv run tools/layout_boxes_export.py from-json --project projects/<name> --input boxes.json
  uv run tools/layout_boxes_export.py manim-note  # print Manim annotation convention

Shape (geometry_probe):
  { "scenes": { "<id>": { "engine": "remotion"|"manim", "canvas": [1,1]|[w,h],
      "boxes": [{"id","x","y","w","h","role"?}] } } }
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _project(raw: str) -> Path:
    p = Path(raw).resolve()
    if not p.is_dir():
        raise SystemExit(f"error: project not found: {p}")
    return p


def _out_path(project: Path, out: str | None) -> Path:
    return Path(out).resolve() if out else (project / "artifacts" / "layout_boxes.json")


def _normalize_box(raw: dict, index: int) -> dict | None:
    if not isinstance(raw, dict):
        return None
    try:
        # Accept either x,y,w,h or left,top,width,height or Remotion-ish
        if all(k in raw for k in ("x", "y", "w", "h")):
            x, y, w, h = float(raw["x"]), float(raw["y"]), float(raw["w"]), float(raw["h"])
        elif all(k in raw for k in ("left", "top", "width", "height")):
            x, y, w, h = (
                float(raw["left"]),
                float(raw["top"]),
                float(raw["width"]),
                float(raw["height"]),
            )
        elif all(k in raw for k in ("x1", "y1", "x2", "y2")):
            x1, y1, x2, y2 = float(raw["x1"]), float(raw["y1"]), float(raw["x2"]), float(raw["y2"])
            x, y, w, h = x1, y1, max(0.0, x2 - x1), max(0.0, y2 - y1)
        else:
            return None
    except (TypeError, ValueError):
        return None
    box = {
        "id": str(raw.get("id") or raw.get("name") or f"box{index}"),
        "x": x,
        "y": y,
        "w": w,
        "h": h,
    }
    if raw.get("role"):
        box["role"] = str(raw["role"])
    if raw.get("label"):
        box["label"] = str(raw["label"])
    return box


def cmd_stub(args: argparse.Namespace) -> int:
    project = _project(args.project)
    scenes: dict = {}
    plan_path = project / "artifacts" / "scene_plan.json"
    if plan_path.is_file():
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        for sc in plan.get("scenes") or []:
            if not isinstance(sc, dict):
                continue
            sid = str(sc.get("id") or sc.get("scene_id") or "")
            if not sid:
                continue
            # Placeholder title/body boxes in normalized 0-1 space for agents to fill.
            scenes[sid] = {
                "engine": str(sc.get("engine") or "remotion"),
                "canvas": [1.0, 1.0],
                "boxes": [
                    {"id": "title", "x": 0.08, "y": 0.08, "w": 0.84, "h": 0.12, "role": "title"},
                    {"id": "body", "x": 0.08, "y": 0.24, "w": 0.84, "h": 0.2, "role": "text"},
                ],
                "note": "Replace stub boxes with measured Remotion/Manim bboxes before compose.",
            }
    if not scenes:
        scenes["scene_1"] = {
            "engine": "remotion",
            "canvas": [1.0, 1.0],
            "boxes": [
                {"id": "title", "x": 0.08, "y": 0.08, "w": 0.84, "h": 0.12, "role": "title"},
            ],
            "note": "No scene_plan; stub scene_1 only.",
        }

    payload = {"version": "1.0", "scenes": scenes}
    out = _out_path(project, args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote stub {out} ({len(scenes)} scene(s))")
    print("next: fill real boxes, then uv run tools/geometry_probe.py --project …")
    return 0


def cmd_from_json(args: argparse.Namespace) -> int:
    project = _project(args.project)
    src = Path(args.input).resolve()
    if not src.is_file():
        print(f"error: input not found: {src}", file=sys.stderr)
        return 1
    raw = json.loads(src.read_text(encoding="utf-8"))
    scenes_in = raw.get("scenes") if isinstance(raw, dict) else None
    if scenes_in is None and isinstance(raw, dict) and "boxes" in raw:
        scenes_in = {str(raw.get("id") or "scene_1"): raw}
    if isinstance(scenes_in, list):
        scenes_in = {str(s.get("id")): s for s in scenes_in if isinstance(s, dict) and s.get("id")}
    if not isinstance(scenes_in, dict) or not scenes_in:
        print("error: expected {scenes:{id:{boxes:[…]}}} or {boxes:[…]}", file=sys.stderr)
        return 1

    scenes: dict = {}
    for sid, entry in scenes_in.items():
        if not isinstance(entry, dict):
            continue
        boxes_raw = entry.get("boxes") or []
        boxes = []
        for i, b in enumerate(boxes_raw):
            nb = _normalize_box(b, i) if isinstance(b, dict) else None
            if nb:
                boxes.append(nb)
        canvas = entry.get("canvas") or [1.0, 1.0]
        try:
            cw, ch = float(canvas[0]), float(canvas[1])
        except (TypeError, ValueError, IndexError):
            cw, ch = 1.0, 1.0
        scenes[str(sid)] = {
            "engine": str(entry.get("engine") or args.engine),
            "canvas": [cw, ch],
            "boxes": boxes,
        }

    payload = {"version": "1.0", "scenes": scenes, "source": str(src)}
    out = _out_path(project, args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out} ({len(scenes)} scene(s))")
    if args.probe:
        import subprocess

        return subprocess.call(
            ["uv", "run", "tools/geometry_probe.py", "--project", str(project), "--layout", str(out)],
            cwd=str(ROOT),
        )
    return 0


def cmd_manim_note(args: argparse.Namespace) -> int:
    note = {
        "convention": "Manim bbox exporter handoff",
        "how": (
            "After a scene plays, collect each Mobject.get_bounding_box() in scene "
            "coordinates, normalize by frame width/height into x,y,w,h in [0,1], "
            "then write {scenes:{<id>:{engine:'manim', canvas:[1,1], boxes:[…]}}}."
        ),
        "roles": ["title", "text", "caption", "chart", "other"],
        "next": "uv run tools/layout_boxes_export.py from-json --project … --input manim_boxes.json --probe",
    }
    print(json.dumps(note, indent=2) if args.json else note["how"])
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_stub = sub.add_parser("stub", help="Write placeholder boxes from scene_plan")
    p_stub.add_argument("--project", required=True)
    p_stub.add_argument("--out", help="default artifacts/layout_boxes.json")
    p_stub.set_defaults(func=cmd_stub)

    p_from = sub.add_parser("from-json", help="Normalize measured boxes into layout_boxes.json")
    p_from.add_argument("--project", required=True)
    p_from.add_argument("--input", required=True, help="Raw boxes JSON")
    p_from.add_argument("--out", help="default artifacts/layout_boxes.json")
    p_from.add_argument("--engine", default="remotion", help="Default engine label")
    p_from.add_argument("--probe", action="store_true", help="Run geometry_probe after write")
    p_from.set_defaults(func=cmd_from_json)

    p_note = sub.add_parser("manim-note", help="Print Manim bbox export convention")
    p_note.add_argument("--json", action="store_true")
    p_note.set_defaults(func=cmd_manim_note)

    args = ap.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
