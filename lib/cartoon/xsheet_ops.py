"""X-sheet expand / validate (anim-toolkit / xsheet-studio patterns)."""

from __future__ import annotations

from typing import Any


def expand_xsheet(
    sheet: dict[str, Any],
    *,
    step: int = 2,
    min_hold: int = 2,
) -> dict[str, Any]:
    """Expand sparse rows into per-frame exposures (on twos by default)."""
    fps = int(sheet.get("fps") or 30)
    dur = int(sheet.get("dur") or 0)
    rows = sorted(sheet.get("rows") or [], key=lambda r: int(r.get("f") or 0))
    frames: list[dict[str, Any]] = []
    if not rows or dur <= 0:
        return {
            "result": "OK" if dur == 0 else "EMPTY",
            "fps": fps,
            "count": 0,
            "frames": [],
            "problems": [] if dur == 0 else ["dur missing or zero"],
            "warnings": [],
        }

    # Build segments between keys
    keys = [(int(r.get("f") or 0), r) for r in rows]
    problems: list[str] = []
    warnings: list[str] = []
    for i, (f, row) in enumerate(keys):
        end = keys[i + 1][0] if i + 1 < len(keys) else dur
        hold = max(1, end - f)
        if hold < min_hold:
            warnings.append(f"hold {hold}f at local {f} < min_hold={min_hold}")
        # Sample on step
        t = f
        while t < end:
            frames.append(
                {
                    "f": t,
                    "keys": row.get("keys"),
                    "prop": row.get("prop"),
                    "face": row.get("face"),
                    "caption": row.get("caption"),
                    "notes": row.get("notes"),
                    "exposure": "hold" if t > f else "key",
                }
            )
            t += max(1, step)

    # De-dupe by f
    seen: set[int] = set()
    unique: list[dict[str, Any]] = []
    for fr in frames:
        if fr["f"] in seen:
            continue
        seen.add(fr["f"])
        unique.append(fr)

    return {
        "result": "OK" if not problems else "FAIL",
        "fps": fps,
        "shot_id": sheet.get("shot_id"),
        "from": sheet.get("from"),
        "dur": dur,
        "step": step,
        "min_hold": min_hold,
        "count": len(unique),
        "frames": unique,
        "problems": problems,
        "warnings": warnings,
    }


def validate_xsheet(
    sheet: dict[str, Any],
    *,
    min_hold: int = 2,
) -> dict[str, Any]:
    rows = sheet.get("rows") or []
    problems: list[str] = []
    warnings: list[str] = []
    if not isinstance(rows, list) or not rows:
        problems.append("rows empty")
        return {"result": "FAIL", "problems": problems, "warnings": warnings}

    prev = -1
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            problems.append(f"rows[{i}] not object")
            continue
        try:
            f = int(row.get("f"))
        except (TypeError, ValueError):
            problems.append(f"rows[{i}] bad f")
            continue
        if f < prev:
            problems.append(f"rows[{i}] f {f} < previous {prev}")
        if f == prev:
            warnings.append(f"rows[{i}] duplicate f {f}")
        prev = f

    dur = int(sheet.get("dur") or 0)
    if dur and prev >= dur:
        warnings.append(f"last key {prev} >= dur {dur}")

    # Hold lengths between keys
    fs = [int(r.get("f") or 0) for r in rows if isinstance(r, dict)]
    for i in range(len(fs) - 1):
        hold = fs[i + 1] - fs[i]
        if hold < min_hold:
            warnings.append(f"hold {hold}f between {fs[i]} and {fs[i+1]} < min_hold")

    return {
        "result": "OK" if not problems else "FAIL",
        "shot_id": sheet.get("shot_id"),
        "problems": problems,
        "warnings": warnings,
        "row_count": len(rows),
    }
