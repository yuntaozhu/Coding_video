# Stage reviewer (OpenMontage-adapted)

Run after each creative stage and before `pipeline_gate`. Advisory, max 2 rounds,
then `PASS_WITH_WARNINGS` if only nits remain.

## Check against

1. Stage `success` criteria in `pipeline.yaml`
2. `artifacts/scene_plan.json` — every scene has `shot_intent` + `narrative_role`
3. Slideshow risk dimensions (via gate report)
4. Delivery promise type vs actual cuts
5. `design.md` / brand palette — one data accent only
6. Public copy through `uv run tools/copy_lint.py`

## Severity

- `critical` — must propose a fix before compose
- `suggestion` — improve before complete
- `nitpick` — optional

## After compose

1. `uv run tools/contact_sheet.py <mp4>`
2. Critique sheet (repetition, empty holds, overlay clutter, end card laziness)
3. Fix → re-render → `uv run tools/qc.py --render <mp4> --fix`
4. `uv run tools/pipeline_gate.py --project projects/<name> --stage complete`
