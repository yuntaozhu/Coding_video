# tone-offline

Programmatic bed + kick baked to WAV for Remotion / FFmpeg (JS audio layer).

```bash
npm install
npm run bake   # → out/bed.wav  (OfflineAudioContext on Node)
```

Browser path (full **Tone.Offline** + Transport scheduling): open
`bake-browser.html` in Chrome and click Bake. Prefer that when you need Tone
FX graphs; Node bake uses the same offline contract because Tone's Listener
Param wrapping does not accept `node-web-audio-api` AudioParams yet.

Then:

```bash
uv sync --extra audio
uv run tools/audio_features.py --input examples/tone-offline/out/bed.wav --fps 30 --out artifacts/audio_features.json
```

Or mix under a picture with `tools/addmusic.py`. Do **not** run `Tone.Transport`
inside Remotion frame render. ACE-Step (`music_gen.py`) stays the default for
full AI beds; this example is for short, code-timed hits and pads.
