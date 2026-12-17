#!/usr/bin/env python3
"""Generate or edit one image through MuAPI with explicit local approval.

The CLI is intentionally interactive. It asks before sending the prompt or a
reference image for a cost quote, then asks again before submitting generation.
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import math
import os
import re
import socket
import sys
import tempfile
import time
import uuid
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Protocol
from urllib.parse import quote, urljoin, urlsplit

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lib.production.validate_artifacts import validate_asset_manifest as _validate_manifest  # noqa: E402

API_BASE = "https://api.muapi.ai/api/v1"
MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
MAX_LIPSYNC_VIDEO_BYTES = 250 * 1024 * 1024
MAX_LIPSYNC_AUDIO_BYTES = 50 * 1024 * 1024
TIMEOUT = (10, 60)
POLL_INTERVAL_SECONDS = 2
MAX_POLL_SECONDS = 600
CAPABILITIES = {
    "text-to-image": {"model": "flux-dev-image"},
    "image-to-image": {"model": "flux-kontext-dev-i2i"},
    "lip-sync": {"model": "sync-lipsync"},
}
IMAGE_TYPES = {
    "image/png": ("PNG", ".png"),
    "image/jpeg": ("JPEG", ".jpg"),
    "image/webp": ("WEBP", ".webp"),
}
REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9._-]{1,200}\Z")


def _valid_request_id(value: str) -> bool:
    return bool(REQUEST_ID_PATTERN.fullmatch(value)) and set(value) != {"."}


class MediaProviderError(RuntimeError):
    def __init__(self, message: str, *, outcome_unknown: bool = False):
        super().__init__(message)
        self.outcome_unknown = outcome_unknown


class ImageProvider(Protocol):
    def upload_reference(self, path: Path) -> str: ...
    def upload_media(self, path: Path) -> str: ...

    def estimate(self, model: str, payload: dict[str, Any]) -> tuple[float, str]: ...

    def submit(self, model: str, payload: dict[str, Any]) -> str: ...

    def result(self, request_id: str) -> dict[str, Any]: ...


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _is_inside(root: Path, candidate: Path) -> bool:
    try:
        candidate.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    return True


def _project_path(value: str | Path) -> Path:
    project = Path(value).expanduser().resolve()
    if not project.is_dir():
        raise ValueError(f"project directory does not exist: {project}")
    return project


def _safe_project_path(project: Path, relative: str) -> Path:
    candidate = project / relative
    if not _is_inside(project, candidate):
        raise ValueError(f"path must resolve inside the project: {relative}")
    return candidate


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validate_local_image(path: Path, project: Path) -> tuple[str, dict[str, int]]:
    if not _is_inside(project, path):
        raise ValueError("reference image must resolve inside the project")
    if not path.is_file():
        raise ValueError(f"reference image is not a file: {path.name}")
    size = path.stat().st_size
    if size <= 0 or size > MAX_IMAGE_BYTES:
        raise ValueError(f"reference image must be between 1 byte and {MAX_IMAGE_BYTES} bytes")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as image:
                if image.format not in {"PNG", "JPEG", "WEBP"}:
                    raise ValueError("reference image must be PNG, JPEG, or WEBP")
                width, height = image.size
                if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
                    raise ValueError("reference image dimensions exceed the supported limit")
                image.verify()
                mime = Image.MIME[image.format]
    except (
        OSError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        raise ValueError("reference image bytes are invalid or unsafe") from exc
    return mime, {"bytes": size, "width": width, "height": height}


def configured_cost_cap(value: str | None = None) -> float:
    raw = value if value is not None else os.environ.get("MEDIA_PROVIDER_MAX_USD")
    if raw is None:
        raise ValueError("set MEDIA_PROVIDER_MAX_USD to a hard per-job USD ceiling")
    try:
        cap = float(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("MEDIA_PROVIDER_MAX_USD must be a positive number") from exc
    if not math.isfinite(cap) or cap <= 0:
        raise ValueError("MEDIA_PROVIDER_MAX_USD must be a finite positive number")
    return cap


def _validated_quote(cost: Any, currency: Any) -> float:
    if (
        isinstance(cost, bool)
        or not isinstance(cost, (int, float))
        or not math.isfinite(float(cost))
        or cost < 0
    ):
        raise MediaProviderError("MuAPI cost quote was missing a valid non-negative amount")
    if not isinstance(currency, str) or currency.strip().upper() != "USD":
        raise MediaProviderError(f"MuAPI quote currency {currency!r} is not USD")
    return float(cost)


def trusted_output_hosts(value: str | None = None) -> set[str]:
    raw = value if value is not None else os.environ.get("MEDIA_PROVIDER_MUAPI_OUTPUT_HOSTS", "")
    hosts = {"api.muapi.ai"}
    for item in raw.split(","):
        host = item.strip().lower().rstrip(".")
        if not host:
            continue
        if "://" in host or "/" in host or ":" in host or "*" in host:
            raise ValueError("output host entries must be exact hostnames without schemes or wildcards")
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise ValueError("output host entries must be DNS hostnames, not IP addresses")
        if not re.fullmatch(r"(?=.{1,253}\Z)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)(?:\.(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?))*", host):
            raise ValueError(f"invalid output hostname: {host!r}")
        if (
            "." not in host
            or host == "localhost"
            or host.endswith((".localhost", ".local", ".internal", ".lan", ".home", ".private"))
        ):
            raise ValueError("output host entries cannot be local or internal names")
        hosts.add(host)
    return hosts


def _validate_https_url(url: str, allowed_hosts: set[str]) -> str:
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port
    except ValueError as exc:
        raise MediaProviderError("provider returned an invalid URL") from exc
    if (
        parsed.scheme.lower() != "https"
        or not host
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 443)
        or host not in allowed_hosts
        or not parsed.path
        or host == "localhost"
        or "." not in host
        or host.endswith((".localhost", ".local", ".internal", ".lan", ".home", ".private"))
    ):
        raise MediaProviderError("provider URL is not HTTPS on an explicitly trusted host")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise MediaProviderError("provider URL must use a trusted DNS hostname")
    return url


class MuApiProvider:
    """Small adapter for the documented MuAPI image task endpoints."""

    def __init__(self, api_key: str, session: Any = requests):
        if not api_key or not api_key.strip():
            raise ValueError("set MUAPI_API_KEY in the process environment")
        self._api_key = api_key.strip()
        self._session = session

    def _json_request(
        self,
        method: str,
        endpoint: str,
        *,
        payload: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], Any]:
        headers = {"x-api-key": self._api_key}
        if files is None:
            headers["Content-Type"] = "application/json"
        url = f"{API_BASE}/{endpoint.lstrip('/')}"
        try:
            response = self._session.request(
                method,
                url,
                headers=headers,
                json=payload if files is None else None,
                files=files,
                timeout=TIMEOUT,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise MediaProviderError(
                "MuAPI request failed before a response was received",
                outcome_unknown=method == "POST",
            ) from exc
        if not 200 <= response.status_code < 300:
            raise MediaProviderError(
                f"MuAPI returned HTTP {response.status_code}",
                outcome_unknown=method == "POST" and response.status_code >= 500,
            )
        try:
            data = response.json()
        except (ValueError, json.JSONDecodeError) as exc:
            raise MediaProviderError("MuAPI returned invalid JSON") from exc
        if not isinstance(data, dict):
            raise MediaProviderError("MuAPI returned a non-object JSON response")
        return data, response

    def upload_reference(self, path: Path) -> str:
        try:
            with Image.open(path) as image:
                mime_type = Image.MIME[image.format]
            with path.open("rb") as image_file:
                result, _ = self._json_request(
                    "POST",
                    "upload_file",
                    files={"file": (path.name, image_file, mime_type)},
                )
        except OSError as exc:
            raise MediaProviderError("could not read the reference image") from exc
        url = result.get("url") or result.get("file_url")
        if not url and isinstance(result.get("output"), list) and result["output"]:
            first = result["output"][0]
            url = first.get("url") if isinstance(first, dict) else first
        if not isinstance(url, str):
            raise MediaProviderError("MuAPI upload response did not contain a hosted URL")
        return url

    def upload_media(self, path: Path) -> str:
        mime_type = {
            ".mp4": "video/mp4",
            ".mp3": "audio/mpeg",
            ".wav": "audio/wav",
            ".m4a": "audio/mp4",
        }.get(path.suffix.lower())
        if not mime_type:
            raise ValueError("unsupported lip-sync media format")
        try:
            with path.open("rb") as media_file:
                result, _ = self._json_request(
                    "POST",
                    "upload_file",
                    files={"file": (path.name, media_file, mime_type)},
                )
        except OSError as exc:
            raise MediaProviderError("could not read the lip-sync source media") from exc
        url = result.get("url") or result.get("file_url")
        if not url and isinstance(result.get("output"), list) and result["output"]:
            first = result["output"][0]
            url = first.get("url") if isinstance(first, dict) else first
        if not isinstance(url, str):
            raise MediaProviderError("MuAPI upload response did not contain a hosted URL")
        return url

    def estimate(self, model: str, payload: dict[str, Any]) -> tuple[float, str]:
        if model not in {item["model"] for item in CAPABILITIES.values()}:
            raise ValueError("model is not in the curated media capability contract")
        model_path = quote(model, safe="")
        result, _ = self._json_request(
            "POST", f"models/{model_path}/estimate-cost", payload=payload
        )
        cost = result.get("cost")
        currency = result.get("currency")
        if (
            isinstance(cost, bool)
            or not isinstance(cost, (int, float))
            or not math.isfinite(float(cost))
            or cost < 0
            or not isinstance(currency, str)
            or not re.fullmatch(r"[A-Za-z]{3}", currency.strip())
        ):
            raise MediaProviderError("MuAPI cost quote was missing a valid cost or currency")
        return float(cost), currency.strip().upper()

    def submit(self, model: str, payload: dict[str, Any]) -> str:
        if model not in {item["model"] for item in CAPABILITIES.values()}:
            raise ValueError("model is not in the curated media capability contract")
        result, _ = self._json_request("POST", quote(model, safe=""), payload=payload)
        request_id = result.get("request_id") or result.get("id")
        if not isinstance(request_id, str) or not _valid_request_id(request_id):
            raise MediaProviderError(
                "MuAPI submission returned no valid request id",
                outcome_unknown=True,
            )
        return request_id

    def result(self, request_id: str) -> dict[str, Any]:
        if not _valid_request_id(request_id):
            raise ValueError("invalid MuAPI request id")
        result, _ = self._json_request(
            "GET", f"predictions/{quote(request_id, safe='')}/result"
        )
        return result


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not _is_inside(path.parents[1], path):
        raise ValueError("job state path resolves outside the project")
    temp_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=path.parent, prefix=".media-job-", suffix=".tmp",
            delete=False,
        ) as temp:
            temp_name = temp.name
            json.dump(value, temp, ensure_ascii=False, indent=2)
            temp.write("\n")
        os.replace(temp_name, path)
    finally:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)


def _job_path(project: Path, job_id: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}", job_id):
        raise ValueError("job id must be a 32-character lowercase hexadecimal id")
    return _safe_project_path(project, f"artifacts/media_provider_jobs/{job_id}.json")


def _save_job(project: Path, job: dict[str, Any]) -> None:
    job["updated_at"] = _utc_now()
    _atomic_json(_job_path(project, job["id"]), job)


def _transition(project: Path, job: dict[str, Any], phase: str, **fields: Any) -> None:
    job.update(fields)
    job["phase"] = phase
    job.setdefault("events", []).append({"phase": phase, "at": _utc_now()})
    _save_job(project, job)


def load_job(project: Path, job_id: str) -> dict[str, Any]:
    path = _job_path(project, job_id)
    try:
        job = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"job not found: {job_id}") from exc
    if not isinstance(job, dict) or job.get("id") != job_id:
        raise ValueError("job state is malformed")
    return job


def _human_confirmation(action: str, detail: str, expected: str) -> bool:
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise MediaProviderError(
            "human approval requires an interactive terminal; MCP or non-interactive calls cannot submit"
        )
    print(detail, file=sys.stderr)
    print(f"To confirm, type exactly: {expected}", file=sys.stderr)
    answer = input(f"{action}> ").strip()
    return answer == expected


def build_payload(
    operation: str,
    prompt: str,
    *,
    reference_url: str | None = None,
    width: int = 1024,
    height: int = 1024,
    aspect_ratio: str = "1:1",
) -> tuple[str, dict[str, Any]]:
    if operation not in CAPABILITIES:
        raise ValueError(f"unsupported operation: {operation}")
    if not prompt or not prompt.strip():
        raise ValueError("prompt must not be empty")
    model = CAPABILITIES[operation]["model"]
    if operation == "text-to-image":
        if reference_url:
            raise ValueError("text-to-image does not accept a reference image")
        if not (256 <= width <= 4096 and 256 <= height <= 4096):
            raise ValueError("width and height must each be between 256 and 4096")
        if width * height > 16_000_000:
            raise ValueError("requested image dimensions exceed the supported pixel limit")
        payload = {
            "prompt": prompt.strip(),
            "num_images": 1,
            "width": width,
            "height": height,
        }
    else:
        if not reference_url:
            raise ValueError("image-to-image requires a reference image")
        if not re.fullmatch(r"\d{1,4}:\d{1,4}", aspect_ratio):
            raise ValueError("aspect ratio must use WIDTH:HEIGHT notation")
        if any(int(part) <= 0 for part in aspect_ratio.split(":")):
            raise ValueError("aspect ratio dimensions must be positive")
        payload = {
            "prompt": prompt.strip(),
            "num_images": 1,
            "aspect_ratio": aspect_ratio,
            "images_list": [reference_url],
        }
    return model, payload


def _validate_lipsync_media(project: Path, path: Path, kind: str) -> dict[str, Any]:
    resolved = path if path.is_absolute() else project / path
    resolved = resolved.resolve()
    if not _is_inside(project, resolved):
        raise ValueError(f"{kind} source must resolve inside the project")
    if not resolved.is_file():
        raise ValueError(f"{kind} source is not a file: {resolved.name}")
    size = resolved.stat().st_size
    suffix = resolved.suffix.lower()
    if kind == "video":
        if suffix != ".mp4" or size <= 0 or size > MAX_LIPSYNC_VIDEO_BYTES:
            raise ValueError("video source must be MP4 and no larger than 250 MiB")
        mime_type = "video/mp4"
        with resolved.open("rb") as source:
            head = source.read(32)
        if b"ftyp" not in head:
            raise ValueError("video source bytes are not a recognized MP4 file")
    else:
        allowed = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4"}
        if suffix not in allowed or size <= 0 or size > MAX_LIPSYNC_AUDIO_BYTES:
            raise ValueError("audio source must be MP3, WAV, or M4A and no larger than 50 MiB")
        mime_type = allowed[suffix]
    return {
        "path": resolved.relative_to(project).as_posix(),
        "sha256": _sha256_file(resolved),
        "bytes": size,
        "mime_type": mime_type,
    }


def build_lipsync_payload(video_url: str, audio_url: str) -> tuple[str, dict[str, Any]]:
    if not isinstance(video_url, str) or not video_url.strip():
        raise ValueError("lip-sync video URL is required")
    if not isinstance(audio_url, str) or not audio_url.strip():
        raise ValueError("lip-sync audio URL is required")
    return "sync-lipsync", {
        "video_url": video_url.strip(),
        "audio_url": audio_url.strip(),
    }


def _output_url(result: dict[str, Any]) -> str:
    outputs = result.get("outputs")
    if isinstance(outputs, list) and outputs:
        first = outputs[0]
        if isinstance(first, str):
            return first
        if isinstance(first, dict) and isinstance(first.get("url"), str):
            return first["url"]
    if isinstance(result.get("url"), str):
        return result["url"]
    output = result.get("output")
    if isinstance(output, dict) and isinstance(output.get("url"), str):
        return output["url"]
    if isinstance(output, list) and output:
        first = output[0]
        if isinstance(first, str):
            return first
        if isinstance(first, dict) and isinstance(first.get("url"), str):
            return first["url"]
    raise MediaProviderError("MuAPI completed without an output image URL")


def _resolve_public_addresses(host: str) -> set[str]:
    try:
        records = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise MediaProviderError("trusted output host did not resolve") from exc
    return {record[4][0] for record in records}


def download_verified_image(
    url: str,
    destination_stem: Path,
    allowed_hosts: set[str],
    *,
    get: Callable[..., Any] = requests.get,
    resolve: Callable[[str], set[str]] = _resolve_public_addresses,
    max_bytes: int = MAX_IMAGE_BYTES,
) -> tuple[Path, dict[str, Any]]:
    current_url = _validate_https_url(url, allowed_hosts)
    destination_dir = destination_stem.parent
    destination_dir.mkdir(parents=True, exist_ok=True)
    temp_path: Path | None = None
    response = None
    try:
        for redirect_count in range(4):
            parsed = urlsplit(current_url)
            addresses = resolve(parsed.hostname or "")
            if not addresses:
                raise MediaProviderError("trusted output host did not resolve")
            try:
                if any(not ipaddress.ip_address(address).is_global for address in addresses):
                    raise MediaProviderError("trusted output host resolved to a non-public address")
            except ValueError as exc:
                raise MediaProviderError("trusted output host resolved to an invalid address") from exc
            headers = {"x-api-key": os.environ["MUAPI_API_KEY"]} if parsed.hostname == "api.muapi.ai" and os.environ.get("MUAPI_API_KEY") else {}
            try:
                response = get(
                    current_url,
                    headers=headers,
                    stream=True,
                    timeout=TIMEOUT,
                    allow_redirects=False,
                )
            except requests.RequestException as exc:
                raise MediaProviderError("could not download the MuAPI image") from exc
            if response.status_code in {301, 302, 303, 307, 308}:
                if redirect_count == 3:
                    raise MediaProviderError("image download exceeded the redirect limit")
                location = response.headers.get("Location")
                if not location:
                    raise MediaProviderError("image download redirect had no location")
                current_url = _validate_https_url(urljoin(current_url, location), allowed_hosts)
                response.close()
                continue
            if response.status_code != 200:
                raise MediaProviderError(f"image download returned HTTP {response.status_code}")
            break
        content_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type not in IMAGE_TYPES:
            raise MediaProviderError("image download did not have an allowed image MIME type")
        content_length = response.headers.get("Content-Length")
        if content_length is not None:
            if not content_length.isdigit():
                raise MediaProviderError("image download had an invalid content length")
            if int(content_length) > max_bytes:
                raise MediaProviderError("image download exceeded the size limit")
        with tempfile.NamedTemporaryFile(
            "wb", dir=destination_dir, prefix=".muapi-image-", suffix=".part", delete=False
        ) as temp:
            temp_path = Path(temp.name)
            total = 0
            digest = hashlib.sha256()
            for chunk in response.iter_content(chunk_size=64 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    raise MediaProviderError("image download exceeded the size limit")
                digest.update(chunk)
                temp.write(chunk)
        if total <= 0:
            raise MediaProviderError("image download was empty")
        expected_format, suffix = IMAGE_TYPES[content_type]
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(temp_path) as image:
                    width, height = image.size
                    if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
                        raise MediaProviderError("image dimensions exceed the supported limit")
                    if image.format != expected_format:
                        raise MediaProviderError("image MIME type does not match its file bytes")
                    image.verify()
        except (
            OSError,
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
        ) as exc:
            raise MediaProviderError("downloaded image bytes are invalid or unsafe") from exc
        destination = destination_stem.with_suffix(suffix)
        if not _is_inside(destination_dir.resolve(), destination):
            raise MediaProviderError("image destination resolves outside the media directory")
        if destination.exists():
            raise MediaProviderError("generated image destination already exists")
        os.replace(temp_path, destination)
        temp_path = None
        return destination, {
            "bytes": total,
            "mime_type": content_type,
            "width": width,
            "height": height,
            "sha256": digest.hexdigest(),
        }
    finally:
        if response is not None:
            response.close()
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def download_verified_lipsync_video(
    url: str,
    destination_stem: Path,
    allowed_hosts: set[str],
    *,
    get: Callable[..., Any] = requests.get,
    resolve: Callable[[str], set[str]] = _resolve_public_addresses,
    max_bytes: int = MAX_LIPSYNC_VIDEO_BYTES,
) -> tuple[Path, dict[str, Any]]:
    current_url = _validate_https_url(url, allowed_hosts)
    destination_dir = destination_stem.parent
    destination_dir.mkdir(parents=True, exist_ok=True)
    temp_path: Path | None = None
    response = None
    try:
        for redirect_count in range(4):
            parsed = urlsplit(current_url)
            addresses = resolve(parsed.hostname or "")
            if not addresses:
                raise MediaProviderError("trusted output host did not resolve")
            if any(not ipaddress.ip_address(address).is_global for address in addresses):
                raise MediaProviderError("trusted output host resolved to a non-public address")
            headers = {"x-api-key": os.environ["MUAPI_API_KEY"]} if parsed.hostname == "api.muapi.ai" and os.environ.get("MUAPI_API_KEY") else {}
            try:
                response = get(
                    current_url,
                    headers=headers,
                    stream=True,
                    timeout=TIMEOUT,
                    allow_redirects=False,
                )
            except requests.RequestException as exc:
                raise MediaProviderError("could not download the MuAPI lip-sync video") from exc
            if response.status_code in {301, 302, 303, 307, 308}:
                if redirect_count == 3:
                    raise MediaProviderError("video download exceeded the redirect limit")
                location = response.headers.get("Location")
                if not location:
                    raise MediaProviderError("video download redirect had no location")
                current_url = _validate_https_url(urljoin(current_url, location), allowed_hosts)
                response.close()
                continue
            if response.status_code != 200:
                raise MediaProviderError(f"video download returned HTTP {response.status_code}")
            break
        content_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type not in {"video/mp4"}:
            raise MediaProviderError("lip-sync download did not have video/mp4 MIME type")
        content_length = response.headers.get("Content-Length")
        if content_length is not None:
            if not content_length.isdigit():
                raise MediaProviderError("lip-sync download had an invalid content length")
            if int(content_length) > max_bytes:
                raise MediaProviderError("lip-sync download exceeded the size limit")
        with tempfile.NamedTemporaryFile(
            "wb", dir=destination_dir, prefix=".muapi-lipsync-", suffix=".part", delete=False
        ) as temp:
            temp_path = Path(temp.name)
            total = 0
            digest = hashlib.sha256()
            for chunk in response.iter_content(chunk_size=64 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    raise MediaProviderError("lip-sync download exceeded the size limit")
                digest.update(chunk)
                temp.write(chunk)
        if total <= 0:
            raise MediaProviderError("lip-sync download was empty")
        if temp_path.stat().st_size < 32:
            raise MediaProviderError("lip-sync download bytes are not a recognized MP4 file")
        with temp_path.open("rb") as source:
            head = source.read(32)
        if b"ftyp" not in head:
            raise MediaProviderError("lip-sync download bytes are not a recognized MP4 file")
        destination = destination_stem.with_suffix(".mp4")
        if not _is_inside(destination_dir.resolve(), destination):
            raise MediaProviderError("video destination resolves outside the media directory")
        if destination.exists():
            raise MediaProviderError("generated lip-sync destination already exists")
        os.replace(temp_path, destination)
        temp_path = None
        return destination, {
            "bytes": total,
            "mime_type": "video/mp4",
            "sha256": digest.hexdigest(),
        }
    finally:
        if response is not None:
            response.close()
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def _actual_cost(result: dict[str, Any]) -> float | None:
    cost = result.get("cost")
    amount = cost.get("amount_usd") if isinstance(cost, dict) else None
    if amount is None:
        return None
    if (
        isinstance(amount, bool)
        or not isinstance(amount, (int, float))
        or not math.isfinite(float(amount))
        or amount < 0
    ):
        raise MediaProviderError("MuAPI returned an invalid actual USD charge")
    return float(amount)


def _manifest_path(project: Path) -> Path:
    return _safe_project_path(project, "artifacts/asset_manifest.json")


def _write_candidate(
    project: Path,
    job: dict[str, Any],
    output: Path,
    image_info: dict[str, Any],
    actual_cost: float | None,
) -> None:
    manifest_path = _manifest_path(project)
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise MediaProviderError("asset manifest could not be read as JSON") from exc
        if not isinstance(manifest, dict) or not isinstance(manifest.get("assets"), list):
            raise MediaProviderError("asset manifest must contain an assets array")
    else:
        manifest = {"assets": []}
    relative = output.resolve().relative_to(project.resolve()).as_posix()
    asset_id = f"muapi-{job['id'][:12]}"
    asset = {
        "id": asset_id,
        "filename": output.name,
        "path": relative,
        "role": (
            "generated lip-sync candidate"
            if job["operation"] == "lip-sync"
            else "generated image candidate"
        ),
        "source": "generated",
        "source_reference": f"muapi:{job['provider_job_id']}",
        "license": "unknown",
        "license_status": "unverified",
        "prompt": job["prompt"],
        "status": "present",
        "approval": {"status": "pending"},
        "generation": {
            "provider": "muapi",
            "gateway": "agent-video-toolkit-media-provider",
            "model": job["model"],
            "operation": job["operation"],
            "prompt": job["prompt"],
            "parameters": job["parameters"],
            "job_id": job["provider_job_id"],
            "sha256": image_info["sha256"],
            "usage": {
                "estimated_cost_usd": job["usage"]["estimated_cost_usd"],
                "actual_cost_usd": actual_cost,
                "currency": "USD",
            },
            "rights_review_status": (
                "reviewed"
                if job["operation"] == "lip-sync"
                else "unreviewed"
            ),
        },
    }
    existing = next(
        (
            entry
            for entry in manifest["assets"]
            if isinstance(entry, dict) and entry.get("id") == asset_id
        ),
        None,
    )
    if existing is None:
        manifest["assets"].append(asset)
    elif (
        existing.get("path") != relative
        or not isinstance(existing.get("generation"), dict)
        or existing["generation"].get("sha256") != image_info["sha256"]
    ):
        raise MediaProviderError("asset manifest already contains conflicting data for this job")
    else:
        job["asset_id"] = asset_id
        job["asset_path"] = relative
        job["asset_sha256"] = image_info["sha256"]
        job["image"] = dict(image_info)
        return
    temp_name: str | None = None
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    if not _is_inside(project, manifest_path):
        raise MediaProviderError("asset manifest path resolves outside the project")
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=manifest_path.parent, prefix=".asset-manifest-", suffix=".tmp",
            delete=False,
        ) as temp:
            temp_name = temp.name
            json.dump(manifest, temp, ensure_ascii=False, indent=2)
            temp.write("\n")
        os.replace(temp_name, manifest_path)
    finally:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)

    job["asset_id"] = asset_id
    job["asset_path"] = relative
    job["asset_sha256"] = image_info["sha256"]
    job["image"] = dict(image_info)


def _refresh_approval(project: Path, job: dict[str, Any]) -> dict[str, Any]:
    if job.get("phase") != "candidate":
        return job
    try:
        manifest = json.loads(_manifest_path(project).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return job
    assets = manifest.get("assets") if isinstance(manifest, dict) else None
    target = next(
        (
            asset
            for asset in assets or []
            if isinstance(asset, dict) and asset.get("id") == job.get("asset_id")
        ),
        None,
    )
    if (
        isinstance(target, dict)
        and isinstance(target.get("approval"), dict)
        and target["approval"].get("status") == "approved"
        and not _validate_manifest(manifest, project, require_approval=True)
    ):
        _transition(project, job, "approved")
    return job


def _complete_job(
    project: Path,
    job: dict[str, Any],
    result: dict[str, Any],
    allowed_hosts: set[str],
    *,
    downloader: Callable[..., tuple[Path, dict[str, Any]]] = download_verified_image,
) -> dict[str, Any]:
    if job.get("phase") == "downloaded_verified":
        output = _safe_project_path(project, job["output_path"])
        image_info = dict(job["image"])
        if not output.is_file() or _sha256_file(output) != image_info.get("sha256"):
            raise MediaProviderError("verified output is missing or has changed")
        _write_candidate(
            project,
            job,
            output,
            image_info,
            job.get("usage", {}).get("actual_cost_usd"),
        )
        _transition(project, job, "candidate")
        return job

    actual_cost = _actual_cost(result)
    if actual_cost is not None and actual_cost > job["usage"]["max_cost_usd"]:
        _transition(
            project,
            job,
            "failed",
            error="provider-reported charge exceeded the configured ceiling",
            error_code="actual_cost_exceeded_cap",
            usage={**job["usage"], "actual_cost_usd": actual_cost},
        )
        return job
    _transition(
        project,
        job,
        "succeeded",
        last_error=None,
        usage={**job["usage"], "actual_cost_usd": actual_cost},
    )
    output_url = _output_url(result)
    media_dir = _safe_project_path(project, "public/props/generated")
    media_dir.mkdir(parents=True, exist_ok=True)
    if not _is_inside(project, media_dir):
        raise MediaProviderError("generated media directory resolves outside the project")
    destination_stem = media_dir / job["id"]
    output, image_info = downloader(output_url, destination_stem, allowed_hosts)
    _transition(project, job, "downloaded_verified", output_path=output.relative_to(project).as_posix(),
                image=image_info)
    _write_candidate(project, job, output, image_info, actual_cost)
    _transition(project, job, "candidate")
    return job


def _record_result(
    project: Path,
    job: dict[str, Any],
    result: dict[str, Any],
    allowed_hosts: set[str],
    *,
    downloader: Callable[..., tuple[Path, dict[str, Any]]] = download_verified_image,
) -> dict[str, Any]:
    status = str(result.get("status", "")).lower()
    if status in {"queued", "pending"}:
        if job.get("phase") != "submitted":
            _transition(project, job, "submitted", provider_status=status)
        else:
            job["provider_status"] = status
            _save_job(project, job)
        return job
    if status in {"processing", "running"}:
        if job.get("phase") != "running":
            _transition(project, job, "running", provider_status=status)
        else:
            job["provider_status"] = status
            _save_job(project, job)
        return job
    if status == "completed":
        return _complete_job(project, job, result, allowed_hosts, downloader=downloader)
    if status == "cancelled":
        _transition(project, job, "cancelled", provider_status=status)
        return job
    if status == "failed":
        _transition(
            project,
            job,
            "failed",
            provider_status=status,
            error="MuAPI reported generation failure",
            error_code="provider_failed",
        )
        return job
    raise MediaProviderError(f"MuAPI returned an unsupported prediction status: {status or 'missing'}")


def run_lipsync(
    project: Path,
    video: Path,
    audio: Path,
    *,
    provider: ImageProvider,
    cost_cap: float,
    confirm: Callable[[str, str, str], bool],
    allowed_hosts: set[str] | None = None,
    poll_interval: float = POLL_INTERVAL_SECONDS,
    max_wait: float = MAX_POLL_SECONDS,
    downloader: Callable[..., tuple[Path, dict[str, Any]]] = download_verified_lipsync_video,
) -> dict[str, Any]:
    project = _project_path(project)
    if (
        isinstance(cost_cap, bool)
        or not isinstance(cost_cap, (int, float))
        or cost_cap <= 0
        or not math.isfinite(float(cost_cap))
    ):
        raise ValueError("cost cap must be a finite positive number")
    video_info = _validate_lipsync_media(project, video, "video")
    audio_info = _validate_lipsync_media(project, audio, "audio")
    job_id = uuid.uuid4().hex
    model = CAPABILITIES["lip-sync"]["model"]
    job: dict[str, Any] = {
        "id": job_id,
        "gateway": "agent-video-toolkit-media-provider",
        "provider": "muapi",
        "model": model,
        "operation": "lip-sync",
        "prompt": "Synchronize source video lip movements to source audio",
        "parameters": {
            "video": video_info,
            "audio": audio_info,
            "rights_confirmed": False,
            "subject_consent_confirmed": False,
            "provider_terms_review_status": "pending",
        },
        "phase": "preflight",
        "created_at": _utc_now(),
        "events": [{"phase": "preflight", "at": _utc_now()}],
        "usage": {"max_cost_usd": float(cost_cap)},
    }
    _save_job(project, job)
    detail = (
        f"MuAPI will receive the project-local video {video_info['path']!r} and "
        f"audio {audio_info['path']!r} for an upload and cost quote. "
        "Confirm you hold rights to both files and explicit permission or consent "
        "for the depicted person and use of their voice."
    )
    if not confirm("PREFLIGHT", detail, f"PREFLIGHT {job_id}"):
        _transition(project, job, "cancelled", error="lip-sync preflight or source rights declined")
        return job
    try:
        allowed_hosts = allowed_hosts or {"api.muapi.ai"}
        video_url = provider.upload_media(project / video_info["path"])
        video_url = _validate_https_url(video_url, allowed_hosts)
        audio_url = provider.upload_media(project / audio_info["path"])
        audio_url = _validate_https_url(audio_url, allowed_hosts)
        provider_model, payload = build_lipsync_payload(video_url, audio_url)
        quote_cost, currency = provider.estimate(provider_model, payload)
        quote_cost = _validated_quote(quote_cost, currency)
        if quote_cost > cost_cap:
            _transition(
                project,
                job,
                "failed",
                error="estimated cost exceeds MEDIA_PROVIDER_MAX_USD",
                error_code="budget_exceeded",
                usage={"estimated_cost_usd": quote_cost, "max_cost_usd": float(cost_cap)},
            )
            return job
        job["usage"] = {"estimated_cost_usd": quote_cost, "max_cost_usd": float(cost_cap), "currency": "USD"}
        job["parameters"]["rights_confirmed"] = True
        job["parameters"]["subject_consent_confirmed"] = True
        job["parameters"]["provider_terms_review_status"] = "user-confirmed-before-submit"
        _transition(project, job, "estimated")
        _transition(project, job, "awaiting_human_approval")
        detail = (
            f"Submit cloud lip sync with {provider_model}; quote ${quote_cost:.6f} USD, "
            f"hard ceiling ${cost_cap:.6f} USD. The video and audio will be sent to "
            "MuAPI and its Sync.so model. Confirm provider/model terms and source rights "
            "have been reviewed; no generation has been submitted."
        )
        expected = f"SUBMIT {job_id} USD {quote_cost:.6f}"
        if not confirm("SUBMIT", detail, expected):
            _transition(project, job, "cancelled", error="lip-sync submission declined")
            return job
        updated_cost, updated_currency = provider.estimate(provider_model, payload)
        updated_cost = _validated_quote(updated_cost, updated_currency)
        if updated_cost > cost_cap:
            _transition(
                project,
                job,
                "failed",
                error="refreshed cost exceeds MEDIA_PROVIDER_MAX_USD",
                error_code="budget_exceeded",
                usage={"estimated_cost_usd": updated_cost, "max_cost_usd": float(cost_cap), "currency": "USD"},
            )
            return job
        if updated_cost != quote_cost:
            job["usage"]["estimated_cost_usd"] = updated_cost
            _transition(project, job, "awaiting_human_approval")
            expected = f"SUBMIT {job_id} USD {updated_cost:.6f}"
            if not confirm(
                "SUBMIT",
                f"The refreshed quote changed to ${updated_cost:.6f} USD. Confirm the new amount.",
                expected,
            ):
                _transition(project, job, "cancelled", error="updated lip-sync quote declined")
                return job
        _transition(project, job, "submitted")
        try:
            provider_job_id = provider.submit(provider_model, payload)
        except Exception as exc:
            _transition(
                project,
                job,
                "failed",
                error="submission failed; provider acceptance may be unknown",
                error_code="submission_outcome_unknown" if getattr(exc, "outcome_unknown", False) else "submit_failed",
            )
            raise
        if not isinstance(provider_job_id, str) or not _valid_request_id(provider_job_id):
            _transition(
                project,
                job,
                "failed",
                error="provider returned an invalid job id",
                error_code="invalid_provider_job_id",
            )
            raise MediaProviderError("MuAPI returned an invalid request id after submission")
        job["provider_job_id"] = provider_job_id
        _save_job(project, job)
        deadline = time.monotonic() + max_wait
        while True:
            try:
                result = provider.result(provider_job_id)
            except Exception as exc:
                job["last_error"] = str(exc) if isinstance(exc, (ValueError, MediaProviderError)) else "MuAPI status check failed"
                job["last_error_code"] = "poll_failed"
                _save_job(project, job)
                return job
            job["last_error"] = None
            job["last_error_code"] = None
            job = _record_result(project, job, result, allowed_hosts, downloader=downloader)
            if job["phase"] in {"candidate", "approved", "failed", "cancelled"}:
                return job
            if time.monotonic() >= deadline:
                _transition(project, job, "cancelled", error="lip-sync polling timeout")
                return job
            time.sleep(max(0.0, poll_interval))
    except KeyboardInterrupt:
        _transition(project, job, "cancelled", error="lip-sync cancelled by user")
        return job
    except Exception as exc:
        if job.get("phase") not in {"failed", "cancelled", "candidate", "approved"}:
            _transition(
                project,
                job,
                "failed",
                error=str(exc) if isinstance(exc, (ValueError, MediaProviderError)) else "lip-sync provider operation failed",
                error_code="provider_error",
            )
        raise
def run_generation(
    project: Path,
    operation: str,
    prompt: str,
    *,
    provider: ImageProvider,
    cost_cap: float,
    confirm: Callable[[str, str, str], bool],
    reference: Path | None = None,
    width: int = 1024,
    height: int = 1024,
    aspect_ratio: str = "1:1",
    allowed_hosts: set[str] | None = None,
    poll_interval: float = POLL_INTERVAL_SECONDS,
    max_wait: float = MAX_POLL_SECONDS,
    downloader: Callable[..., tuple[Path, dict[str, Any]]] = download_verified_image,
) -> dict[str, Any]:
    project = _project_path(project)
    if operation not in CAPABILITIES:
        raise ValueError(f"unsupported operation: {operation}")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt must not be empty")
    prompt = prompt.strip()
    if (
        isinstance(cost_cap, bool)
        or not isinstance(cost_cap, (int, float))
        or cost_cap <= 0
        or not math.isfinite(float(cost_cap))
    ):
        raise ValueError("cost cap must be a finite positive number")
    if operation == "text-to-image":
        build_payload(operation, prompt, width=width, height=height)
    else:
        build_payload(
            operation,
            prompt,
            reference_url="pending-reference-url",
            aspect_ratio=aspect_ratio,
        )
    if operation == "image-to-image":
        if reference is None:
            raise ValueError("image-to-image requires a project reference image")
        reference = reference if reference.is_absolute() else project / reference
        reference = reference.resolve()
        mime_type, reference_info = _validate_local_image(reference, project)
    elif reference is not None:
        raise ValueError("text-to-image does not accept a reference image")
    else:
        mime_type, reference_info = None, None

    job_id = uuid.uuid4().hex
    model = CAPABILITIES[operation]["model"]
    job: dict[str, Any] = {
        "id": job_id,
        "gateway": "agent-video-toolkit-media-provider",
        "provider": "muapi",
        "model": model,
        "operation": operation,
        "prompt": prompt.strip(),
        "parameters": {},
        "phase": "preflight",
        "created_at": _utc_now(),
        "events": [{"phase": "preflight", "at": _utc_now()}],
        "usage": {"max_cost_usd": float(cost_cap)},
    }
    if operation == "text-to-image":
        job["parameters"] = {"width": width, "height": height, "num_images": 1}
    else:
        job["parameters"] = {
            "aspect_ratio": aspect_ratio,
            "num_images": 1,
            "reference_path": reference.relative_to(project).as_posix(),
            "reference_sha256": _sha256_file(reference),
            "reference_bytes": reference_info["bytes"],
            "reference_mime_type": mime_type,
        }
    _save_job(project, job)
    reference_detail = (
        f" and reference image {reference.relative_to(project).as_posix()!r}"
        if reference is not None
        else ""
    )
    approval_detail = (
        f"MuAPI will receive prompt {prompt!r}{reference_detail} to obtain a cost quote."
    )
    if not confirm("PREFLIGHT", approval_detail, f"PREFLIGHT {job_id}"):
        _transition(project, job, "cancelled", error="preflight declined")
        return job

    reference_url = None
    try:
        if reference is not None:
            reference_url = provider.upload_reference(reference)
            reference_url = _validate_https_url(reference_url, allowed_hosts or {"api.muapi.ai"})
        provider_model, payload = build_payload(
            operation,
            prompt,
            reference_url=reference_url,
            width=width,
            height=height,
            aspect_ratio=aspect_ratio,
        )
        quote_cost, currency = provider.estimate(provider_model, payload)
        quote_cost = _validated_quote(quote_cost, currency)
        if quote_cost > cost_cap:
            _transition(
                project,
                job,
                "failed",
                error="estimated cost exceeds MEDIA_PROVIDER_MAX_USD",
                error_code="budget_exceeded",
                usage={"estimated_cost_usd": quote_cost, "max_cost_usd": float(cost_cap)},
            )
            return job
        job["usage"] = {"estimated_cost_usd": quote_cost, "max_cost_usd": float(cost_cap), "currency": "USD"}
        _transition(project, job, "estimated")
        _transition(project, job, "awaiting_human_approval")
        detail = (
            f"Submit one {operation} image with {provider_model}; quote ${quote_cost:.6f} USD, "
            f"hard ceiling ${cost_cap:.6f} USD. Prompt: {prompt!r}{reference_detail}. "
            "No generation has been submitted."
        )
        expected = f"SUBMIT {job_id} USD {quote_cost:.6f}"
        if not confirm("SUBMIT", detail, expected):
            _transition(project, job, "cancelled", error="generation declined")
            return job

        updated_cost, updated_currency = provider.estimate(provider_model, payload)
        updated_cost = _validated_quote(updated_cost, updated_currency)
        if updated_cost > cost_cap:
            _transition(
                project,
                job,
                "failed",
                error="refreshed cost exceeds MEDIA_PROVIDER_MAX_USD",
                error_code="budget_exceeded",
                usage={"estimated_cost_usd": updated_cost, "max_cost_usd": float(cost_cap), "currency": "USD"},
            )
            return job
        if updated_cost != quote_cost:
            job["usage"]["estimated_cost_usd"] = updated_cost
            _transition(project, job, "awaiting_human_approval")
            expected = f"SUBMIT {job_id} USD {updated_cost:.6f}"
            if not confirm(
                "SUBMIT",
                f"The refreshed quote changed to ${updated_cost:.6f} USD. Confirm the new amount.",
                expected,
            ):
                _transition(project, job, "cancelled", error="updated quote declined")
                return job
            quote_cost = updated_cost

        _transition(project, job, "submitted")
        try:
            provider_job_id = provider.submit(provider_model, payload)
        except Exception as exc:
            _transition(
                project,
                job,
                "failed",
                error="submission failed; provider acceptance may be unknown",
                error_code="submission_outcome_unknown" if getattr(exc, "outcome_unknown", False) else "submit_failed",
            )
            raise
        if not isinstance(provider_job_id, str) or not _valid_request_id(provider_job_id):
            _transition(
                project,
                job,
                "failed",
                error="provider returned an invalid job id",
                error_code="invalid_provider_job_id",
            )
            raise MediaProviderError("MuAPI returned an invalid request id after submission")
        job["provider_job_id"] = provider_job_id
        _save_job(project, job)
        allowed_hosts = allowed_hosts or {"api.muapi.ai"}
        deadline = time.monotonic() + max_wait
        while True:
            try:
                result = provider.result(provider_job_id)
            except Exception as exc:
                job["last_error"] = (
                    str(exc)
                    if isinstance(exc, (ValueError, MediaProviderError))
                    else "MuAPI status check failed"
                )
                job["last_error_code"] = "poll_failed"
                _save_job(project, job)
                return job
            job["last_error"] = None
            job["last_error_code"] = None
            job = _record_result(
                project, job, result, allowed_hosts, downloader=downloader
            )
            if job["phase"] in {"candidate", "approved", "failed", "cancelled"}:
                return job
            if time.monotonic() >= deadline:
                return job
            time.sleep(max(0.0, poll_interval))
    except Exception as exc:
        if job.get("phase") in {"succeeded", "downloaded_verified"}:
            job["last_error"] = (
                str(exc) if isinstance(exc, (ValueError, MediaProviderError)) else "image verification failed"
            )
            _save_job(project, job)
        elif job.get("phase") not in {"failed", "cancelled", "candidate", "approved"}:
            _transition(
                project,
                job,
                "failed",
                error=str(exc) if isinstance(exc, (ValueError, MediaProviderError)) else "provider operation failed",
                error_code="provider_error",
            )
        raise


def update_job_status(
    project: Path,
    job_id: str,
    provider: ImageProvider | None,
    *,
    allowed_hosts: set[str],
    downloader: Callable[..., tuple[Path, dict[str, Any]]] = download_verified_image,
) -> dict[str, Any]:
    project = _project_path(project)
    job = load_job(project, job_id)
    job = _refresh_approval(project, job)
    if job.get("phase") in {"preflight", "estimated", "awaiting_human_approval", "cancelled", "failed", "approved"}:
        return job
    if job.get("phase") == "candidate":
        return job
    if job.get("phase") == "downloaded_verified":
        if job.get("operation") == "lip-sync" and downloader is download_verified_image:
            downloader = download_verified_lipsync_video
        return _complete_job(
            project, job, {}, allowed_hosts, downloader=downloader
        )
    provider_job_id = job.get("provider_job_id")
    if not isinstance(provider_job_id, str):
        raise MediaProviderError("job has no MuAPI request id; it cannot be polled")
    try:
        result = provider.result(provider_job_id)
    except Exception as exc:
        job["last_error"] = (
            str(exc)
            if isinstance(exc, (ValueError, MediaProviderError))
            else "MuAPI status check failed"
        )
        job["last_error_code"] = "poll_failed"
        _save_job(project, job)
        return job
    job["last_error"] = None
    job["last_error_code"] = None
    try:
        if job.get("operation") == "lip-sync" and downloader is download_verified_image:
            downloader = download_verified_lipsync_video
        return _record_result(project, job, result, allowed_hosts, downloader=downloader)
    except Exception as exc:
        job["last_error"] = (
            str(exc) if isinstance(exc, (ValueError, MediaProviderError)) else "image verification failed"
        )
        _save_job(project, job)
        raise


def _print_job(job: dict[str, Any]) -> None:
    print(json.dumps(job, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    generate = subparsers.add_parser("generate", help="quote, request explicit approval, then generate one candidate image")
    generate.add_argument("--project", required=True)
    generate.add_argument("--operation", choices=tuple(CAPABILITIES), required=True)
    generate.add_argument("--prompt", required=True)
    generate.add_argument("--reference", help="project-local image path; required for image-to-image")
    generate.add_argument("--width", type=int, default=1024)
    generate.add_argument("--height", type=int, default=1024)
    generate.add_argument("--aspect-ratio", default="1:1")
    lipsync = subparsers.add_parser(
        "lipsync",
        help="quote and explicitly submit a cloud lip-sync job with source rights confirmation",
    )
    lipsync.add_argument("--project", required=True)
    lipsync.add_argument("--video", required=True, help="project-local MP4 source video")
    lipsync.add_argument("--audio", required=True, help="project-local MP3, WAV, or M4A source audio")
    status = subparsers.add_parser("status", help="poll a job or reflect manifest approval")
    status.add_argument("--project", required=True)
    status.add_argument("--job-id", required=True)
    args = parser.parse_args(argv)
    try:
        hosts = trusted_output_hosts()
        project = _project_path(args.project)
        if args.command == "generate":
            cap = configured_cost_cap()
            provider = MuApiProvider(os.environ.get("MUAPI_API_KEY", ""))
            reference = Path(args.reference) if args.reference else None
            if args.operation == "lip-sync":
                raise ValueError("use the lipsync subcommand for cloud lip-sync jobs")
            job = run_generation(
                project,
                args.operation,
                args.prompt,
                provider=provider,
                cost_cap=cap,
                confirm=_human_confirmation,
                reference=reference,
                width=args.width,
                height=args.height,
                aspect_ratio=args.aspect_ratio,
                allowed_hosts=hosts,
            )
        elif args.command == "lipsync":
            cap = configured_cost_cap()
            provider = MuApiProvider(os.environ.get("MUAPI_API_KEY", ""))
            job = run_lipsync(
                project,
                Path(args.video),
                Path(args.audio),
                provider=provider,
                cost_cap=cap,
                confirm=_human_confirmation,
                allowed_hosts=hosts,
            )
        else:
            current = load_job(project, args.job_id)
            provider = None
            if current.get("phase") not in {
                "preflight",
                "estimated",
                "awaiting_human_approval",
                "cancelled",
                "failed",
                "candidate",
                "downloaded_verified",
                "approved",
            }:
                provider = MuApiProvider(os.environ.get("MUAPI_API_KEY", ""))
            job = update_job_status(project, args.job_id, provider, allowed_hosts=hosts)
        _print_job(job)
        return 0 if job.get("phase") not in {"failed"} else 1
    except (ValueError, MediaProviderError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
