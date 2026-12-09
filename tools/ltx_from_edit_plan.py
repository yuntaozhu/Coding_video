#!/usr/bin/env python3
"""Convert segment edit_plan.json + i2v prompts → LTX storyboard.json.

Keeps Blender engine clips out of the LTX board (noted in skipped).
I2V briefs stay motion-only; style suffix goes to design_system, not the prompt.

  uv run tools/ltx_from_edit_plan.py \\
    --plan projects/qiqi-u01-blue-bay-60s/artifacts/segments/edit_plan.json \\
    --i2v projects/qiqi-u01-blue-bay-60s/artifacts/prompts/i2v.json \\
    --project projects/qiqi-u01-blue-bay-60s --force
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lib.ltx.storyboard import validate_storyboard  # noqa: E402


def _frames_for_sec(sec: float, fps: int = 24) -> int:
    # Prefer ~5s generation (121) for LTX, then project stretches to target_sec
    n = int(round(sec * fps))
    if (n - 1) % 8 != 0:
        n = ((n - 1 + 4) // 8) * 8 + 1
    return max(n, 25)


def convert(
    plan: dict,
    i2v: dict,
    *,
    project: Path,
    stage: str = "draft",
    quality: str = "draft",
    width: int = 768,
    height: int = 448,
) -> tuple[dict, list[str]]:
    fps = int(plan.get("fps") or 24)
    prompts = {c["id"]: c for c in i2v.get("clips") or []}
    stills = {s["id"]: s for s in plan.get("stills") or []}
    skipped: list[str] = []
    shots: list[dict] = []

    for clip in plan.get("clips") or []:
        cid = clip["id"]
        if clip.get("engine") == "blender":
            skipped.append(f"{cid}: blender engine")
            continue
        p = prompts.get(cid)
        if not p:
            skipped.append(f"{cid}: no i2v prompt")
            continue
        still_id = clip.get("still")
        still_meta = stills.get(still_id) if still_id else None
        still_rel = p.get("still") or (still_meta or {}).get("file")
        if not still_rel:
            skipped.append(f"{cid}: no still path")
            continue
        # Toolkit-root-relative still path so ltx2/ltx_job resolve from repo root
        still_path = still_rel.replace("\\", "/")
        if not still_path.startswith("projects/"):
            still_path = f"projects/{project.name}/{still_path.lstrip('./')}"
        gen_sec = float(clip.get("gen_sec") or 5)
        n = _frames_for_sec(gen_sec, fps)
        if n < 97:
            n = 121  # default Modal I2V length used by qiqi

        en = (p.get("en") or "").strip().rstrip(".")
        zh = (p.get("zh") or "").strip()
        shots.append(
            {
                "id": cid,
                "mode": "i2v",
                "stage": stage,
                "input": still_path,
                "brief": {
                    "action": en,
                    "camera": "gentle camera push-in then hold, matching the action beat",
                    "audio": "soft foley accents with warm ambient room tone under the motion",
                },
                "notes_zh": zh,
                "width": width,
                "height": height,
                "num_frames": n,
                "fps": fps,
                "quality": quality,
                "output": Path(clip["file"]).name,
                "edit": {
                    "target_sec": clip.get("target_sec"),
                    "gen_sec": clip.get("gen_sec"),
                    "assemble_file": clip.get("file"),
                    "still_id": still_id,
                },
            }
        )

    board = {
        "version": "1.0",
        "title": plan.get("title") or project.name,
        "stage": stage,
        "source": {
            "edit_plan": "artifacts/segments/edit_plan.json",
            "i2v": "artifacts/prompts/i2v.json",
        },
        "design_system": {
            "ltx_role": "3-8s motion + foley only; no on-screen text",
            "compose_role": "project assemble/mix scripts for titles, captions, ducking",
            "style_suffix_en": plan.get("style_suffix_en"),
            "style_note": "Do not paste style_suffix into I2V prompts; stills already carry the look.",
            "negative": i2v.get("negative"),
        },
        "shots": shots,
        "skipped": skipped,
    }
    return board, skipped


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--plan", type=Path, required=True)
    ap.add_argument("--i2v", type=Path, required=True)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--out", type=Path, help="default: <project>/artifacts/ltx_storyboard.json")
    ap.add_argument("--stage", default="draft", choices=["draft", "final"])
    ap.add_argument("--quality", default="draft", choices=["draft", "fast", "standard"])
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    project = args.project if args.project.is_absolute() else (ROOT / args.project).resolve()
    plan = json.loads(Path(args.plan if args.plan.is_absolute() else ROOT / args.plan).read_text(encoding="utf-8"))
    i2v = json.loads(Path(args.i2v if args.i2v.is_absolute() else ROOT / args.i2v).read_text(encoding="utf-8"))

    board, skipped = convert(plan, i2v, project=project, stage=args.stage, quality=args.quality)
    # Validate with project-rooted inputs: temporarily prefix inputs for existence-agnostic schema check
    hits = validate_storyboard(board)
    errs = [h for h in hits if h.level == "error"]
    for h in hits:
        print(f"{'!!' if h.level == 'error' else '??'} {h.rule}: {h.message}")
    if errs:
        print("blocking storyboard errors", file=sys.stderr)
        return 1

    out = args.out
    if out is None:
        out = project / "artifacts" / "ltx_storyboard.json"
    elif not out.is_absolute():
        out = (ROOT / out).resolve()
    if out.exists() and not args.force:
        print(f"keep {out} (use --force)", file=sys.stderr)
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(board, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out} ({len(board['shots'])} LTX shots, skipped {len(skipped)})")
    for s in skipped:
        print(f"  skip {s}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
