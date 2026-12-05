"""Reusable catalog for Blender sets, shots, props and sounds (runs inside Blender).

Everything here is lookup and merging, not geometry: sets/*.json, cameras/*.json, props/*.json,
sounds/*.json under assets/blender/, same pattern as cast.py and actions.py.

A spec names presets in five places, each may be a string ("preset": "night_blue" or
"lib:night_blue") or an object with overrides ({"name": ..., "palette": {...}} merges over the
preset):

    set.palette_preset  (or set.preset)  merges the set preset's palette (+kind if unset)
    shot.preset                          merges the shot fields of a camera preset under the shot
    set.props[].preset                   merges the prop fields of a props preset under the prop
    sounds_preset: "tap_bright" or [...], and sounds values "lib:tap_bright", become layers
    look_preset: "soft_key"              merges exposure/raytracing into the spec's look

Unknown preset names raise timeline.SpecError while validating, not a traceback later.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from timeline import SpecError

HERE = Path(__file__).resolve().parent
LIBRARY = HERE.parents[1] / "assets" / "blender"

KINDS = ("sets", "cameras", "props", "sounds", "lighting")
# the fields inside each preset file's merge, and the key they land on in a spec
FIELDS = {"sets": "palette", "cameras": "shot", "props": "prop", "sounds": "layers", "lighting": "look"}


def list_library(kind=None):
    """Every kind's preset names (id stems, sorted), or one kind's."""
    out = {}
    for k in (kind,) if kind else KINDS:
        folder = LIBRARY / k
        out[k] = sorted(p.stem for p in folder.glob("*.json")) if folder.is_dir() else []
    return out


def _ref_name(ref):
    """A preset reference: a name, or {"name": ..., ...overrides} (the "lib:" prefix tolerated)."""
    name = ref.get("name") if isinstance(ref, dict) else ref
    if not isinstance(name, str) or not name.strip():
        raise SpecError(f"a preset name is a string or an object with a \"name\": {ref!r}")
    return name.removeprefix("lib:")


def load(kind, ref, base=None):
    """Load one preset, for `library` and for expanding a spec. Unknown names are a SpecError."""
    if kind not in KINDS:
        raise SpecError(f"unknown library kind {kind!r} (have: {', '.join(KINDS)})")
    name = _ref_name(ref)
    path = LIBRARY / kind / (name + ".json")
    if not path.exists():
        have = list_library(kind)[kind]
        raise SpecError(f"unknown {kind} preset {name!r} (have: {', '.join(have)})")
    data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("name", name)
    return data


def _preset_block(ref):
    return ref if isinstance(ref, dict) else {}


def expand_spec(spec, base=None):
    """Expand preset references in place: set palette/kind, shot fields, prop fields, sounds."""
    st = spec.get("set") or {}
    if not isinstance(st, dict):
        return spec

    ref = st.pop("palette_preset", None)
    if ref is None:
        ref = st.pop("preset", None)
    else:
        st.pop("preset", None)
    if ref is not None:
        data = load("sets", ref)
        if not st.get("kind"):
            st["kind"] = data.get("kind", "desk_room")
        merged = dict(data.get("palette") or {})
        merged.update(_preset_block(ref).get("palette") or {})
        merged.update(st.get("palette") or {})
        st["palette"] = merged

    for shot in spec.get("shots", []) or []:
        if not isinstance(shot, dict) or shot.get("preset") is None:
            continue
        data = load("cameras", shot["preset"])
        merged = dict(data.get("shot") or {})
        merged.update(_preset_block(shot["preset"]).get("shot") or {})
        merged.update(shot)
        shot.clear()
        shot.update(merged)
        shot.pop("preset", None)

    for prop in st.get("props") or []:
        if not isinstance(prop, dict) or prop.get("preset") is None:
            continue
        data = load("props", prop["preset"])
        merged = dict(data.get("prop") or {})
        merged.update(_preset_block(prop["preset"]).get("prop") or {})
        merged.update(prop)
        prop.clear()
        prop.update(merged)
        prop.pop("preset", None)

    look_ref = spec.pop("look_preset", None)
    if look_ref is not None:
        data = load("lighting", look_ref)
        merged = dict(data.get("look") or {})
        merged.update(_preset_block(look_ref).get("look") or {})
        merged.update(spec.get("look") or {})
        spec["look"] = merged

    sounds = dict(spec.get("sounds") or {})
    preset_names = spec.pop("sounds_preset", None)
    if preset_names is not None:
        if not isinstance(preset_names, (str, list)):
            raise SpecError(f'"sounds_preset" is a name or a list of names: {preset_names!r}')
        for ref in [preset_names] if isinstance(preset_names, str) else preset_names:
            data = load("sounds", ref)
            override_event = ref.get("event") if isinstance(ref, dict) else None
            event_key = override_event or data.get("event") or _ref_name(ref)
            sounds.setdefault(event_key, data.get("layers") or [])
    for key, value in list(sounds.items()):
        if isinstance(value, str):
            sounds[key] = load("sounds", value).get("layers") or []
    if sounds:
        spec["sounds"] = sounds
    return spec
