#!/usr/bin/env python3
"""Convert a CSV into Remotion DataChart JSON (points / series / bars).

Same column conventions as tools/data_video.py (period, series, value). A
two-column CSV with date/period + value is fine for a single series.

  uv run tools/chart_csv.py --input stars.csv --kind line --out public/data/stars.json
  uv run tools/chart_csv.py --input months.csv --kind bars --out public/data/months.json

Then in Remotion:

  import data from '../public/data/stars.json';
  <LineChart points={data.points} xTicks={data.xTicks} … />
  <BarChart bars={data.bars} … />
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.production.chart_csv import convert  # noqa: E402


def _parse_columns(raw: str | None) -> dict[str, str] | None:
    if not raw:
        return None
    out: dict[str, str] = {}
    for part in raw.split(","):
        if "=" not in part:
            raise SystemExit(f"bad --columns entry {part!r}; want period=col,value=col")
        key, val = part.split("=", 1)
        key, val = key.strip(), val.strip()
        if key not in ("period", "series", "value") or not val:
            raise SystemExit(f"bad --columns key {key!r}")
        out[key] = val
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", "-i", required=True, help="CSV or JSON row array")
    ap.add_argument("--out", "-o", required=True, help="Write Remotion DataChart JSON here")
    ap.add_argument("--kind", choices=["line", "bars"], default="line")
    ap.add_argument("--columns", help="period=…,series=…,value=… (defaults: period,series,value)")
    ap.add_argument("--series-name", default="Value", help="Name when CSV has no series column")
    ap.add_argument("--series-index", type=int, default=0, help="Which series to use for --kind bars")
    ap.add_argument("--json", action="store_true", help="Also print the payload on stdout")
    args = ap.parse_args()

    src = Path(args.input).resolve()
    if not src.is_file():
        print(f"error: input not found: {src}", file=sys.stderr)
        return 1
    try:
        payload = convert(
            src,
            kind=args.kind,
            columns=_parse_columns(args.columns),
            series_name=args.series_name,
            series_index=args.series_index,
        )
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    dest = Path(args.out).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    n = len(payload.get("points") or payload.get("bars") or [])
    if payload.get("series"):
        n = sum(len(s.get("points") or []) for s in payload["series"])
    print(f"wrote {dest} ({args.kind}, {n} point(s)/bar(s))")
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
