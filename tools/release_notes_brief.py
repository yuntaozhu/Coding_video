#!/usr/bin/env python3
"""Init / validate a ds-release-notes scene brief (screen, action, target, narration).

  uv run tools/release_notes_brief.py init --out artifacts/release_651_brief.json --release 651
  uv run tools/release_notes_brief.py add --brief … --id 01 --screen room.settings.captions \
    --action click --target "Language" --narration "Pick the language before you join."
  uv run tools/release_notes_brief.py check --brief artifacts/release_651_brief.json

This is the contract before a video_job path can generate Remotion scenes over the kits.
See templates/ds-release-notes/README.md and the synthetic-ui-demo skill.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.production.release_notes_brief import (  # noqa: E402
    ACTIONS,
    KITS,
    empty_brief,
    load_brief,
    save_brief,
    scene_stub,
    validate_brief,
)


def cmd_init(args: argparse.Namespace) -> int:
    path = Path(args.out).resolve()
    if path.exists() and not args.force:
        print(f"error: {path} exists (pass --force)", file=sys.stderr)
        return 1
    data = empty_brief(release=args.release, brand=args.brand, title=args.title or "")
    if args.sample:
        data["scenes"].append(
            scene_stub(
                "01",
                kit="room",
                screen="room.settings.captions",
                action="click",
                target="Language",
                narration="Pick the caption language before you join.",
            )
        )
    save_brief(path, data)
    print(f"wrote {path}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    path = Path(args.brief).resolve()
    data = load_brief(path) if path.is_file() else empty_brief(release=args.release or "draft")
    stub = scene_stub(
        args.id,
        kit=args.kit,
        screen=args.screen,
        action=args.action,
        target=args.target or "",
        narration=args.narration,
    )
    if args.notes:
        stub["notes"] = args.notes
    # replace same id
    data["scenes"] = [s for s in data["scenes"] if s.get("id") != args.id]
    data["scenes"].append(stub)
    data["scenes"].sort(key=lambda s: str(s.get("id")))
    save_brief(path, data)
    print(f"added {args.id} → {path}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    path = Path(args.brief).resolve()
    data = load_brief(path)
    errors = validate_brief(data)
    if args.json:
        print(json.dumps({"ok": not errors, "errors": errors, "scenes": len(data.get("scenes") or [])}, indent=2))
    else:
        if errors:
            for e in errors:
                print(f"error: {e}", file=sys.stderr)
            print(f"FAILED ({len(errors)} issue(s))", file=sys.stderr)
        else:
            print(f"ok: {len(data['scenes'])} scene(s), release {data.get('release')}")
    return 0 if not errors else 1


def cmd_kits(_: argparse.Namespace) -> int:
    print("kits:", ", ".join(KITS))
    print("actions:", ", ".join(ACTIONS))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init", help="Write an empty (or sample) brief")
    s.add_argument("--out", required=True)
    s.add_argument("--release", required=True)
    s.add_argument("--brand", default="digital-samba")
    s.add_argument("--title", default="")
    s.add_argument("--sample", action="store_true", help="Include one example scene")
    s.add_argument("--force", action="store_true")
    s.set_defaults(func=cmd_init)

    s = sub.add_parser("add", help="Add or replace a scene row")
    s.add_argument("--brief", required=True)
    s.add_argument("--release", default=None)
    s.add_argument("--id", required=True)
    s.add_argument("--kit", default="room", choices=KITS)
    s.add_argument("--screen", required=True)
    s.add_argument("--action", default="click", choices=ACTIONS)
    s.add_argument("--target", default="")
    s.add_argument("--narration", required=True)
    s.add_argument("--notes", default="")
    s.set_defaults(func=cmd_add)

    s = sub.add_parser("check", help="Validate brief schema")
    s.add_argument("--brief", required=True)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_check)

    s = sub.add_parser("kits", help="List kit and action vocab")
    s.set_defaults(func=cmd_kits)

    args = p.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
