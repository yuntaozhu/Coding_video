#!/usr/bin/env python3
"""Opt-in hosted LTX-2.5 via RunAPI (escape hatch when Modal is unavailable).

Default remains tools/ltx2.py on Modal. Only use this when the user asks and
RUNAPI_API_KEY is set. A2V (audio-to-video) is the main capability Modal does
not expose yet.

  uv run tools/ltx_runapi.py t2v --prompt "Slow push-in over a misty bay" --output out.mp4
  uv run tools/ltx_runapi.py i2v --prompt "Camera drifts left" --image-url https://example.com/still.png --output out.mp4
  uv run tools/ltx_runapi.py a2v --prompt "Hands follow the rhythm" --audio-url https://example.com/bed.mp3 --output out.mp4

Discipline (from runapi-ai/ltx-video skill): submit once, persist task.json,
resume the same id on retry, verify the video file, never open a second paid
task unless --force-new.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.ltx.runapi import (  # noqa: E402
    api_key,
    resolve_model,
    run_and_download,
)


def _upload_hint(path: Path) -> str:
    """RunAPI expects HTTP(S) URLs for media. Local paths need a prior upload.

    For agent one-offs, pass a public URL with --image-url / --audio-url.
    Local file args are rejected with a clear message rather than silent fail.
    """
    raise SystemExit(
        f"error: RunAPI needs an HTTP(S) URL for {path.name}. "
        "Upload the file (e.g. R2 / any public URL) and pass --image-url / --audio-url. "
        "Do not vendor runapi CLI uploads into this toolkit."
    )


def main() -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--tier", choices=["fast", "pro"], default="fast")
    common.add_argument("--duration", type=int, default=10, help="duration_seconds (model-limited)")
    common.add_argument("--fps", type=int, default=24, choices=[24, 25, 48, 50])
    common.add_argument("--resolution", default="1080p", help="720p | 1080p | 1440p (fast)")
    common.add_argument("--aspect-ratio", default="16:9", dest="aspect_ratio")
    common.add_argument("--seed", type=int)
    common.add_argument("--output", "-o", required=True, help="Output .mp4 path")
    common.add_argument("--task-json", help="Persist/resume task envelope (default: <output>.task.json)")
    common.add_argument("--resume-task", help="Explicit task id to wait (no new create)")
    common.add_argument(
        "--force-new",
        action="store_true",
        help="Ignore prior task.json and create a new billed task",
    )
    common.add_argument("--timeout", type=float, default=900)
    common.add_argument("--dry-run", action="store_true")
    common.add_argument("--json", action="store_true")

    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = ap.add_subparsers(dest="op", required=True)

    p_t2v = sub.add_parser("t2v", parents=[common], help="text_to_video")
    p_t2v.add_argument("--prompt", "-p", required=True)

    p_i2v = sub.add_parser("i2v", parents=[common], help="image_to_video")
    p_i2v.add_argument("--prompt", "-p", required=True)
    p_i2v.add_argument("--image-url", help="HTTPS URL of source image")
    p_i2v.add_argument("--image", type=Path, help="Local image (rejected: needs URL)")

    p_a2v = sub.add_parser("a2v", parents=[common], help="audio_to_video (hosted-only gap fill)")
    p_a2v.add_argument("--prompt", "-p", required=True)
    p_a2v.add_argument("--audio-url", help="HTTPS URL of source audio")
    p_a2v.add_argument("--audio", type=Path, help="Local audio (rejected: needs URL)")
    p_a2v.add_argument("--image-url", help="Optional first-frame image URL")

    args = ap.parse_args()
    if not api_key() and not args.dry_run:
        print(
            "error: RUNAPI_API_KEY not set. Hosted RunAPI is opt-in; "
            "prefer uv run tools/ltx2.py on Modal.",
            file=sys.stderr,
        )
        return 2

    if args.op == "t2v":
        operation = "text_to_video"
        model = resolve_model(operation, args.tier)
        body: dict = {
            "model": model,
            "prompt": args.prompt,
            "duration_seconds": args.duration,
            "fps": args.fps,
            "output_resolution": args.resolution,
            "aspect_ratio": args.aspect_ratio,
        }
    elif args.op == "i2v":
        operation = "image_to_video"
        model = resolve_model(operation, args.tier)
        if args.image:
            _upload_hint(args.image)
        if not args.image_url:
            print("error: --image-url required for i2v", file=sys.stderr)
            return 2
        body = {
            "model": model,
            "prompt": args.prompt,
            "source_image_url": args.image_url,
            "duration_seconds": args.duration,
            "fps": args.fps,
            "output_resolution": args.resolution,
        }
    else:
        operation = "audio_to_video"
        if args.tier != "fast":
            print("error: a2v is fast-tier only on RunAPI", file=sys.stderr)
            return 2
        model = resolve_model(operation, "fast")
        if args.audio:
            _upload_hint(args.audio)
        if not args.audio_url:
            print("error: --audio-url required for a2v", file=sys.stderr)
            return 2
        body = {
            "model": model,
            "prompt": args.prompt,
            "source_audio_url": args.audio_url,
            "fps": args.fps,
            "output_resolution": args.resolution,
        }
        if args.duration:
            body["duration_seconds"] = args.duration
        if args.image_url:
            body["source_image_url"] = args.image_url

    if args.seed is not None:
        body["seed"] = args.seed

    out = Path(args.output)
    task_json = Path(args.task_json) if args.task_json else out.with_suffix(out.suffix + ".task.json")

    if args.dry_run:
        payload = {
            "dry_run": True,
            "operation": operation,
            "body": body,
            "output": str(out),
            "task_json": str(task_json),
        }
        print(json.dumps(payload, indent=2) if args.json else f"Would {operation} → {out}")
        return 0

    try:
        result = run_and_download(
            operation,  # type: ignore[arg-type]
            body,
            out,
            task_json=task_json,
            resume_task_id=args.resume_task,
            force_new=args.force_new,
            timeout=args.timeout,
        )
    except Exception as e:  # noqa: BLE001 — surface provider errors cleanly
        print(f"error: {e}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Saved {result['output']} (task={result['task_id']})")
        if result.get("usage"):
            print(f"usage: {result['usage']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
