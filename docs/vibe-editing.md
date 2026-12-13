# Footage-first reels (vibe-editing method)

Adapt [davidcervinka/vibe-editing](https://github.com/davidcervinka/vibe-editing) (MIT) into Lane **3** without vendoring that tree. Method only: inventory → confirm EDL → normalize beats → concat → score → captions last → self-eval → toolkit `qc.py`.

## When to use

| Brief | Path |
|-------|------|
| Talking-head / interview filler cuts | `video-use-bridge` (transcript + filmstrips) |
| Product / UI / multi-cam **reel** from a folder of clips | this doc + `vibe-editing-bridge` + `tools/vibe_edit.py` |
| Beat-matched code timeline | `openkatana-bridge` |

Keep toolkit TTS (`voiceover.py`) and music (ACE-Step) unless the user asks for another stack. Always finish publishes with `uv run tools/qc.py --render … --fix`.

Related: `docs/editing-gotchas.md`, `docs/launch-video-archetypes.md`, `docs/ui-spec-from-code.md`, `docs/broll-generative.md`, sample EDL `examples/vibe-edl/edl.example.json`, parallel overlay brief `vibe-editing-bridge/animation-slot-brief.md`.

## Contract

Confirmed plan lives at `artifacts/edl.json` (`schemas/artifacts/edl.schema.json`). Nothing is cut until the user confirms the plain-English plan (and ideally the EDL).

Scaffold a gated project:

```bash
uv run tools/init_pipeline.py --project projects/<name> --def footage-reel
```

## Agent loop

1. **Inventory.** `ffprobe` every file under `raw/` (or the drop folder); sample frames (`ffmpeg -ss … -frames:v 1`). Talking-head: prefer video-use / Scribe for word boundaries.
2. **Propose.** aspect, music vs VO, structure in plain English; write `artifacts/edl.json` only after confirm.
3. **Cut.** every beat to the same WxH@fps (default 1920x1080@30) via `vibe_edit extract` / `quad` / `endcard`.
4. **Assemble.** lossless `concat`, then `mux` (music + optional VO duck + loudnorm).
5. **Captions last.** burn after overlays so nothing hides them (toolkit caption tools or video-use).
6. **Self-eval.** `vibe_edit self-eval` samples cut frames + waveform + loudnorm into `artifacts/vibe_self_eval.json`. Fix and re-render before showing.
7. **Ship.** copy master to `out/`, then `qc.py --render --fix` and (if gated) `pipeline_gate.py --stage complete` after a real `render_review`.

One-shot after EDL confirm:

```bash
uv run tools/vibe_edit.py render-edl --project projects/<name> --edl artifacts/edl.json --scene-plan
uv run tools/qc.py --render projects/<name>/edit/final.mp4 --fix
```

## CLI map

| Step | Command |
|------|---------|
| Normalize beat | `uv run tools/vibe_edit.py extract --src … --start … --dur … --out edit/b1.mp4` |
| 2×2 | `… quad --dur 3 --out edit/quad.mp4 --cells A,2.5 … --sources A=raw/a.mp4 …` |
| Join | `… concat --out edit/picture.mp4 edit/*.mp4` |
| End card | `… endcard --out edit/end.mp4 --line1 … --line2 … [--bg …] [--mascot …]` |
| Score | `… mux --video edit/picture.mp4 --music audio/bed.mp3 --out edit/scored.mp4 [--vo …]` |
| Self-eval | `… self-eval --video edit/scored.mp4 --project projects/<name>` |
| EDL → final | `… render-edl --project projects/<name> [--scene-plan]` |

## Hard rules (from upstream GOTCHAS)

- Concat needs identical codec / size / fps / SAR (`setsar=1` on every beat).
- Prefer PIL PNG + overlay for text when FFmpeg lacks `drawtext` / `subtitles`.
- Pad VO before `sidechaincompress` or music truncates to the shorter key.
- Hard cuts for kinetic UI; dissolves fight mid-motion.
- Self-check the **render**, not only the sources.
- Do not vendor `vibe-editing` into this repo; reference the method and keep scripts in `tools/vibe_edit.py`.

## Bridge

`.cursor/skills/vibe-editing-bridge/SKILL.md`
