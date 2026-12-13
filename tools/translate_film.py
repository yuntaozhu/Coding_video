#!/usr/bin/env python3
"""Translate a finished film's per-scene narration, then re-voice, activate, sync.

ROADMAP "Translate a finished video":
  1) init a locale pack from public/audio/scenes/*.txt
  2) edit the target locale .txt (agent or human; no MT API)
  3) check → voice (voiceover.py) → activate → sync_timing

  uv run tools/translate_film.py init --project projects/<name> --lang zh
  uv run tools/translate_film.py status --project projects/<name>
  # edit public/audio/locales/zh/scenes/*.txt
  uv run tools/translate_film.py check --project projects/<name>
  uv run tools/translate_film.py voice --project projects/<name> --voice-id YOUR_CLONE
  uv run tools/translate_film.py activate --project projects/<name>
  uv run tools/sync_timing.py --project projects/<name> --apply

Synthetic UI: also switch rebuilt screens to the app's locale files (note on the pack).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.production.translate_pack import (  # noqa: E402
    activate_locale,
    check_pack,
    init_pack,
    load_pack,
    locale_scenes_dir,
    pack_path,
    pack_summary,
    refresh_scene_status,
    write_pack,
)


def _project(raw: str) -> Path:
    p = Path(raw).resolve()
    if not p.is_dir():
        raise SystemExit(f"error: project not found: {p}")
    return p


def cmd_init(args: argparse.Namespace) -> int:
    project = _project(args.project)
    try:
        pack = init_pack(
            project,
            target_lang=args.lang,
            source_lang=args.from_lang,
            force=args.force,
        )
    except (FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    summary = pack_summary(pack)
    if args.json:
        print(json.dumps({"ok": True, "pack": str(pack_path(project)), **summary, "next": pack.get("next")}, indent=2))
    else:
        print(f"Locale pack → {pack_path(project)}")
        print(
            f"  {summary['source_lang']} → {summary['target_lang']} "
            f"({summary['scene_count']} scenes)"
        )
        print(f"  Edit: {locale_scenes_dir(project, args.lang)}")
        for step in pack.get("next") or []:
            print(f"  next: {step}")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    project = _project(args.project)
    pack = load_pack(project)
    if not pack:
        print(f"error: no pack at {pack_path(project)}; run init first", file=sys.stderr)
        return 1
    if args.lang and pack.get("target_lang") != args.lang.strip().lower().replace("_", "-"):
        print(
            f"warning: pack target is {pack.get('target_lang')!r}, "
            f"you asked for {args.lang!r}",
            file=sys.stderr,
        )
    refresh_scene_status(project, pack)
    write_pack(project, pack)
    summary = pack_summary(pack)
    if args.json:
        print(json.dumps({"ok": True, **summary, "scenes": pack.get("scenes"), "next": pack.get("next")}, indent=2))
    else:
        print(
            f"{summary['source_lang']} → {summary['target_lang']} "
            f"(active={summary['active_lang']})"
        )
        for name, entry in (pack.get("scenes") or {}).items():
            if not isinstance(entry, dict):
                continue
            flags = []
            if entry.get("identical_to_source"):
                flags.append("same-as-source")
            if entry.get("has_mp3"):
                flags.append("mp3")
            extra = f" [{', '.join(flags)}]" if flags else ""
            print(f"  {entry.get('status', '?'):10} {name}{extra}")
        print(f"counts: {summary['counts']}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    project = _project(args.project)
    pack = load_pack(project)
    if not pack:
        print(f"error: no pack at {pack_path(project)}; run init first", file=sys.stderr)
        return 1
    if args.lang:
        pack["target_lang"] = args.lang.strip().lower().replace("_", "-")
    problems = check_pack(project, pack, allow_identical=args.allow_identical)
    write_pack(project, pack)
    if args.json:
        print(json.dumps({"ok": not problems, "problems": problems, **pack_summary(pack)}, indent=2))
    else:
        if problems:
            print(f"{len(problems)} problem(s):", file=sys.stderr)
            for p in problems:
                print(f"  - {p}", file=sys.stderr)
        else:
            print("check ok: all target scenes differ from source and are non-empty")
    return 1 if problems else 0


def cmd_voice(args: argparse.Namespace) -> int:
    project = _project(args.project)
    pack = load_pack(project)
    if not pack:
        print(f"error: no pack at {pack_path(project)}; run init first", file=sys.stderr)
        return 1
    lang = (args.lang or pack.get("target_lang") or "").strip().lower().replace("_", "-")
    if not lang:
        print("error: --lang required", file=sys.stderr)
        return 1
    if not args.allow_identical:
        problems = check_pack(project, pack, allow_identical=False)
        if problems:
            print("error: fix translations first (or pass --allow-identical)", file=sys.stderr)
            for p in problems:
                print(f"  - {p}", file=sys.stderr)
            return 1

    scene_dir = locale_scenes_dir(project, lang)
    if not scene_dir.is_dir():
        print(f"error: missing {scene_dir}", file=sys.stderr)
        return 1

    cmd = [
        sys.executable,
        str(ROOT / "tools" / "voiceover.py"),
        "--scene-dir",
        str(scene_dir),
    ]
    if args.dry_run:
        cmd.append("--dry-run")
    if args.json:
        cmd.append("--json")
    if args.provider:
        cmd.extend(["--provider", args.provider])
    if args.voice_id:
        cmd.extend(["--voice-id", args.voice_id])
    if args.model:
        cmd.extend(["--model", args.model])
    if args.language:
        cmd.extend(["--language", args.language])

    if args.dry_run and args.json:
        # Still shell out so voiceover dry-run shape stays the source of truth
        pass

    print(f"Voicing {scene_dir} ...", file=sys.stderr)
    r = subprocess.run(cmd, cwd=str(ROOT))
    if r.returncode != 0:
        return r.returncode

    refresh_scene_status(project, pack)
    write_pack(project, pack)
    if args.json:
        print(json.dumps({"ok": True, "scene_dir": str(scene_dir), **pack_summary(pack)}, indent=2))
    else:
        print(f"Voiced locale scenes in {scene_dir}")
        print("Next: uv run tools/translate_film.py activate --project … --lang " + lang)
    return 0


def cmd_activate(args: argparse.Namespace) -> int:
    project = _project(args.project)
    pack = load_pack(project)
    if not pack:
        print(f"error: no pack at {pack_path(project)}; run init first", file=sys.stderr)
        return 1
    lang = (args.lang or pack.get("target_lang") or "").strip().lower().replace("_", "-")
    if not lang:
        print("error: --lang required", file=sys.stderr)
        return 1

    restoring_source = lang == pack.get("source_lang")
    if not restoring_source:
        problems = check_pack(project, pack, allow_identical=args.allow_identical)
        text_problems = [p for p in problems if "mp3" not in p.lower()]
        if text_problems:
            print("error: fix translations first (or pass --allow-identical)", file=sys.stderr)
            for p in text_problems:
                print(f"  - {p}", file=sys.stderr)
            return 1
        missing_mp3 = [
            n
            for n, e in (pack.get("scenes") or {}).items()
            if isinstance(e, dict) and not e.get("has_mp3")
        ]
        if missing_mp3 and not args.allow_missing_audio:
            print(
                "error: locale mp3 missing for: "
                + ", ".join(missing_mp3)
                + " (run voice, or pass --allow-missing-audio)",
                file=sys.stderr,
            )
            return 1

    try:
        result = activate_locale(project, pack, lang=lang)
    except FileNotFoundError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps({"ok": True, **result, **pack_summary(pack)}, indent=2))
    else:
        print(f"Active narration -> {result['dir']} (lang={result['active_lang']})")
        print(f"  {len(result['scenes'])} scene(s)")
        print("Next: uv run tools/sync_timing.py --project ... --apply")
        note = pack.get("ui_locale_note")
        if note:
            print(f"UI note: {note}")
    return 0


def main() -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--project", required=True, help="projects/<name>")
    common.add_argument("--json", action="store_true", help="print JSON")

    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", parents=[common], help="Create locale pack from active scene .txt files")
    p_init.add_argument("--lang", required=True, help="Target language code (e.g. zh, de, fr)")
    p_init.add_argument("--from-lang", default="en", help="Source language code (default: en)")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing locale copies")
    p_init.set_defaults(func=cmd_init)

    p_status = sub.add_parser("status", parents=[common], help="Show pack progress")
    p_status.add_argument("--lang", help="Expected target language")
    p_status.set_defaults(func=cmd_status)

    p_check = sub.add_parser("check", parents=[common], help="Fail if target text still matches source")
    p_check.add_argument("--lang", help="Target language (defaults to pack)")
    p_check.add_argument(
        "--allow-identical",
        action="store_true",
        help="Do not fail when target text equals source",
    )
    p_check.set_defaults(func=cmd_check)

    p_voice = sub.add_parser("voice", parents=[common], help="Run voiceover.py on the locale scene dir")
    p_voice.add_argument("--lang", help="Target language (defaults to pack)")
    p_voice.add_argument("--dry-run", action="store_true")
    p_voice.add_argument("--allow-identical", action="store_true")
    p_voice.add_argument("--provider", help="Passed to voiceover.py")
    p_voice.add_argument("--voice-id", help="Passed to voiceover.py (same clone)")
    p_voice.add_argument("--model", help="Passed to voiceover.py")
    p_voice.add_argument("--language", help="TTS language hint (qwen3 / etc.)")
    p_voice.set_defaults(func=cmd_voice)

    p_act = sub.add_parser("activate", parents=[common], help="Copy locale scenes into public/audio/scenes")
    p_act.add_argument("--lang", help="Language to activate (default: pack target)")
    p_act.add_argument("--allow-identical", action="store_true")
    p_act.add_argument(
        "--allow-missing-audio",
        action="store_true",
        help="Activate .txt even when locale .mp3 is missing",
    )
    p_act.set_defaults(func=cmd_activate)

    args = ap.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
