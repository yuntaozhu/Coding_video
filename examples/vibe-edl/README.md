# vibe-edl (Lane 3 reel smoke)

Sample EDL + commands for the footage-first path adapted from
[davidcervinka/vibe-editing](https://github.com/davidcervinka/vibe-editing) (MIT). No third-party tree is vendored.

## Files

| File | Role |
|------|------|
| `edl.example.json` | Confirmed-plan shape (`schemas/artifacts/edl.schema.json`) |
| This README | How to scaffold and cut |

## Full loop

From the toolkit root:

```bash
# 1) Scaffold
mkdir -p projects/vibe-edl-smoke/raw
uv run tools/init_pipeline.py --project projects/vibe-edl-smoke --def footage-reel --force

# 2) Drop sources (example: synthetic)
ffmpeg -y -f lavfi -i color=c=blue:s=1280x720:d=3 -c:v libx264 -pix_fmt yuv420p projects/vibe-edl-smoke/raw/a.mp4
ffmpeg -y -f lavfi -i color=c=red:s=1280x720:d=3 -c:v libx264 -pix_fmt yuv420p projects/vibe-edl-smoke/raw/b.mp4

# 3) Inventory + optional cut helpers
uv run tools/vibe_edit.py inventory --project projects/vibe-edl-smoke
uv run tools/vibe_edit.py source-sheet --src projects/vibe-edl-smoke/raw/a.mp4 --out projects/vibe-edl-smoke/artifacts/a.sheet.png
# talking-head: silence-probe + sibling video-use pack_transcripts (see video-use-bridge)

# 4) Confirm plan → write artifacts/edl.json (start from edl.example.json)

# 5) Cut (grade/HDR defaults on; overlays + captions if listed in EDL)
uv run tools/vibe_edit.py render-edl --project projects/vibe-edl-smoke --edl artifacts/edl.json --scene-plan

# 6) Gates + loudness
uv run tools/pipeline_gate.py --project projects/vibe-edl-smoke --stage compose
uv run tools/qc.py --render projects/vibe-edl-smoke/edit/final.mp4 --fix
```

## CLI map

| Step | Command |
|------|---------|
| Inventory | `vibe_edit inventory` |
| Silence cuts | `vibe_edit silence-probe --src …` |
| Source tile | `vibe_edit source-sheet --src … --out …` |
| Normalize | `vibe_edit extract --grade auto --hdr auto` |
| Assemble | `vibe_edit render-edl` / `composite` / `burn-captions` |
| Self-eval | `vibe_edit self-eval` |

Docs: `docs/vibe-editing.md`, `docs/editing-gotchas.md`, `docs/launch-video-archetypes.md`.  
Bridge: `.cursor/skills/vibe-editing-bridge`.
