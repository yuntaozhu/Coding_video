# documentary-stills

Faceless historical / essay documentary from **researched stills + VO**.

YouTube pattern: https://youtu.be/P3foBOgR3EQ  
Toolkit case: `docs/reference-cases/youtube-documentary-and-whiteboard.md`

## Flow

```bash
# 1. Scaffold
cp -r templates/documentary-stills projects/my-doc
uv run tools/init_pipeline.py --project projects/my-doc --def documentary-stills

# 2. Research → script → named assets
uv run tools/documentary_pack.py topics --project projects/my-doc --apply
uv run tools/documentary_pack.py research --project projects/my-doc --topic "YOUR TOPIC" --apply
# edit VOICEOVER-SCRIPT.md, then:
uv run tools/documentary_pack.py assets --project projects/my-doc --apply
# drop / generate files into public/props exactly as listed
uv run tools/archive_still_pack.py --project projects/my-doc --apply

# 3. VO (toolkit voiceover), word captions, MOTION → scene_plan
uv run tools/documentary_pack.py captions --project projects/my-doc
uv run tools/motion_to_scene_plan.py --project projects/my-doc --apply

# 4. Compose (Ken Burns moviepy + caption pills when .captions.json exists)
uv run templates/documentary-stills/build.py --project projects/my-doc

# Long films: render ≤120s parts, then
uv run tools/chunk_concat.py --parts out/part01.mp4 out/part02.mp4 --out out/storyfilm.mp4

# 5. Gates
uv run tools/pipeline_gate.py --project projects/my-doc --stage compose
uv run tools/contact_sheet.py projects/my-doc/out/storyfilm.mp4
uv run tools/qc.py --render projects/my-doc/out/storyfilm.mp4 --fix
uv run tools/pipeline_gate.py --project projects/my-doc --stage complete
```

`render_runtime` locks to `ffmpeg` (moviepy). Do not swap to Remotion mid-build without updating `project.json` + `pipeline.yaml` together.

## Required artifacts

- `artifacts/research_brief.json` (cited claims)
- `artifacts/asset_manifest.json` (exact filenames, source/license declarations, local file status, and approval)
- `artifacts/scene_plan.json` + measured VO under `public/audio/`

Manifest entries follow `schemas/artifacts/asset_manifest.schema.json`. Use `license: "unknown"` with
`license_status: "unverified"` when a license has not been checked. The compose gate requires each asset to be
approved or marked not required with a reason. These are declarations: neither the manifest nor the gate verifies
license terms or third-party rights. The `asset_manifest_check.py` report separates declared `status` from the
filesystem-derived `file_status`.
