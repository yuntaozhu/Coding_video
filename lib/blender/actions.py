"""Reusable action macros for Blender shot specs (plain Python, no Blender).

Macros live under assets/blender/actions/<name>.json and expand into standard
CHAR_VERBS/SET_VERBS/FX_VERBS beats before validate() and Timeline run.

Example beat in a shot spec:
    {"at": "S2_smile+0.2", "do": "macro", "action": "cheer_celebrate", "dur": 3.0}
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from timeline import SpecError

ACTION_LIBRARY = Path(__file__).resolve().parents[2] / "assets" / "blender" / "actions"
_TRAILING_OFFSET = re.compile(r"^(.*?)([+-]\s*\d+(?:\.\d+)?)\s*$")
_CUE_PREFIX = re.compile(r"^\s*cue:(.+?)(#\d+)?\s*([+-]\s*\d+(?:\.\d+)?)?\s*$")


def list_library() -> list[dict]:
    """List available action macros in assets/blender/actions/."""
    if not ACTION_LIBRARY.is_dir():
        return []
    items: list[dict] = []
    for p in sorted(ACTION_LIBRARY.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        items.append({
            "name": p.stem,
            "description": data.get("description") or "",
            "default_dur": data.get("default_dur"),
            "steps": len(data.get("steps") or []),
            "path": str(p),
        })
    return items


def _resolve_action_path(ref: str, base: Path | None) -> Path:
    name = ref[4:].strip() if ref.startswith("lib:") else ref.strip()
    fname = name if name.endswith(".json") else f"{name}.json"
    lib_path = ACTION_LIBRARY / fname
    if lib_path.is_file():
        return lib_path
    if base is not None:
        local = base / fname
        if local.is_file():
            return local
    p = Path(name)
    if p.is_absolute() and p.is_file():
        return p
    return lib_path


def load_action(ref: str, base: Path | None = None) -> dict:
    path = _resolve_action_path(ref, base)
    if not path.is_file():
        avail = ", ".join(item["name"] for item in list_library())
        raise SpecError(f"unknown action macro {ref!r} (available: {avail or 'none'})")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("steps"), list):
        raise SpecError(f"action macro {ref!r} ({path}) must be an object with a 'steps' list")
    return data


def shift_time(base_at, offset: float):
    """Shift a shot-spec time reference (seconds, 'S1+0.4', 'S1.end-0.2', 'cue:...') by offset seconds."""
    if abs(offset) < 1e-6:
        return base_at
    if isinstance(base_at, (int, float)) and not isinstance(base_at, bool):
        return round(float(base_at) + offset, 4)

    ref = str(base_at).strip()
    if ref.startswith("cue:"):
        m = _CUE_PREFIX.fullmatch(ref)
        if m:
            phrase, nth, existing_off = m.groups()
            cur = float(existing_off.replace(" ", "")) if existing_off else 0.0
            new_off = round(cur + offset, 4)
            head = f"cue:{phrase.strip()}{nth or ''}"
            return head if abs(new_off) < 1e-6 else f"{head}{new_off:+g}"

    # Non-cue: check if there is already an explicit float/decimal offset like S1+0.4 or S1.end-0.2
    # Avoid splitting shot IDs such as "take-2" unless an offset already uses '+' or a decimal '.'
    m = _TRAILING_OFFSET.fullmatch(ref)
    if m and (m.group(2).lstrip().startswith("+") or "." in m.group(2)):
        stem, existing_off = m.group(1).strip(), float(m.group(2).replace(" ", ""))
        new_off = round(existing_off + offset, 4)
        return stem if abs(new_off) < 1e-6 else f"{stem}{new_off:+g}"

    return f"{ref}{offset:+g}"


def _expand_beat(beat: dict, base: Path | None, seen: frozenset[str]) -> list[dict]:
    is_macro = beat.get("do") == "macro" or ("macro" in beat and "do" not in beat)
    if not is_macro:
        return [beat]

    ref = beat.get("action") or beat.get("macro")
    if not ref or not isinstance(ref, str):
        raise SpecError(f'macro beat at {beat.get("at")!r} needs "action" (macro name)')
    if "at" not in beat:
        raise SpecError(f'macro beat {ref!r} needs "at"')
    if ref in seen:
        raise SpecError(f"cyclic action macro reference: {ref!r}")

    macro = load_action(ref, base)
    default_dur = float(macro.get("default_dur") or 1.0)
    scale = 1.0
    if "dur" in beat:
        dur = beat["dur"]
        if isinstance(dur, bool) or not isinstance(dur, (int, float)) or dur <= 0:
            raise SpecError(f'macro beat {ref!r} at {beat["at"]!r}: "dur" must be > 0')
        scale = float(dur) / default_dur

    inherited = {
        k: beat[k]
        for k in ("who", "hand", "by")
        if k in beat
    }

    expanded: list[dict] = []
    for step in macro["steps"]:
        if not isinstance(step, dict) or "do" not in step:
            raise SpecError(f"invalid step in action macro {ref!r}: {step!r}")
        offset = float(step.get("offset", 0.0)) * scale
        out = {
            **inherited,
            **{k: v for k, v in step.items() if k not in ("offset", "until_offset")},
            "at": shift_time(beat["at"], offset),
        }
        if "dur" in step and not isinstance(step["dur"], bool) and isinstance(step["dur"], (int, float)):
            out["dur"] = round(float(step["dur"]) * scale, 4)
        if "until_offset" in step:
            out["until"] = shift_time(beat["at"], float(step["until_offset"]) * scale)
        expanded.extend(_expand_beat(out, base, seen | {ref}))
    return expanded


def expand_beats(beats: list[dict], base: Path | None = None) -> list[dict]:
    """Expand any macro beats in a beat list into primitive beats."""
    out: list[dict] = []
    for beat in beats:
        if isinstance(beat, dict):
            out.extend(_expand_beat(beat, base, frozenset()))
        else:
            out.append(beat)
    return out


def expand_spec(spec: dict, base: Path | None = None) -> dict:
    """Expand macro beats inside `spec` in place and return `spec`."""
    if isinstance(spec.get("beats"), list):
        spec["beats"] = expand_beats(spec["beats"], base)
    return spec
