#!/usr/bin/env python3
"""List / validate look ↔ JS ↔ Blender associations.

Usage:
    uv run tools/look_crosswalk.py
    uv run tools/look_crosswalk.py --json
    uv run tools/look_crosswalk.py --check
    uv run tools/look_crosswalk.py --project projects/gauss-mirror
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CROSSWALK = ROOT / "lib" / "production" / "look_crosswalk.json"
BLENDER_LIB = ROOT / "assets" / "blender"


def load() -> dict:
    return json.loads(CROSSWALK.read_text(encoding="utf-8"))


def _preset_exists(kind: str, name: str) -> bool:
    if name == "*":
        return True
    return (BLENDER_LIB / kind / f"{name}.json").is_file()


def check(doc: dict) -> list[str]:
    errors: list[str] = []
    kind_map = {
        "sets": "sets",
        "cameras": "cameras",
        "lighting": "lighting",
        "actions": "actions",
        "sounds": "sounds",
        "props": "props",
    }
    for entry in doc.get("entries") or []:
        look = entry.get("look", "?")
        blender = entry.get("blender") or {}
        for key, folder in kind_map.items():
            for name in blender.get(key) or []:
                if not _preset_exists(folder, name):
                    errors.append(f"{look}: missing blender {folder}/{name}.json")
        for path in entry.get("js") or []:
            if path.startswith("examples/") or path.startswith("lib/"):
                p = ROOT / path.split()[0]
                if not p.exists() and not any(ROOT.glob(path.split()[0])):
                    # allow globs / descriptive tokens without path
                    if "/" in path and not path.endswith(".tsx") and " " not in path:
                        if not (ROOT / path).exists():
                            errors.append(f"{look}: missing js path {path}")
                    elif path.endswith((".tsx", ".ts", ".mjs", ".py", ".md")):
                        if not (ROOT / path).exists():
                            errors.append(f"{look}: missing js path {path}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--check", action="store_true", help="Exit 1 if blender presets missing")
    parser.add_argument("--project", help="Print project_hooks for this project stem")
    args = parser.parse_args(argv)
    doc = load()
    if args.project:
        stem = Path(args.project).name
        hooks = (doc.get("project_hooks") or {}).get(stem, [])
        if args.json:
            print(json.dumps(hooks, ensure_ascii=False, indent=2))
        else:
            print(f"look crosswalk · {stem}")
            for h in hooks:
                print(f"  {h.get('shot')}: look={h.get('look')} js={h.get('js')}")
                print(f"           blender: {h.get('blender')}")
        return 0
    if args.check:
        errors = check(doc)
        if errors:
            for e in errors:
                print(f"error: {e}", file=sys.stderr)
            return 1
        print(f"look_crosswalk ok ({len(doc.get('entries') or [])} looks)")
        return 0
    if args.json:
        print(json.dumps(doc, ensure_ascii=False, indent=2))
        return 0
    print("look crosswalk")
    for entry in doc.get("entries") or []:
        look = entry.get("look")
        js = ", ".join(entry.get("js") or [])[:80]
        print(f"  [{look}]")
        print(f"    js: {js}")
        b = entry.get("blender") or {}
        for k in ("sets", "cameras", "lighting", "actions", "sounds", "props"):
            vals = b.get(k) or []
            if vals:
                print(f"    blender.{k}: {', '.join(vals)}")
        print(f"    mount: {entry.get('mount')}")
    print(f"source: {CROSSWALK.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
