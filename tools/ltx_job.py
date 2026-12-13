#!/usr/bin/env python3
"""Deterministic LTX job runner (storyboard → render → QC → approve).

Avoids multi-agent chat orchestration. State lives in job_state.json next to outputs.

  uv run tools/ltx_job.py run examples/ltx-storyboard/storyboard.json --out-dir examples/ltx-storyboard/out
  uv run tools/ltx_job.py status examples/ltx-storyboard/out/job_state.json
  uv run tools/ltx_job.py approve examples/ltx-storyboard/out/job_state.json --shot s01_map_i2v
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lib.ltx.deliverable import verify_video_file  # noqa: E402
from lib.ltx.prompt_lint import hits_block_render, lint_prompt  # noqa: E402
from lib.ltx.storyboard import load_storyboard, resolve_shot_prompt, validate_storyboard  # noqa: E402


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_state(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"version": "1", "shots": {}, "updated": None}


def _save_state(path: Path, state: dict) -> None:
    state["updated"] = _now()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def cmd_run(args: argparse.Namespace) -> int:
    board_path = Path(args.storyboard)
    data = load_storyboard(board_path)
    hits = validate_storyboard(data)
    errs = [h for h in hits if h.level == "error"]
    for h in hits:
        print(f"{'!!' if h.level == 'error' else '??'} {h.rule}: {h.message}")
    if errs and not args.force:
        print("blocking storyboard errors", file=sys.stderr)
        return 1

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    state_path = Path(args.state_path) if args.state_path else (out_dir / "job_state.json")
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state = _load_state(state_path)
    state["storyboard"] = str(board_path)
    state.setdefault("shots", {})

    run_stage = args.stage  # draft | final | all
    board_stage = data.get("stage") or "draft"
    quality_override = args.quality if args.quality_set else None

    for shot in data.get("shots", []):
        sid = shot["id"]
        shot_stage = shot.get("stage") or board_stage
        st = state["shots"].setdefault(sid, {"status": "pending"})

        # Stage filter:
        # - draft: render unapproved shots (storyboard stage draft/default)
        # - final: only previously approved shots (standard quality → *.final.mp4)
        # - all: every shot
        if run_stage == "draft":
            if shot_stage == "final" and st.get("status") != "approved" and not args.force:
                print(f"skip {sid} (marked final-only in storyboard)")
                continue
            if st.get("status") == "approved" and not args.force:
                print(f"skip {sid} (approved — use --stage final)")
                continue
        elif run_stage == "final":
            if st.get("status") != "approved" and not args.force:
                print(f"skip {sid} (final requires approve first; status={st.get('status')})")
                continue

        # Draft → fast; final → standard unless --quality explicitly set
        if quality_override:
            quality = quality_override
        elif run_stage == "final":
            quality = "standard"
        else:
            # draft stage prefers quality=draft (8-step) when shot asks for it
            quality = shot.get("quality") or "draft"

        prompt = resolve_shot_prompt(shot)
        shot = {**shot, "prompt": prompt}
        mode = shot.get("mode", "t2v")
        fps = int(shot.get("fps", 24))
        n = int(shot["num_frames"])
        dur = n / max(fps, 1)
        lint_mode = "multishot" if mode == "multishot" else str(mode if mode in ("t2v", "i2v", "a2v") else "t2v")
        phits = lint_prompt(prompt, mode=lint_mode, duration_sec=dur)
        for h in phits:
            print(f"  lint {h.level} {h.rule}: {h.message}")
        if hits_block_render(phits) and not args.allow_lint_errors:
            st.update({"status": "lint_failed", "prompt": prompt, "at": _now()})
            _save_state(state_path, state)
            print(f"FAIL {sid} lint", file=sys.stderr)
            if args.fail_fast:
                return 1
            continue

        # Final renders go to *.final.mp4 unless output already ends with .final.mp4
        base_out = shot.get("output") or f"{sid}.mp4"
        if run_stage == "final" and not str(base_out).endswith(".final.mp4"):
            stem = Path(base_out).stem
            base_out = f"{stem}.final.mp4"
        out = out_dir / base_out
        # Billing discipline: do not open a second paid render while an in-flight
        # attempt exists, and do not replace a verified deliverable without --force.
        if st.get("status") == "render_submitted" and st.get("output") and not args.force:
            print(
                f"skip {sid} (render_submitted; wait for {st.get('output')}; "
                "pass --force only to open a new billed render)",
            )
            continue
        if out.exists() and st.get("status") in ("rendered", "qc_ok", "approved", "final_ok") and not args.force:
            check = verify_video_file(out)
            if check["ok"]:
                print(f"reuse {sid} → {out.name}")
            else:
                print(f"!! {sid} on-disk deliverable bad: {'; '.join(check['errors'])}")
                st.update({"status": "deliverable_failed", "output": str(out), "at": _now(),
                           "deliverable": check})
                _save_state(state_path, state)
                if args.fail_fast:
                    return 1
                continue
        elif args.dry_run:
            provider = str(shot.get("provider") or data.get("provider") or "modal").lower()
            print(
                f"dry-run would render {sid} stage={shot_stage} quality={quality} "
                f"provider={provider} mode={mode}"
            )
            st.update({
                "status": "dry_run",
                "prompt": prompt,
                "output": str(out),
                "stage": shot_stage,
                "quality": quality,
                "provider": provider,
                "at": _now(),
            })
            _save_state(state_path, state)
            continue
        else:
            provider = str(shot.get("provider") or data.get("provider") or "modal").lower()
            use_runapi = provider in ("runapi", "hosted") or mode == "a2v"
            if use_runapi:
                from lib.ltx.runapi_limits import nearest_duration

                op = {"t2v": "t2v", "i2v": "i2v", "a2v": "a2v"}.get(mode, "t2v")
                tier = str(shot.get("runapi_tier") or shot.get("tier") or "fast")
                dur_s = nearest_duration(
                    float(shot.get("duration_seconds") or dur),
                    operation={
                        "t2v": "text_to_video",
                        "i2v": "image_to_video",
                        "a2v": "audio_to_video",
                    }.get(mode, "text_to_video"),
                    tier=tier if mode != "a2v" else "fast",
                )
                cmd = [
                    "uv", "run", "tools/ltx_runapi.py", op,
                    "--prompt", prompt,
                    "--output", str(out),
                    "--tier", "fast" if mode == "a2v" else tier,
                    "--duration", str(dur_s),
                    "--fps", str(fps if fps in (24, 25, 48, 50) else 24),
                    "--resolution", str(shot.get("output_resolution") or shot.get("resolution") or "1080p"),
                    "--task-json", str(out.with_suffix(out.suffix + ".task.json")),
                ]
                if shot.get("seed") is not None:
                    cmd += ["--seed", str(shot["seed"])]
                if mode == "i2v":
                    img = shot.get("image_url") or shot.get("source_image_url")
                    if not img:
                        st.update({"status": "render_failed", "prompt": prompt,
                                   "error": "runapi i2v needs image_url", "at": _now()})
                        _save_state(state_path, state)
                        print(f"FAIL {sid}: runapi i2v needs image_url", file=sys.stderr)
                        if args.fail_fast:
                            return 1
                        continue
                    cmd += ["--image-url", str(img)]
                if mode == "a2v":
                    aud = shot.get("audio_url") or shot.get("source_audio_url")
                    if not aud:
                        st.update({"status": "render_failed", "prompt": prompt,
                                   "error": "a2v needs audio_url", "at": _now()})
                        _save_state(state_path, state)
                        print(f"FAIL {sid}: a2v needs audio_url", file=sys.stderr)
                        if args.fail_fast:
                            return 1
                        continue
                    cmd += ["--audio-url", str(aud)]
                    img = shot.get("image_url") or shot.get("source_image_url")
                    if img:
                        cmd += ["--image-url", str(img)]
                if args.force:
                    cmd.append("--force-new")
            else:
                cmd = [
                    "uv", "run", "tools/ltx2.py",
                    "--prompt", prompt,
                    "--width", str(shot["width"]),
                    "--height", str(shot["height"]),
                    "--num-frames", str(n),
                    "--fps", str(fps),
                    "--quality", quality,
                    "--output", str(out),
                    "--no-open",
                    "--lint",
                    "--cache",
                ]
                if args.allow_lint_errors:
                    cmd.append("--allow-lint-errors")
                if shot.get("seed") is not None:
                    cmd += ["--seed", str(shot["seed"])]
                if mode == "i2v" or shot.get("input"):
                    inp = shot.get("input") or shot.get("still")
                    cmd += ["--input", str(inp), "--i2v-mode"]
                if shot.get("negative_prompt"):
                    cmd += ["--negative-prompt", shot["negative_prompt"]]
            # Mark submitted before spend so a crash mid-call does not silently rebill.
            attempts = int(st.get("render_attempts") or 0) + 1
            st.update({
                "status": "render_submitted",
                "prompt": prompt,
                "output": str(out),
                "stage": shot_stage,
                "quality": quality,
                "provider": "runapi" if use_runapi else "modal",
                "render_attempts": attempts,
                "at": _now(),
            })
            _save_state(state_path, state)
            print(f"==> render {sid} (attempt {attempts}, provider={st['provider']})")
            r = subprocess.run(cmd, cwd=ROOT)
            if r.returncode:
                st.update({"status": "render_failed", "prompt": prompt, "at": _now()})
                _save_state(state_path, state)
                if args.fail_fast:
                    return r.returncode
                continue
            check = verify_video_file(out)
            if not check["ok"]:
                st.update({
                    "status": "deliverable_failed",
                    "prompt": prompt,
                    "output": str(out),
                    "deliverable": check,
                    "at": _now(),
                })
                _save_state(state_path, state)
                print(f"FAIL {sid} deliverable: {'; '.join(check['errors'])}", file=sys.stderr)
                if args.fail_fast:
                    return 1
                continue
            st.update({
                "status": "rendered",
                "prompt": prompt,
                "output": str(out),
                "stage": shot_stage,
                "quality": quality,
                "deliverable": check,
                "at": _now(),
            })

        # QC
        qc_dir = out_dir / "qc" / sid
        if out.exists() and not args.skip_qc:
            qc_cmd = [
                "uv", "run", "tools/ltx_qc_clip.py",
                "--clip", str(out),
                "--out-dir", str(qc_dir),
            ]
            if args.asr:
                qc_cmd.append("--asr")
            print(f"==> qc {sid}")
            qr = subprocess.run(qc_cmd, cwd=ROOT)
            st["qc_dir"] = str(qc_dir)
            if qr.returncode == 0:
                st["status"] = "final_ok" if run_stage == "final" else "qc_ok"
            else:
                st["status"] = "qc_failed"
            st["at"] = _now()
        _save_state(state_path, state)

    print(f"wrote {state_path}")
    failed = [k for k, v in state["shots"].items() if str(v.get("status", "")).endswith("failed")]
    return 1 if failed else 0


def cmd_status(args: argparse.Namespace) -> int:
    state = _load_state(Path(args.state))
    print(json.dumps(state, indent=2, ensure_ascii=False))
    return 0


def cmd_approve(args: argparse.Namespace) -> int:
    path = Path(args.state)
    state = _load_state(path)
    shots = args.shot or list(state.get("shots", {}))
    for sid in shots:
        if sid not in state.get("shots", {}):
            print(f"unknown shot {sid}", file=sys.stderr)
            return 1
        state["shots"][sid]["status"] = "approved"
        state["shots"][sid]["approved_at"] = _now()
    _save_state(path, state)
    print(f"approved: {', '.join(shots)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="validate → render missing → qc")
    p_run.add_argument("storyboard")
    p_run.add_argument("--out-dir", required=True)
    p_run.add_argument(
        "--state-path",
        default="",
        help="job_state.json path (default: <out-dir>/job_state.json)",
    )
    p_run.add_argument(
        "--stage",
        default="draft",
        choices=["draft", "final", "all"],
        help="draft=fast quality; final=standard and requires prior approve",
    )
    p_run.add_argument("--quality", default=None, choices=["draft", "fast", "standard"],
                       help="override stage→quality mapping")
    p_run.add_argument("--force", action="store_true")
    p_run.add_argument("--fail-fast", action="store_true")
    p_run.add_argument("--allow-lint-errors", action="store_true")
    p_run.add_argument("--skip-qc", action="store_true")
    p_run.add_argument("--asr", action="store_true", help="Whisper ASR in QC (needs whisper extra)")
    p_run.add_argument("--dry-run", action="store_true")
    p_run.set_defaults(func=cmd_run)

    p_st = sub.add_parser("status", help="print job_state.json")
    p_st.add_argument("state")
    p_st.set_defaults(func=cmd_status)

    p_ap = sub.add_parser("approve", help="mark shot(s) approved")
    p_ap.add_argument("state")
    p_ap.add_argument("--shot", action="append", default=[])
    p_ap.set_defaults(func=cmd_approve)

    args = ap.parse_args()
    if getattr(args, "cmd", None) == "run":
        # Track whether --quality was explicitly passed
        args.quality_set = args.quality is not None
        if args.quality is None:
            args.quality = "fast" if args.stage != "final" else "standard"
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
