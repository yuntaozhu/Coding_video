---
name: documentary-bridge
description: "YouTube documentary-autopilot route — research brief, named asset pack, Ken Burns compose, ≤120s chunks."
---

# Documentary stills bridge

Ref: https://youtu.be/P3foBOgR3EQ · case notes in
`docs/reference-cases/youtube-documentary-and-whiteboard.md`.

## When to use

Faceless history / essay film. Stills + cinematic VO. Not a product demo.

## Steps

1. Copy `templates/documentary-stills` → `projects/<name>`
2. `uv run tools/init_pipeline.py --project projects/<name> --def documentary-stills`
3. `documentary_pack.py topics|research|assets`
4. `archive_still_pack.py --apply` → fill `public/props/` from `archive_hunt.md`
5. Fill `VOICEOVER-SCRIPT.md` from cited research only
6. Generate VO via toolkit `/generate-voiceover` (or voiceover.py)
7. `documentary_pack.py captions` (whisper word timings)
8. `motion_to_scene_plan.py --apply`
9. `templates/documentary-stills/build.py --project projects/<name>` (burns caption pills when `.captions.json` exists)
10. Long: `chunk_concat.py` after part renders
11. `pipeline_gate` compose → contact sheet → `qc --fix` → complete
12. Optional evidence-board look: `.agents/skills/vintage-documentary` (HyperFrames); still finish with toolkit QC

## Hard rules

- No hallucinated history — `research_brief.json` before script
- Exact filenames in `asset_manifest.json`
- For every asset, record `source`, `license`, `license_status`, local `status`, and `approval` per
  `schemas/artifacts/asset_manifest.schema.json`; compose requires `approved` or `not_required` with a reason
- Use `license: "unknown"` and `license_status: "unverified"` unless a person has checked the license claim.
  The manifest and pipeline gate do not verify license terms or third-party rights
- Run `asset_manifest_check.py --project projects/<name>` after staging files; it reports declared status
  separately from local file presence
- Lock `render_runtime: ffmpeg`; do not silent-swap
- Read `openmontage-patterns` + `chunking-protocol.md`

## External tools (from the YouTube tutorial)

Prefer toolkit substitutes. Full matrix: `docs/reference-cases/youtube-documentary-and-whiteboard.md`.

| Need | Skip |
|------|------|
| Public-domain / archive stills into `public/props/` | Faceless Doc Studio Drive zip |
| `uv sync --extra whisper` for word timing | CapCut as required (use `chunk_concat` / OpenMotion) |
| Music bed (ACE-Step Modal or licensed file) | Second VO stack unless asked |
| Optional: `npx skills add kairo-labs-ai/vintage-documentary` for HyperFrames evidence board | |
