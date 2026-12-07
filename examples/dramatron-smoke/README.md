# Dramatron smoke (hierarchy → shot stubs)

Minimal check that toolkit-native Dramatron scaffolding exports PLAN, Fountain,
shot-director stubs and a MOTION skeleton — no cloud LLM required.

## Run

From the toolkit root:

```bash
uv run tools/dramatron_scaffold.py import-json \
  --project examples/dramatron-smoke \
  --file examples/dramatron-smoke/story.seed.json

uv run tools/dramatron_scaffold.py validate --project examples/dramatron-smoke
uv run tools/dramatron_scaffold.py export --project examples/dramatron-smoke \
  --voiceover --motion --scene-plan

# optional gated project shape:
uv run tools/init_pipeline.py --project examples/dramatron-smoke --def story-film --force
```

Then open:

- `PLAN.md`
- `artifacts/dramatron/screenplay.fountain`
- `artifacts/dramatron/SHOT_LIST.md`
- `MOTION.md`
- `artifacts/scene_plan.json`
- `pipeline.yaml` (after `init_pipeline --def story-film`)

## Directing polish (optional lens)

One method lens at a time (`director-lens-bridge`). Methods only — do not copy real-film shots.

```bash
uv run tools/dramatron_scaffold.py list-lenses
uv run tools/dramatron_scaffold.py set-lens --project examples/dramatron-smoke \
  --lens kubrick
# or project look notes:
# uv run tools/dramatron_scaffold.py set-lens --project … \
#   --from-notes artifacts/ref_look_notes.md --adhoc-id my_look
uv run tools/dramatron_scaffold.py lens-hints --project examples/dramatron-smoke
uv run tools/dramatron_scaffold.py apply-lens --project examples/dramatron-smoke
# → DIRECTOR_LENS.md + director_lens.json; stub size/move/holds sealed
#    and mirrored into MOTION.md ## SH-… fields (use --no-sync-motion to skip)
```

Refine stubs with `directing-bridge` / `shot-director`, then:

```bash
uv run tools/dramatron_scaffold.py sync-scene-plan \
  --project examples/dramatron-smoke --from-motion
uv run tools/dramatron_scaffold.py ready --project examples/dramatron-smoke
uv run tools/dramatron_scaffold.py engines --project examples/dramatron-smoke
uv run tools/dramatron_scaffold.py set-engine --project examples/dramatron-smoke \
  --shot SH-001 --engine blender
uv run tools/dramatron_scaffold.py set-shot --project examples/dramatron-smoke \
  --shot SH-001 --size "CU, 40mm" --move "slow push-in" --dur 7.5 --purpose "…"
uv run tools/dramatron_scaffold.py list-shots --project examples/dramatron-smoke
uv run tools/dramatron_scaffold.py audio-scenes --project examples/dramatron-smoke
uv run tools/dramatron_scaffold.py next --project examples/dramatron-smoke
# Remotion TSX / handdrawn / storyboard_prompts under artifacts/engines/
# VO: copy_lint scenes, then voiceover.py --scene-dir …/public/audio/scenes
uv run tools/motion_to_scene_plan.py --project examples/dramatron-smoke \
  --promise motion_led --runtime remotion --apply
uv run tools/pipeline_gate.py --project examples/dramatron-smoke --stage compose
```

Do not commit generated exports under this example if they are regenerable
(seed JSON + README are enough; see `.gitignore`).

## Lane

Film / animation pre-production only. Teaching explainers use `teaching-video-bridge`.
