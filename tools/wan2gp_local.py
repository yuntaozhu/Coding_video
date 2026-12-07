#!/usr/bin/env python3
"""Local WanGP image generation for Cursor projects.

WanGP stays optional. The runtime is queried through its documented Python API;
settings must come from WanGP's own Export Settings action.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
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
MAX_OUTPUTS = 4
MAX_PIXELS = 1_048_576
MAX_SIDE = 2048
MAX_TIMEOUT = 3600
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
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
    return {
        "available": bool(devices),
        "devices": devices,
        "detail": "GPU information is reported from the installed driver; it does not imply model compatibility.",
    }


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
    models = session.list_model_metadata(main_output="image", include_availability=True)
    return [item for item in models if isinstance(item, dict)]


def _model_metadata(record: dict[str, Any]) -> dict[str, Any]:
    nested = record.get("metadata")
    return nested if isinstance(nested, dict) else record


def _modes(record: dict[str, Any]) -> list[str]:
    meta = _model_metadata(record)
    outputs = meta.get("main_output", [])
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
    return modes


def _discover_models(session: Any) -> list[dict[str, Any]]:
    discovered = []
    for item in _metadata_list(session):
        meta = _model_metadata(item)
        availability = meta.get("availability", item.get("availability"))
        model_type = item.get("model_type") or meta.get("model_type")
        if availability is None and model_type:
            availability = session.get_model_availability(model_type)
        discovered.append(
            {
                "model_type": model_type,
                "name": item.get("name") or meta.get("name"),
                "modes": _modes(item),
                "availability": _availability_summary(availability),
            }
        )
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
    query = session.list_model_metadata(
        model_type=model_type,
        main_output="image",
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
        raise ValueError("Selected model does not advertise this image mode and resolution.")
    return session.get_model_availability(model_type)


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
                raise RuntimeError("WanGP completed without returning an image file.")
            response = {
                "ok": True,
                "model_type": model_type,
                "availability": availability,
                "files": files,
            }
    except Exception as exc:  # noqa: BLE001
        response = {
            "ok": False,
            "error": (
                "WanGP capability discovery failed. Check the installed WanGP runtime and model readiness."
                if payload.get("action") == "discover"
                else "WanGP rejected or could not complete this image job. Check the selected model's downloaded weights and local runtime."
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
        "video",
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
    report: dict[str, Any] = {
        "configured_path": str(runtime) if runtime else None,
        "python": str(python) if python else None,
        "gpu": _gpu_status(),
        "gpu_jobs": _gpu_python_jobs(),
        "runtime": _torch_status(python, runtime) if python and python.is_file() else {"available": False},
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
    lines = ["WanGP local image provider"]
    lines.append(f"  Path: {report['configured_path'] or 'not configured'}")
    lines.append(f"  Python: {report['python'] or 'not found'}")
    lines.append(f"  NVIDIA driver/GPU: {report['gpu']['detail']}")
    lines.append(f"  GPU job check: {report['gpu_jobs']['detail']}")
    lines.append(f"  WanGP PyTorch/CUDA: {report['runtime'].get('detail', 'available' if report['runtime'].get('available') else 'unavailable')}")
    if report["models"] is not None:
        lines.append(f"  Image models discovered: {len(report['models'])}")
        for model in report["models"]:
            modes = ", ".join(model.get("modes") or []) or "no supported text/image mode"
            availability = json.dumps(model.get("availability"), ensure_ascii=False, sort_keys=True)
            lines.append(f"    {model.get('model_type')}: {modes}; availability: {availability}")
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
    if args.mode not in {"t2i", "i2i"}:
        raise ValueError("Mode must be t2i or i2i.")
    settings_path = Path(args.settings)
    settings = _load_settings(settings_path)
    input_images = _input_images(settings, runtime)
    if args.mode == "i2i" and not input_images:
        raise ValueError("I2I requires an existing image path in the unmodified WanGP-exported settings.")
    if args.mode == "t2i" and input_images:
        raise ValueError("T2I settings include a local image input; select i2i or export text-only settings.")
    for image in input_images:
        if image.stat().st_size <= 0 or image.stat().st_size > MAX_IMAGE_BYTES or _image_kind(image) is None:
            raise ValueError("Each I2I source must be a valid PNG, JPEG, or WebP no larger than 25 MiB.")
    gpu = _gpu_status()
    if not gpu.get("available"):
        raise RuntimeError(gpu["detail"])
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
    print("No cloud provider or fallback will be used.")
    if not _confirm("This will initialize WanGP and run one local GPU image job. Start it now?"):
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
            },
            args.timeout + 120,
        )
        files = _validated_outputs(response.get("files"), stage)
        if any(
            _hash_file(path) != source["sha256"]
            for path, source in zip(input_images, source_images)
        ):
            raise ValueError("An I2I source changed while the job was running; outputs were discarded.")
        now = dt.datetime.now(dt.timezone.utc).date().isoformat()
        entries = []
        for source, mime_type, suffix in files:
            asset_id = f"wan2gp-{uuid.uuid4().hex}"
            filename = asset_id + suffix
            destination = generated / filename
            shutil.copyfile(source, destination)
            created.append(destination)
            size_bytes = destination.stat().st_size
            if (
                size_bytes <= 0
                or size_bytes > MAX_IMAGE_BYTES
                or _image_kind(destination) != (mime_type, suffix)
            ):
                raise ValueError("Copied output failed its size or image signature recheck.")
            entries.append(
                {
                    "id": asset_id,
                    "filename": filename,
                    "path": f"generated-assets/{filename}",
                    "role": "generated-image-candidate",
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
            )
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
    doctor = subparsers.add_parser("doctor", help="Check GPU/runtime and optionally discover installed image models.")
    doctor.add_argument("--runtime-root", help="WanGP installation directory (or WANGP_ROOT).")
    doctor.add_argument("--python", help="WanGP Python interpreter (or WANGP_PYTHON).")
    doctor.add_argument("--discover", action="store_true", help="Interactively initialize WanGP and query installed image models.")
    doctor.add_argument("--timeout", type=int, default=300)
    doctor.add_argument("--json", action="store_true")
    generate = subparsers.add_parser("generate", help="Run one confirmed T2I/I2I job from WanGP-exported settings.")
    generate.add_argument("--project", required=True, help="Existing project directory; outputs go only to generated-assets/.")
    generate.add_argument("--settings", required=True, help="Single JSON file created by WanGP's Export Settings.")
    generate.add_argument("--mode", required=True, choices=("t2i", "i2i"))
    generate.add_argument("--runtime-root", help="WanGP installation directory (or WANGP_ROOT).")
    generate.add_argument("--python", help="WanGP Python interpreter (or WANGP_PYTHON).")
    generate.add_argument("--timeout", type=int, default=900, help=f"Generation timeout in seconds (maximum {MAX_TIMEOUT}).")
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
