"""LTX prose prompt rules (Gemma / LTX-2.5 Agent Prompt Skill aligned)."""
from __future__ import annotations

import re
from typing import Any

# Structural anti-patterns for LTX Gemma encoder
FORBIDDEN_PATTERNS = [
    (re.compile(r"(?im)^\s*shot\s*\d+\s*:"), "numbered Shot N: labels"),
    (re.compile(r"(?im)^\s*scene\s*\d+\s*:"), "numbered Scene N: labels"),
    (re.compile(r"(?is)^\s*\{"), "JSON object prompt"),
    (re.compile(r"(?m)^\s*[-*]\s+\S"), "markdown bullet list"),
    (re.compile(r"(?m)^\s*\d+\.\s+\S"), "numbered list"),
    (re.compile(r"`{3}"), "markdown code fence"),
]

ABSTRACT_EMOTION = re.compile(
    r"\b(sad|happy|angry|confused|excited|lonely|afraid|joyful|depressed|anxious)\b",
    re.I,
)

ACTION_VERBS = re.compile(
    r"\b(walks?|runs?|jumps?|flies?|turns?|opens?|closes?|picks?|drops?|throws?|"
    r"pushes?|pulls?|snaps?|claps?|sneezes?|waves?|looks?|points?|builds?|"
    r"glides?|orbits?|zooms?|pans?|tracks?|dollies?|cranes?)\b",
    re.I,
)

CAMERA_WORDS = re.compile(
    r"\b(camera|push-?in|pull-?back|dolly|orbit|crane|handheld|static|pan|tilt|"
    r"tracking|close-?up|wide|medium|overhead|low angle|high angle)\b",
    re.I,
)

AUDIO_WORDS = re.compile(
    r"\b(sound|audio|ambient|footsteps?|whisper|music|rain|whoosh|click|voice|"
    r"dialogue|foley|hum|rustle)\b",
    re.I,
)


def lint_prompt(text: str, *, mode: str = "t2v", duration_sec: float = 5.0) -> list[dict[str, str]]:
    """Return list of {level, code, message} findings."""
    findings: list[dict[str, str]] = []
    s = (text or "").strip()
    if not s:
        findings.append({"level": "error", "code": "empty", "message": "prompt is empty"})
        return findings

    for pat, name in FORBIDDEN_PATTERNS:
        if pat.search(s):
            findings.append(
                {
                    "level": "error",
                    "code": "structure",
                    "message": f"forbidden structure ({name}); use flowing cinematic prose",
                }
            )

    if ABSTRACT_EMOTION.search(s) and not re.search(
        r"\b(eyes?|lips?|shoulders?|hands?|grips?|tremble|slump|widen)\b", s, re.I
    ):
        findings.append(
            {
                "level": "warn",
                "code": "abstract_emotion",
                "message": "abstract emotion label without physical cue — prefer body language",
            }
        )

    verbs = ACTION_VERBS.findall(s)
    # Action density: ~1 dominant action per 2.5s
    budget = max(1, int(duration_sec / 2.5) + (1 if duration_sec % 2.5 > 1.0 else 0))
    # Camera verbs count less as "story actions"
    story_verbs = [v for v in verbs if v.lower() not in {"zooms", "zoom", "pans", "pan", "tracks", "track", "orbits", "orbit", "dollies", "dolly", "cranes", "crane", "glides", "glide"}]
    if len(set(v.lower() for v in story_verbs)) > budget + 1:
        findings.append(
            {
                "level": "warn",
                "code": "action_density",
                "message": (
                    f"~{len(set(v.lower() for v in story_verbs))} distinct actions in "
                    f"{duration_sec:.1f}s (budget ≈{budget}); split shots or simplify"
                ),
            }
        )

    if not CAMERA_WORDS.search(s):
        findings.append(
            {
                "level": "warn",
                "code": "no_camera",
                "message": "no camera / framing terms — specify move or static frame",
            }
        )

    if mode == "i2v":
        # I2V should emphasize motion/sound, not re-paint the still
        words = len(s.split())
        if words > 120:
            findings.append(
                {
                    "level": "warn",
                    "code": "i2v_verbose",
                    "message": "I2V prompt is long; prefer motion + camera + audio deltas only",
                }
            )

    if not AUDIO_WORDS.search(s):
        findings.append(
            {
                "level": "info",
                "code": "no_audio",
                "message": "no audio/foley terms — LTX can generate synced audio if described",
            }
        )

    return findings


def lint_shot(shot: dict[str, Any]) -> list[dict[str, str]]:
    mode = shot.get("mode") or ("i2v" if shot.get("still") or shot.get("input") else "t2v")
    dur = float(shot.get("target_sec") or shot.get("duration_sec") or 5)
    prompt = shot.get("prompt_en") or shot.get("prompt") or shot.get("en") or ""
    findings = lint_prompt(prompt, mode=mode, duration_sec=dur)

    w = int(shot.get("width") or 768)
    h = int(shot.get("height") or 448)
    if w % 64 or h % 64:
        findings.append(
            {
                "level": "error",
                "code": "resolution",
                "message": f"{w}x{h} must be divisible by 64",
            }
        )
    frames = shot.get("num_frames")
    if frames is not None:
        n = int(frames)
        if (n - 1) % 8 != 0:
            findings.append(
                {
                    "level": "error",
                    "code": "frames",
                    "message": f"num_frames={n} must satisfy (n-1)%8==0",
                }
            )
    if mode == "i2v" and not (shot.get("still") or shot.get("input")):
        findings.append(
            {"level": "error", "code": "i2v_missing_still", "message": "i2v mode needs still/input"}
        )
    return findings


def compile_i2v_motion(
    *,
    action: str,
    camera: str = "gentle camera move",
    audio: str = "",
    style_suffix: str = "",
) -> str:
    """Compile a short I2V motion-only prose prompt (no static re-description)."""
    parts = [
        action.strip().rstrip("."),
        camera.strip().rstrip("."),
    ]
    if audio.strip():
        parts.append(audio.strip().rstrip("."))
    prose = ". ".join(p for p in parts if p) + "."
    if style_suffix.strip():
        prose = f"{prose} {style_suffix.strip()}"
    return prose


def compile_a2v_motion(
    *,
    action: str,
    camera: str = "steady frame, subtle drift",
    audio_cue: str = "moves with the source audio",
) -> str:
    """Compile A2V prose: motion that follows the bed; never ask for readable text."""
    parts = [
        action.strip().rstrip("."),
        camera.strip().rstrip("."),
        audio_cue.strip().rstrip("."),
    ]
    return ". ".join(p for p in parts if p) + "."
