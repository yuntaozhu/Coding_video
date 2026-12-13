"""LTX prompt lint aligned with Lightricks / LTX-2.5 Agent Prompt Skill rules."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Structured tags the Gemma encoder handles poorly.
_FORBIDDEN_STRUCTURE = [
    (re.compile(r"(?im)^\s*shot\s*\d+\s*:", re.M), "numbered Shot N: labels — use prose cuts (hard cut / match cut)"),
    (re.compile(r"(?im)^\s*scene\s*\d+\s*:", re.M), "Scene N: labels — write chronological prose"),
    (re.compile(r"```"), "markdown fences around the prompt"),
    (re.compile(r"^\s*[-*]\s+", re.M), "markdown bullet lists"),
    (re.compile(r"\{[^{}]{0,80}:[^{}]{0,80}\}"), "JSON-like key:value blobs"),
]

_EMOTION_LABELS = re.compile(
    r"\b(looks?|seems?|feels?|appears?)\s+(sad|happy|angry|confused|scared|excited|lonely|depressed)\b",
    re.I,
)

_ACTION_VERBS = re.compile(
    r"\b(walks?|runs?|jumps?|flies?|turns?|opens?|closes?|picks?\s+up|puts?\s+down|"
    r"throws?|catches?|climbs?|falls?|sits?|stands?|waves?|claps?|sneezes?|"
    r"pushes?|pulls?|snaps?|scuttles?|glides?|drifts?|zooms?|pans?|dollies?|"
    r"orbits?|tracks?|tilts?|cranes?)\b",
    re.I,
)

_STATIC_APPEARANCE = re.compile(
    r"\b(wearing|dressed in|has\s+\w+\s+hair|orange\s+shirt|blue\s+dinosaur|"
    r"pixar|picture-book|3d\s+stylized|matte\s+cartoon)\b",
    re.I,
)


@dataclass
class LintHit:
    level: str  # error | warn
    rule: str
    message: str


def _word_count(text: str) -> int:
    return len(re.findall(r"\S+", text))


def lint_prompt(
    prompt: str,
    *,
    mode: str = "t2v",
    duration_sec: float | None = None,
    max_words: int = 220,
) -> list[LintHit]:
    """Lint a prompt. mode: t2v | i2v | a2v | multishot."""
    hits: list[LintHit] = []
    text = (prompt or "").strip()
    if not text:
        hits.append(LintHit("error", "empty", "prompt is empty"))
        return hits

    for rx, why in _FORBIDDEN_STRUCTURE:
        if rx.search(text):
            hits.append(LintHit("error", "structure", why))

    if _EMOTION_LABELS.search(text):
        hits.append(
            LintHit(
                "warn",
                "emotion_label",
                "abstract emotion labels — prefer physical cues (eyes lower, grips the cup)",
            )
        )

    words = _word_count(text)
    if words > max_words:
        hits.append(LintHit("warn", "length", f"{words} words > {max_words}; trim for Gemma focus"))

    if duration_sec is not None and duration_sec >= 4 and words < 25:
        hits.append(
            LintHit(
                "warn",
                "under_specified",
                f"only {words} words for ~{duration_sec:.1f}s — expand camera/action/audio",
            )
        )

    verbs = _ACTION_VERBS.findall(text)
    # Density: roughly one dominant action per 2.5s
    if duration_sec and duration_sec > 0:
        budget = max(1, int(duration_sec / 2.5) + 1)
        if len(verbs) > budget + 2:
            hits.append(
                LintHit(
                    "error",
                    "action_density",
                    f"{len(verbs)} action-ish verbs for {duration_sec:.1f}s "
                    f"(budget ~{budget}); split the shot or drop compound actions",
                )
            )

    if mode in ("i2v", "a2v"):
        # I2V/A2V should describe motion/camera/sound, not re-paint the still.
        static_hits = len(_STATIC_APPEARANCE.findall(text))
        if static_hits >= 3 and len(verbs) < 2:
            hits.append(
                LintHit(
                    "warn",
                    "i2v_static",
                    "I2V/A2V prompt re-describes appearance; prefer what moves, camera, and sound",
                )
            )
        if not re.search(r"\b(camera|dolly|pan|push|pull|orbit|track|zoom|tilt|handheld)\b", text, re.I):
            if not verbs:
                hits.append(
                    LintHit(
                        "warn",
                        "i2v_motion",
                        "no camera or motion verbs; I2V/A2V needs incremental motion language",
                    )
                )

    if mode == "a2v":
        if not re.search(r"\b(rhythm|beat|tempo|pulse|audio|music|song|drum|follow)\b", text, re.I):
            hits.append(
                LintHit(
                    "warn",
                    "a2v_audio",
                    "A2V prose should say how motion follows the source audio (rhythm/beat)",
                )
            )

    if mode == "multishot":
        if not re.search(r"\b(hard cut|match cut|dissolve|fade|jump cut)\b", text, re.I):
            hits.append(
                LintHit(
                    "warn",
                    "multishot_transition",
                    "multishot prose should name transitions (hard cut / match cut / dissolve)",
                )
            )
        if re.search(r"(?im)^\s*shot\s*\d+", text):
            hits.append(LintHit("error", "multishot_list", "do not use a shot list; one chronological paragraph"))

    if mode == "t2v" and not re.search(r"\b(camera|shot|wide|close-up|closeup|aerial|dolly|pan)\b", text, re.I):
        hits.append(LintHit("warn", "camera", "no camera/shot language — LTX benefits from explicit framing"))

    return hits


def hits_block_render(hits: list[LintHit]) -> bool:
    return any(h.level == "error" for h in hits)
