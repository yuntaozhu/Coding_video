"""Compile structured shot briefs into LTX cinematic prose (Gemma-friendly)."""

from __future__ import annotations

from typing import Any

from .prompt_rules import compile_a2v_motion, compile_i2v_motion


def compile_t2v_prose(brief: dict[str, Any] | None = None, **kwargs: str) -> str:
    """Six-part LTX prompt: shot → scene → action → character → camera → audio.

    Accept a ``brief`` dict and/or keyword overrides. Missing parts are skipped.
    Output is a single present-tense paragraph — never Shot N: / JSON / bullets.
    """
    b = dict(brief or {})
    b.update({k: v for k, v in kwargs.items() if v})

    # Multishot: optional cuts list → weave with named transitions
    cuts = b.get("cuts")
    if isinstance(cuts, list) and cuts:
        parts = []
        for i, cut in enumerate(cuts):
            if isinstance(cut, dict):
                if cut.get("prose"):
                    prose = str(cut["prose"]).strip()
                else:
                    sub = {k: cut.get(k, "") for k in (
                        "shot", "scene", "action", "character", "camera", "audio"
                    )}
                    prose = compile_t2v_prose(sub)
                trans = (cut.get("transition") or "hard cut").strip()
            else:
                prose = str(cut).strip()
                trans = "hard cut"
            prose = prose.rstrip(".")
            if not prose:
                continue
            if i == 0 or not parts:
                parts.append(prose)
            else:
                rest = prose[0].lower() + prose[1:] if len(prose) > 1 else prose.lower()
                parts.append(f"A {trans} transitions to {rest}")
        if not parts:
            raise ValueError("multishot brief.cuts produced empty prose")
        return ". ".join(parts) + "."

    shot = (b.get("shot") or b.get("framing") or "").strip()
    scene = (b.get("scene") or b.get("lighting") or "").strip()
    action = (b.get("action") or "").strip()
    character = (b.get("character") or b.get("subject") or "").strip()
    camera = (b.get("camera") or "").strip()
    audio = (b.get("audio") or b.get("sound") or "").strip()

    chunks: list[str] = []
    if shot:
        chunks.append(shot.rstrip("."))
    if scene:
        chunks.append(scene.rstrip("."))
    if action:
        chunks.append(action.rstrip("."))
    if character:
        chunks.append(character.rstrip("."))
    if camera:
        chunks.append(camera.rstrip("."))
    if audio:
        chunks.append(audio.rstrip("."))

    if not chunks:
        raise ValueError("compile_t2v_prose needs at least one of shot/scene/action/character/camera/audio")

    return ". ".join(chunks) + "."


def compile_shot_prompt(shot: dict[str, Any]) -> str:
    """Prefer explicit prompt; else compile from brief / i2v motion fields."""
    if shot.get("prompt"):
        return str(shot["prompt"]).strip()
    if shot.get("prompt_en"):
        return str(shot["prompt_en"]).strip()

    mode = shot.get("mode") or (
        "a2v"
        if shot.get("audio_url") or shot.get("source_audio_url")
        else ("i2v" if shot.get("input") or shot.get("still") else "t2v")
    )
    brief = shot.get("brief") or {}

    if mode == "i2v":
        return compile_i2v_motion(
            action=str(brief.get("action") or shot.get("action") or "subtle natural motion"),
            camera=str(brief.get("camera") or shot.get("camera") or "gentle camera move"),
            audio=str(brief.get("audio") or shot.get("audio") or ""),
            style_suffix="",  # never paste long look-sheets into I2V
        )

    if mode == "a2v":
        return compile_a2v_motion(
            action=str(brief.get("action") or shot.get("action") or "body moves with the rhythm"),
            camera=str(brief.get("camera") or shot.get("camera") or "steady frame, subtle drift"),
            audio_cue=str(brief.get("audio") or shot.get("audio_cue") or "follows the source audio beat"),
        )

    if mode == "multishot" and brief.get("cuts"):
        return compile_t2v_prose(brief)

    return compile_t2v_prose(brief)
