#!/usr/bin/env python3
"""Report readiness of 3D / 2D / JS audio stacks used with Remotion.

Web / JS samples (examples/*/package.json or a --project remotion/package.json):
  three / r3f, babylon, pixi, rapier (sim bake), tone, lottie, gsap, p5, anime,
  konva, zdog, two, d3, paper, svg, rough

Offline Python:
  blender (tools/blender_render.py doctor --no-bench)
  manim   (tools/manim_render.py doctor)

Crosswalk (look ↔ JS ↔ Blender presets):
  uv run tools/look_crosswalk.py --check

Usage:
    uv run tools/render_engines_doctor.py
    uv run tools/render_engines_doctor.py --project projects/gauss-mirror --json
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

MARKERS: dict[str, tuple[str, ...]] = {
    "three": ("three", "@remotion/three"),
    "r3f": ("@react-three/fiber", "@react-three/drei"),
    "babylon": ("@babylonjs/core", "babylonjs"),
    "pixi": ("pixi.js", "@pixi/react"),
    "rapier": ("@dimforge/rapier3d-compat", "@react-three/rapier", "@dimforge/rapier3d"),
    "tone": ("tone",),
    "lottie": ("@remotion/lottie", "lottie-web"),
    "gsap": ("gsap",),
    "p5": ("p5",),
    "anime": ("animejs", "anime.js"),
    "konva": ("konva", "react-konva"),
    "zdog": ("zdog",),
    "two": ("two.js",),
    "d3": ("d3",),
    "paper": ("paper",),
    "svg": ("@svgdotjs/svg.js", "svg.js"),
    "rough": ("roughjs", "rough.js"),
}


def _load_deps(package_json: Path) -> set[str]:
    if not package_json.is_file():
        return set()
    try:
        data = json.loads(package_json.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return set()
    deps: set[str] = set()
    for key in ("dependencies", "devDependencies", "peerDependencies"):
        block = data.get(key) or {}
        if isinstance(block, dict):
            deps.update(block)
    return deps


def _package_paths(project: Path | None) -> list[Path]:
    paths = [
        ROOT / "examples" / "remotion-three" / "package.json",
        ROOT / "examples" / "remotion-babylon" / "package.json",
        ROOT / "examples" / "remotion-pixi" / "package.json",
        ROOT / "examples" / "remotion-sim-bake" / "package.json",
        ROOT / "examples" / "tone-offline" / "package.json",
        ROOT / "examples" / "remotion-lottie" / "package.json",
        ROOT / "examples" / "remotion-gsap" / "package.json",
        ROOT / "examples" / "remotion-p5" / "package.json",
        ROOT / "examples" / "remotion-anime" / "package.json",
        ROOT / "examples" / "remotion-konva" / "package.json",
        ROOT / "examples" / "remotion-zdog" / "package.json",
        ROOT / "examples" / "remotion-two" / "package.json",
        ROOT / "examples" / "remotion-d3" / "package.json",
        ROOT / "examples" / "remotion-paper" / "package.json",
        ROOT / "examples" / "remotion-svg" / "package.json",
        ROOT / "examples" / "remotion-rough" / "package.json",
    ]
    if project is not None:
        paths.extend([project / "package.json", project / "remotion" / "package.json"])
    return paths


def _scan_js(project: Path | None) -> dict[str, dict]:
    hits: dict[str, list[str]] = {k: [] for k in MARKERS}
    for path in _package_paths(project):
        deps = _load_deps(path)
        if not deps:
            continue
        try:
            rel = path.relative_to(ROOT).as_posix()
        except ValueError:
            rel = str(path)
        for name, pkgs in MARKERS.items():
            if any(p in deps for p in pkgs):
                hits[name].append(rel)

    look = {
        "three": "remotion_3d",
        "r3f": "remotion_3d",
        "babylon": "babylon_3d",
        "pixi": "pixi_2d",
        "rapier": "sim_bake",
        "tone": "audio bake (WAV → audio_features / addmusic)",
        "lottie": "remotion_2d",
        "gsap": "remotion_2d",
        "p5": "remotion_2d",
        "anime": "remotion_2d",
        "konva": "remotion_2d",
        "zdog": "remotion_2d",
        "two": "remotion_2d",
        "d3": "remotion_2d",
        "paper": "remotion_2d",
        "svg": "remotion_2d",
        "rough": "remotion_2d",
    }
    sample = {
        "three": "examples/remotion-three",
        "r3f": "examples/remotion-three",
        "babylon": "examples/remotion-babylon",
        "pixi": "examples/remotion-pixi",
        "rapier": "examples/remotion-sim-bake",
        "tone": "examples/tone-offline",
        "lottie": "examples/remotion-lottie",
        "gsap": "examples/remotion-gsap",
        "p5": "examples/remotion-p5",
        "anime": "examples/remotion-anime",
        "konva": "examples/remotion-konva",
        "zdog": "examples/remotion-zdog",
        "two": "examples/remotion-two",
        "d3": "examples/remotion-d3",
        "paper": "examples/remotion-paper",
        "svg": "examples/remotion-svg",
        "rough": "examples/remotion-rough",
    }
    out: dict[str, dict] = {}
    for name, found in hits.items():
        out[name] = {
            "ok": bool(found),
            "look": look[name],
            "sample": sample[name],
            "package_json": found,
        }
    return out


def _run_doctor(script: str) -> dict:
    cmd = [sys.executable, str(ROOT / "tools" / script), "doctor"]
    if script == "blender_render.py":
        cmd.append("--no-bench")
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "detail": str(exc)}
    detail = (proc.stdout or proc.stderr or "").strip().splitlines()
    return {
        "ok": proc.returncode == 0,
        "exit": proc.returncode,
        "detail": detail[-5:] if detail else [],
    }


def _crosswalk_status() -> dict:
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        from look_crosswalk import check, load  # noqa: WPS433
    except ImportError as exc:
        return {"ok": False, "path": "lib/production/look_crosswalk.json", "errors": [str(exc)]}
    doc = load()
    errors = check(doc)
    return {
        "ok": not errors,
        "path": "lib/production/look_crosswalk.json",
        "looks": len(doc.get("entries") or []),
        "errors": errors[:12],
        "tool": "tools/look_crosswalk.py",
    }


def build_report(project: Path | None = None) -> dict:
    js = _scan_js(project)
    blender = _run_doctor("blender_render.py")
    blender.update({"look": "offline_clip", "tool": "tools/blender_render.py"})
    manim = _run_doctor("manim_render.py")
    manim.update({"look": "offline_clip", "tool": "tools/manim_render.py"})
    crosswalk = _crosswalk_status()
    return {
        "project": str(project) if project else None,
        "engines": {
            "three_js": js["three"],
            "react_three_fiber": js["r3f"],
            "babylon_js": js["babylon"],
            "pixi_js": js["pixi"],
            "rapier_bake": js["rapier"],
            "tone_offline": js["tone"],
            "lottie": js["lottie"],
            "gsap": js["gsap"],
            "p5_js": js["p5"],
            "anime_js": js["anime"],
            "konva_js": js["konva"],
            "zdog_js": js["zdog"],
            "two_js": js["two"],
            "d3_js": js["d3"],
            "paper_js": js["paper"],
            "svg_js": js["svg"],
            "rough_js": js["rough"],
            "blender_bpy": blender,
            "manim": manim,
        },
        "routing": ".cursor/skills/render-layers/SKILL.md",
        "kickstart": ".claude/skills/remotion/kickstart-inventory.md",
        "crosswalk": crosswalk,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", help="Also scan this project's package.json files")
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit 1 when no JS sample deps and both Blender and Manim doctors fail",
    )
    args = parser.parse_args(argv)
    project = Path(args.project).resolve() if args.project else None
    if project is not None and not project.is_dir():
        print(f"not a directory: {project}", file=sys.stderr)
        return 2
    report = build_report(project)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("render engines doctor")
        for name, info in report["engines"].items():
            mark = "OK" if info.get("ok") else "MISSING"
            look = info.get("look", "")
            print(f"  [{mark}] {name:20} look={look}")
            if info.get("sample"):
                print(f"           sample: {info['sample']}")
            if info.get("package_json"):
                print(f"           deps: {', '.join(info['package_json'])}")
            if info.get("tool"):
                print(f"           tool: {info['tool']}")
            for line in info.get("detail") or []:
                print(f"           {line}")
        print(f"routing: {report['routing']}")
        print(f"kickstart: {report['kickstart']}")
        cw = report.get("crosswalk") or {}
        if isinstance(cw, dict):
            mark = "OK" if cw.get("ok") else "FAIL"
            print(f"crosswalk: [{mark}] {cw.get('path')} ({cw.get('looks', 0)} looks)")
            for err in cw.get("errors") or []:
                print(f"           {err}")
        else:
            print(f"crosswalk: {cw}")
    if not args.strict:
        return 0
    engines = report["engines"]
    has_web = any(
        engines[k]["ok"]
        for k in (
            "three_js",
            "babylon_js",
            "pixi_js",
            "rapier_bake",
            "tone_offline",
            "lottie",
            "gsap",
            "p5_js",
            "anime_js",
            "konva_js",
            "zdog_js",
            "two_js",
            "d3_js",
            "paper_js",
            "svg_js",
            "rough_js",
        )
    )
    has_offline = engines["blender_bpy"]["ok"] or engines["manim"]["ok"]
    cw_ok = True
    cw = report.get("crosswalk")
    if isinstance(cw, dict):
        cw_ok = bool(cw.get("ok"))
    return 0 if (has_web or has_offline) and cw_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
