---
name: "vibe-editing-bridge"
description: "Footage-first reel edit (davidcervinka/vibe-editing method): confirm EDL, normalize beats, concat, score, captions last, self-eval. Use with tools/vibe_edit.py; finish with toolkit qc.py."
---

# vibe-editing bridge

Lane **3: Edit raw footage** for product / UI / multi-cam **reels** (not only talking-head filler).

Upstream method: https://github.com/davidcervinka/vibe-editing (MIT). Do **not** vendor that tree. Toolkit port: `tools/vibe_edit.py`, `docs/vibe-editing.md`, `schemas/artifacts/edl.schema.json`, def `footage-reel`.

## When

| Have | Use |
|------|-----|
| Interview / talking-head takes, filler words | `video-use-bridge` first |
| Folder of product/UI/screen clips → short reel | this bridge |
| Music / cadence timeline on footage | `openkatana-bridge` after cuts |

## Production loop

1. Drop sources in `projects/<name>/raw/` (leave them untouched).
2. Inventory:

```bash
uv run tools/vibe_edit.py inventory --project projects/<name>
```

Ask aspect / music vs VO / structure. For talking-head takes, also use `video-use-bridge` packed transcripts.
3. Write plain-English plan; **wait for confirm**; then `artifacts/edl.json`.
4. Scaffold if gated:

```bash
uv run tools/init_pipeline.py --project projects/<name> --def footage-reel
```

5. Render:

```bash
uv run tools/vibe_edit.py render-edl --project projects/<name> --edl artifacts/edl.json --scene-plan
```

6. Captions **after** picture lock. Voice/music via toolkit tools unless the user asks otherwise.
7. Read `artifacts/vibe_self_eval.json` (and sample JPGs); fix cuts; re-render.
8. `uv run tools/qc.py --render projects/<name>/edit/final.mp4 --fix` (or copy into `out/` first).
9. Gated: inspect master, write `artifacts/render_review.json`, then `pipeline_gate.py --stage complete`.

## Overlays in parallel

For multiple motion slots on the same reel, spawn one Cursor Task per slot using
`animation-slot-brief.md` in this folder. Do not build slots sequentially when they are independent.
Point each finished `render.mp4` from `artifacts/edl.json` → `overlays[]` (`file` + `start`/`end`).
`render-edl` composites them with PTS shift, then burns captions last.

## Do not

- Cut before the user confirms the plan / EDL.
- Replace toolkit loudness with a second master path; still end in `qc.py --fix`.
- Copy vibe-editing scripts into the monorepo; extend `tools/vibe_edit.py` instead.
- Hide captions under overlays; burn captions last.
