#!/usr/bin/env python3
"""Check artifacts/asset_manifest.json against files on disk.

Usage:
    uv run tools/asset_manifest_check.py --project projects/my-doc
    uv run tools/asset_manifest_check.py --project projects/my-doc --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def check(project: Path) -> tuple[list[str], list[str], dict]:
    errors: list[str] = []
    warnings: list[str] = []
    path = project / "artifacts" / "asset_manifest.json"
    if not path.exists():
        return ["missing artifacts/asset_manifest.json"], warnings, {}
    data = json.loads(path.read_text(encoding="utf-8"))
    assets = data.get("assets") or []
    if not assets:
        errors.append("asset_manifest.assets is empty")
    report_assets = []
    for a in assets:
        aid = a.get("id")
        filename = a.get("filename") or ""
        rel = a.get("path") or f"public/props/{filename}"
        full = project / rel
        present = full.is_file() and full.stat().st_size > 0
        status = "present" if present else "missing"
        report_assets.append({**a, "resolved": str(full), "status": status})
        if not present:
            errors.append(f"missing asset {aid!r}: {rel}")
    return errors, warnings, {"assets": report_assets}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    errors, warnings, report = check(project)
    out = {"ok": not errors, "errors": errors, "warnings": warnings, **report}
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        for w in warnings:
            print(f"  warn: {w}")
        for e in errors:
            print(f"  FAIL: {e}")
        print("  OK" if not errors else f"  {len(errors)} error(s)")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
