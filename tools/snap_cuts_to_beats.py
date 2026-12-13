#!/usr/bin/env python3
"""Snap flexible picture cuts to music onsets and/or bar lines.

ROADMAP "music that follows the picture":
  1) onset snap (±0.3s) — default
  2) fit BPM so act cuts land on bar lines; optional bar-grid snap
  Also: measure ACE-Step --bpm fidelity via --requested-bpm

  uv run tools/snap_cuts_to_beats.py --music bed.mp3 --cuts 3,8,14.5
  uv run tools/snap_cuts_to_beats.py --music bed.mp3 --project projects/<name> --mode bar --fit-bpm
  uv run tools/snap_cuts_to_beats.py --music bed.mp3 --requested-bpm 128 --mode onset
  uv run tools/snap_cuts_to_beats.py --music bed.mp3 --project projects/<name> --mode bar --apply

Narration-anchored boundaries stay locked. Judge by ear with tools/audition.py.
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
    bar_grid,
    boundaries_from_edl,
    boundaries_from_scene_plan,
    bpm_fidelity,
    detect_onsets,
    estimate_bpm,
    fit_bpm_to_cuts,
    snap_times,
    snap_times_to_grid,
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
    ap.add_argument(
        "--mode",
        choices=("onset", "bar", "both"),
        default="onset",
        help="snap to onsets, bar grid, or onset then refine to bars",
    )
    ap.add_argument("--tolerance", type=float, default=0.3, help="max |delta| seconds (default 0.3)")
    ap.add_argument("--bpm", type=float, help="force BPM for bar mode (else estimate / fit)")
    ap.add_argument(
        "--fit-bpm",
        action="store_true",
        help="search BPM+phase so cuts land on bar lines (for music_gen --bpm)",
    )
    ap.add_argument("--beats-per-bar", type=int, default=4, dest="beats_per_bar")
    ap.add_argument(
        "--requested-bpm",
        type=float,
        help="music_gen --bpm to compare against measured tempo (fidelity)",
    )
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
    tempo = estimate_bpm(onsets)
    measured_bpm = tempo.get("bpm")

    fit = None
    bpm_for_grid = args.bpm
    phase = 0.0
    if args.fit_bpm or (args.mode in ("bar", "both") and bpm_for_grid is None):
        fit = fit_bpm_to_cuts(
            [times[i] for i in range(len(times)) if i not in locked],
            seed_bpm=float(measured_bpm) if measured_bpm else None,
            beats_per_bar=args.beats_per_bar,
        )
        if bpm_for_grid is None and fit.get("bpm"):
            bpm_for_grid = float(fit["bpm"])
            phase = float(fit.get("phase") or 0.0)
    if bpm_for_grid is None and measured_bpm:
        bpm_for_grid = float(measured_bpm)

    snaps: list[dict]
    if args.mode == "onset":
        snaps = snap_times(times, onsets, tolerance=args.tolerance, locked=locked)
    elif args.mode == "bar":
        if not bpm_for_grid:
            print("error: bar mode needs --bpm, --fit-bpm, or detectable tempo", file=sys.stderr)
            return 1
        duration = max(times + [0.0]) + 8.0
        grid = bar_grid(
            bpm_for_grid,
            phase=phase,
            duration=duration,
            beats_per_bar=args.beats_per_bar,
        )
        snaps = snap_times_to_grid(times, grid, tolerance=args.tolerance, locked=locked)
    else:
        # both: onset first, then pull toward bar if still within tolerance
        snaps = snap_times(times, onsets, tolerance=args.tolerance, locked=locked)
        if bpm_for_grid:
            duration = max(times + [0.0]) + 8.0
            grid = bar_grid(
                bpm_for_grid,
                phase=phase,
                duration=duration,
                beats_per_bar=args.beats_per_bar,
            )
            refined = []
            for s in snaps:
                if s.get("locked"):
                    refined.append(s)
                    continue
                t = float(s["snapped"])
                hit = min(grid, key=lambda g: abs(g - t)) if grid else t
                delta = hit - t
                if abs(delta) <= args.tolerance:
                    orig = float(s["original"])
                    refined.append(
                        {
                            **s,
                            "snapped": round(hit, 4),
                            "delta": round(hit - orig, 4),
                            "snapped_bool": abs(hit - orig) > 1e-4,
                            "grid": "onset+bar",
                        }
                    )
                else:
                    refined.append({**s, "grid": "onset"})
            snaps = refined

    moved = sum(1 for s in snaps if s["snapped_bool"])
    fidelity = None
    if args.requested_bpm:
        fidelity = bpm_fidelity(float(args.requested_bpm), float(measured_bpm) if measured_bpm else None)

    report = {
        "music": str(music.as_posix()),
        "source": source,
        "mode": args.mode,
        "tolerance_sec": args.tolerance,
        "onset_count": len(onsets),
        "tempo": tempo,
        "fit_bpm": fit,
        "grid_bpm": bpm_for_grid,
        "grid_phase": phase if args.mode in ("bar", "both") else None,
        "requested_bpm_fidelity": fidelity,
        "cut_count": len(times),
        "snapped_count": moved,
        "cuts": snaps,
        "hint": (
            "For new beds: pass fit_bpm.bpm to music_gen --bpm. "
            "Listen with audition.py after apply; never snap narration word anchors."
        ),
    }

    out = Path(args.out) if args.out else None
    if out is None:
        out = (project / "artifacts" / "beat_snap.json") if project else Path("beat_snap.json")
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
        tempo_s = f"bpm≈{measured_bpm}" if measured_bpm else "bpm=?"
        fit_s = ""
        if fit and fit.get("bpm"):
            fit_s = f" fit={fit['bpm']}@{fit.get('phase')} mae={fit.get('mae')}"
        print(
            f"mode={args.mode} onsets={len(onsets)} {tempo_s}{fit_s} "
            f"cuts={len(times)} snapped={moved} → {out}"
        )
        if fidelity:
            ok = "OK" if fidelity.get("within_5pct") else "DRIFT"
            print(
                f"  fidelity: requested {fidelity.get('requested_bpm')} vs "
                f"measured {fidelity.get('measured_bpm')} → {ok} "
                f"(Δ{fidelity.get('delta_bpm')} bpm)"
            )
        for s in snaps:
            flag = "LOCK" if s["locked"] else ("SNAP" if s["snapped_bool"] else "keep")
            print(
                f"  [{s['index']}] {s['original']:.3f} → {s['snapped']:.3f} "
                f"(Δ{s['delta']:+.3f}) {flag}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
