#!/usr/bin/env python3
"""Recurring review metrics: init, refresh, narration number check, re-voice list.

One JSON per metric under artifacts/metrics/. Refresh from a script or JSON file,
then `check` fails when spoken numbers disagree with the data. Pipeline compose
runs the same check when the metrics folder is present.

  uv run tools/data_segments.py init --project projects/kpi-review
  uv run tools/data_segments.py add --project … --id nps --label NPS --value 72
  uv run tools/data_segments.py refresh --project … --from values.json
  uv run tools/data_segments.py refresh --project … --script "python fetch_kpis.py"
  uv run tools/data_segments.py check --project …
  uv run tools/data_segments.py list-revoice --project …
  uv run tools/data_segments.py index --project … --zoom monthly --out artifacts/metrics_index.json
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.production.data_segments import (  # noqa: E402
    check_all,
    index_payload,
    lines_needing_revoice,
    load_metrics_dir,
    metric_stub,
    parse_refresh_payload,
    refresh_from_values,
)


def _project(raw: str) -> Path:
    return Path(raw).resolve()


def _metrics_dir(project: Path, raw: str | None) -> Path:
    if raw:
        return Path(raw).resolve()
    return project / "artifacts" / "metrics"


def cmd_init(args: argparse.Namespace) -> int:
    project = _project(args.project)
    folder = _metrics_dir(project, args.metrics_dir)
    folder.mkdir(parents=True, exist_ok=True)
    readme = folder / "_ABOUT.md"
    if not readme.exists() or args.force:
        readme.write_text(
            "# Metrics\n\n"
            "One JSON per KPI. Refresh with `uv run tools/data_segments.py refresh`, "
            "then `check` before render. List narration paths that must contain the "
            "number under `narration_files`.\n"
            "howto-style `facts.json` is the same idea in one file; this folder is for "
            "recurring monthly / quarterly reviews where only changed lines are re-voiced.\n",
            encoding="utf-8",
        )
    print(f"metrics dir {folder}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    project = _project(args.project)
    folder = _metrics_dir(project, args.metrics_dir)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{args.id}.json"
    if path.exists() and not args.force:
        print(f"error: {path} exists (pass --force)", file=sys.stderr)
        return 1
    value: float | int | str = args.value
    if args.value_type == "int":
        value = int(float(args.value))
    elif args.value_type == "float":
        value = float(args.value)
    elif args.value_type == "auto":
        try:
            if "." in str(args.value):
                value = float(args.value)
            else:
                value = int(args.value)
        except ValueError:
            value = args.value
    stub = metric_stub(
        args.id,
        label=args.label or args.id,
        value=value,
        unit=args.unit or "",
        period=args.period,
        spoken=args.spoken,
    )
    if args.narration:
        stub["narration_files"] = list(args.narration)
    if args.checked:
        stub["checked"] = args.checked
    elif args.today:
        stub["checked"] = date.today().isoformat()
    if args.source:
        stub["source"] = args.source
    if args.no_monthly:
        stub["zoom"]["monthly"] = False
    if args.no_quarterly:
        stub["zoom"]["quarterly"] = False
    path.write_text(json.dumps(stub, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {path}")
    return 0


def cmd_refresh(args: argparse.Namespace) -> int:
    project = _project(args.project)
    folder = _metrics_dir(project, args.metrics_dir)
    if not folder.is_dir():
        print(f"error: metrics dir missing: {folder}", file=sys.stderr)
        return 1
    raw_text = ""
    if args.script:
        proc = subprocess.run(
            args.script,
            shell=True,
            cwd=str(project),
            capture_output=True,
            text=True,
            timeout=args.timeout,
        )
        if proc.returncode != 0:
            print(proc.stderr or proc.stdout, file=sys.stderr)
            return proc.returncode or 1
        raw_text = proc.stdout
    elif args.from_file:
        raw_text = Path(args.from_file).read_text(encoding="utf-8")
    elif args.json:
        raw_text = args.json
    else:
        print("error: pass --from, --script, or --json", file=sys.stderr)
        return 1
    try:
        values = parse_refresh_payload(raw_text)
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"error: bad refresh payload: {exc}", file=sys.stderr)
        return 1
    checked = args.checked or (date.today().isoformat() if args.today else None)
    updated = refresh_from_values(folder, values, checked=checked)
    if args.json_out:
        print(json.dumps({"updated": updated, "count": len(updated)}, indent=2))
    else:
        print(f"updated {len(updated)} metric(s): {', '.join(updated) or '(none)'}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    project = _project(args.project)
    folder = _metrics_dir(project, args.metrics_dir)
    report = check_all(project, folder)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        for f in report["findings"]:
            level = f.get("level", "?")
            mid = f.get("metric", "")
            msg = f.get("message", "")
            file = f.get("file")
            loc = f" {file}" if file else ""
            print(f"[{level}] {mid}{loc}: {msg}")
        print(
            f"{report['metrics']} metric(s); "
            f"{'ok' if report['ok'] else 'FAILED'}"
        )
    return 0 if report["ok"] else 1


def cmd_list_revoice(args: argparse.Namespace) -> int:
    project = _project(args.project)
    folder = _metrics_dir(project, args.metrics_dir)
    rows = lines_needing_revoice(project, folder)
    if args.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
    else:
        if not rows:
            print("no narration files need a re-voice for number drift")
        for r in rows:
            print(f"{r['metric']}\t{r['file']}\t{r['message']}")
    return 0 if not rows else 1


def cmd_index(args: argparse.Namespace) -> int:
    project = _project(args.project)
    folder = _metrics_dir(project, args.metrics_dir)
    metrics = load_metrics_dir(folder)
    payload = index_payload(metrics, zoom=args.zoom)
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        out = Path(args.out)
        if not out.is_absolute():
            out = project / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out} ({len(payload['metrics'])} metrics)")
    else:
        print(text, end="")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    project = _project(args.project)
    folder = _metrics_dir(project, args.metrics_dir)
    metrics = load_metrics_dir(folder)
    if args.json:
        print(json.dumps(metrics, indent=2, ensure_ascii=False))
    else:
        for m in metrics:
            print(f"{m.get('id')}\t{m.get('value')}\t{m.get('spoken')}\t{m.get('label')}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_proj(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--project", required=True, help="Project root")
        sp.add_argument("--metrics-dir", default=None, help="Override artifacts/metrics")

    s = sub.add_parser("init", help="Create artifacts/metrics/")
    add_proj(s)
    s.add_argument("--force", action="store_true")
    s.set_defaults(func=cmd_init)

    s = sub.add_parser("add", help="Add one metric JSON")
    add_proj(s)
    s.add_argument("--id", required=True)
    s.add_argument("--label", default=None)
    s.add_argument("--value", required=True)
    s.add_argument("--value-type", choices=("auto", "int", "float", "str"), default="auto")
    s.add_argument("--unit", default="")
    s.add_argument("--period", default="monthly", choices=("monthly", "quarterly", "weekly"))
    s.add_argument("--spoken", default=None)
    s.add_argument("--narration", action="append", default=[], help="Relative narration path (repeatable)")
    s.add_argument("--source", default="")
    s.add_argument("--checked", default=None)
    s.add_argument("--today", action="store_true", help="Set checked to today")
    s.add_argument("--no-monthly", action="store_true")
    s.add_argument("--no-quarterly", action="store_true")
    s.add_argument("--force", action="store_true")
    s.set_defaults(func=cmd_add)

    s = sub.add_parser("refresh", help="Update values from JSON or a script's stdout")
    add_proj(s)
    s.add_argument("--from", dest="from_file", default=None, help="JSON file of id->value")
    s.add_argument("--script", default=None, help="Shell command; stdout must be JSON")
    s.add_argument("--json", default=None, help="Inline JSON string")
    s.add_argument("--checked", default=None)
    s.add_argument("--today", action="store_true")
    s.add_argument("--timeout", type=int, default=120)
    s.add_argument("--json-out", action="store_true")
    s.set_defaults(func=cmd_refresh)

    s = sub.add_parser("check", help="Fail when narration lacks the metric number")
    add_proj(s)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_check)

    s = sub.add_parser("list-revoice", help="Narration files that fail the number check")
    add_proj(s)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_list_revoice)

    s = sub.add_parser("index", help="Write Remotion-friendly metrics index JSON")
    add_proj(s)
    s.add_argument("--zoom", choices=("monthly", "quarterly"), default=None)
    s.add_argument("--out", default=None)
    s.set_defaults(func=cmd_index)

    s = sub.add_parser("list", help="List metric files")
    add_proj(s)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_list)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
