#!/usr/bin/env python3
"""Validate / lint / plan an LTX storyboard manifest (AI Coding ↔ render contract).

  uv run tools/ltx_storyboard.py validate examples/ltx-storyboard/storyboard.json
  uv run tools/ltx_storyboard.py lint-prompt --mode i2v --text "Slow push-in as..."
  uv run tools/ltx_storyboard.py plan examples/ltx-storyboard/storyboard.json
  uv run tools/ltx_storyboard.py render-missing examples/ltx-storyboard/storyboard.json --out-dir out/ltx
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.ltx.compile import compile_shot_prompt, compile_t2v_prose  # noqa: E402
from lib.ltx.prompt_lint import hits_block_render, lint_prompt  # noqa: E402
from lib.ltx.storyboard import load_storyboard, resolve_shot_prompt, validate_storyboard  # noqa: E402


def _print_hits(hits) -> int:
    errors = 0
    for h in hits:
        mark = "!!" if h.level == "error" else "??"
        print(f"{mark} [{h.level}] {h.rule}: {h.message}")
        if h.level == "error":
            errors += 1
    return errors


def cmd_validate(args: argparse.Namespace) -> int:
    data = load_storyboard(Path(args.storyboard))
    hits = validate_storyboard(data)
    if not hits:
        print(f"OK {args.storyboard}: {len(data.get('shots', []))} shots")
        return 0
    n = _print_hits(hits)
    return 1 if n else 0


def cmd_compile(args: argparse.Namespace) -> int:
    """Compile brief → prose for one shot or whole board."""
    if args.storyboard:
        data = load_storyboard(Path(args.storyboard))
        out = []
        for shot in data.get("shots", []):
            prose = resolve_shot_prompt(shot)
            out.append({"id": shot.get("id"), "mode": shot.get("mode"), "prompt": prose})
        print(json.dumps({"shots": out}, indent=2, ensure_ascii=False))
        return 0
    brief = {
        "shot": args.shot,
        "scene": args.scene,
        "action": args.action,
        "character": args.character,
        "camera": args.camera,
        "audio": args.audio,
    }
    if args.mode == "i2v":
        from lib.ltx.prompt_rules import compile_i2v_motion

        prose = compile_i2v_motion(
            action=args.action or "subtle natural motion",
            camera=args.camera or "gentle camera move",
            audio=args.audio or "",
        )
    else:
        prose = compile_t2v_prose(brief)
    print(prose)
    hits = lint_prompt(prose, mode=args.mode, duration_sec=args.duration)
    n = _print_hits(hits)
    return 1 if (n and not args.warn_only) else 0


def cmd_lint_prompt(args: argparse.Namespace) -> int:
    text = args.text
    if args.file:
        text = Path(args.file).read_text(encoding="utf-8")
    hits = lint_prompt(text, mode=args.mode, duration_sec=args.duration)
    if not hits:
        print("OK prompt clean")
        return 0
    n = _print_hits(hits)
    return 1 if (n and not args.warn_only) else 0


def cmd_plan(args: argparse.Namespace) -> int:
    data = load_storyboard(Path(args.storyboard))
    hits = validate_storyboard(data)
    err = _print_hits([h for h in hits if h.level == "error"])
    for h in hits:
        if h.level != "error":
            print(f"?? [{h.level}] {h.rule}: {h.message}")
    plan = []
    for shot in data.get("shots", []):
        out = shot.get("output") or f"{shot['id']}.mp4"
        resolved = {**shot, "prompt": resolve_shot_prompt(shot)}
        plan.append(
            {
                "id": shot["id"],
                "mode": shot["mode"],
                "output": out,
                "prompt": resolved["prompt"],
                "cmd": _shot_cmd(resolved, out, quality=shot.get("quality", "fast")),
            }
        )
    print(json.dumps({"shots": plan, "blocking_errors": err}, indent=2, ensure_ascii=False))
    return 1 if err else 0


def _shot_cmd(shot: dict, out: str, quality: str) -> list[str]:
    prompt = shot.get("prompt") or compile_shot_prompt(shot)
    cmd = [
        "uv",
        "run",
        "tools/ltx2.py",
        "--prompt",
        prompt,
        "--width",
        str(shot["width"]),
        "--height",
        str(shot["height"]),
        "--num-frames",
        str(shot["num_frames"]),
        "--fps",
        str(shot.get("fps", 24)),
        "--quality",
        quality,
        "--output",
        out,
        "--no-open",
        "--lint",
        "--cache",
    ]
    if shot.get("seed") is not None:
        cmd += ["--seed", str(shot["seed"])]
    if shot.get("input"):
        cmd += ["--input", str(shot["input"]), "--i2v-mode"]
    if shot.get("negative_prompt"):
        cmd += ["--negative-prompt", shot["negative_prompt"]]
    if shot.get("lora"):
        cmd += ["--lora", shot["lora"]]
    return cmd


def cmd_render_missing(args: argparse.Namespace) -> int:
    data = load_storyboard(Path(args.storyboard))
    if hits_block_render(validate_storyboard(data)):
        print("storyboard has blocking errors; run validate first", file=sys.stderr)
        return 1
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for shot in data["shots"]:
        out = out_dir / (shot.get("output") or f"{shot['id']}.mp4")
        if out.exists() and not args.force:
            print(f"skip {shot['id']} (exists)")
            continue
        resolved = {**shot, "prompt": resolve_shot_prompt(shot)}
        cmd = _shot_cmd(resolved, str(out), quality=args.quality)
        print("==>", " ".join(cmd[:8]), "...")
        r = subprocess.run(cmd, cwd=ROOT)
        if r.returncode:
            print(f"FAIL {shot['id']}", file=sys.stderr)
            return r.returncode
    print("done")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate", help="schema + prompt + geometry lint")
    p_val.add_argument("storyboard")
    p_val.set_defaults(func=cmd_validate)

    p_comp = sub.add_parser("compile", help="compile brief → LTX cinematic prose")
    p_comp.add_argument("storyboard", nargs="?", default="")
    p_comp.add_argument("--mode", choices=["t2v", "i2v", "multishot"], default="t2v")
    p_comp.add_argument("--shot", default="")
    p_comp.add_argument("--scene", default="")
    p_comp.add_argument("--action", default="")
    p_comp.add_argument("--character", default="")
    p_comp.add_argument("--camera", default="")
    p_comp.add_argument("--audio", default="")
    p_comp.add_argument("--duration", type=float, default=5.0)
    p_comp.add_argument("--warn-only", action="store_true")
    p_comp.set_defaults(func=cmd_compile)

    p_lint = sub.add_parser("lint-prompt", help="lint one prompt string or file")
    p_lint.add_argument("--mode", choices=["t2v", "i2v", "multishot"], default="t2v")
    p_lint.add_argument("--text", default="")
    p_lint.add_argument("--file")
    p_lint.add_argument("--duration", type=float, default=5.0)
    p_lint.add_argument("--warn-only", action="store_true")
    p_lint.set_defaults(func=cmd_lint_prompt)

    p_plan = sub.add_parser("plan", help="print render plan JSON")
    p_plan.add_argument("storyboard")
    p_plan.set_defaults(func=cmd_plan)

    p_run = sub.add_parser("render-missing", help="call ltx2 for shots without outputs")
    p_run.add_argument("storyboard")
    p_run.add_argument("--out-dir", required=True)
    p_run.add_argument("--quality", default="fast", choices=["fast", "standard"])
    p_run.add_argument("--force", action="store_true")
    p_run.set_defaults(func=cmd_render_missing)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
