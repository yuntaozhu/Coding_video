#!/usr/bin/env python3
"""
Generate speech with Doubao / Volcengine Seed-TTS (openspeech unidirectional HTTP).

New console auth is a single API Key in X-Api-Key (no App ID). Pair resource id with
the speaker family: seed-tts-2.0 for *_uranus_bigtts voices, seed-tts-1.0 for moon/etc.

Usage:
    uv run tools/doubao_tts.py --text "你好，探奇星球" --output hello.mp3
    uv run tools/doubao_tts.py --text "你好" --speaker zh_female_vv_uranus_bigtts --output hello.mp3
    uv run tools/doubao_tts.py --list-voices

Env (.env):
    DOUBAO_TTS_API_KEY=...          # X-Api-Key (required)
    DOUBAO_TTS_RESOURCE_ID=seed-tts-2.0
    DOUBAO_TTS_VOICE=zh_female_vv_uranus_bigtts
"""
from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
import uuid
from pathlib import Path

import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent))
from config import (
    get_doubao_tts_api_key,
    get_doubao_tts_resource_id,
    get_doubao_tts_voice,
)

load_dotenv()

TTS_URL = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"
DEFAULT_RESOURCE = "seed-tts-2.0"
DEFAULT_VOICE = "zh_female_vv_uranus_bigtts"  # warm CN female, TTS 2.0

# A short built-in menu for --list-voices (console has the full catalog).
KNOWN_VOICES = [
    ("zh_female_vv_uranus_bigtts", "2.0", "温暖女声 VV"),
    ("zh_female_xiaohe_uranus_bigtts", "2.0", "亲切女声 小何"),
    ("zh_male_liufei_uranus_bigtts", "2.0", "沉稳男声 刘飞"),
    ("zh_female_shuangkuaisisi_moon_bigtts", "1.0", "爽快女声（需 seed-tts-1.0）"),
]


def get_audio_duration(file_path: str) -> float | None:
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "csv=p=0",
                file_path,
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            return float(result.stdout.strip())
    except (FileNotFoundError, ValueError):
        pass
    return None


def generate_audio(
    text: str,
    output_path: str | Path,
    *,
    speaker: str | None = None,
    resource_id: str | None = None,
    api_key: str | None = None,
    sample_rate: int = 24000,
    speech_rate: int = 0,
    emotion: str | None = None,
) -> dict:
    """Synthesize text to an mp3 via Doubao Seed-TTS. Returns result dict."""
    key = api_key or get_doubao_tts_api_key()
    if not key:
        raise RuntimeError(
            "DOUBAO_TTS_API_KEY missing. Create a key in the Doubao voice console "
            "(speech/new/setting/apikeys) and put it in .env."
        )
    voice = speaker or get_doubao_tts_voice() or DEFAULT_VOICE
    resource = resource_id or get_doubao_tts_resource_id() or DEFAULT_RESOURCE
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    headers = {
        "X-Api-Key": key,
        "X-Api-Resource-Id": resource,
        "X-Api-Request-Id": str(uuid.uuid4()),
        "Content-Type": "application/json",
    }
    audio_params: dict = {
        "format": "mp3",
        "sample_rate": sample_rate,
        "speech_rate": speech_rate,
    }
    if emotion:
        audio_params["emotion"] = emotion
    payload = {
        "user": {"uid": "agent-video-toolkit"},
        "req_params": {
            "text": text,
            "speaker": voice,
            "audio_params": audio_params,
        },
    }

    chunks: list[bytes] = []
    with requests.post(TTS_URL, headers=headers, json=payload, stream=True, timeout=120) as resp:
        if resp.status_code != 200:
            raise RuntimeError(
                f"Doubao TTS HTTP {resp.status_code}: {resp.text[:500]}"
            )
        for raw in resp.iter_lines(decode_unicode=True):
            if not raw:
                continue
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError as e:
                raise RuntimeError(f"Doubao TTS bad chunk: {raw[:200]}") from e
            code = msg.get("code")
            if code == 0 and msg.get("data"):
                chunks.append(base64.b64decode(msg["data"]))
            elif code == 20000000:
                break
            elif code not in (0, None) and code != 20000000:
                raise RuntimeError(
                    f"Doubao TTS error {code}: {msg.get('message') or msg}"
                )

    if not chunks:
        raise RuntimeError("Doubao TTS returned no audio data")

    out.write_bytes(b"".join(chunks))
    duration = get_audio_duration(str(out))
    return {
        "path": str(out),
        "duration": duration,
        "speaker": voice,
        "resource_id": resource,
        "chars": len(text),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Doubao / Volcengine Seed-TTS")
    parser.add_argument("--text", "-t", help="Text to speak")
    parser.add_argument("--output", "-o", help="Output .mp3 path")
    parser.add_argument("--speaker", "-s", help="Speaker id (voice)")
    parser.add_argument("--resource-id", help="X-Api-Resource-Id (default seed-tts-2.0)")
    parser.add_argument("--speech-rate", type=int, default=0, help="[-50,100], 0=normal")
    parser.add_argument("--emotion", help="Optional emotion tag if the voice supports it")
    parser.add_argument("--list-voices", action="store_true")
    args = parser.parse_args()

    if args.list_voices:
        print("Built-in voice shortcuts (full list is in the Doubao console):\n")
        print(f"{'Speaker':<42} {'Model':<6} Name")
        print("-" * 70)
        for sid, model, name in KNOWN_VOICES:
            print(f"{sid:<42} {model:<6} {name}")
        print("\nSet DOUBAO_TTS_VOICE / DOUBAO_TTS_RESOURCE_ID in .env to pick defaults.")
        return 0

    if not args.text or not args.output:
        parser.error("--text and --output are required (unless --list-voices)")

    result = generate_audio(
        args.text,
        args.output,
        speaker=args.speaker,
        resource_id=args.resource_id,
        speech_rate=args.speech_rate,
        emotion=args.emotion,
    )
    dur = f"{result['duration']:.2f}s" if result["duration"] else "?"
    print(f"ok  {result['path']}  {dur}  speaker={result['speaker']}  chars={result['chars']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
