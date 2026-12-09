"""Draft mouth cues from beat captions (Latin + CJK particle heuristics, pre-VO)."""

from __future__ import annotations

from typing import Any

_CHAR_MAP = {
    "a": "wide",
    "o": "wide",
    "e": "narrow",
    "i": "narrow",
    "y": "narrow",
    "u": "round",
    "w": "round",
    "s": "teeth",
    "t": "teeth",
    "c": "teeth",
    "z": "teeth",
    "m": "rest",
    "b": "rest",
    "p": "rest",
}

_CJK_MOUTH = {
    "啊": "wide",
    "呀": "wide",
    "哈": "wide",
    "大": "wide",
    "啦": "wide",
    "哦": "wide",
    "喔": "wide",
    "噢": "wide",
    "嗯": "rest",
    "呣": "rest",
    "唔": "rest",
    "呜": "round",
    "乎": "round",
    "呼": "round",
    "咦": "narrow",
    "嘻": "narrow",
    "咪": "narrow",
    "唧": "narrow",
    "嘶": "teeth",
    "嗤": "teeth",
    "嘿": "smile",
    "呵": "smile",
}

_VOWEL_CJK = set("啊呀哈哦喔噢啦咦嘻咪呜乎呼")


def _is_han(ch: str) -> bool:
    o = ord(ch)
    return 0x3400 <= o <= 0x9FFF or 0xF900 <= o <= 0xFAFF


def _mouth_from_han(ch: str) -> str:
    if ch in _CJK_MOUTH:
        return _CJK_MOUTH[ch]
    return ("wide", "narrow", "round", "smile")[ord(ch) % 4]


def mouth_from_char(ch: str) -> str:
    if _is_han(ch):
        return _mouth_from_han(ch)
    low = ch.lower()
    if not low.isalpha() or len(low) != 1:
        return "closed"
    return _CHAR_MAP.get(low, "smile")


def mouth_from_text(word: str) -> str:
    chars = [ch for ch in word if ch.isalpha() or _is_han(ch)]
    if not chars:
        return "closed"
    last = "smile"
    last_vowel = None
    for ch in chars:
        m = mouth_from_char(ch)
        last = m
        if ch.lower() in "aeiou" or ch in _VOWEL_CJK:
            last_vowel = m
    return last_vowel or last


def _tokenize_caption(caption: str) -> list[str]:
    text = caption.strip()
    if not text:
        return []
    if any(ch.isspace() for ch in text):
        return [w for w in text.split() if w]
    if any(_is_han(ch) for ch in text):
        chars = list(text)
        return ["".join(chars[i : i + 2]) for i in range(0, len(chars), 2)]
    return [w for w in text.split() if w]


def cues_from_caption(
    caption: str,
    *,
    start_frame: int = 0,
    char_frames: int = 3,
) -> list[dict[str, Any]]:
    words = _tokenize_caption(caption)
    cues: list[dict[str, Any]] = []
    f = start_frame
    per = max(1, char_frames)
    for w in words:
        units = max(1, sum(1 for ch in w if ch.isalpha() or _is_han(ch)))
        dur = max(per, units * per)
        cues.append(
            {
                "at": f,
                "dur": dur,
                "mouth": mouth_from_text(w),
                "word": w,
            }
        )
        f += dur + 2
    return cues


def lipsync_from_timeline(
    timeline: dict[str, Any],
    *,
    char_frames: int = 3,
) -> dict[str, Any]:
    beats_out: list[dict[str, Any]] = []
    for beat in timeline.get("beats") or []:
        caption = beat.get("caption")
        if not caption or not isinstance(caption, str):
            continue
        start = 0
        for a in beat.get("actions") or []:
            if a.get("kind") == "caption_cue":
                start = int(a.get("at") or 0)
                break
        abs_start = int(beat.get("from") or 0) + start
        cues = cues_from_caption(caption, start_frame=0, char_frames=char_frames)
        beats_out.append(
            {
                "beat_id": beat.get("id"),
                "from": abs_start,
                "caption": caption,
                "cues": cues,
            }
        )
    return {
        "version": "1.0",
        "method": "spelling_guess_latin_cjk",
        "char_frames": char_frames,
        "beats": beats_out,
        "film_regen_allowed": False,
        "notes": "Latin + CJK particles; other Han uses stable hash. Replace after VO align.",
    }
