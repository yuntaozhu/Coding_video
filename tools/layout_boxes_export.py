#!/usr/bin/env python3
"""Export / normalize artifacts/layout_boxes.json for geometry_probe.

Live exporters:
  remotion     — bundle Remotion + qc_layout.mjs text bboxes → layout_boxes
  from-qc-json — convert a saved qc_layout JSON dump
  from-manim   — normalize Manim record_box / layout JSON
  stub / from-json / manim-note — handoff + docs

  uv run tools/layout_boxes_export.py stub --project projects/<name>
  uv run tools/layout_boxes_export.py from-json --project projects/<name> --input boxes.json
  uv run tools/layout_boxes_export.py from-qc-json --project projects/<name> --input audit.json
  uv run tools/layout_boxes_export.py remotion --project projects/<name>
  uv run tools/layout_boxes_export.py from-manim --project projects/<name> --input clip.layout.json
  uv run tools/layout_boxes_export.py manim-note

Shape (geometry_probe):
  { "scenes": { "<id>": { "engine": "remotion"|"manim", "canvas": [1,1]|[w,h],
      "boxes": [{"id","x","y","w","h","role"?}] } } }
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.production.layout_boxes_io import (  # noqa: E402
    layout_doc_from_manim,
    layout_doc_from_qc,
)


def _project(raw: str) -> Path:
    p = Path(raw).resolve()
    if not p.is_dir():
        raise SystemExit(f"error: project not found: {p}")
    return p


def _out_path(project: Path, out: str | None) -> Path:
    return Path(out).resolve() if out else (project / "artifacts" / "layout_boxes.json")


def _write_payload(project: Path, out: str | None, payload: dict, *, probe: bool) -> int:
    dest = _out_path(project, out)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    n = len(payload.get("scenes") or {})
    print(f"wrote {dest} ({n} scene(s))")
    if probe:
        return subprocess.call(
            ["uv", "run", "tools/geometry_probe.py", "--project", str(project), "--layout", str(dest)],
            cwd=str(ROOT),
        )
    return 0


def _merge_scenes(existing: dict | None, incoming: dict) -> dict:
    base = dict(existing or {})
    for sid, entry in (incoming or {}).items():
        base[str(sid)] = entry
    return base


def _load_existing(path: Path) -> dict:
    if not path.is_file():
        return {"version": "1.0", "scenes": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"version": "1.0", "scenes": {}}
    if not isinstance(data, dict):
        return {"version": "1.0", "scenes": {}}
    scenes = data.get("scenes") if isinstance(data.get("scenes"), dict) else {}
    return {"version": str(data.get("version") or "1.0"), "scenes": scenes}


def _normalize_box(raw: dict, index: int) -> dict | None:
    if not isinstance(raw, dict):
        return None
    try:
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

    return _write_payload(project, args.out, {"version": "1.0", "scenes": scenes}, probe=False)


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
    if args.merge:
        dest = _out_path(project, args.out)
        prev = _load_existing(dest)
        payload["scenes"] = _merge_scenes(prev.get("scenes"), scenes)
        payload["version"] = prev.get("version") or "1.0"
    return _write_payload(project, args.out, payload, probe=args.probe)


def cmd_from_qc_json(args: argparse.Namespace) -> int:
    project = _project(args.project)
    src = Path(args.input).resolve()
    if not src.is_file():
        print(f"error: input not found: {src}", file=sys.stderr)
        return 1
    audit = json.loads(src.read_text(encoding="utf-8"))
    if not isinstance(audit, dict):
        print("error: qc_layout JSON must be an object", file=sys.stderr)
        return 1
    doc = layout_doc_from_qc(audit, scene_id=args.scene_id, frame=args.frame)
    if args.merge:
        dest = _out_path(project, args.out)
        prev = _load_existing(dest)
        doc["scenes"] = _merge_scenes(prev.get("scenes"), doc.get("scenes") or {})
        doc["version"] = prev.get("version") or doc.get("version") or "1.0"
    doc["source"] = str(src)
    return _write_payload(project, args.out, doc, probe=args.probe)


def _composition_prefer(project: Path) -> str | None:
    pj = project / "project.json"
    if not pj.is_file():
        return None
    try:
        data = json.loads(pj.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    for key in ("composition", "compositionId", "remotionComposition"):
        val = data.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    render = data.get("render") if isinstance(data.get("render"), dict) else {}
    for key in ("composition", "compositionId"):
        val = render.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def cmd_remotion(args: argparse.Namespace) -> int:
    """Bundle a Remotion project and measure text boxes via qc_layout.mjs."""
    project = _project(args.project)
    if not (project / "package.json").is_file():
        print(f"error: Remotion project needs package.json at {project}", file=sys.stderr)
        return 1
    node, npx = shutil.which("node"), shutil.which("npx")
    if not node or not npx:
        print("error: remotion export needs node and npx on PATH", file=sys.stderr)
        return 1
    if not (ROOT / "playwright" / "node_modules" / "playwright").exists():
        print("error: Playwright missing. Run: cd playwright && npm install", file=sys.stderr)
        return 1

    bundle = Path(tempfile.mkdtemp(prefix="layout-boxes-"))
    audit_path = project / "artifacts" / "qc_layout.json"
    try:
        print(f"bundling Remotion project at {project} …")
        r = subprocess.run(
            [npx, "remotion", "bundle", "--out-dir", str(bundle)],
            cwd=project,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
        )
        if r.returncode != 0:
            print(f"error: remotion bundle failed:\n{(r.stderr or r.stdout).strip()[-400:]}", file=sys.stderr)
            return 1
        cmd = [
            node,
            str(ROOT / "tools" / "qc_layout.mjs"),
            "--bundle",
            str(bundle),
            "--every",
            str(args.every),
        ]
        if args.composition:
            cmd += ["--composition", args.composition]
        else:
            prefer = _composition_prefer(project)
            if prefer:
                cmd += ["--prefer", prefer]
        print("measuring text boxes with qc_layout.mjs …")
        r = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=1800,
        )
        if r.returncode != 0:
            print(f"error: layout audit failed:\n{(r.stderr or '').strip()[-400:]}", file=sys.stderr)
            return 1
        if not r.stdout.strip():
            print("error: qc_layout printed nothing on stdout", file=sys.stderr)
            return 1
        try:
            audit = json.loads(r.stdout)
        except json.JSONDecodeError as e:
            print(f"error: qc_layout output is not JSON ({e})", file=sys.stderr)
            return 1

        audit_path.parent.mkdir(parents=True, exist_ok=True)
        if not args.no_save_audit:
            audit_path.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"saved audit {audit_path}")

        doc = layout_doc_from_qc(audit, scene_id=args.scene_id, frame=args.frame)
        if args.merge:
            dest = _out_path(project, args.out)
            prev = _load_existing(dest)
            doc["scenes"] = _merge_scenes(prev.get("scenes"), doc.get("scenes") or {})
            doc["version"] = prev.get("version") or doc.get("version") or "1.0"
        doc["source"] = "qc_layout"
        return _write_payload(project, args.out, doc, probe=args.probe)
    except subprocess.TimeoutExpired as e:
        print(f"error: timed out on {e.cmd[0] if e.cmd else 'subprocess'}", file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(bundle, ignore_errors=True)


def cmd_from_manim(args: argparse.Namespace) -> int:
    project = _project(args.project)
    src = Path(args.input).resolve()
    if not src.is_file():
        print(f"error: input not found: {src}", file=sys.stderr)
        return 1
    raw = json.loads(src.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        print("error: Manim layout JSON must be an object", file=sys.stderr)
        return 1

    # Already a layout_boxes document (from record_box tear_down).
    if isinstance(raw.get("scenes"), dict) and raw["scenes"]:
        doc = {
            "version": str(raw.get("version") or "1.0"),
            "scenes": raw["scenes"],
            "source": str(src),
        }
    else:
        boxes = raw.get("boxes") or raw.get("raw") or []
        if not isinstance(boxes, list) or not boxes:
            print("error: expected scenes{} or boxes[] / raw[]", file=sys.stderr)
            return 1
        fw = float(raw.get("frame_width") or args.frame_width)
        fh = float(raw.get("frame_height") or args.frame_height)
        sid = str(args.scene_id or raw.get("scene_id") or "ManimScene")
        doc = layout_doc_from_manim(boxes, scene_id=sid, frame_width=fw, frame_height=fh)
        doc["source"] = str(src)

    if args.merge:
        dest = _out_path(project, args.out)
        prev = _load_existing(dest)
        doc["scenes"] = _merge_scenes(prev.get("scenes"), doc.get("scenes") or {})
        doc["version"] = prev.get("version") or doc.get("version") or "1.0"

    return _write_payload(project, args.out, doc, probe=args.probe)


def cmd_manim_note(args: argparse.Namespace) -> int:
    note = {
        "convention": "Manim bbox exporter",
        "how": (
            "In a ToolkitScene, call self.record_box(mobject, 'title', role='title') after "
            "the mobject lands. manim_render sets MANIM_TOOLKIT_LAYOUT and writes "
            "<clip>.layout.json on tear_down. Then: "
            "uv run tools/layout_boxes_export.py from-manim --project … --input clip.layout.json --probe"
        ),
        "roles": ["title", "text", "caption", "chart", "other"],
        "coords": "Manim origin centre / y-up → layout_boxes top-left / y-down, normalized [0,1]",
        "next": "uv run tools/layout_boxes_export.py from-manim --project … --input <clip>.layout.json --probe",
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
    p_from.add_argument("--merge", action="store_true", help="Merge into existing layout_boxes.json")
    p_from.add_argument("--probe", action="store_true", help="Run geometry_probe after write")
    p_from.set_defaults(func=cmd_from_json)

    p_qc = sub.add_parser("from-qc-json", help="Convert qc_layout.mjs JSON into layout_boxes.json")
    p_qc.add_argument("--project", required=True)
    p_qc.add_argument("--input", required=True, help="Saved qc_layout stdout JSON")
    p_qc.add_argument("--out", help="default artifacts/layout_boxes.json")
    p_qc.add_argument("--scene-id", help="Override scene id (default: composition id)")
    p_qc.add_argument("--frame", type=int, help="Pick texts from this sample frame (default: mid)")
    p_qc.add_argument("--merge", action="store_true")
    p_qc.add_argument("--probe", action="store_true")
    p_qc.set_defaults(func=cmd_from_qc_json)

    p_rem = sub.add_parser("remotion", help="Bundle Remotion + measure text boxes via Playwright")
    p_rem.add_argument("--project", required=True)
    p_rem.add_argument("--out", help="default artifacts/layout_boxes.json")
    p_rem.add_argument("--composition", help="Remotion composition id")
    p_rem.add_argument("--scene-id", help="Override layout scene id")
    p_rem.add_argument("--frame", type=int, help="Sample frame for boxes (default: mid)")
    p_rem.add_argument("--every", type=float, default=1.0, help="qc_layout sample interval seconds")
    p_rem.add_argument("--no-save-audit", action="store_true", help="Skip artifacts/qc_layout.json")
    p_rem.add_argument("--merge", action="store_true")
    p_rem.add_argument("--probe", action="store_true")
    p_rem.set_defaults(func=cmd_remotion)

    p_man = sub.add_parser("from-manim", help="Normalize Manim layout JSON into layout_boxes.json")
    p_man.add_argument("--project", required=True)
    p_man.add_argument("--input", required=True, help="<clip>.layout.json from manim_render")
    p_man.add_argument("--out", help="default artifacts/layout_boxes.json")
    p_man.add_argument("--scene-id", help="Override scene id when input has no scenes{}")
    p_man.add_argument("--frame-width", type=float, default=14.222, help="Manim frame_width fallback")
    p_man.add_argument("--frame-height", type=float, default=8.0, help="Manim frame_height fallback")
    p_man.add_argument("--merge", action="store_true")
    p_man.add_argument("--probe", action="store_true")
    p_man.set_defaults(func=cmd_from_manim)

    p_note = sub.add_parser("manim-note", help="Print Manim bbox export convention")
    p_note.add_argument("--json", action="store_true")
    p_note.set_defaults(func=cmd_manim_note)

    args = ap.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
