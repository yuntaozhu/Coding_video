# Generative b-roll (optional)

When you need footage you do not have (establishing shot, abstract transition, product still in motion), generate a short clip and fold it into the cut like any other EDL beat. Prefer toolkit GPU tools first; hosted APIs stay opt-in.

## Default (this toolkit)

| Need | Tool |
|------|------|
| Text-bearing still / card | Ideogram 4 (`docs/image-tools.md`) |
| Background plate (text overlaid later) | FLUX.2 |
| Short motion from a still | `ltx2.py --input` (`docs/ltx-coding.md`) |
| Normalize into a reel | `uv run tools/vibe_edit.py extract …` then EDL |

Keep generative shots short (about 2–4s). Grade toward the rest of the reel. Match push-in / push-out direction with neighbouring beats.

## Opt-in hosted routes (do not vendor)

Only when the user asks and keys are present. Do not make these the default path.

| Route | How | Notes |
|-------|-----|-------|
| [Higgsfield](https://higgsfield.ai/) MCP | Agent calls generate_image / generate_video / reframe / upscale in conversation | Enable MCP in the host; no glue code in this repo |
| [Runway](https://runwayml.com/) REST | Image-to-video poll + download | Script lives upstream in vibe-editing `scripts/gen_broll_runway.py`; keep as sibling reference, or ask before adding a toolkit wrapper |
| [RunAPI LTX-2.5](https://runapi.ai/models/ltx-video) | `uv run tools/ltx_runapi.py t2v\|i2v\|a2v …` when `RUNAPI_API_KEY` is set | Hosted Fast/Pro + **audio-to-video**. Media inputs need HTTPS URLs. Persist `*.task.json` and resume the same task id; never open a second paid task without `--force-new`. Do not vendor [runapi-ai/ltx-video](https://github.com/runapi-ai/ltx-video). |

Upstream method notes: [vibe-editing BROLL.md](https://github.com/davidcervinka/vibe-editing/blob/main/BROLL.md) (MIT).

## Fold into Lane 3

1. Download / render the clip into `projects/<name>/raw/` or `edit/broll/`.
2. Normalize to project WxH@fps (`vibe_edit extract`).
3. Reference it from `artifacts/edl.json` as a `clip` beat.
4. Self-eval + `qc.py --render --fix` as usual (`docs/vibe-editing.md`).
