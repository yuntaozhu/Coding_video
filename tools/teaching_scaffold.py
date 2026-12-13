#!/usr/bin/env python3
"""Teaching / Manim explainer scaffold (sibling to dramatron_scaffold).

    uv run tools/init_pipeline.py --project projects/my-lesson --def teaching-explainer
    # author VOICEOVER-SCRIPT.md with ## sections, then:
    uv run tools/teaching_scaffold.py from-vo --project projects/my-lesson
    uv run tools/teaching_scaffold.py next --project projects/my-lesson
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.scripting.teaching import (  # noqa: E402
    build_teaching_scene_plan,
    export_audio_from_sections,
    export_manim_stubs,
    export_teaching_motion,
    parse_vo_sections,
    teaching_next_steps,
)


def _project(path: str) -> Path:
    p = Path(path)
    if not p.is_absolute():
        p = (ROOT / p).resolve()
    return p


def _load_sections(project: Path) -> list[dict]:
    vo = project / "VOICEOVER-SCRIPT.md"
    if not vo.is_file():
        raise SystemExit(f"Missing {vo} — write ## Scene sections first")
    sections = parse_vo_sections(vo.read_text(encoding="utf-8"))
    if not sections:
        raise SystemExit(f"No ## sections found in {vo}")
    return sections


def cmd_from_vo(args: argparse.Namespace) -> int:
    project = _project(args.project)
    sections = _load_sections(project)
    project.mkdir(parents=True, exist_ok=True)
    (project / "artifacts").mkdir(parents=True, exist_ok=True)

    from lib.production.scene_plan_io import write_scene_plan

    plan = build_teaching_scene_plan(
        sections,
        playbook=args.playbook,
        promise=args.promise,
        runtime=args.runtime,
        default_dur_s=args.default_dur,
    )
    plan_path = project / "artifacts" / "scene_plan.json"
    if plan_path.is_file() and not args.force:
        try:
            old = json.loads(plan_path.read_text(encoding="utf-8"))
            for key in ("style_playbook", "delivery_promise", "render_runtime", "require_visual_mode"):
                if key in old:
                    plan[key] = old[key]
        except json.JSONDecodeError:
            pass
    # Attach facts.json claim ids onto anchors when present (teaching review).
    facts_path = project / "facts.json"
    if facts_path.is_file():
        try:
            facts = json.loads(facts_path.read_text(encoding="utf-8"))
            claims = facts.get("claims") or facts.get("facts") or []
            if isinstance(claims, list):
                for i, scene in enumerate(plan.get("scenes") or []):
                    if not isinstance(scene, dict):
                        continue
                    claim = claims[i] if i < len(claims) else None
                    fact_id = None
                    if isinstance(claim, dict):
                        fact_id = claim.get("id") or claim.get("fact_id")
                    elif isinstance(claim, str):
                        fact_id = f"fact{i + 1}"
                    if fact_id:
                        scene["anchors"] = [
                            {
                                "id": f"{scene.get('id')}_a1",
                                "text": scene.get("shot_intent") or "",
                                "t_start": 0.0,
                                "t_end": float(scene.get("duration_sec") or 0),
                                "fact_id": str(fact_id),
                            }
                        ]
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            pass
    plan_path = write_scene_plan(project, plan)
    print(f"Wrote {plan_path} ({len(plan['scenes'])} scenes)")

    motion = export_teaching_motion(project, sections, default_dur_s=args.default_dur)
    print(f"Wrote {motion}")

    for p in export_audio_from_sections(project, sections, force=args.force):
        print(f"Wrote {p}")

    brand = "default"
    pj = project / "project.json"
    if pj.is_file():
        try:
            brand = json.loads(pj.read_text(encoding="utf-8")).get("brand") or brand
        except json.JSONDecodeError:
            pass
    for p in export_manim_stubs(project, sections, brand=brand):
        print(f"Wrote {p}")

    design = project / "design.md"
    if not design.is_file():
        design.write_text(
            "\n".join(
                [
                    f"# Design: {project.name}",
                    "",
                    "Source: teaching-explainer.",
                    "",
                    "## Direction",
                    "",
                    "- Clarity over spectacle; one idea per beat.",
                    "- Manim diagrams as offline_clip plates in Remotion when needed.",
                    "- Toolkit VO and brands only unless asked otherwise.",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        print(f"Wrote {design}")

    print("Next: teaching_scaffold.py next — then manim_render / voiceover")
    return 0


def cmd_manim_stubs(args: argparse.Namespace) -> int:
    project = _project(args.project)
    sections = _load_sections(project)
    brand = args.brand
    if not brand:
        brand = "default"
        pj = project / "project.json"
        if pj.is_file():
            try:
                brand = json.loads(pj.read_text(encoding="utf-8")).get("brand") or brand
            except json.JSONDecodeError:
                pass
    for p in export_manim_stubs(project, sections, brand=brand):
        print(f"Wrote {p}")
    return 0


def cmd_audio_scenes(args: argparse.Namespace) -> int:
    project = _project(args.project)
    sections = _load_sections(project)
    for p in export_audio_from_sections(project, sections, force=args.force):
        print(f"Wrote {p}")
    return 0


def cmd_next(args: argparse.Namespace) -> int:
    project = _project(args.project)
    report = teaching_next_steps(project)
    if args.json:
        print(json.dumps({"project": str(project), **report}, indent=2, ensure_ascii=False))
        return 0
    print(f"Next for teaching project {project}")
    for i, step in enumerate(report["steps"], 1):
        print(f"{i}. {step['why']}")
        print(f"   {step['cmd']}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_from = sub.add_parser(
        "from-vo",
        help="Parse VOICEOVER-SCRIPT.md → scene_plan + MOTION + audio scenes + Manim stubs",
    )
    p_from.add_argument("--project", required=True)
    p_from.add_argument("--playbook", default="clean-professional")
    p_from.add_argument("--promise", default="data_explainer")
    p_from.add_argument(
        "--runtime",
        default="remotion",
        choices=("remotion", "openmotion", "hyperframes", "ffmpeg"),
    )
    p_from.add_argument("--default-dur", type=float, default=8.0)
    p_from.add_argument("--force", action="store_true", help="Overwrite audio txt / ignore old plan keys")
    p_from.set_defaults(func=cmd_from_vo)

    p_manim = sub.add_parser("manim-stubs", help="(Re)write public/manim/teaching_stubs.py")
    p_manim.add_argument("--project", required=True)
    p_manim.add_argument("--brand", default="")
    p_manim.set_defaults(func=cmd_manim_stubs)

    p_audio = sub.add_parser("audio-scenes", help="Write public/audio/scenes/sN.txt from VO sections")
    p_audio.add_argument("--project", required=True)
    p_audio.add_argument("--force", action="store_true")
    p_audio.set_defaults(func=cmd_audio_scenes)

    p_next = sub.add_parser("next", help="Suggest ordered next commands for a teaching project")
    p_next.add_argument("--project", required=True)
    p_next.add_argument("--json", action="store_true")
    p_next.set_defaults(func=cmd_next)

    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
