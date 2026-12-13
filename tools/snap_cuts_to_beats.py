#!/usr/bin/env python3
"""Snap flexible picture cuts to music onsets (ROADMAP: music follows the picture).

  uv run tools/snap_cuts_to_beats.py --music public/audio/bed.mp3 --cuts 3,8,14.5
  uv run tools/snap_cuts_to_beats.py --music bed.mp3 --project projects/<name>
  uv run tools/snap_cuts_to_beats.py --music bed.mp3 --project projects/<name> --apply

Reads cut times from --cuts, or from artifacts/scene_plan.json / artifacts/edl.json.
Narration-anchored boundaries stay locked. Default snap window ±0.3s.
Does not re-generate music; judge by ear with tools/audition.py afterward.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.production.music_beats import (  # noqa: E402
    apply_scene_plan_boundaries,
    boundaries_from_edl,
    boundaries_from_scene_plan,
    detect_onsets,
    snap_times,
)
from lib.production.scene_plan_io import write_scene_plan  # noqa: E402


def _parse_cuts(raw: str | None) -> list[float]:
    if not raw:
        return []
    return [float(x.strip()) for x in raw.split(",") if x.strip()]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--music", required=True, help="bed / take to detect onsets from")
    ap.add_argument("--cuts", help="comma-separated cut times in seconds")
    ap.add_argument("--project", help="load scene_plan and/or edl under artifacts/")
    ap.add_argument("--tolerance", type=float, default=0.3, help="max |delta| seconds (default 0.3)")
    ap.add_argument("--apply", action="store_true", help="write snapped scene_plan (and report)")
    ap.add_argument("--json", action="store_true", help="print report JSON on stdout")
    ap.add_argument(
        "--out",
        help="write report JSON (default: <project>/artifacts/beat_snap.json or ./beat_snap.json)",
    )
    args = ap.parse_args()

    music = Path(args.music)
    if not music.is_file():
        print(f"error: music not found: {music}", file=sys.stderr)
        return 1

    project = Path(args.project).resolve() if args.project else None
    plan = None
    edl = None
    times = _parse_cuts(args.cuts)
    locked: set[int] = set()
    source = "cuts"

    if project:
        sp = project / "artifacts" / "scene_plan.json"
        edl_path = project / "artifacts" / "edl.json"
        if sp.is_file():
            plan = json.loads(sp.read_text(encoding="utf-8"))
            times, locked = boundaries_from_scene_plan(plan)
            source = "scene_plan"
        elif edl_path.is_file():
            edl = json.loads(edl_path.read_text(encoding="utf-8"))
            times = boundaries_from_edl(edl)
            source = "edl"
        elif not times:
            print("error: no --cuts and no scene_plan/edl under project", file=sys.stderr)
            return 1
    elif not times:
        print("error: pass --cuts or --project", file=sys.stderr)
        return 1

    onsets = detect_onsets(music)
    snaps = snap_times(times, onsets, tolerance=args.tolerance, locked=locked)
    moved = sum(1 for s in snaps if s["snapped_bool"])
    report = {
        "music": str(music.as_posix()),
        "source": source,
        "tolerance_sec": args.tolerance,
        "onset_count": len(onsets),
        "cut_count": len(times),
        "snapped_count": moved,
        "cuts": snaps,
        "hint": "Listen with audition.py after apply; never snap narration word anchors.",
    }

    out = Path(args.out) if args.out else None
    if out is None:
        if project:
            out = project / "artifacts" / "beat_snap.json"
        else:
            out = Path("beat_snap.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.apply:
        if plan is None or project is None:
            print("error: --apply needs --project with artifacts/scene_plan.json", file=sys.stderr)
            return 1
        new_plan = apply_scene_plan_boundaries(plan, snaps)
        write_scene_plan(project, new_plan)
        print(f"applied {moved} snaps → {project / 'artifacts' / 'scene_plan.json'}")

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"onsets={len(onsets)} cuts={len(times)} snapped={moved} → {out}")
        for s in snaps:
            flag = "LOCK" if s["locked"] else ("SNAP" if s["snapped_bool"] else "keep")
            print(
                f"  [{s['index']}] {s['original']:.3f} → {s['snapped']:.3f} "
                f"(Δ{s['delta']:+.3f}) {flag}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
