"""CSV / row tables → Remotion DataChart shapes (points, series, bars).

Column defaults match tools/data_video.py: period, series, value.
A two-column sheet (period|date + value) becomes one line/bar series.
"""

from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_COLUMNS = {"period": "period", "series": "series", "value": "value"}


def _load_rows(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise ValueError("CSV needs unique header names")
            return list(reader)
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        raise ValueError("JSON dataset must be an array of row objects")
    raise ValueError("Dataset must be .csv or a JSON array of row objects")


def _parse_date(label: str) -> datetime | None:
    label = label.strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}", label):
        try:
            # Strip timezone / time for day-level charts
            core = label.replace("Z", "").split("+")[0].split("T")[0]
            return datetime.strptime(core[:10], "%Y-%m-%d")
        except ValueError:
            pass
    for pattern in ("%Y-%m-%d", "%Y-%m", "%b %Y", "%B %Y"):
        try:
            return datetime.strptime(label, pattern)
        except ValueError:
            continue
    return None


def _resolve_columns(fieldnames: list[str], columns: dict[str, str]) -> tuple[dict[str, str], bool]:
    """Return (column map, has_series). Accept date as alias for period."""
    lower = {f.lower(): f for f in fieldnames}
    period = columns.get("period", "period")
    value = columns.get("value", "value")
    series = columns.get("series", "series")
    if period not in fieldnames and "date" in lower:
        period = lower["date"]
    if period not in fieldnames and period.lower() in lower:
        period = lower[period.lower()]
    if value not in fieldnames and value.lower() in lower:
        value = lower[value.lower()]
    has_series = series in fieldnames or series.lower() in lower
    if has_series and series not in fieldnames:
        series = lower[series.lower()]
    if period not in fieldnames or value not in fieldnames:
        raise ValueError(
            f"Need period/date and value columns; got {fieldnames}. "
            "Pass --columns period=…,value=… or use headers period,value."
        )
    return {"period": period, "series": series, "value": value}, has_series


def load_table(
    path: Path,
    *,
    columns: dict[str, str] | None = None,
    series_name: str = "Value",
) -> dict[str, Any]:
    """Return {periods, series, values, positions, date_axis}."""
    cols_in = {**DEFAULT_COLUMNS, **(columns or {})}
    rows = _load_rows(path)
    if not rows:
        raise ValueError("Dataset is empty")
    fieldnames = list(rows[0].keys())
    cols, has_series = _resolve_columns(fieldnames, cols_in)

    periods: list[str] = []
    names: list[str] = []
    cells: dict[tuple[str, str], float] = {}
    for index, row in enumerate(rows):
        period = str(row[cols["period"]]).strip()
        name = str(row[cols["series"]]).strip() if has_series else series_name
        raw = row[cols["value"]]
        if not period or not name:
            raise ValueError(f"Row {index}: empty period or series")
        try:
            value = float(raw)
        except (TypeError, ValueError) as e:
            raise ValueError(f"Row {index} value must be numeric") from e
        if (period, name) in cells:
            raise ValueError(f"Duplicate value for {period}/{name}")
        cells[period, name] = value
        if period not in periods:
            periods.append(period)
        if name not in names:
            names.append(name)

    dates = [_parse_date(p) for p in periods]
    if any(dates) and not all(dates):
        raise ValueError("Periods must all be dates or all categorical labels")
    date_axis = all(d is not None for d in dates)
    if date_axis:
        order = sorted(range(len(periods)), key=lambda i: dates[i] or datetime.min)
        periods = [periods[i] for i in order]
        # UTC ms so Remotion Date.parse('YYYY-MM-DD') matches
        positions = [
            int(dates[i].replace(tzinfo=timezone.utc).timestamp() * 1000) for i in order
        ]
    else:
        positions = list(range(len(periods)))

    # Fill missing period×series with error (same rule as data_video)
    for n in names:
        for p in periods:
            if (p, n) not in cells:
                raise ValueError(f"Missing value for {p}/{n}")
    values = [[cells[p, n] for p in periods] for n in names]
    return {
        "periods": periods,
        "series": names,
        "values": values,
        "positions": positions,
        "date_axis": date_axis,
    }


def to_line_chart(table: dict[str, Any]) -> dict[str, Any]:
    """Remotion LineChart payload: points (single) or series (multi) + xTicks."""
    periods = table["periods"]
    positions = table["positions"]
    names = table["series"]
    values = table["values"]
    x_ticks = [{"x": positions[i], "label": periods[i]} for i in range(len(periods))]
    lines = []
    for name, row in zip(names, values):
        points = [{"x": positions[i], "y": row[i]} for i in range(len(periods))]
        lines.append({"name": name, "points": points})
    out: dict[str, Any] = {
        "kind": "line",
        "dateAxis": bool(table.get("date_axis")),
        "xTicks": x_ticks,
        "source": "chart_csv",
    }
    if len(lines) == 1:
        out["points"] = lines[0]["points"]
    else:
        out["series"] = lines
    return out


def to_bar_chart(table: dict[str, Any], *, series_index: int = 0) -> dict[str, Any]:
    """Remotion BarChart payload from one series (default: first)."""
    names = table["series"]
    if not names:
        raise ValueError("No series in table")
    if series_index < 0 or series_index >= len(names):
        raise ValueError(f"series_index {series_index} out of range")
    row = table["values"][series_index]
    bars = [{"label": table["periods"][i], "value": row[i]} for i in range(len(table["periods"]))]
    return {
        "kind": "bars",
        "seriesName": names[series_index],
        "bars": bars,
        "source": "chart_csv",
    }


def convert(
    path: Path,
    *,
    kind: str = "line",
    columns: dict[str, str] | None = None,
    series_name: str = "Value",
    series_index: int = 0,
) -> dict[str, Any]:
    table = load_table(path, columns=columns, series_name=series_name)
    if kind == "line":
        return to_line_chart(table)
    if kind in ("bars", "bar"):
        return to_bar_chart(table, series_index=series_index)
    raise ValueError("kind must be line or bars")
