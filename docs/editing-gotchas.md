# Footage editing gotchas

Battle scars adapted from [davidcervinka/vibe-editing](https://github.com/davidcervinka/vibe-editing) `GOTCHAS.md` (MIT). Method only; do not vendor that tree. Prefer `tools/vibe_edit.py` for normalize / concat / mux.

## FFmpeg / build

- **No `libass` / `freetype`:** `subtitles`, `ass`, and `drawtext` may be missing. Render text as PIL PNGs + `overlay` with `enable='between(t,a,b)'`. Check: `ffmpeg -filters` for those names.
- **`force_style` commas break the filtergraph.** Prefer a styled `.ass`, or skip libass.
- **Concat needs identical specs.** `-c copy` only works when every segment shares codec, size, fps, timebase. Normalize beats first (`vibe_edit extract`), including fps (60/25 to 30).
- **Mixed SAR breaks concat.** Apply `setsar=1` on every input (done in `vibe_edit extract` / `quad`).
- **Silent framework renders.** Feed matched-length silence or mux music later; bare video concat can drop audio sync if some segments have audio and some do not.
- **Overlays show the wrong frame.** Reset with `setpts=PTS-STARTPTS+{offset}/TB` so overlay frame 0 lands at its window.
- **HDR tags on SDR exports.** Tone-map explicitly if the source is PQ/HLG. `vibe_edit extract --hdr auto` prepends zscale+tonemap when `color_transfer` is PQ/HLG; builds without those filters get a warning instead of a silent blow-out on social re-encodes.
- **Pixel-art scales blurry.** PIL `Image.NEAREST` / FFmpeg `-sws_flags neighbor`.

## Audio

- **`sidechaincompress` length = shorter input.** Pad the VO key (`apad` then `atrim`) to full picture length (`vibe_edit mux` does this).
- **Filter labels are single-use.** `asplit=2` when VO is both key and mix input.
- **Pops at cuts.** ~30 ms `afade` in/out at segment boundaries.
- **Social loudness.** Master to -14 LUFS (`loudnorm=I=-14:TP=-1.5`); toolkit publishes still end in `qc.py --render --fix`.

## Cutting

- **Cut on silence; snap to word boundaries.** Prefer transcript (video-use / Scribe) over guessing; pad edges 30 to 200 ms for ASR drift.
- **Dissolves fight kinetic UI.** Hard cuts read cleaner on typing / dashboard motion.
- **Do not span a source's internal cuts.** Map with a contact sheet; extend in/out so each beat contains its payoff.

## Reading footage (do not dump every frame)

- Start with `uv run tools/vibe_edit.py inventory --project …` (durations + a few sample JPGs).
- Talking-head: sibling `pack_transcripts.py` → `takes_packed.md`; use `timeline_view.py` only at decision points (`video-use-bridge`).
- Contact sheet for fast-intercut sources: `uv run tools/vibe_edit.py source-sheet --src … --out …sheet.png` (or ffmpeg `fps=2,tile=8x7`).
- Silence cut candidates: `uv run tools/vibe_edit.py silence-probe --src … [--out artifacts/silences.json]`.

## Process

- **Self-check the render, not the sources.** Sample cut-boundary frames + waveform from the final file (`vibe_edit self-eval`).
- Cap fix loops (about 3 passes), then flag what you cannot fix.
- Keep prior masters (`final_v1` …) when iterating approved patterns.
- Trust frames over lint: a clean lint is not a correct cut.

See also: `docs/vibe-editing.md`, `.claude/skills/ffmpeg/SKILL.md`.
