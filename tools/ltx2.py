#!/usr/bin/env python3
"""
AI video generation using LTX-2 (22B DiT model).

Generates ~5 second video clips from text prompts or images via Modal cloud GPU.
Supports text-to-video and image-to-video with joint audio generation.

The Modal app runs LTX-2.3 by default, or LTX-2.5 if it was deployed with
LTX2_VERSION=2.5. The "Model:" line printed after each clip says which one ran.

Examples:
  # Text-to-video
  uv run tools/ltx2.py --prompt "A cat playing with yarn in a sunlit room"

  # Higher resolution
  uv run tools/ltx2.py --prompt "Ocean waves at sunset" --width 1024 --height 576

  # Image-to-video (animate a still image)
  uv run tools/ltx2.py --prompt "Camera slowly pans right" --input photo.jpg

  # Fast mode (fewer steps, lower quality)
  uv run tools/ltx2.py --prompt "A rocket launch" --quality fast

  # Custom parameters
  uv run tools/ltx2.py --prompt "A timelapse of flowers blooming" \\
      --num-frames 161 --fps 24 --steps 40 --seed 42

  # Output to specific file
  uv run tools/ltx2.py --prompt "A dog running on the beach" --output dog_beach.mp4
"""

import argparse
import base64
import os
import shutil
import sys
from pathlib import Path
from typing import Optional

try:
    from dotenv import load_dotenv
except ImportError as e:
    print(f"Missing dependency: {e}")
    print("Install with: uv sync")
    sys.exit(1)

load_dotenv()

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(ROOT))
from file_transfer import delete_from_r2, download_from_url, get_r2_payload_config

from lib.ltx.cache import cache_key, cache_lookup, cache_store  # noqa: E402
from lib.ltx.conditioning import (  # noqa: E402
    guide_keyframe_payload,
    parse_guide_cli,
    retake_payload,
    video_conditioning_payload,
)
from lib.ltx.prompt_lint import hits_block_render, lint_prompt  # noqa: E402

# Style LoRA presets. Keep keys in sync with AVAILABLE_LORAS in
# docker/modal-ltx2/app.py — the server only accepts keys it has baked in.
LORA_PRESETS = {
    "crt-terminal": {
        "trigger": "crtanim",
        "default_width": 1024,
        "default_height": 1024,
        "default_num_frames": 121,
        # Default neg prompt keeps on-screen text in frame; the generic one
        # excludes "text, logo" which neutralises the whole LoRA.
        "default_negative_prompt": (
            "worst quality, inconsistent motion, blurry, jittery, distorted, "
            "watermark, signature, jpeg artifacts, compression artifacts"
        ),
    },
}


def log(msg: str, level: str = "info"):
    """Print formatted log message."""
    colors = {
        "info": "\033[94m",
        "success": "\033[92m",
        "error": "\033[91m",
        "warn": "\033[93m",
        "dim": "\033[90m",
    }
    reset = "\033[0m"
    prefix = {"info": "->", "success": "OK", "error": "!!", "warn": "??", "dim": "  "}
    color = colors.get(level, "")
    print(f"{color}{prefix.get(level, '->')} {msg}{reset}")


def encode_image(path: str) -> str:
    """Encode image file to base64."""
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def validate_frames(num_frames: int) -> int:
    """Ensure num_frames satisfies (n-1) % 8 == 0 constraint."""
    if (num_frames - 1) % 8 != 0:
        adjusted = ((num_frames - 1 + 4) // 8) * 8 + 1
        log(f"Adjusted num_frames {num_frames} -> {adjusted} (must satisfy (n-1)%8==0)", "warn")
        return adjusted
    return num_frames


def validate_dimensions(width: int, height: int) -> tuple[int, int]:
    """Ensure dimensions are divisible by 64."""
    w = (width // 64) * 64
    h = (height // 64) * 64
    if w != width or h != height:
        log(f"Adjusted dimensions {width}x{height} -> {w}x{h} (must be divisible by 64)", "warn")
    return w, h


def generate_video(
    prompt: str,
    input_path: Optional[str] = None,
    output_path: Optional[str] = None,
    negative_prompt: Optional[str] = None,
    width: int = 768,
    height: int = 512,
    num_frames: int = 121,
    fps: int = 24,
    steps: Optional[int] = None,
    seed: Optional[int] = None,
    quality: str = "standard",
    lora: Optional[str] = None,
    open_result: bool = True,
    cloud: str = "modal",
    progress=None,
    lint: bool = False,
    i2v_mode: bool = False,
    allow_lint_errors: bool = False,
    use_cache: bool = False,
    cache_dir: Optional[str] = None,
    guide_keyframes: Optional[list[str]] = None,
    layout_video: Optional[str] = None,
    layout_strength: float = 1.0,
    retake_video: Optional[str] = None,
    retake_start: Optional[float] = None,
    retake_end: Optional[float] = None,
    pipeline: Optional[str] = None,
) -> Optional[str]:
    """
    Generate video from text prompt (and optional input image).

    Returns output path on success, None on failure.
    """
    # Validate parameters
    width, height = validate_dimensions(width, height)
    num_frames = validate_frames(num_frames)

    if output_path is None:
        slug = prompt[:40].strip().replace(" ", "_").lower()
        slug = "".join(c for c in slug if c.isalnum() or c == "_")
        output_path = f"{slug}.mp4"

    duration = num_frames / fps
    mode = "i2v" if (input_path or i2v_mode) else "t2v"

    if lint or i2v_mode:
        hits = lint_prompt(prompt, mode=mode, duration_sec=duration)
        for h in hits:
            log(f"lint {h.rule}: {h.message}", "error" if h.level == "error" else "warn")
        if hits_block_render(hits) and not allow_lint_errors:
            log("prompt lint blocked render (pass --allow-lint-errors to override)", "error")
            return None

    log(f"Prompt: {prompt}", "info")
    log(f"Size: {width}x{height}, {num_frames} frames @ {fps}fps ({duration:.1f}s)", "dim")
    if input_path:
        log(f"Input image: {input_path}", "info")
    if quality == "draft":
        log("Quality draft → ~8 inference steps (distilled-like schedule)", "dim")

    guide_paths: list[Path] = []
    guide_payloads = []
    for spec in guide_keyframes or []:
        gpath, gframe, gstrength = parse_guide_cli(spec)
        if not gpath.exists():
            log(f"Guide still missing: {gpath}", "error")
            return None
        guide_paths.append(gpath)
        guide_payloads.append(guide_keyframe_payload(gpath, gframe, gstrength))
        log(f"Guide keyframe: {gpath.name} @ frame {gframe} strength={gstrength}", "dim")

    cdir = Path(cache_dir or os.environ.get("LTX_CACHE_DIR") or (ROOT / ".cache" / "ltx"))
    key = None
    retake_window = None
    if retake_video is not None and retake_start is not None and retake_end is not None:
        retake_window = (float(retake_start), float(retake_end))
    if use_cache:
        key = cache_key(
            prompt=prompt,
            negative_prompt=negative_prompt,
            width=width,
            height=height,
            num_frames=num_frames,
            fps=fps,
            quality=quality,
            steps=steps,
            seed=seed,
            lora=lora,
            input_image=Path(input_path) if input_path else None,
            guide_images=guide_paths or None,
            layout_video=Path(layout_video) if layout_video else None,
            retake_window=retake_window,
            pipeline=pipeline or "modal-ltx2",
        )
        hit = cache_lookup(cdir, key)
        if hit:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(hit, output_path)
            log(f"cache hit {key[:12]}… → {output_path}", "success")
            return output_path

    payload = {
        "input": {
            "prompt": prompt,
            "width": width,
            "height": height,
            "num_frames": num_frames,
            "fps": fps,
            "quality": quality,
        }
    }

    if negative_prompt:
        payload["input"]["negative_prompt"] = negative_prompt
    if steps is not None:
        payload["input"]["num_inference_steps"] = steps
    if seed is not None:
        payload["input"]["seed"] = seed
    if lora:
        payload["input"]["lora"] = lora
    if guide_payloads:
        payload["input"]["guide_keyframes"] = guide_payloads
    if pipeline:
        payload["input"]["pipeline"] = pipeline

    # Encode input image for I2V
    if input_path:
        if not Path(input_path).exists():
            log(f"File not found: {input_path}", "error")
            return None
        payload["input"]["image_base64"] = encode_image(input_path)

    if layout_video:
        lv = Path(layout_video)
        if not lv.exists():
            log(f"Layout video missing: {lv}", "error")
            return None
        payload["input"]["pipeline"] = payload["input"].get("pipeline") or "ic_lora"
        payload["input"]["video_conditioning"] = [
            video_conditioning_payload(lv, layout_strength)
        ]
        log(f"Layout conditioning: {lv}", "dim")

    if retake_video is not None:
        rv = Path(retake_video)
        if not rv.exists():
            log(f"Retake source missing: {rv}", "error")
            return None
        if retake_start is None or retake_end is None:
            log("--retake-start and --retake-end required with --retake-video", "error")
            return None
        payload["input"]["pipeline"] = "retake"
        payload["input"]["retake"] = retake_payload(rv, retake_start, retake_end)
        log(f"Native retake [{retake_start:.2f},{retake_end:.2f}] on {rv.name}", "dim")

    # R2 config for large video files
    r2_payload = get_r2_payload_config()
    if r2_payload:
        payload["input"]["r2"] = r2_payload

    from cloud_gpu import call_cloud_endpoint

    result, elapsed = call_cloud_endpoint(
        provider=cloud,
        payload=payload,
        tool_name="ltx2",
        timeout=900,
        progress_label="Generating video",
        verbose=True,
        progress=progress,
    )

    if "error" in result:
        log(f"Generation failed: {result['error']}", "error")
        if result.get("fallback"):
            log(f"Suggested fallback: {result['fallback']}", "warn")
        return None

    # Download or decode result
    if "output_url" in result:
        log("Downloading from R2...", "dim")
        if download_from_url(result["output_url"], output_path, verbose=False):
            # The GPU side leaves the result object in R2. Drop it once the
            # download succeeded, so the bucket does not grow without bound.
            if result.get("r2_key"):
                delete_from_r2(result["r2_key"])
    elif "video_base64" in result:
        with open(output_path, "wb") as f:
            f.write(base64.b64decode(result["video_base64"]))
    else:
        log("No video data in response", "error")
        return None

    from lib.ltx.deliverable import verify_video_file

    check = verify_video_file(output_path)
    if not check["ok"]:
        log("Deliverable check failed: " + "; ".join(check["errors"]), "error")
        try:
            Path(output_path).unlink(missing_ok=True)
        except OSError:
            pass
        return None

    inference_ms = result.get("inference_time_ms", 0)
    out_duration = result.get("duration", duration)
    out_seed = result.get("seed", "unknown")

    log(f"Saved: {output_path}", "success")
    if result.get("model"):
        log(f"Model: {result['model']}", "dim")
    if result.get("ltx2_version") or result.get("pipeline") or result.get("quality"):
        log(
            f"Worker: v{result.get('ltx2_version', '?')} "
            f"pipeline={result.get('pipeline', '?')} "
            f"quality={result.get('quality', '?')} "
            f"guides={result.get('guide_keyframes', 0)}",
            "dim",
        )
    log(f"Duration: {out_duration}s, {result.get('num_frames', num_frames)} frames @ {result.get('fps', fps)}fps", "dim")
    log(f"Time: {elapsed:.1f}s total, {inference_ms/1000:.1f}s inference", "dim")
    log(f"Seed: {out_seed}", "dim")

    if use_cache and key:
        stored = cache_store(cdir, key, Path(output_path))
        log(f"cache store {key[:12]}… → {stored}", "dim")

    if open_result and sys.platform == "darwin":
        import subprocess
        subprocess.run(["open", output_path], check=False)

    return output_path


def main():
    parser = argparse.ArgumentParser(
        description="AI video generation using LTX-2 (22B DiT model).\n"
                    "The Modal app runs LTX-2.3 by default, or LTX-2.5 if it was\n"
                    "deployed with LTX2_VERSION=2.5.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --prompt "A cat playing with yarn"
  %(prog)s --prompt "Camera pans over a city" --width 1024 --height 576
  %(prog)s --prompt "Slow zoom in" --input photo.jpg
  %(prog)s --prompt "A rocket launch" --quality fast
  %(prog)s --prompt "Waves crashing" --num-frames 161 --seed 42
        """
    )

    # Input
    input_group = parser.add_argument_group("Input")
    input_group.add_argument("--prompt", "-p", required=True, help="Text description of the video")
    input_group.add_argument("--input", "-i", help="Input image for image-to-video")
    input_group.add_argument("--negative-prompt", help="What to avoid (has sensible default)")

    # Video parameters (defaults deferred — LoRA presets may override)
    video_group = parser.add_argument_group("Video parameters")
    video_group.add_argument("--width", "-W", type=int, default=None,
                             help="Video width, divisible by 64 (default: 768, or 1024 with a LoRA preset)")
    video_group.add_argument("--height", "-H", type=int, default=None,
                             help="Video height, divisible by 64 (default: 512, or 1024 with a LoRA preset)")
    video_group.add_argument("--num-frames", "-n", type=int, default=None,
                             help="Number of frames, (n-1)%%8==0 (default: 121, ~5s)")
    video_group.add_argument("--fps", type=int, default=24,
                             help="Frames per second (default: 24)")

    # Style LoRA
    lora_group = parser.add_argument_group("Style LoRA")
    lora_group.add_argument("--lora", choices=list(LORA_PRESETS), default=None,
                            help="Apply a style LoRA preset. Presets were trained on LTX-2.3; "
                                 "crt-terminal does not keep its look on an LTX2_VERSION=2.5 "
                                 "deployment (see docs/ltx2.md).")

    # Quality
    quality_group = parser.add_argument_group("Quality")
    quality_group.add_argument("--quality", "-q", choices=["standard", "fast", "draft"], default="standard",
                               help="Quality preset (draft≈8 steps; fast≤15; standard≈30)")
    quality_group.add_argument("--steps", type=int,
                               help="Inference steps (default: 30 standard, 15 fast, 8 draft)")
    quality_group.add_argument("--seed", type=int, help="Random seed for reproducibility")

    cond = parser.add_argument_group("Conditioning / retake (Phase C)")
    cond.add_argument("--guide-keyframe", action="append", default=[],
                      help="Guide still as path:frame_idx[:strength]; repeatable")
    cond.add_argument("--layout-video", help="Layout/depth MP4 for IC-LoRA (needs 2.5 + LTX_IC_LORA_PATH)")
    cond.add_argument("--layout-strength", type=float, default=1.0)
    cond.add_argument("--retake-video", help="Source MP4 for native RetakePipeline (LTX-2.5)")
    cond.add_argument("--retake-start", type=float, help="Retake window start seconds")
    cond.add_argument("--retake-end", type=float, help="Retake window end seconds")
    cond.add_argument("--pipeline", choices=["ti2vid", "retake", "ic_lora"], default=None,
                      help="Force worker pipeline kind")

    # Output
    output_group = parser.add_argument_group("Output")
    output_group.add_argument("--output", "-o", help="Output file path (default: auto-named .mp4)")
    output_group.add_argument("--no-open", action="store_true", help="Don't open result automatically")
    output_group.add_argument("--json", action="store_true", help="Output result as JSON")
    output_group.add_argument("--progress", choices=["human", "json"], default="human",
                              help="Progress output mode: human (colored stderr, default) "
                                   "or json (JSON Lines to stderr for bots/agents)")

    # Cloud GPU
    cloud_group = parser.add_argument_group("Cloud GPU")
    cloud_group.add_argument("--cloud", type=str, default="modal", choices=["modal"],
                             help="Cloud GPU provider (default: modal)")

    # AI Coding / production gates
    gate = parser.add_argument_group("Lint and cache")
    gate.add_argument("--lint", action="store_true",
                      help="Lint prompt (prose rules, action density) before spend")
    gate.add_argument("--i2v-mode", action="store_true",
                      help="Treat prompt as I2V (motion/camera/sound only expectations)")
    gate.add_argument("--allow-lint-errors", action="store_true",
                      help="Warn on lint errors but still render")
    gate.add_argument("--cache", action="store_true",
                      help="Reuse .cache/ltx (or LTX_CACHE_DIR) by sha256 of inputs")
    gate.add_argument("--cache-dir", help="Override cache directory")

    args = parser.parse_args()

    from cloud_gpu import ProgressReporter
    reporter = ProgressReporter(mode=args.progress)

    # Resolve LoRA preset defaults. A preset only fills in values the user
    # didn't set explicitly, so --lora crt-terminal --width 768 still honours
    # the user's width.
    prompt = args.prompt
    width = args.width
    height = args.height
    num_frames = args.num_frames
    negative_prompt = args.negative_prompt

    if args.lora:
        preset = LORA_PRESETS[args.lora]
        trigger = preset["trigger"]
        if not prompt.lstrip().lower().startswith(trigger.lower()):
            prompt = f"{trigger}, {prompt}"
            log(f"Prepended LoRA trigger: '{trigger},'", "dim")
        if width is None:
            width = preset["default_width"]
        if height is None:
            height = preset["default_height"]
        if num_frames is None:
            num_frames = preset["default_num_frames"]
        if negative_prompt is None:
            negative_prompt = preset["default_negative_prompt"]

    # Fall back to the original non-LoRA defaults for anything still unset.
    if width is None:
        width = 768
    if height is None:
        height = 512
    if num_frames is None:
        num_frames = 121

    print()
    log("LTX-2 Video Generation (22B DiT)", "info")
    log("=" * 45, "dim")

    result_path = generate_video(
        prompt=prompt,
        input_path=args.input,
        output_path=args.output,
        negative_prompt=negative_prompt,
        width=width,
        height=height,
        num_frames=num_frames,
        fps=args.fps,
        steps=args.steps,
        seed=args.seed,
        quality=args.quality,
        lora=args.lora,
        open_result=not args.no_open,
        cloud=args.cloud,
        progress=reporter,
        lint=args.lint,
        i2v_mode=args.i2v_mode,
        allow_lint_errors=args.allow_lint_errors,
        use_cache=args.cache,
        cache_dir=args.cache_dir,
        guide_keyframes=args.guide_keyframe,
        layout_video=args.layout_video,
        layout_strength=args.layout_strength,
        retake_video=args.retake_video,
        retake_start=args.retake_start,
        retake_end=args.retake_end,
        pipeline=args.pipeline,
    )

    if result_path is None:
        sys.exit(1)


if __name__ == "__main__":
    main()
