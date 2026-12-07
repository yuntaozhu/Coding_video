#!/usr/bin/env python3
"""Dramatron-inspired hierarchical screenplay scaffold for toolkit projects.

Does not call a cloud LLM. The Cursor agent (or another LLM you plug in) fills
each level: logline → title → characters → scenes → places → dialogs.

    uv run tools/dramatron_scaffold.py init --project projects/my-film \\
        --logline \"A lonely robot finds a plant and teaches a spaceship to care.\"
    uv run tools/dramatron_scaffold.py status --project projects/my-film
    uv run tools/dramatron_scaffold.py set --project projects/my-film --title \"Green Signal\"
    uv run tools/dramatron_scaffold.py set-character --project projects/my-film \\
        --name WALL-E --description \"A waste-compacting robot who collects treasures.\"
    uv run tools/dramatron_scaffold.py add-scene --project projects/my-film \\
        --place \"City dump\" --plot Beginning --beat \"WALL-E finds a living plant.\"
    uv run tools/dramatron_scaffold.py set-place --project projects/my-film \\
        --name \"City dump\" --description \"Mountains of compacted trash under a hazy sky.\"
    uv run tools/dramatron_scaffold.py set-dialog --project projects/my-film --scene 1 \\
        --text \"WALL-E\\nBeep?\\n\\nHe cradles the plant.\"
    uv run tools/dramatron_scaffold.py export --project projects/my-film \\
        --voiceover --motion --scene-plan
    uv run tools/dramatron_scaffold.py shots --project projects/my-film \\
        --motion --scene-plan
    uv run tools/dramatron_scaffold.py sync-scene-plan --project projects/my-film
    uv run tools/dramatron_scaffold.py engines --project projects/my-film
    uv run tools/dramatron_scaffold.py set-engine --project projects/my-film \\
        --shot SH-001 --engine blender
    uv run tools/dramatron_scaffold.py set-shot --project projects/my-film \\
        --shot SH-001 --size \"CU, 40mm\" --move \"slow push-in\" --dur 7.5
    uv run tools/dramatron_scaffold.py list-shots --project projects/my-film
    uv run tools/dramatron_scaffold.py audio-scenes --project projects/my-film
    uv run tools/dramatron_scaffold.py sync-vo --project projects/my-film
    uv run tools/dramatron_scaffold.py next --project projects/my-film
    uv run tools/dramatron_scaffold.py ready --project projects/my-film
    uv run tools/dramatron_scaffold.py validate --project projects/my-film

Reference: https://github.com/google-deepmind/dramatron (Apache-2.0 co-writing method).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.scripting.dramatron import (  # noqa: E402
    LEVELS,
    DramatronStory,
    SceneBeat,
    export_toolkit_artifacts,
    load_story,
    save_story,
    story_path,
    story_status,
)


def _project(path: str) -> Path:
    p = Path(path)
    if not p.is_absolute():
        p = (ROOT / p).resolve()
    return p


def cmd_init(args: argparse.Namespace) -> int:
    project = _project(args.project)
    project.mkdir(parents=True, exist_ok=True)
    existing = load_story(project)
    if existing and not args.force:
        print(f"Already exists: {story_path(project)} (use --force to overwrite)")
        return 1
    story = DramatronStory(logline=(args.logline or "").strip())
    path = save_story(project, story)
    print(f"Initialized {path}")
    print(f"Next level: {story_status(story)['next_level']}")
    print("Fill levels with the agent via dramatron-bridge, or use set / add-scene / …")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    project = _project(args.project)
    story = load_story(project)
    if story is None:
        print(f"No story at {story_path(project)} — run init first")
        return 1
    status = story_status(story)
    if args.json:
        print(json.dumps({"project": str(project), **status, "title": story.title}, indent=2))
        return 0 if status["complete"] else 1
    print(f"Dramatron hierarchy — {project}")
    print(f"  Title: {story.title or '(none)'}")
    print(f"  Logline: {(story.logline[:80] + '…') if len(story.logline) > 80 else story.logline or '(none)'}")
    print()
    for name in LEVELS:
        level = status["levels"][name]
        mark = "OK" if level["ok"] else ".."
        print(f"  [{mark}] {name}: {level['detail']}")
    print()
    print(f"Complete: {status['complete']}  Next: {status['next_level']}")
    return 0 if status["complete"] else 1


def _require_story(project: Path) -> DramatronStory:
    story = load_story(project)
    if story is None:
        raise SystemExit(f"No story at {story_path(project)} — run init first")
    return story


def cmd_set(args: argparse.Namespace) -> int:
    project = _project(args.project)
    story = _require_story(project)
    if args.logline is not None:
        story.logline = args.logline.strip()
    if args.title is not None:
        story.title = args.title.strip()
    save_story(project, story)
    print(f"Updated {story_path(project)}")
    print(f"Next level: {story_status(story)['next_level']}")
    return 0


def cmd_set_character(args: argparse.Namespace) -> int:
    project = _project(args.project)
    story = _require_story(project)
    name = args.name.strip()
    if not name:
        print("--name required", file=sys.stderr)
        return 2
    if args.delete:
        story.characters.pop(name, None)
    else:
        story.characters[name] = (args.description or "").strip()
    save_story(project, story)
    print(f"Characters: {len(story.characters)}")
    return 0


def cmd_add_scene(args: argparse.Namespace) -> int:
    project = _project(args.project)
    story = _require_story(project)
    story.scenes.append(
        SceneBeat(
            place=(args.place or "").strip(),
            plot_element=(args.plot or "").strip(),
            beat=(args.beat or "").strip(),
        )
    )
    while len(story.dialogs) < len(story.scenes):
        story.dialogs.append("")
    save_story(project, story)
    print(f"Scenes: {len(story.scenes)}")
    return 0


def cmd_set_place(args: argparse.Namespace) -> int:
    project = _project(args.project)
    story = _require_story(project)
    name = args.name.strip()
    if not name:
        print("--name required", file=sys.stderr)
        return 2
    story.places[name] = (args.description or "").strip()
    save_story(project, story)
    print(f"Places: {len(story.places)}")
    return 0


def cmd_set_dialog(args: argparse.Namespace) -> int:
    project = _project(args.project)
    story = _require_story(project)
    idx = args.scene - 1
    if idx < 0:
        print("--scene must be >= 1", file=sys.stderr)
        return 2
    while len(story.dialogs) <= idx:
        story.dialogs.append("")
    story.dialogs[idx] = (args.text or "").replace("\\n", "\n")
    save_story(project, story)
    print(f"Dialog scene {args.scene} set ({len(story.dialogs[idx])} chars)")
    return 0


def cmd_import_json(args: argparse.Namespace) -> int:
    project = _project(args.project)
    data = json.loads(Path(args.file).read_text(encoding="utf-8"))
    story = DramatronStory.from_dict(data)
    save_story(project, story)
    print(f"Imported → {story_path(project)}")
    print(f"Next level: {story_status(story)['next_level']}")
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    from lib.scripting.dramatron import export_audio_scenes

    project = _project(args.project)
    story = _require_story(project)
    paths = export_toolkit_artifacts(
        project,
        story,
        write_plan=not args.no_plan,
        write_fountain=not args.no_fountain,
        write_voiceover=args.voiceover,
        write_shots=args.shots or args.motion or args.scene_plan,
        write_motion=args.motion,
        write_scene_plan=args.scene_plan,
        playbook=args.playbook,
        promise=args.promise,
        runtime=args.runtime,
        default_dur_s=args.default_dur,
        force_shots=args.force_shots,
    )
    for p in paths:
        print(f"Wrote {p}")
    if args.voiceover and not args.no_audio_scenes:
        for p in export_audio_scenes(project, story, force=False):
            print(f"Wrote {p}")
    status = story_status(story)
    if not status["complete"]:
        print(f"Warning: hierarchy incomplete; next={status['next_level']}", file=sys.stderr)
        return 1
    return 0


def cmd_shots(args: argparse.Namespace) -> int:
    """Export shot-director stubs only (SHOT_LIST + optional MOTION / scene_plan)."""
    from lib.scripting.dramatron import export_shot_artifacts

    project = _project(args.project)
    story = _require_story(project)
    if not story.scenes:
        print("No scenes yet — add-scene first", file=sys.stderr)
        return 1
    paths = export_shot_artifacts(
        project,
        story,
        write_shots_json=True,
        write_shots_md=True,
        write_motion=args.motion,
        write_scene_plan=args.scene_plan,
        force_shots=getattr(args, "force_shots", False),
        playbook=args.playbook,
        promise=args.promise,
        runtime=args.runtime,
        default_dur_s=args.default_dur,
    )
    for p in paths:
        print(f"Wrote {p}")
    print("Next: directing-bridge → refine with shot-director → pipeline_gate compose")
    return 0


def cmd_sync_scene_plan(args: argparse.Namespace) -> int:
    """Rebuild artifacts/scene_plan.json from shot_list.json (optionally after MOTION.md)."""
    from lib.scripting.dramatron import (
        load_shot_list,
        merge_shots_from_motion,
        parse_motion_shot_sections,
        save_shot_list,
        scene_plan_from_shots,
    )

    project = _project(args.project)
    try:
        shots = load_shot_list(project)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        print("Run: dramatron_scaffold.py shots --project … first", file=sys.stderr)
        return 1

    notes = (
        "Synced from artifacts/dramatron/shot_list.json after directing refine. "
        "Clear exclude_from_vo_sync when audio is locked."
    )
    if getattr(args, "from_motion", False):
        motion_path = project / "MOTION.md"
        if not motion_path.is_file():
            print(f"error: missing {motion_path}", file=sys.stderr)
            return 1
        motion_shots = parse_motion_shot_sections(motion_path.read_text(encoding="utf-8"))
        if not motion_shots:
            print("error: no ## SH-… sections found in MOTION.md", file=sys.stderr)
            return 1
        story = load_story(project)
        shots = merge_shots_from_motion(shots, motion_shots)
        save_shot_list(
            project,
            shots,
            title=(story.title if story else "") or "",
            logline=(story.logline if story else "") or "",
        )
        print(f"Updated shot_list.json from MOTION.md ({len(shots)} shots)")
        notes = (
            "Synced from MOTION.md sections into shot_list.json then scene_plan. "
            "Clear exclude_from_vo_sync when audio is locked."
        )

    payload = scene_plan_from_shots(
        shots,
        playbook=args.playbook,
        promise=args.promise,
        runtime=args.runtime,
        default_dur_s=args.default_dur,
        notes=notes,
    )
    plan_path = project / "artifacts" / "scene_plan.json"
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    plan_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {plan_path} ({len(payload['scenes'])} scenes)")
    return 0


def _add_scene_plan_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--scene-plan",
        action="store_true",
        help="Write artifacts/scene_plan.json stubs for pipeline_gate",
    )
    parser.add_argument(
        "--playbook",
        default="clean-professional",
        help="style_playbook for scene_plan (default: clean-professional)",
    )
    parser.add_argument(
        "--promise",
        default="motion_led",
        help="delivery_promise type for scene_plan (default: motion_led)",
    )
    parser.add_argument(
        "--runtime",
        default="remotion",
        choices=("remotion", "openmotion", "hyperframes", "ffmpeg"),
        help="render_runtime for scene_plan (default: remotion)",
    )
    parser.add_argument(
        "--default-dur",
        type=float,
        default=8.0,
        help="Seconds per scene stub when dur_s is unset (default: 8)",
    )


def _refresh_engines(project: Path, story: DramatronStory, *, no_tsx: bool) -> None:
    from lib.scripting.dramatron import export_engine_stubs

    paths = export_engine_stubs(
        project,
        story,
        apply_dialog_durs=False,
        write_remotion_tsx=not no_tsx,
    )
    for p in paths:
        print(f"Wrote {p}")


def cmd_set_engine(args: argparse.Namespace) -> int:
    """Narrow engine_hint on one shot, then refresh engines stubs."""
    from lib.scripting.dramatron import set_shot_engine

    project = _project(args.project)
    story = _require_story(project)
    try:
        set_shot_engine(
            project,
            args.shot,
            args.engine,
            title=story.title,
            logline=story.logline,
        )
    except (FileNotFoundError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"Set {args.shot} engine_hint={args.engine}")
    if not args.no_refresh:
        _refresh_engines(project, story, no_tsx=args.no_tsx)
    return 0


def cmd_set_shot(args: argparse.Namespace) -> int:
    """Patch directing fields on one shot (size/move/dur/purpose/…)."""
    from lib.scripting.dramatron import update_shot_fields

    project = _project(args.project)
    story = _require_story(project)
    fields: dict = {}
    mapping = {
        "size": "size_angle_lens",
        "move": "move",
        "start_end": "start_end",
        "holds": "holds",
        "purpose": "beat_purpose",
        "visual_mode": "visual_mode",
        "dur": "dur_s",
        "on_screen": "on_screen",
        "place": "place",
        "engine": "engine_hint",
    }
    for arg_name, field_name in mapping.items():
        val = getattr(args, arg_name, None)
        if val is not None:
            fields[field_name] = val
    if not fields:
        print("error: pass at least one field flag (--size, --move, --dur, …)", file=sys.stderr)
        return 2
    try:
        update_shot_fields(
            project,
            args.shot,
            fields,
            title=story.title,
            logline=story.logline,
        )
    except (FileNotFoundError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"Updated {args.shot}: {', '.join(f'{k}={v!r}' for k, v in fields.items())}")
    if not args.no_refresh:
        _refresh_engines(project, story, no_tsx=args.no_tsx)
        # Also sync MOTION/scene_plan from shot_list when directing fields change
        from lib.scripting.dramatron import export_shot_artifacts

        export_shot_artifacts(
            project,
            story,
            write_shots_json=False,
            write_shots_md=True,
            write_motion=True,
            write_scene_plan=True,
        )
        print("Refreshed SHOT_LIST.md / MOTION.md / scene_plan.json")
    return 0


def cmd_engines(args: argparse.Namespace) -> int:
    """Export Blender / Remotion / HANDOFF stubs from shot_list (+ optional dialog durations)."""
    from lib.scripting.dramatron import export_engine_stubs

    project = _project(args.project)
    story = _require_story(project)
    if not story.scenes:
        print("No scenes yet — add-scene first", file=sys.stderr)
        return 1
    # Ensure shot_list exists
    shot_path = project / "artifacts" / "dramatron" / "shot_list.json"
    if not shot_path.is_file():
        from lib.scripting.dramatron import export_shot_artifacts

        export_shot_artifacts(
            project,
            story,
            write_shots_json=True,
            write_shots_md=True,
            write_motion=False,
            write_scene_plan=False,
        )
    paths = export_engine_stubs(
        project,
        story,
        default_dur_s=args.default_dur,
        apply_dialog_durs=not args.no_dialog_durs,
        write_remotion_tsx=not args.no_tsx,
    )
    for p in paths:
        print(f"Wrote {p}")
    print("Next: blender-skills-bridge / remotion-bridge / handdrawn-bridge")
    return 0


def cmd_list_shots(args: argparse.Namespace) -> int:
    from lib.scripting.dramatron import list_shots_table

    project = _project(args.project)
    try:
        table = list_shots_table(project)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(table, indent=2, ensure_ascii=False))
        return 0
    print(f"Shots: {table['count']}  stubs: {table['stub_count']}  undecided: {table['undecided_count']}")
    print(f"{'ID':8} {'ENG':12} {'DUR':6} {'STUB':4} {'MODE':14} PURPOSE")
    for r in table["shots"]:
        dur = "-" if r["dur_s"] is None else f"{r['dur_s']:.1f}"
        stub = "yes" if r["stub"] else "no"
        print(
            f"{str(r['id']):8} {r['engine']:12} {dur:6} {stub:4} "
            f"{(r['visual_mode'] or '-'):14} {r['purpose']}"
        )
    return 0


def cmd_audio_scenes(args: argparse.Namespace) -> int:
    """Write public/audio/scenes/sN.txt from dialogs for voiceover.py."""
    from lib.scripting.dramatron import export_audio_scenes

    project = _project(args.project)
    story = _require_story(project)
    if not story.scenes:
        print("No scenes yet", file=sys.stderr)
        return 1
    paths = export_audio_scenes(project, story, force=args.force)
    for p in paths:
        print(f"Wrote {p}")
    print("Next: copy_lint → voiceover.py --scene-dir public/audio/scenes")
    return 0


def cmd_sync_vo(args: argparse.Namespace) -> int:
    """Apply measured sN.mp3 durations into scene_plan / shot_list."""
    from lib.scripting.dramatron import apply_vo_sync

    project = _project(args.project)
    report = apply_vo_sync(project, default_dur_s=args.default_dur)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(
            f"VO sync: measured={report['measured']} "
            f"synced={len(report['synced_ids'])} span={report['span_sec']}s"
        )
        if report["synced_ids"]:
            print("  " + ", ".join(report["synced_ids"]))
        elif report["measured"] == 0:
            print(
                "No public/audio/scenes/sN.mp3|.wav found. "
                "Run audio-scenes → voiceover.py first.",
                file=sys.stderr,
            )
            return 1
    return 0 if report["measured"] > 0 else 1


def cmd_list_lenses(args: argparse.Namespace) -> int:
    """List DirectorSKILL method lens ids (and whether modules are installed)."""
    from lib.scripting.director_lens import list_lenses

    rows = list_lenses()
    if args.json:
        print(json.dumps({"lenses": rows}, indent=2, ensure_ascii=False))
        return 0
    print(f"{'id':18} {'mod':6} label")
    for r in rows:
        flag = "yes" if r["installed"] else "no"
        print(f"{r['id']:18} {flag:6} {r['label']}")
    missing = sum(1 for r in rows if not r["installed"])
    if missing:
        print(
            f"\n{missing} module file(s) missing — install DirectorSKILL into "
            ".agents/skills/cinematic-director/ (see director-lens-bridge).",
            file=sys.stderr,
        )
    return 0


def cmd_set_lens(args: argparse.Namespace) -> int:
    """Write artifacts/engines/DIRECTOR_LENS.md (+ director_lens.json) for one method lens."""
    from lib.scripting.director_lens import write_adhoc_lens, write_director_lens
    from lib.scripting.dramatron import DramatronStory, load_story

    project = _project(args.project)
    try:
        if args.from_notes:
            notes = Path(args.from_notes)
            paths = write_adhoc_lens(
                project,
                notes_path=notes,
                lens_id=args.adhoc_id,
                label=args.adhoc_label,
                note=args.note,
            )
        else:
            if not args.lens:
                print("error: --lens is required unless --from-notes is set", file=sys.stderr)
                return 1
            paths = write_director_lens(project, args.lens, note=args.note)
    except (KeyError, FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for path in paths:
        print(f"Wrote {path}")
    if not args.no_refresh:
        story_path = project / "artifacts" / "dramatron" / "story.json"
        if story_path.is_file():
            try:
                story = load_story(project)
            except Exception:
                story = DramatronStory(title=project.name, logline="")
            _refresh_engines(project, story, no_tsx=args.no_tsx)
        else:
            print("skip engines refresh (no dramatron story yet)")
    return 0


def cmd_lens_hints(args: argparse.Namespace) -> int:
    """Print shot_craft_hints from the active director_lens.json."""
    from lib.scripting.director_lens import lens_hints_report

    project = _project(args.project)
    report = lens_hints_report(project)
    if args.json:
        print(json.dumps({"project": str(project), **report}, indent=2, ensure_ascii=False))
    else:
        if not report.get("ok"):
            print(f"error: {report.get('error')}", file=sys.stderr)
            return 1
        print(f"Lens {report.get('id')} — {report.get('label')}")
        hints = report.get("shot_craft_hints") or {}
        for key in ("size", "move", "holds", "purpose"):
            if hints.get(key):
                print(f"  {key}: {hints[key]}")
        params = report.get("params") or {}
        if params.get("lens_kit_mm"):
            print(f"  lens_kit_mm: {params['lens_kit_mm']}")
        if params.get("prefer"):
            print("  prefer moves:")
            for p in params["prefer"][:5]:
                print(f"    - {p}")
        if params.get("avoid"):
            print("  avoid:")
            for p in params["avoid"][:5]:
                print(f"    - {p}")
    return 0 if report.get("ok") else 1


def cmd_apply_lens(args: argparse.Namespace) -> int:
    """Merge lens craft hints into stub shots (skip refined unless --force)."""
    from lib.scripting.director_lens import apply_lens_to_stubs
    from lib.scripting.dramatron import load_story

    project = _project(args.project)
    title = ""
    logline = ""
    story_path = project / "artifacts" / "dramatron" / "story.json"
    if story_path.is_file():
        try:
            story = load_story(project)
            title = story.title or ""
            logline = story.logline or ""
        except Exception:
            pass
    report = apply_lens_to_stubs(
        project,
        force=args.force,
        sync_motion=not args.no_sync_motion,
        title=title,
        logline=logline,
    )
    if args.json:
        print(json.dumps({"project": str(project), **report}, indent=2, ensure_ascii=False))
    else:
        if not report.get("ok"):
            print(f"error: {report.get('error')}", file=sys.stderr)
            return 1
        print(f"Applied lens {report.get('id')} to {len(report.get('updated') or [])} shot(s)")
        if report.get("updated"):
            print("  updated: " + ", ".join(report["updated"]))
        if report.get("skipped"):
            print(
                f"  skipped (already sealed): {', '.join(report['skipped'])} "
                "(use --force to overwrite)"
            )
        hints = report.get("hints") or {}
        if hints.get("size"):
            print(f"  size← {hints['size']}")
        if hints.get("move"):
            print(f"  move← {hints['move']}")
        ms = report.get("motion_sync") or {}
        if ms.get("ok"):
            print(f"  MOTION.md synced: {', '.join(ms.get('synced') or []) or '(none)'}")
        elif args.no_sync_motion:
            print("  MOTION.md sync skipped (--no-sync-motion)")
        elif ms.get("error"):
            print(f"  MOTION.md sync: {ms['error']}")
    if report.get("ok") and report.get("updated") and not args.no_refresh:
        if story_path.is_file():
            try:
                story = load_story(project)
            except Exception:
                from lib.scripting.dramatron import DramatronStory

                story = DramatronStory(title=title or project.name, logline=logline)
            _refresh_engines(project, story, no_tsx=args.no_tsx)
    return 0 if report.get("ok") else 1


def cmd_next(args: argparse.Namespace) -> int:
    """Print ordered next commands for this story-film project."""
    from lib.scripting.dramatron import suggest_next_steps
    from lib.scripting.teaching import teaching_next_steps

    project = _project(args.project)
    # Teaching lane: route when template/pipeline says so and no Dramatron story
    pj = {}
    pj_path = project / "project.json"
    if pj_path.is_file():
        try:
            pj = json.loads(pj_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pj = {}
    pipe_name = ""
    pipe_path = project / "pipeline.yaml"
    if pipe_path.is_file():
        for line in pipe_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("name:"):
                pipe_name = line.split(":", 1)[1].strip()
                break
    is_teaching = (
        pj.get("template") == "teaching-explainer"
        or pipe_name == "teaching-explainer"
        or (
            not (project / "artifacts" / "dramatron" / "story.json").is_file()
            and (project / "VOICEOVER-SCRIPT.md").is_file()
            and args.teaching
        )
    )
    if is_teaching and not (project / "artifacts" / "dramatron" / "story.json").is_file():
        report = {"steps": teaching_next_steps(project)["steps"], "ready": {"ok": True}}
    else:
        report = suggest_next_steps(project)
    if args.json:
        # Avoid dumping full ready tree unless asked
        payload = {
            "project": str(project),
            "steps": report["steps"],
            "ready_ok": (report.get("ready") or {}).get("ok"),
            "ready_errors": (report.get("ready") or {}).get("errors"),
            "ready_warnings": (report.get("ready") or {}).get("warnings"),
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0 if report["steps"] else 0
    print(f"Next for {project}")
    for i, step in enumerate(report["steps"], 1):
        print(f"{i}. {step['why']}")
        print(f"   {step['cmd']}")
    if not report["steps"]:
        print("  (nothing queued)")
    return 0


def cmd_ready(args: argparse.Namespace) -> int:
    """Story-film pre-compose readiness (hierarchy + MOTION + scene_plan + fountain)."""
    from lib.scripting.dramatron import story_film_readiness

    project = _project(args.project)
    report = story_film_readiness(project)
    if args.json:
        print(json.dumps({"project": str(project), **report}, indent=2, ensure_ascii=False))
    else:
        print(f"Story-film readiness — {project}")
        print(f"  OK: {report['ok']}")
        for e in report["errors"]:
            print(f"  ERR  {e}")
        for w in report["warnings"]:
            print(f"  WARN {w}")
        hier = (report.get("checks") or {}).get("hierarchy") or {}
        if isinstance(hier, dict) and "complete" in hier:
            print(f"  Hierarchy complete: {hier['complete']}  next={hier.get('next_level')}")
        shots = (report.get("checks") or {}).get("shot_list") or {}
        if shots.get("count") is not None:
            print(f"  Shots: {shots['count']}  stubs: {len(shots.get('stub_shot_ids') or [])}")
        scenes = (report.get("checks") or {}).get("scene_plan") or {}
        if scenes.get("count") is not None:
            print(f"  scene_plan scenes: {scenes['count']}")
    return 0 if report["ok"] else 1


def cmd_validate(args: argparse.Namespace) -> int:
    return cmd_status(args)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Create artifacts/dramatron/story.json")
    p_init.add_argument("--project", required=True)
    p_init.add_argument("--logline", default="")
    p_init.add_argument("--force", action="store_true")
    p_init.set_defaults(func=cmd_init)

    p_status = sub.add_parser("status", help="Show hierarchy readiness")
    p_status.add_argument("--project", required=True)
    p_status.add_argument("--json", action="store_true")
    p_status.set_defaults(func=cmd_status)

    p_set = sub.add_parser("set", help="Set logline and/or title")
    p_set.add_argument("--project", required=True)
    p_set.add_argument("--logline")
    p_set.add_argument("--title")
    p_set.set_defaults(func=cmd_set)

    p_char = sub.add_parser("set-character", help="Add/update/delete a character")
    p_char.add_argument("--project", required=True)
    p_char.add_argument("--name", required=True)
    p_char.add_argument("--description", default="")
    p_char.add_argument("--delete", action="store_true")
    p_char.set_defaults(func=cmd_set_character)

    p_scene = sub.add_parser("add-scene", help="Append a scene beat")
    p_scene.add_argument("--project", required=True)
    p_scene.add_argument("--place", required=True)
    p_scene.add_argument("--plot", default="", help="Plot element label")
    p_scene.add_argument("--beat", required=True)
    p_scene.set_defaults(func=cmd_add_scene)

    p_place = sub.add_parser("set-place", help="Set place description")
    p_place.add_argument("--project", required=True)
    p_place.add_argument("--name", required=True)
    p_place.add_argument("--description", required=True)
    p_place.set_defaults(func=cmd_set_place)

    p_dialog = sub.add_parser("set-dialog", help="Set dialog for scene N (1-based)")
    p_dialog.add_argument("--project", required=True)
    p_dialog.add_argument("--scene", type=int, required=True)
    p_dialog.add_argument("--text", required=True)
    p_dialog.set_defaults(func=cmd_set_dialog)

    p_imp = sub.add_parser("import-json", help="Replace story from a JSON file")
    p_imp.add_argument("--project", required=True)
    p_imp.add_argument("--file", required=True)
    p_imp.set_defaults(func=cmd_import_json)

    p_exp = sub.add_parser(
        "export",
        help="Write PLAN.md + Fountain (+ optional VO / shot list / MOTION / scene_plan)",
    )
    p_exp.add_argument("--project", required=True)
    p_exp.add_argument("--voiceover", action="store_true")
    p_exp.add_argument("--shots", action="store_true", help="Also write SHOT_LIST stubs")
    p_exp.add_argument(
        "--motion",
        action="store_true",
        help="Also write MOTION.md + shot stubs for directing-bridge",
    )
    p_exp.add_argument("--no-plan", action="store_true")
    p_exp.add_argument("--no-fountain", action="store_true")
    p_exp.add_argument(
        "--no-audio-scenes",
        action="store_true",
        help="With --voiceover, skip writing public/audio/scenes/sN.txt",
    )
    p_exp.add_argument(
        "--force-shots",
        action="store_true",
        help="Rebuild shot_list from story stubs (discard directing craft)",
    )
    _add_scene_plan_flags(p_exp)
    p_exp.set_defaults(func=cmd_export)

    p_shots = sub.add_parser(
        "shots",
        help="Export shot-director stubs from scenes (SHOT_LIST.md / shot_list.json)",
    )
    p_shots.add_argument("--project", required=True)
    p_shots.add_argument("--motion", action="store_true", help="Also write MOTION.md stub")
    p_shots.add_argument(
        "--force-shots",
        action="store_true",
        help="Rebuild shot_list from story stubs (discard directing craft)",
    )
    _add_scene_plan_flags(p_shots)
    p_shots.set_defaults(func=cmd_shots)

    p_sync = sub.add_parser(
        "sync-scene-plan",
        help="Rebuild scene_plan.json from shot_list.json (optional --from-motion)",
    )
    p_sync.add_argument("--project", required=True)
    p_sync.add_argument(
        "--from-motion",
        action="store_true",
        help="Merge ## SH-… sections from MOTION.md into shot_list.json first",
    )
    _add_scene_plan_flags(p_sync)
    # sync always writes scene_plan; flag kept for shared playbook/promise/runtime
    p_sync.set_defaults(func=cmd_sync_scene_plan, scene_plan=True)

    p_eng = sub.add_parser(
        "engines",
        help="Write Blender/Remotion stubs + HANDOFF.md from shot_list (dialog dur hints)",
    )
    p_eng.add_argument("--project", required=True)
    p_eng.add_argument(
        "--default-dur",
        type=float,
        default=8.0,
        help="Fallback seconds when dur_s and dialog hint missing",
    )
    p_eng.add_argument(
        "--no-dialog-durs",
        action="store_true",
        help="Do not fill missing dur_s from dialog word counts",
    )
    p_eng.add_argument(
        "--no-tsx",
        action="store_true",
        help="Skip artifacts/engines/remotion/*.tsx placeholders",
    )
    p_eng.set_defaults(func=cmd_engines)

    p_set_eng = sub.add_parser(
        "set-engine",
        help="Set engine_hint on one shot (blender|handdrawn|remotion|still-to-film|opentoonz)",
    )
    p_set_eng.add_argument("--project", required=True)
    p_set_eng.add_argument("--shot", required=True, help="Shot id, e.g. SH-001")
    p_set_eng.add_argument(
        "--engine",
        required=True,
        choices=("blender", "handdrawn", "remotion", "still-to-film", "opentoonz"),
    )
    p_set_eng.add_argument(
        "--no-refresh",
        action="store_true",
        help="Do not regenerate engines stubs after update",
    )
    p_set_eng.add_argument("--no-tsx", action="store_true")
    p_set_eng.set_defaults(func=cmd_set_engine)

    p_set_shot = sub.add_parser(
        "set-shot",
        help="Patch shot fields (size/move/dur/purpose/visual_mode/…) and refresh MOTION",
    )
    p_set_shot.add_argument("--project", required=True)
    p_set_shot.add_argument("--shot", required=True)
    p_set_shot.add_argument("--size", help="size_angle_lens")
    p_set_shot.add_argument("--move", help="camera move")
    p_set_shot.add_argument("--start-end", dest="start_end")
    p_set_shot.add_argument("--holds")
    p_set_shot.add_argument("--purpose", help="beat_purpose")
    p_set_shot.add_argument(
        "--visual-mode",
        dest="visual_mode",
        choices=("code_motion", "generated_plate", "hybrid", "live_action", "static_graphic"),
    )
    p_set_shot.add_argument("--dur", type=float, help="dur_s seconds")
    p_set_shot.add_argument("--on-screen", dest="on_screen")
    p_set_shot.add_argument("--place")
    p_set_shot.add_argument(
        "--engine",
        choices=("blender", "handdrawn", "remotion", "still-to-film", "opentoonz"),
    )
    p_set_shot.add_argument("--no-refresh", action="store_true")
    p_set_shot.add_argument("--no-tsx", action="store_true")
    p_set_shot.set_defaults(func=cmd_set_shot)

    p_list = sub.add_parser("list-shots", help="Print shot_list summary (engine / dur / stub)")
    p_list.add_argument("--project", required=True)
    p_list.add_argument("--json", action="store_true")
    p_list.set_defaults(func=cmd_list_shots)

    p_audio = sub.add_parser(
        "audio-scenes",
        help="Write public/audio/scenes/sN.txt from dialogs for voiceover.py",
    )
    p_audio.add_argument("--project", required=True)
    p_audio.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing sN.txt (default: keep human edits)",
    )
    p_audio.set_defaults(func=cmd_audio_scenes)

    p_svo = sub.add_parser(
        "sync-vo",
        help="Apply sN.mp3 durations into scene_plan / shot_list (clear exclude_from_vo_sync)",
    )
    p_svo.add_argument("--project", required=True)
    p_svo.add_argument("--json", action="store_true")
    p_svo.add_argument("--default-dur", type=float, default=8.0)
    p_svo.set_defaults(func=cmd_sync_vo)

    p_list_lens = sub.add_parser(
        "list-lenses",
        help="List named-director method lens ids (DirectorSKILL / cinematic-director)",
    )
    p_list_lens.add_argument("--json", action="store_true")
    p_list_lens.set_defaults(func=cmd_list_lenses)

    p_set_lens = sub.add_parser(
        "set-lens",
        help="Write DIRECTOR_LENS.md (+ json): named lens or --from-notes ad-hoc look",
    )
    p_set_lens.add_argument("--project", required=True)
    p_set_lens.add_argument(
        "--lens",
        default="",
        help="Lens id or alias (wong_kar_wai / 王家卫 / hitchcock / …); omit with --from-notes",
    )
    p_set_lens.add_argument(
        "--from-notes",
        default="",
        help="Path to look notes (e.g. artifacts/ref_look_notes.md) for an ad-hoc project lens",
    )
    p_set_lens.add_argument("--adhoc-id", default="adhoc", help="Id when using --from-notes")
    p_set_lens.add_argument(
        "--adhoc-label",
        default="Project look (ad-hoc)",
        help="Label when using --from-notes",
    )
    p_set_lens.add_argument(
        "--note",
        default="high-level method only; original shots for this story",
    )
    p_set_lens.add_argument(
        "--no-refresh",
        action="store_true",
        help="Do not regenerate engines HANDOFF after writing the lens",
    )
    p_set_lens.add_argument("--no-tsx", action="store_true")
    p_set_lens.set_defaults(func=cmd_set_lens)

    p_lens_hints = sub.add_parser(
        "lens-hints",
        help="Print set-shot defaults from artifacts/engines/director_lens.json",
    )
    p_lens_hints.add_argument("--project", required=True)
    p_lens_hints.add_argument("--json", action="store_true")
    p_lens_hints.set_defaults(func=cmd_lens_hints)

    p_apply_lens = sub.add_parser(
        "apply-lens",
        help="Merge active lens craft into stub shots (size/move/holds); skip sealed unless --force",
    )
    p_apply_lens.add_argument("--project", required=True)
    p_apply_lens.add_argument(
        "--force",
        action="store_true",
        help="Also overwrite non-stub (already sealed) shots",
    )
    p_apply_lens.add_argument(
        "--no-refresh",
        action="store_true",
        help="Do not regenerate engines HANDOFF after applying",
    )
    p_apply_lens.add_argument(
        "--no-sync-motion",
        action="store_true",
        help="Do not patch Size/Move/Holds lines in MOTION.md",
    )
    p_apply_lens.add_argument("--no-tsx", action="store_true")
    p_apply_lens.add_argument("--json", action="store_true")
    p_apply_lens.set_defaults(func=cmd_apply_lens)

    p_next = sub.add_parser(
        "next",
        help="Suggest ordered next commands from project disk state",
    )
    p_next.add_argument("--project", required=True)
    p_next.add_argument("--json", action="store_true")
    p_next.add_argument(
        "--teaching",
        action="store_true",
        help="Prefer teaching-explainer next steps when no Dramatron story",
    )
    p_next.set_defaults(func=cmd_next)

    p_ready = sub.add_parser(
        "ready",
        help="Story-film readiness: hierarchy + MOTION + shot_list + scene_plan + fountain",
    )
    p_ready.add_argument("--project", required=True)
    p_ready.add_argument("--json", action="store_true")
    p_ready.set_defaults(func=cmd_ready)

    p_val = sub.add_parser("validate", help="Alias for status (exit 1 if incomplete)")
    p_val.add_argument("--project", required=True)
    p_val.add_argument("--json", action="store_true")
    p_val.set_defaults(func=cmd_validate)

    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
