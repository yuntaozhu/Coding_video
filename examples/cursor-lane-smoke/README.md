# Cursor four-lane smoke

A checklist example (no full film). Use it to prove this machine's Cursor AI Coding Video hub before a real brief.

## 0. Doctor

From the toolkit root:

```bash
uv run tools/cursor_ecosystem_doctor.py
# or: uv run tools/verify_setup.py --ecosystem
```

Required checks must pass. Optional gaps (ElevenLabs for video-use, CartCut desktop open, OpenMotion OAuth) are fine until you need that lane.

## Lane 1: Generate

- Remotion: `examples/hello-world` → `npm run studio` / `npm run render`
- On Windows, if full `npm run render` hits `EPIPE`, use: `npx remotion render src/index.ts SprintReview out/preview.mp4 --scale=0.5 --concurrency=1`
- Silent Remotion masters fail `qc.py --render` with "no audio track"; that is expected until VO is added
- Core FFmpeg+QC path (with audio): see **Results** below
- Bridges: `.cursor/skills/remotion-bridge`, `remocn-bridge`, `handdrawn-bridge`

## Lane 2: Studio + templates

- OpenMotion Cloud MCP: authorize `openmotion` in Cursor (`https://motion.open-design.ai/mcp`)
- HyperFrames: `npx hyperframes --version` then a short HTML title via `.agents/skills/hyperframes`
- CartCut: open the desktop app, then enable `cartcut` MCP
- Bridges: `openmotion-bridge`, `hyperframes-bridge`, `cartcut-bridge`

## Lane 3: Edit footage

- video-use: set `ELEVENLABS_API_KEY` in `G:\AICodingVideo\video-use\.env`, drop takes in a folder, follow `.agents/skills/video-use/SKILL.md`
- vibe-editing method (product/UI reel, no sibling required): `uv run tools/vibe_edit.py --help`; sample `examples/vibe-edl/`; bridge `vibe-editing-bridge`; def `footage-reel`
- OpenKatana: project `G:\AICodingVideo\OpenKatana\projects\cursor-lane-smoke` (create with `project-init` if missing). MCP `openkatana` or CLI `.venv\Scripts\python.exe -m openkatana`
- Bridges: `video-use-bridge`, `vibe-editing-bridge`, `openkatana-bridge`
- Always self-eval then `qc.py --fix` for toolkit publish (`docs/qc.md`)

## Lane 4: Timeline MCP

- Pireel: hosted MCP in `.cursor/mcp.json`
- OpenChatCut: start the sibling app, then `openchatcut` MCP at `http://localhost:5199/api/external-mcp/mcp`
- Bridges: `pireel-bridge`, `openchatcut-bridge`

## Mixed engines

Stitch with FFmpeg concat (see `.claude/skills/ffmpeg`), then:

```bash
uv run tools/qc.py --render out/joined.mp4 --fix
```

Public words: `uv run tools/copy_lint.py`.

## Results (this machine, 2026-12-01)

| Step | Result |
|------|--------|
| `cursor_ecosystem_doctor.py` | Required checks passed (optional: video-use ElevenLabs key empty) |
| Remotion `hello-world` full render | Failed once with `EPIPE` at concurrency 4 |
| Remotion `out/preview.mp4` (`--scale=0.5 --concurrency=1`) | OK (~469 KB, silent; QC reports no audio) |
| FFmpeg 3s tone + color → `out/lane-core-ffmpeg.mp4` | OK |
| `qc.py --render out/lane-core-ffmpeg.mp4 --fix` | PASS at -14.0 LUFS |
| OpenKatana `projects/cursor-lane-smoke` | `project-init` done |
| `quick-spot` moviepy build | MemoryError on this host; skip for smoke |
