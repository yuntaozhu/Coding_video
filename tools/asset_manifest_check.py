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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lib.production.validate_artifacts import validate_asset_manifest  # noqa: E402


def check(project: Path) -> tuple[list[str], list[str], dict]:
    errors: list[str] = []
    warnings: list[str] = []
    path = project / "artifacts" / "asset_manifest.json"
    if not path.exists():
        return ["missing artifacts/asset_manifest.json"], warnings, {}
    data = json.loads(path.read_text(encoding="utf-8"))
    errors.extend(validate_asset_manifest(data, project))
    assets = data.get("assets", []) if isinstance(data, dict) else []
    if not isinstance(assets, list):
        assets = []
    report_assets = []
    for a in assets:
        if not isinstance(a, dict):
            continue
        aid = a.get("id")
        filename = a.get("filename") or ""
        rel = a["path"] if "path" in a else f"public/props/{filename}"
        if not isinstance(rel, str) or not rel.strip():
            report_assets.append({**a, "resolved": None, "file_status": "invalid_path"})
            continue
        full = (project / rel).resolve()
        try:
            full.relative_to(project.resolve())
        except ValueError:
            report_assets.append(
                {**a, "resolved": str(full), "file_status": "outside_project"}
            )
            continue
        present = full.is_file() and full.stat().st_size > 0
        report_assets.append(
            {**a, "resolved": str(full), "file_status": "present" if present else "missing"}
        )
        if a.get("license_status") == "unverified":
            warnings.append(
                f"asset {aid!r} license declaration is unverified; this check does not verify rights"
            )
        approval = a.get("approval", {})
        if isinstance(approval, dict) and approval.get("status") == "pending":
            warnings.append(f"asset {aid!r} approval is pending")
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
