#!/usr/bin/env python3
"""Compile a script, or an OpenMAIC classroom, into a teaching-animation timeline.

    uv run tools/teaching_anim.py compile --project projects/qiqi-ep01-sneeze
    uv run tools/teaching_anim.py import --project projects/<name> --classroom classroom.json
    uv run tools/teaching_anim.py pull --project projects/<name> --url http://localhost:3000 --classroom-id <id>

Writes artifacts/teaching/classroom.json, outline.json, and timeline.json.
Does not change project.json or render a film.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.scripting.teaching_anim import (  # noqa: E402
    compile_script,
    fetch_openmaic_classroom,
    import_openmaic,
    load_cue_beats,
    write_classroom,
)


def _project(path: str) -> Path:
    p = Path(path)
    if not p.is_absolute():
        p = (ROOT / p).resolve()
    return p


def _report(classroom: dict, written: list[Path]) -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass
    print(f"stage {classroom['stage'].get('id')} ({classroom['source']})")
    for scene in classroom["scenes"]:
        print(
            f"  {scene['id']} {scene.get('type')}/{scene.get('anim_role')} "
            f"{scene.get('duration_sec')}s  {scene.get('title')}"
        )
    for path in written:
        print(f"Wrote {path}")


def cmd_compile(args: argparse.Namespace) -> int:
    project = _project(args.project)
    classroom = compile_script(project)
    written = write_classroom(project, classroom, load_cue_beats(project))
    _report(classroom, written)
    return 0


def cmd_import(args: argparse.Namespace) -> int:
    project = _project(args.project)
    raw = json.loads(Path(args.classroom).read_text(encoding="utf-8"))
    classroom = import_openmaic(raw, stage_id=project.name)
    written = write_classroom(project, classroom, load_cue_beats(project))
    _report(classroom, written)
    return 0


def cmd_pull(args: argparse.Namespace) -> int:
    project = _project(args.project)
    try:
        raw = fetch_openmaic_classroom(args.url, args.classroom_id)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    classroom = import_openmaic(raw, stage_id=project.name)
    written = write_classroom(project, classroom, load_cue_beats(project))
    _report(classroom, written)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_compile = sub.add_parser("compile", help="VOICEOVER-SCRIPT.md to an OpenMAIC-shaped classroom")
    p_compile.add_argument("--project", required=True)
    p_compile.set_defaults(func=cmd_compile)

    p_import = sub.add_parser("import", help="Import an OpenMAIC classroom JSON file")
    p_import.add_argument("--project", required=True)
    p_import.add_argument("--classroom", required=True)
    p_import.set_defaults(func=cmd_import)

    p_pull = sub.add_parser("pull", help="GET a classroom from a running OpenMAIC server")
    p_pull.add_argument("--project", required=True)
    p_pull.add_argument("--url", required=True)
    p_pull.add_argument("--classroom-id", required=True)
    p_pull.set_defaults(func=cmd_pull)

    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
