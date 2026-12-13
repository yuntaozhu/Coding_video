"""Parse a YouTube Studio Advanced-mode CSV (impressions / CTR by traffic source).

The Analytics API often refuses thumbnail impressions and click-through; Studio
exports still carry them. Columns vary by locale and date; we match by header
name (case-insensitive substrings).
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path
from typing import Any


def _norm_header(h: str) -> str:
    return re.sub(r"\s+", " ", (h or "").strip().lower())


def _pick(headers: list[str], *needles: str) -> str | None:
    """First header that contains every needle substring."""
    for h in headers:
        n = _norm_header(h)
        if all(needle in n for needle in needles):
            return h
    return None


def _num(raw: str) -> float | None:
    if raw is None:
        return None
    s = str(raw).strip().replace(",", "").replace("%", "")
    if not s or s in {".", "-"}:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def parse_studio_export(text: str | Path) -> dict[str, Any]:
    """Return rows grouped by video id / title with traffic-source metrics."""
    if isinstance(text, Path):
        raw = text.read_text(encoding="utf-8-sig")
    else:
        raw = text
    # Studio sometimes prefixes a title row; find the header line with "impressions"
    lines = raw.splitlines()
    start = 0
    for i, line in enumerate(lines[:30]):
        if "impression" in line.lower() or "traffic source" in line.lower():
            start = i
            break
    sample = "\n".join(lines[start:])
    reader = csv.DictReader(io.StringIO(sample))
    if not reader.fieldnames:
        raise ValueError("CSV has no header row")
    headers = list(reader.fieldnames)
    col_id = _pick(headers, "video id") or _pick(headers, "content")
    col_title = _pick(headers, "video title") or _pick(headers, "title")
    col_source = _pick(headers, "traffic source") or _pick(headers, "source")
    col_impr = (
        _pick(headers, "thumbnail impression")
        or _pick(headers, "impressions")
        or _pick(headers, "impression")
    )
    col_ctr = (
        _pick(headers, "click-through")
        or _pick(headers, "click through")
        or _pick(headers, "ctr")
    )
    col_views = _pick(headers, "views")
    if not col_impr and not col_ctr:
        raise ValueError(
            "CSV missing impressions / click-through columns "
            f"(headers: {headers[:12]})"
        )

    videos: dict[str, dict[str, Any]] = {}
    for row in reader:
        if not any((row.get(h) or "").strip() for h in headers):
            continue
        vid = (row.get(col_id) or "").strip() if col_id else ""
        title = (row.get(col_title) or "").strip() if col_title else ""
        key = vid or title or "unknown"
        source = (row.get(col_source) or "All").strip() if col_source else "All"
        bucket = videos.setdefault(
            key,
            {"videoId": vid or None, "title": title or None, "sources": []},
        )
        if title and not bucket.get("title"):
            bucket["title"] = title
        entry = {
            "traffic_source": source,
            "impressions": _num(row.get(col_impr or "", "")) if col_impr else None,
            "ctr": _num(row.get(col_ctr or "", "")) if col_ctr else None,
            "views": _num(row.get(col_views or "", "")) if col_views else None,
        }
        # CTR in Studio is often a percent already (4.2) or a fraction; leave as exported
        bucket["sources"].append(entry)

    # Totals per video
    for v in videos.values():
        impr = [s["impressions"] for s in v["sources"] if s["impressions"] is not None]
        v["impressions_total"] = round(sum(impr), 0) if impr else None
        # Prefer Search / Browse / Suggested when present
        by_name = {s["traffic_source"].lower(): s for s in v["sources"]}
        for label in ("browse features", "browse", "youtube search", "search", "suggested videos", "suggested"):
            if label in by_name:
                v.setdefault("highlight", {})[label] = by_name[label]

    return {
        "videos": list(videos.values()),
        "video_count": len(videos),
        "columns": {
            "id": col_id,
            "title": col_title,
            "source": col_source,
            "impressions": col_impr,
            "ctr": col_ctr,
            "views": col_views,
        },
    }


def format_studio_report(data: dict[str, Any]) -> str:
    lines = [f"Studio export: {data.get('video_count', 0)} video(s)"]
    for v in data.get("videos") or []:
        label = v.get("title") or v.get("videoId") or "?"
        total = v.get("impressions_total")
        lines.append(f"\n{label}" + (f"  ({v['videoId']})" if v.get("videoId") else ""))
        if total is not None:
            lines.append(f"  impressions total: {int(total)}")
        for s in v.get("sources") or []:
            bits = [s["traffic_source"]]
            if s.get("impressions") is not None:
                bits.append(f"{int(s['impressions'])} impr")
            if s.get("ctr") is not None:
                ctr = s["ctr"]
                bits.append(f"CTR {ctr}%" if ctr > 1 else f"CTR {ctr}")
            if s.get("views") is not None:
                bits.append(f"{int(s['views'])} views")
            lines.append("  " + ", ".join(bits))
    return "\n".join(lines)
