#!/usr/bin/env python3
"""Check that cartoon / kids animation production capability is installed.

Does not render films. Exit 0 when the skill pack, helpers, pipeline def,
compile tools and templates are present. Optional --project checks scaffold.

Usage:
    uv run tools/cartoon_anim_doctor.py
    uv run tools/cartoon_anim_doctor.py --project examples/cartoon-pack-smoke --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SKILL = ROOT / ".agents" / "skills" / "cartoon-story-craft"
LIB = ROOT / "lib" / "remotion-anim"
CARTOON_PY = ROOT / "lib" / "cartoon"
PIPE = ROOT / "pipeline_defs" / "kids-cartoon-short.yaml"
DOCS = ROOT / "docs" / "cartoon-story-craft.md"

REQUIRED_REFS = [
    "story-spine.md",
    "production-pipeline.md",
    "pipeline-stages-full.md",
    "layering-depth.md",
    "twelve-principles-remotion.md",
    "staging-camera.md",
    "grounding-hybrid.md",
    "gag-timing.md",
    "acting-qa-gates.md",
    "xsheet-timing.md",
    "series-bible.md",
    "film-regen-gate.md",
    "character-rig-2d.md",
    "compile-pipeline.md",
    "expression-lipsync.md",
    "secondary-motion.md",
    "animatic-placement.md",
    "asset-cutout-pipeline.md",
    "take-doubletake.md",
    "safe-zones.md",
    "lipsync-from-text.md",
    "shot-packets.md",
    "story-flows.md",
    "prop-state-machine.md",
    "readiness-checklist.md",
    "look-still-capture.md",
    "sources.md",
]

REQUIRED_LIB = [
    "index.ts",
    "springs.ts",
    "camera.ts",
    "CameraKick.tsx",
    "ContactShadow.tsx",
    "StageDim.tsx",
    "ParallaxLayer.tsx",
    "roleMotion.ts",
    "anticipation.ts",
    "ImpactFlash.tsx",
    "volumeLock.ts",
    "blink.ts",
    "breath.ts",
    "lookAt.ts",
    "HitShake.tsx",
    "pivot.ts",
    "followThrough.ts",
    "poseLerp.ts",
    "smear.ts",
    "arc.ts",
    "beatClock.ts",
    "useBeatActions.ts",
    "ActionStage.tsx",
    "CaptionCue.tsx",
    "CutoutActor.tsx",
    "oddRule.ts",
    "PropActor.tsx",
    "BeatWipe.tsx",
    "PlateStack.tsx",
    "onTwos.ts",
    "lineBoil.ts",
    "secondarySpring.ts",
    "evalOrder.ts",
    "ExpressionLayer.tsx",
    "take.ts",
    "safeZone.ts",
    "mouthFromText.ts",
    "jumpShadow.ts",
    "propState.ts",
    "lipsyncClock.ts",
    "CartoonFilmDelivery.tsx",
    "GroundedCast.tsx",
    "DeskOccluder.tsx",
    "ClayStandee.tsx",
    "placementAt.ts",
]

REQUIRED_PY = [
    "__init__.py",
    "validate.py",
    "compile_timeline.py",
    "pose_draft.py",
    "gates.py",
    "to_scene_plan.py",
    "sfx_cues.py",
    "preview_html.py",
    "recipes.py",
    "contact_frames.py",
    "still_batch.py",
    "xsheet_ops.py",
    "placement.py",
    "motion_qa.py",
    "lipsync_cues.py",
    "shot_packets.py",
    "story_flows.py",
    "readiness.py",
    "look_still_ops.py",
    "delivery_checks.py",
]

REQUIRED_TOOLS = [
    "cartoon_anim_doctor.py",
    "cartoon_scaffold.py",
    "cartoon_compile.py",
    "cartoon_pose_draft.py",
    "cartoon_gates.py",
    "cartoon_export_scene_plan.py",
    "cartoon_preview.py",
    "cartoon_run.py",
    "cartoon_selftest.py",
    "cartoon_still_batch.py",
    "cartoon_sync_docs.py",
    "cartoon_xsheet.py",
    "cartoon_placement.py",
    "cartoon_split_green.py",
    "cartoon_motion_qa.py",
    "cartoon_lipsync.py",
    "cartoon_shot_packet.py",
    "cartoon_story_flow.py",
    "cartoon_readiness.py",
    "cartoon_look_still.py",
]

REQUIRED_TEMPLATES = [
    "beat_plan.schema.json",
    "beat_plan.example.json",
    "GATES.md",
    "progress.example.json",
    "SERIES_BIBLE.example.md",
    "SPINE.example.md",
    "rig_plan.schema.json",
    "rig_plan.example.json",
    "pose_library.schema.json",
    "pose_library.example.json",
    "action_timeline.schema.json",
    "recipes.example.json",
    "placement.schema.json",
    "placement.example.json",
    "shot_packet.schema.json",
    "shot_packet.example.json",
    "story_flow.schema.json",
    "story_flows.example.json",
    "CartoonFilm.tsx",
]


def check_path(label: str, path: Path, items: list[dict]) -> bool:
    ok = path.is_file() if path.suffix else path.is_dir()
    items.append({"id": label, "ok": ok, "path": str(path.relative_to(ROOT))})
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", help="Optional projects/<name> to check scaffold")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    items: list[dict] = []
    ok = True

    ok &= check_path("skill", SKILL / "SKILL.md", items)
    ok &= check_path("docs", DOCS, items)
    ok &= check_path("pipeline_def", PIPE, items)
    ok &= check_path("lib_dir", LIB, items)
    ok &= check_path("lib_cartoon_dir", CARTOON_PY, items)

    for name in REQUIRED_REFS:
        ok &= check_path(f"ref:{name}", SKILL / "references" / name, items)
    for name in REQUIRED_TEMPLATES:
        ok &= check_path(f"tpl:{name}", SKILL / "templates" / name, items)
    for name in REQUIRED_LIB:
        ok &= check_path(f"lib:{name}", LIB / name, items)
    for name in REQUIRED_PY:
        ok &= check_path(f"pycartoon:{name}", CARTOON_PY / name, items)
    for name in REQUIRED_TOOLS:
        ok &= check_path(f"tool:{name}", ROOT / "tools" / name, items)

    bridge = ROOT / ".cursor" / "skills" / "cartoon-story-craft" / "SKILL.md"
    ok &= check_path("cursor_bridge", bridge, items)

    smoke = ROOT / "examples" / "cartoon-pack-smoke" / "README.md"
    ok &= check_path("example_smoke", smoke, items)

    project_notes: list[str] = []
    if args.project:
        proj = Path(args.project)
        if not proj.is_absolute():
            proj = (Path.cwd() / proj).resolve()
        cartoon = proj / "artifacts" / "cartoon"
        for label, rel in [
            ("project:beat_plan", "beat_plan.json"),
            ("project:gates", "GATES.md"),
            ("project:bible", "SERIES_BIBLE.md"),
            ("project:progress", "progress.json"),
            ("project:rig_plan", "rig_plan.json"),
            ("project:action_timeline", "action_timeline.json"),
            ("project:placement", "placement.json"),
        ]:
            p = cartoon / rel
            present = p.is_file()
            items.append(
                {
                    "id": label,
                    "ok": present,
                    "path": str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p),
                    "required_for_compose": True,
                }
            )
            if not present:
                project_notes.append(f"missing {rel} (scaffold/compile before compose)")

    ready = ok and not project_notes
    system_ok = all(
        i["ok"] for i in items if not str(i["id"]).startswith("project:")
    )

    report = {
        "system_ok": system_ok,
        "project_compose_ready": ready if args.project else None,
        "film_regen_allowed": False,
        "note": "Film regeneration stays blocked until product owner flips readiness; this tool only checks capability pack + optional scaffold.",
        "checks": items,
        "project_notes": project_notes,
        "next": [
            "uv run tools/cartoon_scaffold.py --project projects/<name>",
            "uv run tools/cartoon_compile.py --project projects/<name> --ts",
            "uv run tools/cartoon_pose_draft.py --project projects/<name> --force",
            "uv run tools/cartoon_gates.py --project projects/<name>",
            "uv run tools/cartoon_export_scene_plan.py --project projects/<name> --force",
        ],
    }

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        status = "PASS" if system_ok else "FAIL"
        print(f"cartoon_anim_doctor: system {status}")
        for i in items:
            mark = "ok" if i["ok"] else "MISSING"
            print(f"  [{mark}] {i['id']}: {i['path']}")
        if project_notes:
            print("project scaffold:")
            for n in project_notes:
                print(f"  - {n}")
        print("film_regen_allowed: false (capability build mode)")
        print("docs: docs/cartoon-story-craft.md")

    return 0 if system_ok else 1


if __name__ == "__main__":
    sys.exit(main())
