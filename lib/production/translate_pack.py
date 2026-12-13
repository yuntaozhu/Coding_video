"""Locale packs for translating a finished film's per-scene narration.

Layout under a project:

  public/audio/scenes/*.txt          # active narration (what Remotion / voiceover use)
  public/audio/locales/<lang>/scenes/*.txt[+.mp3]
  artifacts/translate_pack.json      # status for one target language at a time

The agent (or a human) edits the target locale .txt files; this module does not
call a machine-translation API. Synthetic UI locale swaps stay a note on the pack.
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PACK_VERSION = "1.0"


def scenes_dir(project: Path) -> Path:
    return project / "public" / "audio" / "scenes"


def locale_scenes_dir(project: Path, lang: str) -> Path:
    return project / "public" / "audio" / "locales" / _norm_lang(lang) / "scenes"


def pack_path(project: Path) -> Path:
    return project / "artifacts" / "translate_pack.json"


def _norm_lang(lang: str) -> str:
    return lang.strip().replace("_", "-").lower()


def list_scene_txts(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    return sorted(p for p in directory.glob("*.txt") if p.is_file())


def spoken_fingerprint(text: str) -> str:
    """Normalize for "still the source language" checks."""
    return " ".join(text.replace("\r\n", "\n").split()).strip().lower()


def empty_pack(
    *,
    project_id: str | None,
    source_lang: str,
    target_lang: str,
    scenes: list[str],
) -> dict[str, Any]:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "version": PACK_VERSION,
        "id": project_id,
        "source_lang": _norm_lang(source_lang),
        "target_lang": _norm_lang(target_lang),
        "active_lang": _norm_lang(source_lang),
        "created": now,
        "updated": now,
        "scenes": {
            name: {
                "status": "pending",  # pending | translated | voiced | active
                "identical_to_source": True,
                "has_mp3": False,
            }
            for name in scenes
        },
        "ui_locale_note": (
            "For synthetic UI films, also point rebuilt screens at the app's own "
            f"locale files for {_norm_lang(target_lang)} before render."
        ),
        "next": [
            f"Edit public/audio/locales/{_norm_lang(target_lang)}/scenes/*.txt",
            f"uv run tools/translate_film.py check --project <proj> --lang {_norm_lang(target_lang)}",
            f"uv run tools/translate_film.py voice --project <proj> --lang {_norm_lang(target_lang)}",
            f"uv run tools/translate_film.py activate --project <proj> --lang {_norm_lang(target_lang)}",
            "uv run tools/sync_timing.py --project <proj> --apply",
            "uv run tools/captions.py … then re-render and qc.py --render --fix",
        ],
    }


def write_pack(project: Path, pack: dict[str, Any]) -> Path:
    path = pack_path(project)
    path.parent.mkdir(parents=True, exist_ok=True)
    pack = dict(pack)
    pack["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    path.write_text(json.dumps(pack, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def load_pack(project: Path) -> dict[str, Any] | None:
    path = pack_path(project)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def init_pack(
    project: Path,
    *,
    target_lang: str,
    source_lang: str = "en",
    force: bool = False,
) -> dict[str, Any]:
    """Copy active scenes into source + target locale folders; write pack."""
    src = scenes_dir(project)
    txts = list_scene_txts(src)
    if not txts:
        raise FileNotFoundError(f"No scene .txt files under {src}")

    source_lang = _norm_lang(source_lang)
    target_lang = _norm_lang(target_lang)
    if source_lang == target_lang:
        raise ValueError("source_lang and target_lang must differ")

    source_loc = locale_scenes_dir(project, source_lang)
    target_loc = locale_scenes_dir(project, target_lang)
    source_loc.mkdir(parents=True, exist_ok=True)
    target_loc.mkdir(parents=True, exist_ok=True)

    names: list[str] = []
    for txt in txts:
        names.append(txt.name)
        dest_src = source_loc / txt.name
        if force or not dest_src.is_file():
            shutil.copy2(txt, dest_src)
        mp3 = txt.with_suffix(".mp3")
        if mp3.is_file() and (force or not (source_loc / mp3.name).is_file()):
            shutil.copy2(mp3, source_loc / mp3.name)

        dest_tgt = target_loc / txt.name
        if force or not dest_tgt.is_file():
            shutil.copy2(txt, dest_tgt)

    project_id = None
    pj = project / "project.json"
    if pj.is_file():
        try:
            project_id = json.loads(pj.read_text(encoding="utf-8")).get("name")
        except (OSError, json.JSONDecodeError):
            project_id = project.name
    else:
        project_id = project.name

    pack = empty_pack(
        project_id=project_id,
        source_lang=source_lang,
        target_lang=target_lang,
        scenes=names,
    )
    refresh_scene_status(project, pack)
    write_pack(project, pack)
    return pack


def refresh_scene_status(project: Path, pack: dict[str, Any]) -> dict[str, Any]:
    source_lang = _norm_lang(str(pack.get("source_lang") or "en"))
    target_lang = _norm_lang(str(pack.get("target_lang") or ""))
    source_loc = locale_scenes_dir(project, source_lang)
    target_loc = locale_scenes_dir(project, target_lang)
    scenes = pack.setdefault("scenes", {})
    for name, entry in list(scenes.items()):
        if not isinstance(entry, dict):
            continue
        src_txt = source_loc / name
        tgt_txt = target_loc / name
        tgt_mp3 = target_loc / Path(name).with_suffix(".mp3").name
        identical = True
        if src_txt.is_file() and tgt_txt.is_file():
            identical = spoken_fingerprint(src_txt.read_text(encoding="utf-8")) == spoken_fingerprint(
                tgt_txt.read_text(encoding="utf-8")
            )
        entry["identical_to_source"] = identical
        entry["has_mp3"] = tgt_mp3.is_file()
        if entry.get("status") == "active":
            continue
        if entry["has_mp3"] and not identical:
            entry["status"] = "voiced"
        elif not identical:
            entry["status"] = "translated"
        else:
            entry["status"] = "pending"
    return pack


def check_pack(
    project: Path,
    pack: dict[str, Any],
    *,
    allow_identical: bool = False,
) -> list[str]:
    """Return human-readable problems (empty = ok)."""
    refresh_scene_status(project, pack)
    problems: list[str] = []
    target = pack.get("target_lang")
    target_loc = locale_scenes_dir(project, str(target))
    scenes = pack.get("scenes") or {}
    if not scenes:
        problems.append("pack has no scenes")
    for name, entry in scenes.items():
        if not isinstance(entry, dict):
            continue
        path = target_loc / name
        if not path.is_file():
            problems.append(f"missing {path.relative_to(project)}")
            continue
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            problems.append(f"{name} is empty")
        if entry.get("identical_to_source") and not allow_identical:
            problems.append(f"{name} still matches the source language text")
    return problems


def activate_locale(
    project: Path,
    pack: dict[str, Any],
    *,
    lang: str | None = None,
) -> dict[str, Any]:
    """Copy locale scenes (+ mp3 when present) into the active public/audio/scenes."""
    lang = _norm_lang(lang or str(pack.get("target_lang") or ""))
    source_lang = _norm_lang(str(pack.get("source_lang") or "en"))
    loc = locale_scenes_dir(project, lang)
    txts = list_scene_txts(loc)
    if not txts:
        raise FileNotFoundError(f"No locale scenes under {loc}")

    active = scenes_dir(project)
    # Ensure source archive exists before overwrite
    if lang != source_lang:
        source_loc = locale_scenes_dir(project, source_lang)
        source_loc.mkdir(parents=True, exist_ok=True)
        for txt in list_scene_txts(active):
            dest = source_loc / txt.name
            if not dest.is_file():
                shutil.copy2(txt, dest)
            mp3 = txt.with_suffix(".mp3")
            if mp3.is_file() and not (source_loc / mp3.name).is_file():
                shutil.copy2(mp3, source_loc / mp3.name)

    active.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for txt in txts:
        shutil.copy2(txt, active / txt.name)
        copied.append(txt.name)
        mp3 = txt.with_suffix(".mp3")
        if mp3.is_file():
            shutil.copy2(mp3, active / mp3.name)

    refresh_scene_status(project, pack)
    for name, entry in (pack.get("scenes") or {}).items():
        if isinstance(entry, dict) and name in copied:
            entry["status"] = "active"
    pack["active_lang"] = lang
    write_pack(project, pack)
    _touch_project_locale(project, lang)
    return {"active_lang": lang, "scenes": copied, "dir": str(active)}


def _touch_project_locale(project: Path, lang: str) -> None:
    pj = project / "project.json"
    if not pj.is_file():
        return
    try:
        data = json.loads(pj.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return
    audio = data.setdefault("audio", {})
    if not isinstance(audio, dict):
        return
    vo = audio.setdefault("voiceover", {})
    if isinstance(vo, dict):
        vo["locale"] = lang
        vo["status"] = "present"
        vo["mode"] = "per_scene"
    data["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    pj.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def pack_summary(pack: dict[str, Any]) -> dict[str, Any]:
    scenes = pack.get("scenes") or {}
    counts = {"pending": 0, "translated": 0, "voiced": 0, "active": 0}
    for entry in scenes.values():
        if not isinstance(entry, dict):
            continue
        st = str(entry.get("status") or "pending")
        counts[st] = counts.get(st, 0) + 1
    return {
        "source_lang": pack.get("source_lang"),
        "target_lang": pack.get("target_lang"),
        "active_lang": pack.get("active_lang"),
        "scene_count": len(scenes),
        "counts": counts,
    }
