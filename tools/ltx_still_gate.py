#!/usr/bin/env python3
"""Batch-review stills before I2V spend (resolution / exposure / flat-plate heuristics).

  uv run tools/ltx_still_gate.py --dir projects/qiqi-u01-blue-bay-60s/public/stills
  uv run tools/ltx_still_gate.py --storyboard examples/ltx-storyboard/storyboard.json
  uv run tools/ltx_still_gate.py --files still_a.png still_b.png --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lib.ltx.still_gate import check_stills  # noqa: E402
from lib.ltx.storyboard import load_storyboard  # noqa: E402

IMAGE_GLOB = ("*.png", "*.jpg", "*.jpeg", "*.webp")


def _collect_from_dir(folder: Path) -> list[Path]:
    paths: list[Path] = []
    for pattern in IMAGE_GLOB:
        paths.extend(sorted(folder.glob(pattern)))
    return paths


def _collect_from_storyboard(board_path: Path) -> list[Path]:
    data = load_storyboard(board_path)
    root = board_path.parent
    paths: list[Path] = []
    for shot in data.get("shots") or []:
        if shot.get("mode") != "i2v" and not (shot.get("input") or shot.get("still")):
            continue
        raw = shot.get("input") or shot.get("still")
        if not raw:
            continue
        p = Path(str(raw))
        if not p.is_absolute():
            # Prefer toolkit-root-relative (common in samples), else board-relative
            cand = ROOT / p
            p = cand if cand.exists() else (root / p)
        paths.append(p)
    return paths


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dir", type=Path, help="folder of stills")
    ap.add_argument("--storyboard", type=Path, help="pull i2v input paths from storyboard")
    ap.add_argument("--files", nargs="*", default=[], help="explicit still paths")
    ap.add_argument("--min-side", type=int, default=512)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", type=Path, help="write report JSON")
    args = ap.parse_args()

    paths: list[Path] = []
    if args.dir:
        paths.extend(_collect_from_dir(args.dir))
    if args.storyboard:
        paths.extend(_collect_from_storyboard(args.storyboard))
    for f in args.files:
        paths.append(Path(f))

    # de-dupe preserving order
    seen: set[str] = set()
    uniq: list[Path] = []
    for p in paths:
        key = str(p.resolve()) if p.exists() else str(p)
        if key in seen:
            continue
        seen.add(key)
        uniq.append(p)

    if not uniq:
        print("no stills to check", file=sys.stderr)
        return 1

    reports = check_stills(uniq, min_side=args.min_side)
    payload = {
        "count": len(reports),
        "passed": sum(1 for r in reports if r.ok),
        "failed": sum(1 for r in reports if not r.ok),
        "stills": [r.to_dict() for r in reports],
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {args.out}")

    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        for r in reports:
            mark = "OK" if r.ok else "FAIL"
            print(f"{mark} {r.path}  {r.width}x{r.height}  luma={r.mean_luma}")
            for f in r.findings:
                print(f"  [{f.level}] {f.rule}: {f.message}")
        print(f"summary: {payload['passed']}/{payload['count']} passed")

    return 0 if payload["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
