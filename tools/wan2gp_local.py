#!/usr/bin/env python3
"""Local WanGP image and short-video generation for Cursor projects.

WanGP stays optional. The runtime is queried through its documented Python API;
settings must come from WanGP's own Export Settings action.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
MAX_SETTINGS_BYTES = 2 * 1024 * 1024
MAX_IMAGE_BYTES = 25 * 1024 * 1024
MAX_VIDEO_BYTES = 100 * 1024 * 1024
MAX_OUTPUTS = 4
MAX_PIXELS = 1_048_576
MAX_SIDE = 2048
MAX_VIDEO_PIXELS = 921_600
MAX_VIDEO_SIDE = 1280
MAX_VIDEO_FRAMES = 97
MAX_VIDEO_SECONDS = 4.0
MAX_VIDEO_FPS = 60.0
MAX_VIDEO_DURATION_TOLERANCE = 0.1
MIN_VIDEO_TOTAL_VRAM_GB = 23.0
MIN_VIDEO_FREE_VRAM_GB = 20.0
MAX_TIMEOUT = 3600
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_SUFFIXES = {".mp4", ".webm"}
INPUT_VIDEO_SUFFIXES = {".mp4", ".mov", ".webm", ".mkv"}
WORKER_MARKER = "WAN2GP_RESULT:"


def _python_candidates(runtime: Path) -> list[Path]:
    candidates = [
        runtime / ".venv" / "Scripts" / "python.exe",
        runtime / "venv" / "Scripts" / "python.exe",
        runtime / ".venv" / "bin" / "python",
        runtime / "venv" / "bin" / "python",
    ]
    return [path for path in candidates if path.is_file()]


def resolve_runtime(runtime_value: str | None, python_value: str | None) -> tuple[Path | None, Path | None, list[str]]:
    errors: list[str] = []
    configured = runtime_value or os.environ.get("WANGP_ROOT")
    runtime = Path(configured).expanduser().resolve() if configured else None
    if runtime is None:
        errors.append("WanGP path is not configured; pass --runtime-root or set WANGP_ROOT.")
    elif not (runtime / "wgp.py").is_file():
        errors.append(f"Configured WanGP path has no wgp.py: {runtime}")

    configured_python = python_value or os.environ.get("WANGP_PYTHON")
    if configured_python:
        python = Path(configured_python).expanduser().resolve()
    elif runtime:
        candidates = _python_candidates(runtime)
        python = candidates[0] if candidates else Path(sys.executable).resolve()
    else:
        python = Path(sys.executable).resolve()
    if not python.is_file():
        errors.append(f"WanGP Python runtime does not exist: {python}")
    return runtime, python, errors


def _gpu_status() -> dict[str, Any]:
    executable = shutil.which("nvidia-smi")
    if not executable:
        return {"available": False, "detail": "nvidia-smi not found; install/update the NVIDIA driver or check its PATH."}
    try:
        result = subprocess.run(
            [
                executable,
                "--query-gpu=name,memory.total,memory.free,driver_version",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"available": False, "detail": "nvidia-smi timed out while checking the driver."}
    if result.returncode:
        return {"available": False, "detail": "nvidia-smi could not query the NVIDIA driver."}
    devices = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    device_memory = []
    for line in devices:
        parts = [part.strip() for part in line.rsplit(",", 3)]
        if len(parts) != 4:
            continue
        try:
            device_memory.append(
                {
                    "name": parts[0],
                    "memory_total_mib": int(parts[1]),
                    "memory_free_mib": int(parts[2]),
                    "driver_version": parts[3],
                }
            )
        except ValueError:
            continue
    return {
        "available": bool(devices),
        "devices": devices,
        "device_memory": device_memory,
        "detail": "GPU information is reported from the installed driver; it does not imply model compatibility.",
    }


def _video_gpu_preflight(gpu: dict[str, Any], min_total_gb: float, min_free_gb: float) -> dict[str, Any]:
    if not gpu.get("available"):
        raise RuntimeError(gpu.get("detail", "NVIDIA GPU status is unavailable."))
    devices = gpu.get("device_memory")
    if not isinstance(devices, list) or not devices:
        raise RuntimeError("nvidia-smi did not report parseable total and free VRAM for the primary GPU.")
    primary = devices[0]
    total_mib = primary.get("memory_total_mib")
    free_mib = primary.get("memory_free_mib")
    if not isinstance(total_mib, int) or not isinstance(free_mib, int):
        raise RuntimeError("nvidia-smi did not report parseable total and free VRAM for the primary GPU.")
    if total_mib < min_total_gb * 1024:
        raise RuntimeError(
            f"Video generation requires at least {min_total_gb:g} GiB total VRAM on the primary GPU; "
            f"the driver reports {total_mib / 1024:.1f} GiB."
        )
    if free_mib < min_free_gb * 1024:
        raise RuntimeError(
            f"Video generation requires at least {min_free_gb:g} GiB free VRAM on the primary GPU; "
            f"the driver reports {free_mib / 1024:.1f} GiB free. Close GPU workloads and retry."
        )
    return primary


def _gpu_python_jobs() -> dict[str, Any]:
    executable = shutil.which("nvidia-smi")
    if not executable:
        return {"available": False, "detail": "Cannot check for an active GPU job without nvidia-smi."}
    try:
        result = subprocess.run(
            [executable, "--query-compute-apps=process_name", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"available": False, "detail": "Timed out checking for another GPU job."}
    if result.returncode:
        return {"available": False, "detail": "Could not check whether another compute job is using the GPU."}
    names = [line.strip().strip('"').lower() for line in result.stdout.splitlines() if line.strip()]
    active = [name for name in names if Path(name).name.startswith("python") or "wangp" in name]
    return {
        "available": True,
        "active_python_jobs": len(active),
        "detail": "No active Python/WanGP compute process detected." if not active else "An active Python/WanGP process is using the GPU.",
    }


def _torch_status(python: Path, runtime: Path | None) -> dict[str, Any]:
    snippet = (
        "import json; "
        "import torch; "
        "print(json.dumps({'torch': torch.__version__, "
        "'cuda_available': bool(torch.cuda.is_available()), "
        "'devices': [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]}))"
    )
    try:
        result = subprocess.run(
            [str(python), "-c", snippet],
            cwd=str(runtime) if runtime else None,
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"available": False, "detail": "Could not run a bounded PyTorch/CUDA check in the configured Python."}
    if result.returncode:
        return {"available": False, "detail": "PyTorch is unavailable in the configured WanGP Python; use WanGP's own runtime interpreter."}
    try:
        data = json.loads(result.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        return {"available": False, "detail": "WanGP Python returned an unreadable PyTorch/CUDA status."}
    return {"available": bool(data.get("cuda_available")), **data}


def _safe_resolve(project: Path, *, create: bool = False) -> tuple[Path, Path]:
    project = project.expanduser().resolve(strict=True)
    if not project.is_dir():
        raise ValueError("Project path must be an existing directory.")
    target = project / "generated-assets"
    if create:
        target.mkdir(parents=True, exist_ok=True)
    resolved_target = target.resolve(strict=target.exists())
    resolved_target.relative_to(project)
    if target.exists() and not resolved_target.is_dir():
        raise ValueError("Project generated-assets path is not a directory.")
    return project, resolved_target


def _load_settings(path: Path) -> dict[str, Any]:
    path = path.expanduser().resolve(strict=True)
    if not path.is_file() or path.stat().st_size > MAX_SETTINGS_BYTES:
        raise ValueError("Settings must be a JSON file no larger than 2 MiB.")
    try:
        settings = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Could not read valid UTF-8 WanGP JSON settings.") from exc
    if not isinstance(settings, dict):
        raise ValueError("WanGP settings must be one exported JSON object, not a batch.")
    if not isinstance(settings.get("model_type"), str) or not settings["model_type"].strip():
        raise ValueError("Exported settings must contain WanGP's model_type.")
    if not isinstance(settings.get("prompt"), str) or not settings["prompt"].strip():
        raise ValueError("Exported settings must contain a non-empty prompt.")
    resolution = settings.get("resolution")
    if not isinstance(resolution, str):
        raise ValueError("Exported settings must contain WanGP's documented WIDTHxHEIGHT resolution.")
    match = re.fullmatch(r"([1-9]\d{1,3})x([1-9]\d{1,3})", resolution)
    if not match:
        raise ValueError("Resolution must use WanGP's WIDTHxHEIGHT format.")
    width, height = (int(value) for value in match.groups())
    if width > MAX_SIDE or height > MAX_SIDE or width * height > MAX_PIXELS:
        raise ValueError(
            f"Resolution exceeds this tool's safety cap ({MAX_SIDE}px per side and {MAX_PIXELS} pixels total)."
        )
    return settings


def _worker_call(python: Path, runtime: Path, payload: dict[str, Any], timeout: int) -> dict[str, Any]:
    try:
        result = subprocess.run(
            [str(python), str(Path(__file__).resolve()), "--runtime-worker"],
            cwd=str(runtime),
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError("WanGP runtime exceeded the configured timeout; its process was stopped.") from exc
    except OSError as exc:
        raise RuntimeError("Could not start the configured WanGP Python runtime.") from exc
    for line in reversed(result.stdout.splitlines()):
        if line.startswith(WORKER_MARKER):
            try:
                response = json.loads(line[len(WORKER_MARKER):])
            except json.JSONDecodeError as exc:
                raise RuntimeError("WanGP returned an invalid structured result.") from exc
            if result.returncode or not isinstance(response, dict) or not response.get("ok"):
                message = response.get("error") if isinstance(response, dict) else None
                raise RuntimeError(message or "WanGP runtime rejected the request.")
            return response
    raise RuntimeError("WanGP did not return a structured result; its output was not shown because it may contain private data.")


def _metadata_list(session: Any) -> list[dict[str, Any]]:
    models = session.list_model_metadata(main_output=["image", "video"], include_availability=True)
    return [item for item in models if isinstance(item, dict)]


def _model_metadata(record: dict[str, Any]) -> dict[str, Any]:
    nested = record.get("metadata")
    return nested if isinstance(nested, dict) else record


def _modes(record: dict[str, Any]) -> list[str]:
    meta = _model_metadata(record)
    outputs = meta.get("outputs") or meta.get("main_output", [])
    inputs = meta.get("inputs", [])
    if isinstance(outputs, str):
        outputs = [outputs]
    if isinstance(inputs, str):
        inputs = [inputs]
    modes: list[str] = []
    if "image" in outputs and "text" in inputs:
        modes.append("t2i")
    image_roles = meta.get("media_inputs", {}).get("image", {}) if isinstance(meta.get("media_inputs"), dict) else {}
    if "image" in outputs and "image" in inputs and isinstance(image_roles, dict) and any(value is True for value in image_roles.values()):
        modes.append("i2i")
    capabilities = meta.get("capabilities", {})
    if "video" in outputs and isinstance(capabilities, dict):
        if capabilities.get("text_to_video") is True:
            modes.append("t2v")
        if (
            capabilities.get("image_to_video") is True
            and isinstance(image_roles, dict)
            and image_roles.get("start") is True
        ):
            modes.append("i2v")
    return modes


def _discover_models(session: Any) -> list[dict[str, Any]]:
    discovered = []
    for item in _metadata_list(session):
        meta = _model_metadata(item)
        availability = meta.get("availability", item.get("availability"))
        model_type = item.get("model_type") or meta.get("model_type")
        modes = _modes(item)
        video_schema = {}
        if model_type and any(mode in modes for mode in ("t2v", "i2v")):
            schema = session.get_model_schema(model_type)
            video_schema = _model_metadata(schema) if isinstance(schema, dict) else {}
        if availability is None and model_type:
            availability = session.get_model_availability(model_type)
        entry = {
            "model_type": model_type,
            "name": item.get("name") or meta.get("name"),
            "modes": modes,
            "availability": _availability_summary(availability),
        }
        for field in ("fps", "frames_minimum", "frames_maximum"):
            value = video_schema.get(field)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                entry[field] = value
        discovered.append(entry)
    return discovered


def _availability_summary(value: Any) -> dict[str, Any]:
    """Keep availability signals while dropping runtime paths and filenames."""
    if isinstance(value, bool):
        return {"available": value}
    signals = {
        "available",
        "is_available",
        "ready",
        "is_ready",
        "status",
        "missing",
        "missing_files",
        "files_available",
        "file_status",
        "installed",
        "complete",
        "exists",
        "present",
        "required_files",
        "files",
    }

    def summarize(item: Any, key: str = "") -> Any:
        if isinstance(item, dict):
            output = {}
            for name, child in item.items():
                lowered = str(name).lower()
                if any(part in lowered for part in ("path", "filename", "directory", "folder", "url")):
                    continue
                if lowered not in signals and not isinstance(child, (dict, list)):
                    continue
                cleaned = summarize(child, lowered)
                if cleaned is not None:
                    output[str(name)] = cleaned
            return output
        if isinstance(item, list):
            if key in {"missing_files", "required_files", "files"}:
                return {"count": len(item)}
            return [cleaned for child in item if (cleaned := summarize(child, key)) is not None]
        if isinstance(item, bool) or isinstance(item, (int, float)):
            return item if key in signals else None
        if isinstance(item, str) and key == "status":
            allowed = {"available", "ready", "installed", "missing", "absent", "incomplete", "unavailable"}
            return item.lower() if item.lower() in allowed else None
        return None

    summary = summarize(value)
    return summary if isinstance(summary, dict) else {"reported": summary is not None}


def _validate_model_request(session: Any, settings: dict[str, Any], mode: str) -> Any:
    model_type = settings["model_type"]
    output = "image" if mode in {"t2i", "i2i"} else "video"
    query = session.list_model_metadata(
        model_type=model_type,
        main_output=output,
        resolution=settings["resolution"],
        include_availability=True,
    )
    matching = next(
        (
            record
            for record in query
            if isinstance(record, dict)
            and (record.get("model_type") or _model_metadata(record).get("model_type")) == model_type
        ),
        None,
    )
    if matching is None or mode not in _modes(matching):
        raise ValueError(f"Selected model does not advertise {mode} and this resolution.")
    availability = session.get_model_availability(model_type)
    if mode not in {"t2v", "i2v"}:
        return availability
    if not isinstance(availability, dict) or availability.get("available") is not True:
        status = availability.get("status", "unknown") if isinstance(availability, dict) else "unknown"
        raise ValueError(f"Selected video model weights are not fully available (status: {status}).")
    schema_result = session.get_model_schema(model_type)
    schema = _model_metadata(schema_result) if isinstance(schema_result, dict) else {}
    return {"availability": availability, "video_schema": schema}


def _video_request(
    session: Any,
    settings: dict[str, Any],
    mode: str,
    runtime: Path,
    *,
    max_video_seconds: float,
    max_video_pixels: int,
) -> dict[str, Any]:
    validated = _validate_model_request(session, settings, mode)
    schema = validated["video_schema"]
    resolution_match = re.fullmatch(r"([1-9]\d{1,3})x([1-9]\d{1,3})", settings["resolution"])
    if not resolution_match:
        raise ValueError("Video resolution must use WanGP's WIDTHxHEIGHT format.")
    width, height = (int(value) for value in resolution_match.groups())
    if width > MAX_VIDEO_SIDE or height > MAX_VIDEO_SIDE or width * height > max_video_pixels:
        raise ValueError(
            f"Video resolution exceeds the configured cap ({MAX_VIDEO_SIDE}px per side and "
            f"{max_video_pixels} pixels total)."
        )
    raw_frames = settings.get("video_length")
    if isinstance(raw_frames, bool) or not (
        isinstance(raw_frames, int)
        or isinstance(raw_frames, str) and raw_frames.isdecimal()
    ):
        raise ValueError(
            "This short-clip path requires the exported video_length as an integer frame count; "
            "choose a frame count in WanGP and export settings again."
        )
    frames = int(raw_frames)
    fps_value = schema.get("fps")
    force_fps = settings.get("force_fps")
    if isinstance(force_fps, bool):
        raise ValueError("force_fps must be WanGP's model FPS or a numeric FPS value.")
    if force_fps not in (None, "") and str(force_fps).strip().lower() != "auto":
        try:
            fps_value = float(force_fps)
        except (TypeError, ValueError) as exc:
            raise ValueError("Video jobs require WanGP's model FPS or a numeric force_fps value.") from exc
    if (
        isinstance(fps_value, bool)
        or not isinstance(fps_value, (int, float))
        or not math.isfinite(fps_value)
        or fps_value <= 0
        or fps_value > MAX_VIDEO_FPS
    ):
        raise ValueError(f"WanGP did not report a usable FPS between 0 and {MAX_VIDEO_FPS:g}.")
    fps = float(fps_value)
    minimum = schema.get("frames_minimum")
    maximum = schema.get("frames_maximum")
    if (
        isinstance(minimum, bool)
        or not isinstance(minimum, int)
        or isinstance(maximum, bool)
        or not isinstance(maximum, int)
        or maximum < minimum
    ):
        raise ValueError("WanGP did not report safe frame bounds for the selected model.")
    maximum = min(maximum, MAX_VIDEO_FRAMES)
    if frames < minimum or frames > maximum:
        raise ValueError(
            f"Requested {frames} frames; this model allows {minimum} to {maximum} frames "
            "within the local short-clip cap."
        )
    duration = max(0, frames - 1) / fps
    if duration > max_video_seconds:
        raise ValueError(
            f"Requested clip is {duration:.2f}s; the configured maximum is {max_video_seconds:g}s."
        )
    repeat_generation = settings.get("repeat_generation", 1)
    if isinstance(repeat_generation, bool) or repeat_generation != 1:
        raise ValueError("The local short-clip path accepts exactly one video per job.")
    if "duration_seconds" in settings:
        audio_duration = settings["duration_seconds"]
        if (
            isinstance(audio_duration, bool)
            or not isinstance(audio_duration, (int, float))
            or not math.isfinite(audio_duration)
            or audio_duration <= 0
            or audio_duration > max_video_seconds
            or abs(audio_duration - duration) > (1 / fps)
        ):
            raise ValueError("duration_seconds must match video_length and fit within the configured clip limit.")
    input_videos = _input_videos(settings, runtime)
    input_images = _input_images(settings, runtime)
    if input_videos:
        raise ValueError("This path supports T2V and I2V only; video-source and video-to-video inputs are refused.")
    if mode == "t2v" and input_images:
        raise ValueError("T2V settings contain an image input; export a text-only task or select i2v.")
    if mode == "i2v" and not input_images:
        raise ValueError("I2V requires an image_start or image reference in the exported settings.")
    for image in input_images:
        if image.stat().st_size <= 0 or image.stat().st_size > MAX_IMAGE_BYTES or _image_kind(image) is None:
            raise ValueError("Each I2V source must be a valid PNG, JPEG, or WebP no larger than 25 MiB.")
    return {
        "availability": validated["availability"],
        "frames": frames,
        "fps": fps,
        "duration_seconds": duration,
        "width": width,
        "height": height,
        "source_images": input_images,
    }


def _worker_main() -> int:
    payload = json.load(sys.stdin)
    runtime = Path(payload["runtime"])
    sys.path.insert(0, str(runtime))
    try:
        from shared.api import init

        session = init(
            root=runtime,
            output_dir=Path(payload["output_dir"]) if payload.get("output_dir") else None,
            console_output=False,
        )
        if payload["action"] == "discover":
            response = {"ok": True, "models": _discover_models(session)}
        else:
            settings = payload["settings"]
            model_type = settings["model_type"]
            mode = payload["mode"]
            video_info = None
            if mode in {"t2v", "i2v"}:
                video_info = _video_request(
                    session,
                    settings,
                    mode,
                    runtime,
                    max_video_seconds=payload["max_video_seconds"],
                    max_video_pixels=payload["max_video_pixels"],
                )
                availability = video_info["availability"]
            else:
                availability = _validate_model_request(session, settings, mode)
            job = session.submit_task(settings)
            try:
                result = job.result(timeout=payload["timeout"])
            except TimeoutError:
                job.cancel()
                raise
            if not getattr(result, "success", False):
                raise RuntimeError("WanGP reported a failed generation.")
            files = [str(path) for path in (getattr(result, "generated_files", None) or [])]
            if not files:
                raise RuntimeError("WanGP completed without returning an output file.")
            response = {
                "ok": True,
                "model_type": model_type,
                "availability": availability,
                "files": files,
            }
            if video_info is not None:
                response["video_info"] = {
                    key: video_info[key]
                    for key in ("frames", "fps", "duration_seconds", "width", "height")
                }
    except Exception as exc:  # noqa: BLE001
        response = {
            "ok": False,
            "error": (
                "WanGP capability discovery failed. Check the installed WanGP runtime and model readiness."
                if payload.get("action") == "discover"
                else "WanGP rejected or could not complete this local media job. Check the selected model's downloaded weights and local runtime."
            ),
            "error_type": type(exc).__name__,
        }
    print(WORKER_MARKER + json.dumps(response, ensure_ascii=True, default=str))
    return 0 if response.get("ok") else 1


def _image_kind(path: Path) -> tuple[str, str] | None:
    try:
        with path.open("rb") as source:
            header = source.read(12)
    except OSError:
        return None
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        kind, suffix = "image/png", ".png"
    elif header.startswith(b"\xff\xd8\xff"):
        kind, suffix = "image/jpeg", ".jpg"
    elif header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        kind, suffix = "image/webp", ".webp"
    else:
        return None
    if path.suffix.lower() not in ({".jpg", ".jpeg"} if suffix == ".jpg" else {suffix}):
        return None
    return kind, suffix


def _validated_outputs(files: Any, stage: Path) -> list[tuple[Path, str, str]]:
    if not isinstance(files, list) or not 1 <= len(files) <= MAX_OUTPUTS:
        raise ValueError(f"WanGP returned an unexpected number of image files (limit {MAX_OUTPUTS}).")
    outputs = []
    for value in files:
        source = Path(value).resolve(strict=True)
        source.relative_to(stage)
        if not source.is_file() or source.stat().st_size <= 0 or source.stat().st_size > MAX_IMAGE_BYTES:
            raise ValueError("WanGP output is empty or exceeds the 25 MiB per-image limit.")
        mime = _image_kind(source)
        if mime is None:
            raise ValueError("WanGP output failed image MIME/signature validation.")
        outputs.append((source, mime[0], mime[1]))
    return outputs


def _video_kind(path: Path) -> tuple[str, str] | None:
    try:
        with path.open("rb") as source:
            header = source.read(12)
    except OSError:
        return None
    if path.suffix.lower() == ".mp4" and len(header) >= 8 and header[4:8] == b"ftyp":
        return "video/mp4", ".mp4"
    if path.suffix.lower() == ".webm" and header.startswith(b"\x1a\x45\xdf\xa3"):
        return "video/webm", ".webm"
    return None


def _probe_video(path: Path) -> dict[str, Any]:
    executable = shutil.which("ffprobe")
    if not executable:
        raise RuntimeError("ffprobe is required to validate generated video duration and dimensions; install FFmpeg.")
    try:
        result = subprocess.run(
            [
                executable,
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type,width,height,duration:format=duration",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("ffprobe timed out while validating the generated video.") from exc
    except OSError as exc:
        raise RuntimeError("Could not start ffprobe to validate the generated video.") from exc
    if result.returncode:
        raise ValueError("ffprobe could not read the generated video.")
    try:
        data = json.loads(result.stdout)
        video_stream = next(stream for stream in data["streams"] if stream.get("codec_type") == "video")
        duration_value = data.get("format", {}).get("duration") or video_stream.get("duration")
        duration = float(duration_value)
        width = int(video_stream["width"])
        height = int(video_stream["height"])
    except (KeyError, StopIteration, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError("ffprobe returned incomplete video stream metadata.") from exc
    if not math.isfinite(duration) or duration <= 0 or width <= 0 or height <= 0:
        raise ValueError("Generated video has invalid duration or dimensions.")
    return {"duration_seconds": duration, "width": width, "height": height}


def _ffprobe_available() -> bool:
    return bool(shutil.which("ffprobe"))


def _validated_videos(
    files: Any,
    stage: Path,
    *,
    max_bytes: int,
    max_seconds: float,
    max_pixels: int,
    frame_rate: float,
) -> list[tuple[Path, str, str, dict[str, Any]]]:
    if isinstance(frame_rate, bool) or not math.isfinite(frame_rate) or not 0 < frame_rate <= MAX_VIDEO_FPS:
        raise ValueError("WanGP did not return a valid video frame rate for output validation.")
    if not isinstance(files, list) or not 1 <= len(files) <= MAX_OUTPUTS:
        raise ValueError("WanGP returned an unexpected number of files for the single-video job.")
    video_paths = [value for value in files if isinstance(value, str) and Path(value).suffix.lower() in VIDEO_SUFFIXES]
    if len(video_paths) != 1:
        raise ValueError("WanGP must return exactly one MP4 or WebM clip for this job.")
    source = Path(video_paths[0]).resolve(strict=True)
    source.relative_to(stage.resolve(strict=True))
    if not source.is_file() or source.stat().st_size <= 0 or source.stat().st_size > max_bytes:
        raise ValueError(f"WanGP video output is empty or exceeds the {max_bytes // (1024 * 1024)} MiB limit.")
    mime = _video_kind(source)
    if mime is None:
        raise ValueError("WanGP output failed video MIME/signature validation.")
    media = _probe_video(source)
    tolerance = min(MAX_VIDEO_DURATION_TOLERANCE, 1 / frame_rate)
    if media["duration_seconds"] > max_seconds + tolerance:
        raise ValueError(
            f"Generated video is {media['duration_seconds']:.2f}s; the configured maximum is "
            f"{max_seconds:g}s plus mux tolerance."
        )
    if (
        media["width"] > MAX_VIDEO_SIDE
        or media["height"] > MAX_VIDEO_SIDE
        or media["width"] * media["height"] > max_pixels
    ):
        raise ValueError("Generated video dimensions exceed the configured resolution cap.")
    return [(source, mime[0], mime[1], media)]


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _input_images(value: Any, runtime: Path) -> list[Path]:
    found: dict[str, Path] = {}
    if isinstance(value, dict):
        values = value.values()
    elif isinstance(value, list):
        values = value
    else:
        values = []
    for item in values:
        if isinstance(item, (dict, list)):
            for path in _input_images(item, runtime):
                found[str(path)] = path
        elif isinstance(item, str) and Path(item).suffix.lower() in IMAGE_SUFFIXES:
            for base in (Path(item).expanduser(), runtime / item):
                try:
                    candidate = base.resolve(strict=True)
                except OSError:
                    continue
                if candidate.is_file() and candidate.suffix.lower() in IMAGE_SUFFIXES:
                    found[str(candidate)] = candidate
    return list(found.values())


def _input_videos(value: Any, runtime: Path) -> list[Path]:
    found: dict[str, Path] = {}
    if isinstance(value, dict):
        values = value.values()
    elif isinstance(value, list):
        values = value
    else:
        values = []
    for item in values:
        if isinstance(item, (dict, list)):
            for path in _input_videos(item, runtime):
                found[str(path)] = path
        elif isinstance(item, str) and Path(item).suffix.lower() in INPUT_VIDEO_SUFFIXES:
            for base in (Path(item).expanduser(), runtime / item):
                try:
                    candidate = base.resolve(strict=True)
                except OSError:
                    continue
                if candidate.is_file():
                    found[str(candidate)] = candidate
    return list(found.values())


def _safe_settings_provenance(settings: dict[str, Any]) -> dict[str, Any]:
    excluded = (
        "prompt",
        "token",
        "secret",
        "password",
        "credential",
        "apikey",
        "authorization",
        "auth",
        "path",
        "file",
        "image",
        "audio",
        "source",
        "output",
    )

    def clean(value: Any, key: str = "") -> Any:
        normalized = re.sub(r"[^a-z0-9]", "", key.lower())
        if any(part in normalized for part in excluded):
            return None
        if isinstance(value, dict):
            return {k: cleaned for k, v in value.items() if (cleaned := clean(v, str(k))) is not None}
        if isinstance(value, list):
            return [cleaned for item in value if (cleaned := clean(item, key)) is not None]
        if isinstance(value, (str, int, float, bool)):
            return value
        return None

    return clean(settings)


def _lock_path() -> Path:
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        base = Path(os.environ["LOCALAPPDATA"])
    else:
        base = Path.home() / ".cache"
    return base / "agent-video-toolkit" / "wan2gp.lock"


def _acquire_lock() -> tuple[int, Path]:
    path = _lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise RuntimeError("Another local WanGP job is already active. Wait for it to finish before retrying.") from exc
    os.write(descriptor, f"{os.getpid()}\n".encode("ascii"))
    return descriptor, path


def _append_manifest(project: Path, entries: list[dict[str, Any]]) -> None:
    manifest_path = project / "artifacts" / "asset_manifest.json"
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("Existing artifacts/asset_manifest.json is unreadable; refusing to overwrite it.") from exc
        if not isinstance(manifest, dict) or not isinstance(manifest.get("assets"), list):
            raise ValueError("Existing asset manifest has an invalid shape; refusing to overwrite it.")
    else:
        manifest = {"assets": []}
    manifest["assets"].extend(entries)
    from lib.production.validate_artifacts import validate_asset_manifest

    errors = validate_asset_manifest(manifest, project)
    if errors:
        raise ValueError("Generated asset manifest failed validation: " + "; ".join(errors))
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = manifest_path.with_name(f".{manifest_path.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, manifest_path)
    finally:
        temporary.unlink(missing_ok=True)


def _confirm(message: str) -> bool:
    if not sys.stdin.isatty():
        raise RuntimeError("This operation needs an interactive Cursor terminal confirmation; non-interactive execution is refused.")
    try:
        answer = input(message + " [y/N] ").strip().lower()
    except EOFError:
        return False
    return answer in {"y", "yes"}


def _doctor(args: argparse.Namespace) -> int:
    runtime, python, errors = resolve_runtime(args.runtime_root, args.python)
    gpu = _gpu_status()
    try:
        video_gpu_preflight = {
            "available": True,
            "primary_gpu": _video_gpu_preflight(
                gpu,
                MIN_VIDEO_TOTAL_VRAM_GB,
                MIN_VIDEO_FREE_VRAM_GB,
            ),
        }
    except RuntimeError as exc:
        video_gpu_preflight = {"available": False, "detail": str(exc)}
    report: dict[str, Any] = {
        "configured_path": str(runtime) if runtime else None,
        "python": str(python) if python else None,
        "gpu": gpu,
        "video_gpu_preflight": video_gpu_preflight,
        "gpu_jobs": _gpu_python_jobs(),
        "runtime": _torch_status(python, runtime) if python and python.is_file() else {"available": False},
        "ffprobe_available": _ffprobe_available(),
        "errors": errors,
        "models": None,
        "note": "GPU model names and VRAM are observations, not compatibility guarantees.",
    }
    if args.discover:
        if errors:
            report["errors"].append("Configure a valid WanGP root and Python before model discovery.")
        elif not _confirm("WanGP's documented API initializes its runtime for model discovery. Continue?"):
            report["errors"].append("Runtime discovery was not confirmed.")
        else:
            try:
                discovered = _worker_call(
                    python,
                    runtime,
                    {"action": "discover", "runtime": str(runtime), "output_dir": None},
                    args.timeout,
                )
                report["models"] = discovered.get("models", [])
            except (RuntimeError, TimeoutError) as exc:
                report["errors"].append(str(exc))
    report["ok"] = (
        not report["errors"]
        and bool(report["gpu"].get("available"))
        and bool(report["gpu_jobs"].get("available"))
        and not report["gpu_jobs"].get("active_python_jobs")
        and bool(report["runtime"].get("available"))
    )
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else _format_doctor(report))
    return 0 if report["ok"] else 1


def _format_doctor(report: dict[str, Any]) -> str:
    lines = ["WanGP local media provider"]
    lines.append(f"  Path: {report['configured_path'] or 'not configured'}")
    lines.append(f"  Python: {report['python'] or 'not found'}")
    lines.append(f"  NVIDIA driver/GPU: {report['gpu']['detail']}")
    devices = report["gpu"].get("device_memory") or []
    if devices:
        primary = devices[0]
        lines.append(
            f"  Primary GPU memory: {primary['memory_total_mib'] / 1024:.1f} GiB total, "
            f"{primary['memory_free_mib'] / 1024:.1f} GiB free"
        )
    lines.append(f"  Video VRAM preflight: {report['video_gpu_preflight'].get('detail', 'passes default VRAM floors')}")
    lines.append(f"  GPU job check: {report['gpu_jobs']['detail']}")
    lines.append(f"  WanGP PyTorch/CUDA: {report['runtime'].get('detail', 'available' if report['runtime'].get('available') else 'unavailable')}")
    lines.append(f"  Video validation (ffprobe): {'available' if report['ffprobe_available'] else 'not found'}")
    if report["models"] is not None:
        lines.append(f"  Models discovered: {len(report['models'])}")
        for model in report["models"]:
            modes = ", ".join(model.get("modes") or []) or "no supported image/video mode"
            availability = json.dumps(model.get("availability"), ensure_ascii=False, sort_keys=True)
            video_info = ""
            if "t2v" in (model.get("modes") or []) or "i2v" in (model.get("modes") or []):
                video_info = (
                    f"; fps: {model.get('fps', 'unknown')}; frames: "
                    f"{model.get('frames_minimum', 'unknown')}..{model.get('frames_maximum', 'unknown')}"
                )
            lines.append(f"    {model.get('model_type')}: {modes}; availability: {availability}{video_info}")
    lines.extend(f"  ERROR: {error}" for error in report["errors"])
    if not report["models"]:
        lines.append("  Model capabilities and weights have not been discovered.")
    return "\n".join(lines)


def _generate(args: argparse.Namespace) -> int:
    runtime, python, errors = resolve_runtime(args.runtime_root, args.python)
    if errors:
        raise ValueError(" ".join(errors))
    if args.timeout < 1 or args.timeout > MAX_TIMEOUT:
        raise ValueError(f"Timeout must be between 1 and {MAX_TIMEOUT} seconds.")
    if args.mode not in {"t2i", "i2i", "t2v", "i2v"}:
        raise ValueError("Mode must be t2i, i2i, t2v, or i2v.")
    is_video = args.mode in {"t2v", "i2v"}
    if is_video:
        if not _ffprobe_available():
            raise RuntimeError("ffprobe is required to validate generated video duration and dimensions; install FFmpeg.")
        if not math.isfinite(args.max_video_seconds) or not 0 < args.max_video_seconds <= MAX_VIDEO_SECONDS:
            raise ValueError(f"Maximum video duration must be above zero and no more than {MAX_VIDEO_SECONDS:g}s.")
        if not 1 <= args.max_video_pixels <= MAX_VIDEO_PIXELS:
            raise ValueError(f"Video pixel cap must be between 1 and {MAX_VIDEO_PIXELS}.")
        if not math.isfinite(args.min_total_vram_gb) or args.min_total_vram_gb < MIN_VIDEO_TOTAL_VRAM_GB:
            raise ValueError(f"Minimum total VRAM cannot be below {MIN_VIDEO_TOTAL_VRAM_GB:g} GiB.")
        if not math.isfinite(args.min_free_vram_gb) or args.min_free_vram_gb < MIN_VIDEO_FREE_VRAM_GB:
            raise ValueError(f"Minimum free VRAM cannot be below {MIN_VIDEO_FREE_VRAM_GB:g} GiB.")
        if args.min_free_vram_gb > args.min_total_vram_gb:
            raise ValueError("Minimum free VRAM cannot exceed minimum total VRAM.")
    settings_path = Path(args.settings)
    settings = _load_settings(settings_path)
    input_images = _input_images(settings, runtime)
    input_videos = _input_videos(settings, runtime) if is_video else []
    if args.mode in {"i2i", "i2v"} and not input_images:
        raise ValueError(f"{args.mode.upper()} requires an existing image path in the unmodified WanGP-exported settings.")
    if args.mode in {"t2i", "t2v"} and input_images:
        raise ValueError(f"{args.mode.upper()} settings include a local image input; select the image-conditioned mode or export text-only settings.")
    if input_videos:
        raise ValueError("This provider supports T2V and I2V only; video-source inputs are refused.")
    for image in input_images:
        if image.stat().st_size <= 0 or image.stat().st_size > MAX_IMAGE_BYTES or _image_kind(image) is None:
            raise ValueError("Each image input must be a valid PNG, JPEG, or WebP no larger than 25 MiB.")
    gpu = _gpu_status()
    if not gpu.get("available"):
        raise RuntimeError(gpu["detail"])
    if is_video:
        _video_gpu_preflight(gpu, args.min_total_vram_gb, args.min_free_vram_gb)
    gpu_jobs = _gpu_python_jobs()
    if not gpu_jobs.get("available"):
        raise RuntimeError(gpu_jobs["detail"])
    if gpu_jobs.get("active_python_jobs"):
        raise RuntimeError("Another Python/WanGP compute process is using the GPU. Wait for it to finish before retrying.")
    runtime_status = _torch_status(python, runtime)
    if not runtime_status.get("available"):
        raise RuntimeError(runtime_status.get("detail", "WanGP PyTorch/CUDA runtime is unavailable."))
    project, _ = _safe_resolve(Path(args.project))

    job_id = uuid.uuid4().hex
    print(f"Provider: local WanGP; mode: {args.mode}; model: {settings['model_type']}")
    print(f"Resolution: {settings['resolution']}; output: {project / 'generated-assets'}; timeout: {args.timeout}s")
    if is_video:
        print(
            f"Video caps: {args.max_video_seconds:g}s, {MAX_VIDEO_FRAMES} frames, "
            f"{args.max_video_pixels} pixels, {MAX_VIDEO_BYTES // (1024 * 1024)} MiB."
        )
    print("No cloud provider or fallback will be used.")
    job_kind = "video clip" if is_video else "image"
    if not _confirm(f"This will initialize WanGP and run one local GPU {job_kind} job. Start it now?"):
        print("Cancelled; no job was submitted.")
        return 2

    settings_digest = hashlib.sha256(
        json.dumps(settings, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    source_images = [
        {"filename": path.name, "sha256": _hash_file(path)}
        for path in input_images
    ]
    descriptor, lock = _acquire_lock()
    stage: Path | None = None
    created: list[Path] = []
    try:
        if is_video:
            latest_jobs = _gpu_python_jobs()
            if not latest_jobs.get("available"):
                raise RuntimeError(latest_jobs["detail"])
            if latest_jobs.get("active_python_jobs"):
                raise RuntimeError("Another Python/WanGP compute process started while awaiting confirmation.")
            _video_gpu_preflight(_gpu_status(), args.min_total_vram_gb, args.min_free_vram_gb)
        project, generated = _safe_resolve(project, create=True)
        stage = Path(tempfile.mkdtemp(prefix=".wan2gp-", dir=generated)).resolve()
        response = _worker_call(
            python,
            runtime,
            {
                "action": "generate",
                "runtime": str(runtime),
                "output_dir": str(stage),
                "settings": settings,
                "mode": args.mode,
                "timeout": args.timeout,
                "max_video_seconds": args.max_video_seconds,
                "max_video_pixels": args.max_video_pixels,
            },
            args.timeout + 120,
        )
        if is_video:
            video_info = response.get("video_info")
            if (
                not isinstance(video_info, dict)
                or isinstance(video_info.get("fps"), bool)
                or not isinstance(video_info.get("fps"), (int, float))
                or not math.isfinite(video_info["fps"])
            ):
                raise ValueError("WanGP did not return video frame-rate metadata for output validation.")
            files = _validated_videos(
                response.get("files"),
                stage,
                max_bytes=MAX_VIDEO_BYTES,
                max_seconds=args.max_video_seconds,
                max_pixels=args.max_video_pixels,
                frame_rate=float(video_info["fps"]),
            )
        else:
            files = _validated_outputs(response.get("files"), stage)
        if any(
            _hash_file(path) != source["sha256"]
            for path, source in zip(input_images, source_images)
        ):
            raise ValueError("An input image changed while the job was running; outputs were discarded.")
        now = dt.datetime.now(dt.timezone.utc).date().isoformat()
        entries = []
        for output in files:
            if is_video:
                source, mime_type, suffix, media = output
            else:
                source, mime_type, suffix = output
                media = None
            asset_id = f"wan2gp-{uuid.uuid4().hex}"
            filename = asset_id + suffix
            destination = generated / filename
            shutil.copyfile(source, destination)
            created.append(destination)
            size_bytes = destination.stat().st_size
            if is_video:
                if size_bytes <= 0 or size_bytes > MAX_VIDEO_BYTES or _video_kind(destination) != (mime_type, suffix):
                    raise ValueError("Copied output failed its size or video signature recheck.")
            elif size_bytes <= 0 or size_bytes > MAX_IMAGE_BYTES or _image_kind(destination) != (mime_type, suffix):
                raise ValueError("Copied output failed its size or image signature recheck.")
            entry = {
                "id": asset_id,
                "filename": filename,
                "path": f"generated-assets/{filename}",
                "role": "generated-video-candidate" if is_video else "generated-image-candidate",
                "source": "generated",
                "license": "unknown",
                "license_status": "unverified",
                "status": "present",
                "approval": {"status": "pending"},
                "provider": "WanGP",
                "model": settings["model_type"],
                "job_id": job_id,
                "mode": args.mode,
                "mime_type": mime_type,
                "size_bytes": size_bytes,
                "sha256": _hash_file(destination),
                "settings": _safe_settings_provenance(settings),
                "settings_sha256": settings_digest,
                "prompt_sha256": hashlib.sha256(settings["prompt"].encode("utf-8")).hexdigest(),
                "source_images": source_images,
                "job_date": now,
            }
            if media is not None:
                entry.update(
                    {
                        "duration_seconds": media["duration_seconds"],
                        "width": media["width"],
                        "height": media["height"],
                    }
                )
            entries.append(entry)
        _append_manifest(project, entries)
        for entry in entries:
            print(f"Candidate saved: {entry['path']} ({entry['mime_type']}, {entry['size_bytes']} bytes)")
        print(f"Approval remains pending in artifacts/asset_manifest.json; job {job_id}.")
        return 0
    except Exception:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    finally:
        if stage is not None:
            shutil.rmtree(stage, ignore_errors=True)
        os.close(descriptor)
        lock.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if argv == ["--runtime-worker"]:
        return _worker_main()
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    doctor = subparsers.add_parser("doctor", help="Check GPU/runtime and optionally discover installed image/video models.")
    doctor.add_argument("--runtime-root", help="WanGP installation directory (or WANGP_ROOT).")
    doctor.add_argument("--python", help="WanGP Python interpreter (or WANGP_PYTHON).")
    doctor.add_argument("--discover", action="store_true", help="Interactively initialize WanGP and query installed image models.")
    doctor.add_argument("--timeout", type=int, default=300)
    doctor.add_argument("--json", action="store_true")
    generate = subparsers.add_parser("generate", help="Run one confirmed T2I/I2I/T2V/I2V job from WanGP-exported settings.")
    generate.add_argument("--project", required=True, help="Existing project directory; outputs go only to generated-assets/.")
    generate.add_argument("--settings", required=True, help="Single JSON file created by WanGP's Export Settings.")
    generate.add_argument("--mode", required=True, choices=("t2i", "i2i", "t2v", "i2v"))
    generate.add_argument("--runtime-root", help="WanGP installation directory (or WANGP_ROOT).")
    generate.add_argument("--python", help="WanGP Python interpreter (or WANGP_PYTHON).")
    generate.add_argument("--timeout", type=int, default=900, help=f"Generation timeout in seconds (maximum {MAX_TIMEOUT}).")
    generate.add_argument("--max-video-seconds", type=float, default=MAX_VIDEO_SECONDS)
    generate.add_argument("--max-video-pixels", type=int, default=MAX_VIDEO_PIXELS)
    generate.add_argument("--min-total-vram-gb", type=float, default=MIN_VIDEO_TOTAL_VRAM_GB)
    generate.add_argument("--min-free-vram-gb", type=float, default=MIN_VIDEO_FREE_VRAM_GB)
    args = parser.parse_args(argv)
    try:
        if args.command == "doctor":
            return _doctor(args)
        return _generate(args)
    except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
