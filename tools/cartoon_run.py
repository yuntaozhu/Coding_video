#!/usr/bin/env python3
"""One-shot kids-cartoon capability pipeline (no film render).

Runs: scaffold(optional) → compile → pose_draft → gates → scene_plan → sfx → preview HTML.

Usage:
    uv run tools/cartoon_run.py --project examples/cartoon-pack-smoke
    uv run tools/cartoon_run.py --project projects/my-short --scaffold --ts
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.cartoon.preview_html import write_timeline_preview
from lib.cartoon.sfx_cues import sfx_cues_from_timeline


def _run(args: list[str]) -> int:
    print("+", " ".join(args))
    proc = subprocess.run(args, cwd=str(ROOT))
    return int(proc.returncode)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--scaffold", action="store_true", help="Run cartoon_scaffold --force first")
    parser.add_argument("--with-pipeline", action="store_true")
    parser.add_argument("--ts", action="store_true", help="Emit cartoonCues.ts")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    project = args.project
    py = sys.executable
    tools = ROOT / "tools"

    if args.scaffold:
        cmd = [py, str(tools / "cartoon_scaffold.py"), "--project", project, "--force"]
        if args.with_pipeline:
            cmd.append("--with-pipeline")
        if _run(cmd) != 0:
            return 1

    compile_cmd = [py, str(tools / "cartoon_compile.py"), "--project", project]
    if args.ts:
        compile_cmd.append("--ts")
    if _run(compile_cmd) != 0:
        return 1

    # Record selected flow (does not overwrite beat_plan unless user --apply)
    flow_cmd = [
        py,
        str(tools / "cartoon_story_flow.py"),
        "--project",
        project,
        "--flow",
        "gag-short",
    ]
    if _run(flow_cmd) != 0:
        return 1

    for script, extra in [
        ("cartoon_pose_draft.py", ["--force"]),
        ("cartoon_placement.py", ["--force"]),
        ("cartoon_shot_packet.py", ["--force"]),
        ("cartoon_gates.py", []),
        ("cartoon_export_scene_plan.py", ["--force"]),
        ("cartoon_xsheet.py", ["validate"]),
        ("cartoon_motion_qa.py", []),
        ("cartoon_lipsync.py", []),
        ("cartoon_look_still.py", ["--placeholder"]),
    ]:
        cmd = [py, str(tools / script), "--project", project, *extra]
        # cartoon_xsheet takes subcommand before --project
        if script == "cartoon_xsheet.py":
            cmd = [py, str(tools / script), "validate", "--project", project]
        if _run(cmd) != 0:
            return 1

    proj = Path(project)
    if not proj.is_absolute():
        proj = (Path.cwd() / proj).resolve()
    cartoon = proj / "artifacts" / "cartoon"
    timeline_path = cartoon / "action_timeline.json"
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    placement = None
    placement_path = cartoon / "placement.json"
    if placement_path.is_file():
        placement = json.loads(placement_path.read_text(encoding="utf-8"))
    lipsync = None
    lipsync_path = cartoon / "lipsync_cues.json"
    if lipsync_path.is_file():
        lipsync = json.loads(lipsync_path.read_text(encoding="utf-8"))

    sfx = sfx_cues_from_timeline(timeline)
    sfx_path = cartoon / "sfx_cues.json"
    sfx_path.write_text(json.dumps(sfx, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {sfx_path} ({len(sfx.get('cues') or [])} cues)")

    preview_path = cartoon / "timeline_preview.html"
    write_timeline_preview(
        timeline, preview_path, placement=placement, lipsync=lipsync
    )
    print(f"wrote {preview_path}")

    for script in ("cartoon_sync_docs.py", "cartoon_still_batch.py", "cartoon_readiness.py"):
        if _run([py, str(tools / script), "--project", project]) != 0:
            return 1

    # doctor + selftest
    if _run([py, str(tools / "cartoon_anim_doctor.py"), "--project", project]) != 0:
        return 1
    if _run([py, str(tools / "cartoon_selftest.py")]) != 0:
        return 1

    readiness_path = cartoon / "READINESS.json"
    craft_ready = False
    if readiness_path.is_file():
        craft_ready = bool(
            json.loads(readiness_path.read_text(encoding="utf-8")).get("craft_ready")
        )

    summary = {
        "ok": True,
        "project": project,
        "sfx_cues": str(sfx_path),
        "preview": str(preview_path),
        "contact_frames": str(cartoon / "contact_frames.json"),
        "readiness": str(readiness_path),
        "craft_ready": craft_ready,
        "film_regen_allowed": False,
    }
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print("cartoon_run: OK")
        print(f"craft_ready: {craft_ready}")
        print("film_regen_allowed: false")
        print(f"open preview: {preview_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
