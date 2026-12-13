# vibe-edl (Lane 3 reel smoke)

Sample EDL + commands for the footage-first path adapted from
[davidcervinka/vibe-editing](https://github.com/davidcervinka/vibe-editing) (MIT). No third-party tree is vendored.

## Files

| File | Role |
|------|------|
| `edl.example.json` | Confirmed-plan shape (`schemas/artifacts/edl.schema.json`) |
| This README | How to scaffold and cut |

## Smoke (synthetic clips)

From the toolkit root:

```bash
# 1) Scaffold a gated project
mkdir -p projects/vibe-edl-smoke/raw
uv run tools/init_pipeline.py --project projects/vibe-edl-smoke --def footage-reel

# 2) Two short color clips as fake sources
ffmpeg -y -f lavfi -i color=c=blue:s=1280x720:d=3 -c:v libx264 -pix_fmt yuv420p projects/vibe-edl-smoke/raw/a.mp4
ffmpeg -y -f lavfi -i color=c=red:s=1280x720:d=3 -c:v libx264 -pix_fmt yuv420p projects/vibe-edl-smoke/raw/b.mp4

# 3) Minimal confirmed EDL (edit paths to match)
# Copy edl.example.json → projects/vibe-edl-smoke/artifacts/edl.json and simplify timeline to two clips.

# 4) Cut + self-eval
uv run tools/vibe_edit.py render-edl --project projects/vibe-edl-smoke --edl artifacts/edl.json --scene-plan
uv run tools/qc.py --render projects/vibe-edl-smoke/edit/final.mp4 --fix
```

Docs: `docs/vibe-editing.md`, `docs/editing-gotchas.md`, `docs/launch-video-archetypes.md`.
Bridge: `.cursor/skills/vibe-editing-bridge`.
