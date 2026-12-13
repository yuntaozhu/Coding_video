#!/usr/bin/env python3
"""Tutorial batch manifest for howto-style series (one spec per tutorial).

Pairs with upload_queue.py: finish each project, set video paths, enqueue, plan
publish times under the ~6 YouTube inserts/day quota.

  uv run tools/tutorial_batch.py init --batch artifacts/tutorial_batch.json
  uv run tools/tutorial_batch.py add --batch … --id 01 --title "…" --project projects/howto-01
  uv run tools/tutorial_batch.py status --batch …
  uv run tools/tutorial_batch.py enqueue --batch … --queue artifacts/upload_queue.json
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

VERSION = "1.0"


def _load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != VERSION:
        raise SystemExit(f"error: need version {VERSION} batch object")
    data.setdefault("tutorials", [])
    return data


def _save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def cmd_init(args: argparse.Namespace) -> int:
    path = Path(args.batch).resolve()
    if path.exists() and not args.force:
        print(f"error: {path} exists", file=sys.stderr)
        return 1
    data = {
        "version": VERSION,
        "template": args.template,
        "brand": args.brand,
        "tutorials": [],
        "note": "One howto (or similar) project per tutorial; set video after render, then enqueue.",
    }
    _save(path, data)
    print(f"wrote {path}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    path = Path(args.batch).resolve()
    data = _load(path) if path.is_file() else {
        "version": VERSION,
        "template": "howto",
        "brand": None,
        "tutorials": [],
    }
    ids = {str(t.get("id")) for t in data["tutorials"] if isinstance(t, dict)}
    if args.id in ids:
        print(f"error: id {args.id!r} already in batch", file=sys.stderr)
        return 1
    row = {
        "id": args.id,
        "title": args.title,
        "project": args.project,
        "spec": args.spec,
        "video": args.video,
        "thumbnail": args.thumbnail,
        "captions": args.captions,
        "description": args.description,
        "status": args.status,
    }
    data["tutorials"].append(row)
    _save(path, data)
    print(f"added {args.id}: {args.title}")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    path = Path(args.batch).resolve()
    data = _load(path)
    rows = data.get("tutorials") or []
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0
    print(f"batch {path}  template={data.get('template')}  brand={data.get('brand')}  n={len(rows)}")
    for t in rows:
        if not isinstance(t, dict):
            continue
        vid = t.get("video") or "-"
        print(f"  {t.get('id'):8s}  {t.get('status', '?'):8s}  video={vid}  {t.get('title')!r}")
    return 0


def cmd_set_video(args: argparse.Namespace) -> int:
    path = Path(args.batch).resolve()
    data = _load(path)
    for t in data.get("tutorials") or []:
        if isinstance(t, dict) and t.get("id") == args.id:
            t["video"] = args.video
            if args.thumbnail:
                t["thumbnail"] = args.thumbnail
            if args.captions:
                t["captions"] = args.captions
            t["status"] = args.status or "ready"
            _save(path, data)
            print(f"{args.id} video → {args.video}")
            return 0
    print(f"error: no tutorial {args.id!r}", file=sys.stderr)
    return 1


def cmd_enqueue(args: argparse.Namespace) -> int:
    cmd = [
        sys.executable,
        str(ROOT / "tools" / "upload_queue.py"),
        "from-batch",
        "--queue",
        args.queue,
        "--batch",
        args.batch,
    ]
    if args.include_drafts:
        cmd.append("--include-drafts")
    return subprocess.call(cmd, cwd=str(ROOT))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init")
    p.add_argument("--batch", required=True)
    p.add_argument("--template", default="howto")
    p.add_argument("--brand")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("add")
    p.add_argument("--batch", required=True)
    p.add_argument("--id", required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--project")
    p.add_argument("--spec")
    p.add_argument("--video")
    p.add_argument("--thumbnail")
    p.add_argument("--captions")
    p.add_argument("--description")
    p.add_argument("--status", default="draft", choices=["draft", "ready", "queued", "done"])
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("status")
    p.add_argument("--batch", required=True)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("set-video")
    p.add_argument("--batch", required=True)
    p.add_argument("--id", required=True)
    p.add_argument("--video", required=True)
    p.add_argument("--thumbnail")
    p.add_argument("--captions")
    p.add_argument("--status", choices=["draft", "ready", "queued", "done"])
    p.set_defaults(func=cmd_set_video)

    p = sub.add_parser("enqueue")
    p.add_argument("--batch", required=True)
    p.add_argument("--queue", required=True)
    p.add_argument("--include-drafts", action="store_true")
    p.set_defaults(func=cmd_enqueue)

    args = ap.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
