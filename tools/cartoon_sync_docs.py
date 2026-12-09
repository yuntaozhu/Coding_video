#!/usr/bin/env python3
"""Sync SPINE.md and MOTION.md from beat_plan / action_timeline.

Does not render films.

Usage:
    uv run tools/cartoon_sync_docs.py --project examples/cartoon-pack-smoke
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _spine_md(plan: dict) -> str:
    spine = plan.get("spine") or {}
    lines = [
        "# Spine",
        "",
        f"1. **Want / setup:** {spine.get('setup', '')}",
        f"2. **Turn:** {spine.get('turn', '')}",
        f"3. **Payoff:** {spine.get('payoff', '')}",
        "",
        f"Token: {plan.get('token', '')}",
        "",
        f"Duration: {plan.get('duration_sec', '')}s @ {plan.get('fps', 30)}fps",
        "",
    ]
    return "\n".join(lines)


def _motion_md(timeline: dict) -> str:
    lines = [
        "# MOTION",
        "",
        "Generated from action_timeline. Edit beat_plan then re-compile / sync.",
        "",
        "| Beat | Frames | Interaction | Cam | Hero | SEE |",
        "|------|--------|-------------|-----|------|-----|",
    ]
    for b in timeline.get("beats") or []:
        fr = f"{b.get('from')}-{int(b.get('from', 0)) + int(b.get('dur', 0))}"
        see = (b.get("see") or "").replace("|", "/")
        lines.append(
            f"| {b.get('id')} | {fr} | {b.get('interaction')} | {b.get('cam')} | {b.get('hero')} | {see} |"
        )
    look = timeline.get("look_still") or {}
    lines.extend(
        [
            "",
            f"Look-still frame: **{look.get('frame')}** ({look.get('beat_id')})",
            "",
            "film_regen_allowed: false",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    args = parser.parse_args()

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    cartoon = project / "artifacts" / "cartoon"
    beat_path = cartoon / "beat_plan.json"
    timeline_path = cartoon / "action_timeline.json"
    if not beat_path.is_file():
        print(f"error: missing {beat_path}", file=sys.stderr)
        return 1

    plan = json.loads(beat_path.read_text(encoding="utf-8"))
    (cartoon / "SPINE.md").write_text(_spine_md(plan), encoding="utf-8")
    print(f"wrote {cartoon / 'SPINE.md'}")

    if timeline_path.is_file():
        timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
        motion_cartoon = cartoon / "MOTION.md"
        motion_cartoon.write_text(_motion_md(timeline), encoding="utf-8")
        print(f"wrote {motion_cartoon}")
        # Also project-root MOTION.md if story projects expect it
        root_motion = project / "MOTION.md"
        root_motion.write_text(_motion_md(timeline), encoding="utf-8")
        print(f"wrote {root_motion}")
    else:
        print("skip MOTION.md (no action_timeline yet)")

    print("film_regen_allowed: false")
    return 0


if __name__ == "__main__":
    sys.exit(main())
