"""YouTube upload queue: spread inserts across days (~6/day default quota)."""

from __future__ import annotations

import json
import re
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any

VERSION = "1.0"
DEFAULT_QUOTA_PER_DAY = 6
STATUSES = ("queued", "scheduled", "uploaded", "failed", "skipped")


def empty_queue(*, quota_per_day: int = DEFAULT_QUOTA_PER_DAY, timezone_name: str = "UTC") -> dict[str, Any]:
    return {
        "version": VERSION,
        "quota_per_day": int(quota_per_day),
        "timezone": timezone_name,
        "items": [],
    }


def load_queue(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("queue must be a JSON object")
    if data.get("version") != VERSION:
        raise ValueError(f"unsupported queue version {data.get('version')!r} (want {VERSION})")
    items = data.get("items")
    if not isinstance(items, list):
        raise ValueError("queue.items must be a list")
    data.setdefault("quota_per_day", DEFAULT_QUOTA_PER_DAY)
    data.setdefault("timezone", "UTC")
    return data


def save_queue(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _slug(text: str, index: int) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:40]
    return base or f"item-{index:02d}"


def add_item(
    queue: dict[str, Any],
    *,
    title: str,
    video: str,
    project: str | None = None,
    description: str | None = None,
    thumbnail: str | None = None,
    captions: str | None = None,
    item_id: str | None = None,
) -> dict[str, Any]:
    items = queue.setdefault("items", [])
    ids = {str(i.get("id")) for i in items if isinstance(i, dict)}
    sid = item_id or _slug(title, len(items) + 1)
    if sid in ids:
        n = 2
        while f"{sid}-{n}" in ids:
            n += 1
        sid = f"{sid}-{n}"
    item = {
        "id": sid,
        "title": title,
        "video": video,
        "project": project,
        "description": description,
        "thumbnail": thumbnail,
        "captions": captions,
        "status": "queued",
        "publish_at": None,
        "video_id": None,
        "notes": "",
    }
    items.append(item)
    return item


def plan_publish_times(
    queue: dict[str, Any],
    *,
    start: date,
    hour: int = 15,
    minute: int = 0,
    per_day: int | None = None,
    only_queued: bool = True,
) -> list[dict[str, Any]]:
    """Assign publish_at ISO timestamps, spreading items across days."""
    quota = int(per_day if per_day is not None else queue.get("quota_per_day") or DEFAULT_QUOTA_PER_DAY)
    if quota < 1:
        raise ValueError("quota_per_day must be >= 1")
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError("hour/minute out of range")

    items = [i for i in queue.get("items") or [] if isinstance(i, dict)]
    targets = [
        i
        for i in items
        if (not only_queued or i.get("status") in ("queued", "scheduled"))
        and i.get("status") not in ("uploaded", "skipped")
    ]
    day = start
    slot = 0
    planned: list[dict[str, Any]] = []
    for item in targets:
        if slot >= quota:
            day = day + timedelta(days=1)
            slot = 0
        # Stagger within the hour by a few minutes so inserts are not identical
        when = datetime.combine(day, time(hour, minute), tzinfo=timezone.utc) + timedelta(minutes=slot * 5)
        item["publish_at"] = when.strftime("%Y-%m-%dT%H:%M:%SZ")
        item["status"] = "scheduled"
        planned.append({"id": item["id"], "publish_at": item["publish_at"]})
        slot += 1
    return planned


def next_item(queue: dict[str, Any], *, now: datetime | None = None) -> dict[str, Any] | None:
    """Next scheduled/queued item that is due (publish_at <= now) or the earliest scheduled."""
    now = now or datetime.now(timezone.utc)
    candidates: list[tuple[datetime, dict[str, Any]]] = []
    for item in queue.get("items") or []:
        if not isinstance(item, dict):
            continue
        if item.get("status") not in ("queued", "scheduled"):
            continue
        raw = item.get("publish_at")
        if not raw:
            candidates.append((datetime.max.replace(tzinfo=timezone.utc), item))
            continue
        try:
            when = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        except ValueError:
            continue
        candidates.append((when, item))
    if not candidates:
        return None
    candidates.sort(key=lambda t: t[0])
    # Prefer due items
    due = [c for c in candidates if c[0] <= now]
    return (due[0] if due else candidates[0])[1]


def mark_item(
    queue: dict[str, Any],
    item_id: str,
    *,
    status: str,
    video_id: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}")
    for item in queue.get("items") or []:
        if isinstance(item, dict) and item.get("id") == item_id:
            item["status"] = status
            if video_id is not None:
                item["video_id"] = video_id
            if notes is not None:
                item["notes"] = notes
            return item
    raise KeyError(f"no item {item_id!r}")


def summary(queue: dict[str, Any]) -> dict[str, Any]:
    counts: dict[str, int] = {s: 0 for s in STATUSES}
    for item in queue.get("items") or []:
        if isinstance(item, dict):
            st = str(item.get("status") or "queued")
            counts[st] = counts.get(st, 0) + 1
    return {
        "total": sum(counts.values()),
        "counts": counts,
        "quota_per_day": queue.get("quota_per_day", DEFAULT_QUOTA_PER_DAY),
    }


def youtube_upload_argv(item: dict[str, Any], *, dry_run: bool = False, account: str | None = None) -> list[str]:
    """Build argv for tools/youtube_upload.py (without the python/uv prefix)."""
    cmd = [
        "tools/youtube_upload.py",
        "--video",
        str(item["video"]),
        "--title",
        str(item["title"]),
        "--privacy",
        "private",
        "--json-out",
    ]
    if item.get("description"):
        cmd += ["--description", str(item["description"])]
    if item.get("thumbnail"):
        cmd += ["--thumbnail", str(item["thumbnail"])]
    if item.get("captions"):
        cmd += ["--captions", str(item["captions"])]
    if item.get("publish_at"):
        cmd += ["--publish-at", str(item["publish_at"])]
    if account:
        cmd += ["--account", account]
    if dry_run:
        cmd.append("--dry-run")
    return cmd
