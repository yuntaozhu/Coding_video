#!/usr/bin/env python3
"""Scaffold kids/cartoon artifacts under projects/<name>/artifacts/cartoon/.

Does not render films. Pairs with kids-cartoon-short pipeline def.

Usage:
    uv run tools/cartoon_scaffold.py --project projects/my-short
    uv run tools/cartoon_scaffold.py --project projects/my-short --force
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / ".agents" / "skills" / "cartoon-story-craft" / "templates"


def _default_beat_plan(project_id: str) -> dict:
    """Eight-beat 60s skeleton (interaction-led). Agent fills see/caption."""
    # 8 × 225f = 1800f = 60s
    slots = [
        ("b1-hook", "hide_reveal", "punch", "desk_shelf"),
        ("b2-meet", "bump", "cut", "desk_shelf"),
        ("b3-play", "press_wipe", "creep", "sand"),
        ("b4-escalate", "bump", "kick", "sand"),
        ("b5-fail", "fall", "kick", "sand"),
        ("b6-chain", "sneeze_chain", "punch", "sand"),
        ("b7-lock", "lock", "crane", "sand"),
        ("b8-home", "stick_close", "wipe", "sand"),
    ]
    beats = []
    for i, (bid, interaction, cam, ground) in enumerate(slots):
        beats.append(
            {
                "id": bid,
                "from": i * 225,
                "dur": 225,
                "see": f"TODO picture for {bid}",
                "interaction": interaction,
                "cam": cam,
                "hero": "prop_or_character",
                "ground": ground,
                "caption": "",
            }
        )
    return {
        "id": project_id,
        "fps": 30,
        "duration_sec": 60,
        "delivery_promise": "motion_led",
        "style": "interaction_led",
        "spine": {
            "setup": "TODO: who wants what in the first look.",
            "turn": "TODO: the hinge/gag that fails or snaps.",
            "payoff": "TODO: lock and token home together.",
        },
        "token": "TODO token object",
        "beats": beats,
    }


def _write(path: Path, text: str, force: bool) -> str:
    if path.exists() and not force:
        return f"keep {path}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return f"wrote {path}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, help="projects/<name>")
    parser.add_argument("--force", action="store_true", help="Overwrite existing files")
    parser.add_argument(
        "--with-pipeline",
        action="store_true",
        help="Also run init_pipeline --def kids-cartoon-short",
    )
    args = parser.parse_args()

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    if not project.is_dir():
        print(f"error: not a directory: {project}", file=sys.stderr)
        return 1

    if args.with_pipeline:
        import subprocess

        cmd = [
            sys.executable,
            str(ROOT / "tools" / "init_pipeline.py"),
            "--project",
            str(project),
            "--def",
            "kids-cartoon-short",
        ]
        if args.force:
            cmd.append("--force")
        subprocess.run(cmd, cwd=str(ROOT), check=False)

    cartoon = project / "artifacts" / "cartoon"
    cartoon.mkdir(parents=True, exist_ok=True)
    notes: list[str] = []

    beat_path = cartoon / "beat_plan.json"
    if beat_path.exists() and not args.force:
        notes.append(f"keep {beat_path}")
    else:
        beat_path.write_text(
            json.dumps(_default_beat_plan(project.name), indent=2, ensure_ascii=False)
            + "\n",
            encoding="utf-8",
        )
        notes.append(f"wrote {beat_path}")

    # Copy markdown / json templates
    copies = [
        ("SPINE.example.md", "SPINE.md"),
        ("SERIES_BIBLE.example.md", "SERIES_BIBLE.md"),
        ("GATES.md", "GATES.md"),
        ("progress.example.json", "progress.json"),
        ("rig_plan.example.json", "rig_plan.json"),
        ("pose_library.example.json", "pose_library.json"),
    ]
    for src_name, dest_name in copies:
        src = TEMPLATES / src_name
        dest = cartoon / dest_name
        if not src.is_file():
            notes.append(f"missing template {src_name}")
            continue
        if dest.exists() and not args.force:
            notes.append(f"keep {dest}")
            continue
        shutil.copyfile(src, dest)
        notes.append(f"wrote {dest}")

    # Readiness stub (regen still off)
    ready = {
        "film_regen_allowed": False,
        "scaffolded": date.today().isoformat(),
        "next": [
            "Edit artifacts/cartoon/beat_plan.json spine + see lines",
            "uv run tools/cartoon_compile.py --project " + str(project.relative_to(ROOT) if project.is_relative_to(ROOT) else project),
            "Approve look-still before any episode render",
        ],
    }
    notes.append(
        _write(
            cartoon / "READINESS.json",
            json.dumps(ready, indent=2) + "\n",
            args.force,
        )
    )

    for n in notes:
        print(n)
    print("film_regen_allowed: false")
    print("next: uv run tools/cartoon_compile.py --project", args.project)
    return 0


if __name__ == "__main__":
    sys.exit(main())
