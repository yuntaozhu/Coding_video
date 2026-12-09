"""Idempotent LTX render cache keyed by sha256 of inputs + params."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any


def _file_digest(path: Path | None) -> str | None:
    if path is None or not path.exists():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cache_key(
    *,
    prompt: str,
    negative_prompt: str | None,
    width: int,
    height: int,
    num_frames: int,
    fps: int,
    quality: str,
    steps: int | None,
    seed: int | None,
    lora: str | None,
    input_image: Path | None,
    pipeline: str = "modal-ltx2",
    guide_images: list[Path] | None = None,
    layout_video: Path | None = None,
    retake_window: tuple[float, float] | None = None,
) -> str:
    payload: dict[str, Any] = {
        "pipeline": pipeline,
        "prompt": prompt.strip(),
        "negative_prompt": (negative_prompt or "").strip(),
        "width": width,
        "height": height,
        "num_frames": num_frames,
        "fps": fps,
        "quality": quality,
        "steps": steps,
        "seed": seed,
        "lora": lora,
        "input_sha256": _file_digest(input_image),
        "guide_sha256": [_file_digest(p) for p in (guide_images or [])],
        "layout_sha256": _file_digest(layout_video),
        "retake_window": list(retake_window) if retake_window else None,
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def cache_path(cache_dir: Path, key: str) -> Path:
    return cache_dir / key[:2] / f"{key}.mp4"


def cache_lookup(cache_dir: Path, key: str) -> Path | None:
    path = cache_path(cache_dir, key)
    return path if path.exists() else None


def cache_store(cache_dir: Path, key: str, src: Path) -> Path:
    dest = cache_path(cache_dir, key)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    meta = dest.with_suffix(".json")
    meta.write_text(
        json.dumps({"key": key, "source": str(src), "bytes": src.stat().st_size}, indent=2),
        encoding="utf-8",
    )
    return dest
