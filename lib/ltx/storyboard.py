"""Storyboard manifest: deterministic contract between AI Coding and LTX render."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .compile import compile_shot_prompt
from .constraints import lint_shot_params
from .prompt_lint import LintHit, hits_block_render, lint_prompt

SCHEMA_VERSION = "1.0"

REQUIRED_SHOT_KEYS = ("id", "mode", "width", "height", "num_frames")


def load_storyboard(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("storyboard root must be an object")
    return data


def resolve_shot_prompt(shot: dict[str, Any]) -> str:
    """Return explicit prompt or compile from brief / motion fields."""
    return compile_shot_prompt(shot)


def validate_storyboard(data: dict[str, Any]) -> list[LintHit]:
    hits: list[LintHit] = []
    ver = data.get("version", "")
    if ver and ver != SCHEMA_VERSION:
        hits.append(LintHit("warn", "version", f"expected version {SCHEMA_VERSION}, got {ver!r}"))

    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        hits.append(LintHit("error", "shots", "storyboard.shots must be a non-empty array"))
        return hits

    ids: set[str] = set()
    for i, shot in enumerate(shots):
        if not isinstance(shot, dict):
            hits.append(LintHit("error", f"shots[{i}]", "each shot must be an object"))
            continue
        prefix = shot.get("id") or f"shots[{i}]"
        for key in REQUIRED_SHOT_KEYS:
            if key not in shot:
                hits.append(LintHit("error", str(prefix), f"missing required field {key!r}"))
        has_prompt = bool(shot.get("prompt") or shot.get("prompt_en"))
        has_brief = isinstance(shot.get("brief"), dict) and any(shot["brief"].values())
        if not has_prompt and not has_brief and not (shot.get("action") or shot.get("camera")):
            hits.append(
                LintHit(
                    "error",
                    str(prefix),
                    "need prompt or brief (or action/camera fields for I2V compile)",
                )
            )
        sid = shot.get("id")
        if isinstance(sid, str):
            if sid in ids:
                hits.append(LintHit("error", sid, "duplicate shot id"))
            ids.add(sid)

        mode = shot.get("mode", "t2v")
        if mode not in ("t2v", "i2v", "a2v", "multishot"):
            hits.append(
                LintHit("error", str(prefix), f"mode must be t2v|i2v|a2v|multishot, got {mode!r}")
            )

        stage = shot.get("stage") or data.get("stage") or "draft"
        if stage not in ("draft", "final"):
            hits.append(LintHit("error", str(prefix), f"stage must be draft|final, got {stage!r}"))

        if mode == "i2v" and not (shot.get("input") or shot.get("image_url") or shot.get("source_image_url")):
            hits.append(LintHit("error", str(prefix), "i2v shot needs input still path or image_url"))

        if mode == "a2v" and not (shot.get("audio_url") or shot.get("source_audio_url") or shot.get("audio")):
            hits.append(LintHit("error", str(prefix), "a2v shot needs audio_url (HTTPS for RunAPI)"))

        provider = str(shot.get("provider") or data.get("provider") or "modal").lower()
        if mode == "a2v" and provider not in ("runapi", "hosted"):
            hits.append(
                LintHit(
                    "warn",
                    str(prefix),
                    "a2v is hosted-only today; set provider=runapi (tools/ltx_runapi.py)",
                )
            )
        if provider in ("runapi", "hosted"):
            from .runapi_limits import check_runapi_shot

            for msg in check_runapi_shot(shot):
                hits.append(LintHit("error", str(prefix), msg))

        try:
            w, h, n, fps = int(shot["width"]), int(shot["height"]), int(shot["num_frames"]), int(shot.get("fps", 24))
        except (KeyError, TypeError, ValueError):
            hits.append(LintHit("error", str(prefix), "width/height/num_frames must be ints"))
            continue

        for ph in lint_shot_params(width=w, height=h, num_frames=n, fps=fps):
            hits.append(LintHit(ph.level, f"{prefix}.{ph.field}", ph.message))

        dur = n / max(fps, 1)
        try:
            prompt = resolve_shot_prompt(shot)
        except ValueError as exc:
            hits.append(LintHit("error", f"{prefix}.prompt", str(exc)))
            continue
        lint_mode = "multishot" if mode == "multishot" else mode
        for lh in lint_prompt(prompt, mode=lint_mode, duration_sec=dur):
            hits.append(LintHit(lh.level, f"{prefix}.prompt/{lh.rule}", lh.message))

        # Optional time windows (Prompt Relay design reference)
        windows = shot.get("prompt_windows") or []
        if windows and not isinstance(windows, list):
            hits.append(LintHit("error", str(prefix), "prompt_windows must be an array"))
        elif isinstance(windows, list):
            for j, win in enumerate(windows):
                if not isinstance(win, dict) or "at_sec" not in win or "text" not in win:
                    hits.append(LintHit("error", f"{prefix}.prompt_windows[{j}]", "need at_sec + text"))

        guides = shot.get("guide_keyframes") or []
        if guides and not isinstance(guides, list):
            hits.append(LintHit("error", str(prefix), "guide_keyframes must be an array"))
        elif isinstance(guides, list):
            for j, g in enumerate(guides):
                if not isinstance(g, dict) or "frame_idx" not in g or "path" not in g:
                    hits.append(
                        LintHit(
                            "error",
                            f"{prefix}.guide_keyframes[{j}]",
                            "need frame_idx + path (maps to ImageConditioningInput)",
                        )
                    )

    return hits


def storyboard_errors(data: dict[str, Any]) -> list[LintHit]:
    return [h for h in validate_storyboard(data) if h.level == "error"]


def is_renderable(data: dict[str, Any]) -> bool:
    return not hits_block_render(validate_storyboard(data))
