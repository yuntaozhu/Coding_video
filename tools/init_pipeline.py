#!/usr/bin/env python3
"""Scaffold OpenMontage-adapted pipeline files for a toolkit project.

Usage:
    uv run tools/init_pipeline.py --project projects/my-video \\
        --runtime ffmpeg --playbook teacher-explainer --promise teacher_explainer
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "docs" / "pipeline.example.yaml"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, help="projects/<name>")
    parser.add_argument(
        "--runtime",
        default="remotion",
        choices=("remotion", "openmotion", "hyperframes", "ffmpeg"),
    )
    parser.add_argument("--playbook", default="clean-professional")
    parser.add_argument("--promise", default="teacher_explainer")
    parser.add_argument(
        "--def",
        dest="pipeline_def",
        default=None,
        help="Copy stages from pipeline_defs/<name>.yaml (teacher-explainer|story-film|teaching-explainer|ltx-segment-film|…)",
    )
    parser.add_argument("--force", action="store_true", help="Overwrite pipeline.yaml")
    args = parser.parse_args()

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    if not project.is_dir():
        print(f"error: not a directory: {project}", file=sys.stderr)
        return 1

    # Apply defaults from pipeline def when provided
    if args.pipeline_def:
        def_path = ROOT / "pipeline_defs" / f"{args.pipeline_def}.yaml"
        if not def_path.exists():
            print(f"error: unknown pipeline def {args.pipeline_def!r} ({def_path})", file=sys.stderr)
            return 1
        # Minimal parse of default_* keys
        for line in def_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("default_playbook:"):
                args.playbook = line.split(":", 1)[1].strip()
            elif line.startswith("default_promise:"):
                args.promise = line.split(":", 1)[1].strip()
            elif line.startswith("default_runtime:"):
                args.runtime = line.split(":", 1)[1].strip()

    artifacts = project / "artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)

    pipe = project / "pipeline.yaml"
    if pipe.exists() and not args.force:
        print(f"keep {pipe} (use --force to overwrite)")
    else:
        if args.pipeline_def:
            def_path = ROOT / "pipeline_defs" / f"{args.pipeline_def}.yaml"
            text = def_path.read_text(encoding="utf-8")
            # Ensure top-level keys pipeline_gate expects
            if "render_runtime:" not in text:
                text = f"render_runtime: {args.runtime}\n" + text
            else:
                lines = []
                for line in text.splitlines():
                    if line.startswith("render_runtime:"):
                        lines.append(f"render_runtime: {args.runtime}")
                    elif line.startswith("delivery_promise:"):
                        lines.append(f"delivery_promise: {args.promise}")
                    elif line.startswith("style_playbook:"):
                        lines.append(f"style_playbook: {args.playbook}")
                    else:
                        lines.append(line)
                text = "\n".join(lines) + "\n"
            if "delivery_promise:" not in text:
                text = f"delivery_promise: {args.promise}\n" + text
            if "style_playbook:" not in text:
                text = f"style_playbook: {args.playbook}\n" + text
            if not text.lstrip().startswith("name:"):
                text = f"name: {project.name}\n" + text
            else:
                text = text.replace(
                    f"name: {args.pipeline_def}",
                    f"name: {project.name}",
                    1,
                )
        else:
            text = EXAMPLE.read_text(encoding="utf-8")
            text = text.replace("name: example-film", f"name: {project.name}")
            text = text.replace(
                "render_runtime: remotion  # remotion | openmotion | hyperframes | ffmpeg",
                f"render_runtime: {args.runtime}",
            )
            text = text.replace(
                "delivery_promise: teacher_explainer  # or full map under artifacts/scene_plan.json",
                f"delivery_promise: {args.promise}",
            )
            text = text.replace(
                "style_playbook: clean-professional  # styles/<name>.json",
                f"style_playbook: {args.playbook}",
            )
        pipe.write_text(text, encoding="utf-8")
        print(f"wrote {pipe}")

    pj_path = project / "project.json"
    if pj_path.exists():
        pj = json.loads(pj_path.read_text(encoding="utf-8"))
        changed = False
        if pj.get("render_runtime") != args.runtime:
            pj["render_runtime"] = args.runtime
            changed = True
        if not pj.get("delivery_promise"):
            pj["delivery_promise"] = args.promise
            changed = True
        if not pj.get("style_playbook"):
            pj["style_playbook"] = args.playbook
            changed = True
        if args.pipeline_def == "story-film" and not pj.get("require_dramatron"):
            pj["require_dramatron"] = True
            changed = True
        if args.pipeline_def in ("story-film", "teaching-explainer") and not pj.get("brand"):
            pj["brand"] = "default"
            changed = True
        if changed:
            pj_path.write_text(json.dumps(pj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"updated {pj_path}")
    else:
        pj = {
            "name": project.name,
            "phase": "planning",
            "render_runtime": args.runtime,
            "delivery_promise": args.promise,
            "style_playbook": args.playbook,
            "template": args.pipeline_def or project.name,
        }
        if args.pipeline_def == "story-film":
            pj["require_dramatron"] = True
            pj["brand"] = "default"
        if args.pipeline_def == "teaching-explainer":
            pj["brand"] = "default"
        pj_path.write_text(json.dumps(pj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {pj_path}")

    scene_plan = artifacts / "scene_plan.json"
    if not scene_plan.exists():
        if args.pipeline_def == "teaching-explainer":
            notes = (
                "Empty until teaching_scaffold from-vo. Author VOICEOVER-SCRIPT.md with "
                "## sections, then: uv run tools/teaching_scaffold.py from-vo --project <path>."
            )
        elif args.pipeline_def == "story-film":
            notes = (
                "Empty until dramatron_scaffold export. Run: "
                "uv run tools/dramatron_scaffold.py next --project <path>."
            )
        elif args.pipeline_def == "ltx-segment-film":
            notes = (
                "Empty until LTX storyboard export. Author artifacts/ltx_storyboard.json "
                "(or examples/ltx-storyboard), then: "
                "uv run tools/ltx_to_scene_plan.py --storyboard <board> --project <path> --force."
            )
        else:
            notes = (
                "Fill scenes before compose. Each needs shot_intent and visual_mode "
                "(code_motion | generated_plate | hybrid | live_action | static_graphic)."
            )
        stub = {
            "version": "1.0",
            "style_playbook": args.playbook,
            "delivery_promise": {
                "promise_type": args.promise,
                "motion_required": args.promise in ("motion_led", "avatar_presenter"),
                "source_required": False,
                "tone_mode": "educational",
                "quality_floor": "presentable",
            },
            "render_runtime": args.runtime,
            "require_visual_mode": args.runtime == "remotion",
            "scenes": [],
            "notes": notes,
        }
        scene_plan.write_text(json.dumps(stub, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {scene_plan} (empty scenes — fill before compose)")

    # Seed decision: runtime lock
    sys.path.insert(0, str(ROOT))
    from lib.production.checkpoint import append_decision

    append_decision(
        project,
        category="render_runtime_selection",
        subject="render_runtime",
        choice=args.runtime,
        reason=f"Locked via init_pipeline.py with playbook={args.playbook}",
        alternatives=[r for r in ("remotion", "openmotion", "hyperframes", "ffmpeg") if r != args.runtime],
        confidence=0.9,
    )
    print(f"appended artifacts/decision_log.jsonl")

    playbook_src = ROOT / "styles" / f"{args.playbook}.json"
    if playbook_src.exists():
        print(f"playbook: {playbook_src.relative_to(ROOT)}")
    else:
        print(f"warn: playbook {args.playbook} not found under styles/")

    proj = project.as_posix()
    if args.pipeline_def == "teaching-explainer":
        print("next: author VOICEOVER-SCRIPT.md with ## sections, then:")
        print(f"  uv run tools/teaching_scaffold.py from-vo --project {proj}")
        print(f"  uv run tools/teaching_scaffold.py next --project {proj}")
    elif args.pipeline_def == "story-film":
        print("next: hierarchical story scaffold, then:")
        print(f"  uv run tools/dramatron_scaffold.py next --project {proj}")
    elif args.pipeline_def == "ltx-segment-film":
        print("next: author LTX storyboard + stills, then:")
        print(f"  uv run tools/ltx_still_gate.py --dir {proj}/public/stills")
        print(f"  uv run tools/ltx_to_scene_plan.py --storyboard {proj}/artifacts/ltx_storyboard.json --project {proj} --force")
        print(f"  uv run tools/ltx_job.py run {proj}/artifacts/ltx_storyboard.json --out-dir {proj}/artifacts/ltx_job --stage draft")
        print(f"  uv run tools/pipeline_gate.py --project {proj} --stage compose")
    else:
        print("next: write MOTION.md / fill scene_plan, then:")
        print(f"  uv run tools/pipeline_gate.py --project {proj} --stage compose")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
