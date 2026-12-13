#!/usr/bin/env python3
"""YouTube upload queue: plan inserts across days (~6/day default quota).

howto / tutorial batches land one finished MP4 per item; this tool spreads
`youtube_upload.py` calls so a Cloud project stays under the daily insert quota.

  uv run tools/upload_queue.py init --queue artifacts/upload_queue.json
  uv run tools/upload_queue.py add --queue … --title "…" --video out/a.mp4 [--project projects/…]
  uv run tools/upload_queue.py plan --queue … --start 2026-12-15 --per-day 6
  uv run tools/upload_queue.py status --queue …
  uv run tools/upload_queue.py next --queue … [--json]
  uv run tools/upload_queue.py run-next --queue … [--dry-run] [--account personal]
  uv run tools/upload_queue.py mark --queue … --id ep-01 --uploaded VIDEO_ID
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.production.upload_queue import (  # noqa: E402
    add_item,
    empty_queue,
    load_queue,
    mark_item,
    next_item,
    plan_publish_times,
    save_queue,
    summary,
    youtube_upload_argv,
)


def _queue_path(raw: str) -> Path:
    return Path(raw).resolve()


def cmd_init(args: argparse.Namespace) -> int:
    path = _queue_path(args.queue)
    if path.exists() and not args.force:
        print(f"error: {path} exists (pass --force to overwrite)", file=sys.stderr)
        return 1
    data = empty_queue(quota_per_day=args.per_day)
    save_queue(path, data)
    print(f"wrote {path}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    path = _queue_path(args.queue)
    data = load_queue(path) if path.is_file() else empty_queue(quota_per_day=args.per_day)
    video = Path(args.video)
    if not video.is_file() and not args.allow_missing:
        print(f"error: video not found: {video} (pass --allow-missing to enqueue anyway)", file=sys.stderr)
        return 1
    item = add_item(
        data,
        title=args.title,
        video=str(video),
        project=args.project,
        description=args.description,
        thumbnail=args.thumbnail,
        captions=args.captions,
        item_id=args.id,
    )
    save_queue(path, data)
    print(json.dumps(item, indent=2, ensure_ascii=False) if args.json else f"added {item['id']}: {item['title']}")
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    path = _queue_path(args.queue)
    data = load_queue(path)
    try:
        start = date.fromisoformat(args.start)
    except ValueError:
        print(f"error: --start must be YYYY-MM-DD, got {args.start!r}", file=sys.stderr)
        return 1
    planned = plan_publish_times(
        data,
        start=start,
        hour=args.hour,
        minute=args.minute,
        per_day=args.per_day,
    )
    save_queue(path, data)
    if args.json:
        print(json.dumps({"planned": planned, "summary": summary(data)}, indent=2))
    else:
        for row in planned:
            print(f"{row['id']}  {row['publish_at']}")
        print(f"{len(planned)} item(s) scheduled at {args.per_day or data.get('quota_per_day')} / day")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    path = _queue_path(args.queue)
    data = load_queue(path)
    s = summary(data)
    if args.json:
        print(json.dumps({"summary": s, "items": data.get("items")}, indent=2, ensure_ascii=False))
        return 0
    print(f"queue {path}  total={s['total']}  quota/day={s['quota_per_day']}")
    for k, v in s["counts"].items():
        if v:
            print(f"  {k}: {v}")
    for item in data.get("items") or []:
        if not isinstance(item, dict):
            continue
        when = item.get("publish_at") or "-"
        print(f"  {item.get('id'):20s}  {item.get('status'):10s}  {when}  {item.get('title')!r}")
    return 0


def cmd_next(args: argparse.Namespace) -> int:
    path = _queue_path(args.queue)
    data = load_queue(path)
    item = next_item(data)
    if not item:
        print("{}", flush=True) if args.json else print("queue empty")
        return 2
    argv = youtube_upload_argv(item, dry_run=True, account=args.account)
    if args.json:
        print(json.dumps({"item": item, "upload_argv": argv}, indent=2, ensure_ascii=False))
    else:
        print(f"{item['id']}  {item.get('status')}  publish_at={item.get('publish_at')}")
        print("uv run " + " ".join(argv))
    return 0


def cmd_run_next(args: argparse.Namespace) -> int:
    path = _queue_path(args.queue)
    data = load_queue(path)
    item = next_item(data)
    if not item:
        print("queue empty", file=sys.stderr)
        return 2
    video = Path(str(item["video"]))
    if not video.is_file():
        print(f"error: video missing: {video}", file=sys.stderr)
        return 1
    argv = youtube_upload_argv(item, dry_run=args.dry_run, account=args.account)
    cmd = ["uv", "run", *argv]
    print(" ".join(cmd), flush=True)
    r = subprocess.run(cmd, cwd=str(ROOT))
    if r.returncode != 0:
        if not args.dry_run:
            mark_item(data, str(item["id"]), status="failed", notes=f"exit {r.returncode}")
            save_queue(path, data)
        return r.returncode
    if args.dry_run:
        return 0
    # Best effort: leave scheduled until mark; agent should pass --uploaded from --json-out
    print(f"upload finished for {item['id']}; run mark --uploaded VIDEO_ID when you have the id")
    return 0


def cmd_mark(args: argparse.Namespace) -> int:
    path = _queue_path(args.queue)
    data = load_queue(path)
    status = "uploaded" if args.uploaded else ("failed" if args.failed else ("skipped" if args.skipped else None))
    if not status:
        print("error: pass --uploaded ID, --failed, or --skipped", file=sys.stderr)
        return 2
    try:
        item = mark_item(
            data,
            args.id,
            status=status,
            video_id=args.uploaded,
            notes=args.notes,
        )
    except KeyError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    save_queue(path, data)
    print(json.dumps(item, indent=2, ensure_ascii=False) if args.json else f"{item['id']} → {item['status']}")
    return 0


def cmd_from_batch(args: argparse.Namespace) -> int:
    """Enqueue finished tutorials from a tutorial_batch.json manifest."""
    batch_path = Path(args.batch).resolve()
    if not batch_path.is_file():
        print(f"error: batch not found: {batch_path}", file=sys.stderr)
        return 1
    batch = json.loads(batch_path.read_text(encoding="utf-8"))
    tutorials = batch.get("tutorials") if isinstance(batch, dict) else None
    if not isinstance(tutorials, list) or not tutorials:
        print("error: batch needs tutorials[]", file=sys.stderr)
        return 1
    path = _queue_path(args.queue)
    data = load_queue(path) if path.is_file() else empty_queue()
    added = 0
    for t in tutorials:
        if not isinstance(t, dict):
            continue
        title = str(t.get("title") or t.get("id") or "")
        video = t.get("video") or t.get("render")
        if not title or not video:
            continue
        status = str(t.get("status") or "draft")
        if status == "draft" and not args.include_drafts:
            continue
        if status not in ("ready", "queued", "draft") and not args.include_drafts:
            continue
        add_item(
            data,
            title=title,
            video=str(video),
            project=t.get("project"),
            description=t.get("description"),
            thumbnail=t.get("thumbnail"),
            captions=t.get("captions"),
            item_id=str(t.get("id")) if t.get("id") else None,
        )
        added += 1
    save_queue(path, data)
    print(f"enqueued {added} from {batch_path} → {path}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Create an empty queue file")
    p_init.add_argument("--queue", required=True)
    p_init.add_argument("--per-day", type=int, default=6)
    p_init.add_argument("--force", action="store_true")
    p_init.set_defaults(func=cmd_init)

    p_add = sub.add_parser("add", help="Append one finished video")
    p_add.add_argument("--queue", required=True)
    p_add.add_argument("--title", required=True)
    p_add.add_argument("--video", required=True)
    p_add.add_argument("--project")
    p_add.add_argument("--description")
    p_add.add_argument("--thumbnail")
    p_add.add_argument("--captions")
    p_add.add_argument("--id", help="Stable item id")
    p_add.add_argument("--per-day", type=int, default=6)
    p_add.add_argument("--allow-missing", action="store_true")
    p_add.add_argument("--json", action="store_true")
    p_add.set_defaults(func=cmd_add)

    p_plan = sub.add_parser("plan", help="Assign publish_at across days")
    p_plan.add_argument("--queue", required=True)
    p_plan.add_argument("--start", required=True, help="YYYY-MM-DD (UTC)")
    p_plan.add_argument("--per-day", type=int, default=None)
    p_plan.add_argument("--hour", type=int, default=15)
    p_plan.add_argument("--minute", type=int, default=0)
    p_plan.add_argument("--json", action="store_true")
    p_plan.set_defaults(func=cmd_plan)

    p_st = sub.add_parser("status", help="Summarise the queue")
    p_st.add_argument("--queue", required=True)
    p_st.add_argument("--json", action="store_true")
    p_st.set_defaults(func=cmd_status)

    p_next = sub.add_parser("next", help="Show the next item and upload argv")
    p_next.add_argument("--queue", required=True)
    p_next.add_argument("--account")
    p_next.add_argument("--json", action="store_true")
    p_next.set_defaults(func=cmd_next)

    p_run = sub.add_parser("run-next", help="Run youtube_upload for the next item")
    p_run.add_argument("--queue", required=True)
    p_run.add_argument("--dry-run", action="store_true")
    p_run.add_argument("--account")
    p_run.set_defaults(func=cmd_run_next)

    p_mark = sub.add_parser("mark", help="Record upload outcome")
    p_mark.add_argument("--queue", required=True)
    p_mark.add_argument("--id", required=True)
    g = p_mark.add_mutually_exclusive_group(required=True)
    g.add_argument("--uploaded", metavar="VIDEO_ID")
    g.add_argument("--failed", action="store_true")
    g.add_argument("--skipped", action="store_true")
    p_mark.add_argument("--notes")
    p_mark.add_argument("--json", action="store_true")
    p_mark.set_defaults(func=cmd_mark)

    p_fb = sub.add_parser("from-batch", help="Enqueue items from tutorial_batch.json")
    p_fb.add_argument("--queue", required=True)
    p_fb.add_argument("--batch", required=True)
    p_fb.add_argument("--include-drafts", action="store_true")
    p_fb.set_defaults(func=cmd_from_batch)

    args = ap.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
