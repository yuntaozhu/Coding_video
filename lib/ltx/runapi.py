"""Opt-in RunAPI LTX-2.5 client (hosted escape hatch).

Default stack remains Modal via tools/ltx2.py. Use this only when the user
asks and RUNAPI_API_KEY is set. Do not shell out to the runapi CLI.

Contract: https://runapi.ai/docs/api/ltx-video/
Methods adapted from runapi-ai/ltx-video skill (Apache-2.0): submit once,
persist task id, poll the same id, verify video deliverable, never replace
a billed task without explicit force.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Literal

import requests

from lib.ltx.deliverable import verify_video_file

BASE = "https://runapi.ai/api/v1/ltx_video"
Operation = Literal["text_to_video", "image_to_video", "audio_to_video"]

MODELS = {
    "text_to_video": {
        "fast": "ltx-2.5-fast-text-to-video",
        "pro": "ltx-2.5-pro-text-to-video",
    },
    "image_to_video": {
        "fast": "ltx-2.5-fast-image-to-video",
        "pro": "ltx-2.5-pro-image-to-video",
    },
    "audio_to_video": {
        "fast": "ltx-2.5-fast-audio-to-video",
    },
}


def api_key(env: dict[str, str] | None = None) -> str | None:
    e = env if env is not None else os.environ
    return (e.get("RUNAPI_API_KEY") or "").strip() or None


def _headers(key: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def resolve_model(operation: Operation, tier: str = "fast") -> str:
    table = MODELS.get(operation) or {}
    if tier not in table:
        raise ValueError(f"tier {tier!r} not available for {operation}; have {sorted(table)}")
    return table[tier]


def create_task(
    operation: Operation,
    body: dict[str, Any],
    *,
    key: str | None = None,
    timeout: int = 60,
) -> dict[str, Any]:
    """POST once. Returns the create envelope (must include id)."""
    token = key or api_key()
    if not token:
        raise RuntimeError("RUNAPI_API_KEY not set")
    url = f"{BASE}/{operation}"
    r = requests.post(url, headers=_headers(token), json=body, timeout=timeout)
    if r.status_code not in (200, 202):
        raise RuntimeError(f"RunAPI create HTTP {r.status_code}: {r.text[:500]}")
    data = r.json()
    if not isinstance(data, dict) or not data.get("id"):
        raise RuntimeError(f"RunAPI create missing task id: {data!r}")
    return data


def get_task(
    operation: Operation,
    task_id: str,
    *,
    key: str | None = None,
    timeout: int = 60,
) -> dict[str, Any]:
    token = key or api_key()
    if not token:
        raise RuntimeError("RUNAPI_API_KEY not set")
    url = f"{BASE}/{operation}/{task_id}"
    r = requests.get(url, headers=_headers(token), timeout=timeout)
    if r.status_code != 200:
        raise RuntimeError(f"RunAPI poll HTTP {r.status_code}: {r.text[:500]}")
    data = r.json()
    if not isinstance(data, dict):
        raise RuntimeError(f"RunAPI poll bad body: {data!r}")
    return data


def wait_task(
    operation: Operation,
    task_id: str,
    *,
    key: str | None = None,
    timeout: float = 900,
    poll_interval: float = 5.0,
    task_path: Path | None = None,
) -> dict[str, Any]:
    """Poll the same task id until completed/failed. Never creates a new task."""
    deadline = time.time() + timeout
    last: dict[str, Any] = {}
    while time.time() < deadline:
        last = get_task(operation, task_id, key=key)
        if task_path is not None:
            task_path.parent.mkdir(parents=True, exist_ok=True)
            task_path.write_text(json.dumps(last, indent=2) + "\n", encoding="utf-8")
        status = str(last.get("status") or "")
        if status == "completed":
            return last
        if status == "failed":
            err = last.get("error") or last
            raise RuntimeError(f"RunAPI task {task_id} failed: {err}")
        time.sleep(poll_interval)
    raise TimeoutError(f"RunAPI wait timed out for {task_id} after {timeout:.0f}s")


def first_video_url(result: dict[str, Any]) -> str:
    videos = result.get("videos") or []
    if not videos:
        raise RuntimeError("RunAPI completed response has no videos[]")
    url = videos[0].get("url") if isinstance(videos[0], dict) else None
    if not url:
        raise RuntimeError("RunAPI videos[0] missing url")
    return str(url)


def download_url(url: str, dest: Path, *, timeout: int = 300) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=timeout) as r:
        r.raise_for_status()
        with dest.open("wb") as f:
            for chunk in r.iter_content(1 << 20):
                if chunk:
                    f.write(chunk)
    return dest


def run_and_download(
    operation: Operation,
    body: dict[str, Any],
    output: Path,
    *,
    key: str | None = None,
    task_json: Path | None = None,
    resume_task_id: str | None = None,
    force_new: bool = False,
    timeout: float = 900,
) -> dict[str, Any]:
    """Submit (or resume) one task, wait, download all listed videos[0], verify.

    If task_json already holds a processing/completed id and force_new is false,
    resume that id instead of creating another billed task.
    """
    token = key or api_key()
    if not token:
        raise RuntimeError(
            "RUNAPI_API_KEY not set. Hosted LTX via RunAPI is opt-in; "
            "default remains Modal (tools/ltx2.py)."
        )

    task_id = resume_task_id
    if task_id is None and task_json and task_json.is_file() and not force_new:
        try:
            prior = json.loads(task_json.read_text(encoding="utf-8"))
            if isinstance(prior, dict) and prior.get("id"):
                task_id = str(prior["id"])
        except (OSError, json.JSONDecodeError):
            task_id = None

    if task_id is None:
        created = create_task(operation, body, key=token)
        task_id = str(created["id"])
        if task_json:
            task_json.parent.mkdir(parents=True, exist_ok=True)
            task_json.write_text(json.dumps(created, indent=2) + "\n", encoding="utf-8")

    result = wait_task(
        operation,
        task_id,
        key=token,
        timeout=timeout,
        task_path=task_json,
    )
    url = first_video_url(result)
    download_url(url, output)
    check = verify_video_file(output)
    if not check["ok"]:
        raise RuntimeError("downloaded video failed deliverable check: " + "; ".join(check["errors"]))

    return {
        "ok": True,
        "task_id": task_id,
        "operation": operation,
        "output": str(output),
        "usage": result.get("usage"),
        "model": body.get("model"),
        "deliverable": check,
        "skill_conformance": True,
        "task_outcome": "completed",
    }
