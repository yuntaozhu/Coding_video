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

1. **Inventory.**

```bash
uv run tools/vibe_edit.py inventory --project projects/<name>
```

Writes `artifacts/inventory.md` + sample JPGs under `artifacts/inventory/frames/`. Talking-head: prefer video-use / Scribe for word boundaries (see `video-use-bridge`).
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

## Overlays + captions last

After picture concat, `render-edl` applies `overlays[]` with PTS shift
(`setpts=PTS-STARTPTS+t/TB`, gated `between`), then muxes audio, then burns
`subtitles` / `captions.file` **last** so nothing hides them.

```json
"overlays": [
  {"file": "edit/animations/slot_a/render.mp4", "start": 3.0, "end": 8.0}
],
"subtitles": "edit/master.srt"
```

Standalone:

```bash
uv run tools/vibe_edit.py composite --video edit/picture.mp4 --out edit/picture_ov.mp4 --project projects/<name> --overlay-json edit/_overlays.json
uv run tools/vibe_edit.py burn-captions --video edit/scored.mp4 --subs edit/master.srt --out edit/final.mp4
```

No libass: burn-captions falls back to PIL PNG overlays (dark text + white outline). Parallel slot brief: `vibe-editing-bridge/animation-slot-brief.md`.

## Grade + HDR

`extract` / `render-edl` default to `--grade auto` (subtle ±8% cleanup from signalstats) and `--hdr auto` (PQ/HLG → Rec.709 via zscale+tonemap when FFmpeg has those filters). Creative looks (`warm_cinematic`) are opt-in. Per-beat override: `"grade": "none"` on a timeline clip. Talking-head segments that keep source audio: `--keep-audio` (30 ms edge afades).

## Music snap (optional)

After a bed exists, snap flexible EDL / scene_plan cuts to onsets (±0.3s):

```bash
uv run tools/snap_cuts_to_beats.py --music public/audio/bed.mp3 --project projects/<name> [--apply]
```

See `docs/music-and-sound.md`. Judge by ear with `audition.py`.

## Compose gate (footage-reel)

For `render_runtime: ffmpeg` with `artifacts/edl.json` (or def `footage-reel`):

1. EDL is the cut source of truth (`validate_edl`).
2. Derive `scene_plan` with `render-edl --scene-plan` (`source: vibe_edit_edl`).
3. Compose warns if `vibe_self_eval.json` is missing; qc/complete require it.
4. Music-only reels: `audio.voiceover.status: none` (set automatically when EDL has no voiceover).

## Hard rules (from upstream GOTCHAS)

- Concat needs identical codec / size / fps / SAR (`setsar=1` on every beat).
- Prefer PIL PNG + overlay for text when FFmpeg lacks `drawtext` / `subtitles`.
- Pad VO before `sidechaincompress` or music truncates to the shorter key.
- Hard cuts for kinetic UI; dissolves fight mid-motion.
- Self-check the **render**, not only the sources.
- Do not vendor `vibe-editing` into this repo; reference the method and keep scripts in `tools/vibe_edit.py`.

## Bridge

`.cursor/skills/vibe-editing-bridge/SKILL.md`
