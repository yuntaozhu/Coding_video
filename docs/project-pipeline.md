# Project pipeline (stage gates)

OpenMontage-adapted stages for any `projects/<name>/`. Governance modules live
in `lib/production/` (adapted from OpenMontage; local non-commercial use).
Enforce with `uv run tools/pipeline_gate.py` — soft markdown alone is not enough.

## Files

| File | Role |
|------|------|
| `project.json` | Phase, brand, template, locked `render_runtime` / `style_playbook` (source of truth) |
| `pipeline.yaml` | Required for gated projects (scaffold with `tools/init_pipeline.py`) |
| `artifacts/scene_plan.json` | Machine-readable shots + `delivery_promise` + `style_playbook` |
| `artifacts/checkpoint_<stage>.json` | Written when `pipeline_gate` passes |
| `artifacts/decision_log.jsonl` | Append-only runtime / creative decisions |
| `PLAN.md` | Story / brief |
| `artifacts/dramatron/story.json` | Optional Dramatron hierarchy (logline→dialogs); see `dramatron-bridge` |
| `MOTION.md` | Shot order / seconds / transitions; fill via `directing-bridge` after script |
| `VOICEOVER-SCRIPT.md` | Narration |
| `design.md` | Visual direction |
| `styles/<playbook>.json` | Shared visual contract (see `styles/README.md`) |

## Scaffold

```bash
uv run tools/init_pipeline.py --project projects/<name> --def teacher-explainer
# or:
uv run tools/init_pipeline.py --project projects/<name> --runtime ffmpeg --playbook teacher-explainer
# feature / animation short:
uv run tools/init_pipeline.py --project projects/<name> --def story-film
```

Pipeline templates: `pipeline_defs/`. Scene plan shape: `schemas/artifacts/scene_plan.schema.json`
(enforced lightly by `lib/production/validate_artifacts.py` inside `pipeline_gate`).

Optional `look` on each scene: `remotion_2d`, `remotion_3d`, `babylon_3d`, `pixi_2d`, `sim_bake`, `offline_clip`, `shader_bg`.
Three/R3F → `remotion_3d`; Babylon → `babylon_3d`; Pixi → `pixi_2d`; Rapier bake → `sim_bake`; Blender/Manim → `offline_clip`.
Tone offline WAV: `examples/tone-offline`. Routing: `.cursor/skills/render-layers/SKILL.md`. Doctor: `uv run tools/render_engines_doctor.py`.

Documentary stills (`--def documentary-stills`) also require
`artifacts/research_brief.json` and `artifacts/asset_manifest.json` before compose. Each manifest entry records
source, a declared license and its verification state, local file status, and approval; the compose gate requires
approval to be `approved` or `not_required` with a reason. The gate checks declarations and local files only.
It does not verify license terms or third-party rights; unverified license declarations remain warnings.
Whiteboard explainers: `--def whiteboard-explainer`. Reference write-up:
`docs/reference-cases/youtube-documentary-and-whiteboard.md`.

Chaptered long-form (16:9 YouTube, Python/moviepy): `--def chaptered-longform` after copying
`templates/youtube-longform`. Skill `.claude/skills/youtube-longform`. Build with
`uv run build.py` (chapter cache under `out/chapters/`).

### Story film / animation (`--def story-film`)

`motion_led` promise. Script stage uses `dramatron-bridge`; motion stage uses `directing-bridge`.

```bash
uv run tools/dramatron_scaffold.py init --project projects/<name> --logline "…"
# fill hierarchy, then:
uv run tools/dramatron_scaffold.py export --project projects/<name> \
  --voiceover --motion --scene-plan
# optional: director-lens-bridge (one style lens) + directing-bridge / shot-director
# refine SHOT_LIST / MOTION / scene_plan, then:
uv run tools/dramatron_scaffold.py ready --project projects/<name>
uv run tools/dramatron_scaffold.py engines --project projects/<name>
# → artifacts/engines/ (Blender + Remotion stubs + HANDOFF.md)
uv run tools/dramatron_scaffold.py audio-scenes --project projects/<name>
uv run tools/copy_lint.py projects/<name>/public/audio/scenes/*.txt
# voiceover.py --scene-dir … then:
uv run tools/dramatron_scaffold.py sync-vo --project projects/<name>
uv run tools/pipeline_gate.py --project projects/<name> --stage compose
```

Teaching / Manim lessons (not feature film):

```bash
uv run tools/init_pipeline.py --project projects/<name> --def teaching-explainer
# VOICEOVER-SCRIPT.md with ## sections, then:
uv run tools/teaching_scaffold.py from-vo --project projects/<name>
uv run tools/teaching_scaffold.py next --project projects/<name>
```

`story-film` sets `require_dramatron: true`. Compose fails without a complete Dramatron
hierarchy, `MOTION.md` (## SH-…), `shot_list.json`, and `scene_plan.json`. Stub shot
language is a warning at compose and an error at `complete`.

## Default stages

```text
research → script → motion_md → assets → voice → clips → compose → studio_refine → qc → complete → publish
```

| Stage | Typical artifacts | Success |
|-------|-------------------|---------|
| research | notes, source PDF/links | Facts checked |
| script | `VOICEOVER-SCRIPT.md`, `PLAN.md` | `copy_lint` clean; word budget OK |
| motion_md | `MOTION.md`, `artifacts/scene_plan.json` | Beats + VO sync; Remotion Studio short loop; tag `visual_mode` (`code_motion` / `generated_plate` / `hybrid`) |
| assets | `public/sets/`, `public/props/`, `artifacts/asset_manifest.json` | Local files match manifest; provenance declarations recorded; approval stated |
| voice | `public/audio/*.mp3` | Duration measured; drives scene lengths |
| clips | Blender/Manim/LTX under `public/` | `check` / contact sheet OK |
| compose | Locked runtime output | `pipeline_gate --stage compose` |
| studio_refine | Optional CapCut-like pass | Human OK |
| qc | loudnorm mp4 + final `.sheet.png` + `artifacts/render_review.json` | Render QC passed and review record written for the final output |
| complete | `artifacts/checkpoint_complete.json`, `artifacts/render_report.json` | Complete gate passes, including review hash match |
| publish | YouTube / kit | Upload or hand-off |

## Hard gates

```bash
uv run tools/pipeline_gate.py --project projects/<name> --stage compose
uv run tools/pipeline_gate.py --project projects/<name> --stage complete
uv run tools/qc.py --project projects/<name> --pipeline-gate complete
```

Compose fails when:

1. `render_runtime` missing or drifts between `project.json` and `pipeline.yaml`
2. Missing `artifacts/scene_plan.json` or empty scenes
3. Slideshow risk verdict is `fail`
4. Delivery promise motion ratio not met
5. Brand directory missing (unless brand is `video-toolkit` with palette in `design.md`)
6. Scene span vs measured VO drifts by more than 1.5s — **or**, when scenes carry `anchors`, a sentence anchor falls outside its scene span (anchors win; span drift becomes a warning)
7. Remotion picture source (`remotion/src`, `src`, or `lib`) calls `Date.now()`, `performance.now()`, `Math.random()`, `useFrame(`, or `random(null)` (`tools/frame_purity.py`)
8. A scene tagged `look: sim_bake` has neither `artifacts/sim.json` nor an image sequence in `artifacts/sim_frames/` or `public/sim/`
9. A required asset manifest has missing or empty local files, stale file status, incomplete provenance, rejected/pending approval, or an invalid approval record
10. `artifacts/geometry_report.json` exists and lists open overlap / overflow / occlusion / camera_block residuals on `code_motion` scenes (`uv run tools/geometry_probe.py`)
11. `artifacts/metrics/*.json` exist and a metric's `narration_files` no longer contain that number (`uv run tools/data_segments.py check --project …`)

Complete additionally requires a final contact sheet newer than the render, a loudnorm master, and `artifacts/render_review.json` whose path and SHA-256 match the selected render. Findings marked `fixed` must not share `prior_render.sha256` with the current render, and must not still fail in `geometry_report`.

Shared writers: every lane writes `scene_plan` through `lib/production/scene_plan_io.py`. Refresh sentence timing with `uv run tools/sync_timing_anchors.py --project projects/<name> [--beats]` (writes `public/audio/timestamps.json` and optional `artifacts/beats/<id>/contract.json`).

## Runtime lock

Set once in `project.json`:

```json
"render_runtime": "ffmpeg"
```

Allowed: `remotion`, `openmotion`, `hyperframes`, `ffmpeg`. Do not silently swap; ask first and update both `project.json` and `pipeline.yaml`.

## scene_plan.json (minimum)

```json
{
  "delivery_promise": "teacher_explainer",
  "scenes": [
    {
      "id": "s1",
      "type": "blender",
      "start_sec": 0,
      "end_sec": 4.2,
      "shot_intent": "Establish the student problem on the laptop screen",
      "narrative_role": "hook",
      "information_role": "problem",
      "visual": "public/blender/room.mp4",
      "on_screen": "重拾初心",
      "shot_language": { "shot_size": "closeup", "camera_movement": "pull_out" }
    }
  ]
}
```

## Render review and repair

Review the render and contact sheet after compose. Fix issues and render again before marking them resolved. The review can be done by a person or an agent; no Superpowers or other review API is required.

After an actual watch-through, run `uv run tools/pipeline_gate.py --project projects/<name> --stage complete --json` to obtain `checks.render` and `checks.render_sha256`; a missing review record is expected to fail. Use those exact values when recording the review. Do not write an empty findings list before watching the output.

Record the review in `artifacts/render_review.json`:

```json
{
  "version": "1.0",
  "prior_render": {
    "path": "out/storyfilm.loudnorm.mp4",
    "sha256": "<SHA-256 before the fix>"
  },
  "render": {
    "path": "out/storyfilm.loudnorm.mp4",
    "sha256": "<SHA-256 of this exact file>"
  },
  "reviewer": "Cursor agent",
  "summary": "Reviewed scene clarity, motion, pacing, and sound.",
  "findings": [
    {
      "id": "opening-title",
      "check_id": "geom:s1:overlap:title:body",
      "timecode": "00:00:03.200",
      "issue": "The opening title held after the narration moved on.",
      "resolution": "fixed",
      "evidence": "Shortened the hold and checked the final render."
    }
  ]
}
```

Each finding needs an `id`, `timecode`, `issue`, `resolution`, and evidence describing what the reviewer observed. Prefer `check_id` from `geometry_report`, `copy_lint`, or VO sync when the defect is machine-checkable. Use a timecode or range for a moment, or `whole-video` for a global issue. Use `fixed` only after a **new** render (record the previous hash under `prior_render`); `accepted` with a reason when a known issue is intentionally kept; or `not_a_defect` when review confirms the concern is intentional. Use `"findings": []` only when the actual review found no issues. The SHA-256 binds this record to the exact render selected by the gate; any later render or loudness change makes the review stale.

The complete gate checks this record alongside the contact sheet and loudnorm master. If a render changes after review, review that new render, update the hash and record, then rerun the gate:

```bash
uv run tools/pipeline_gate.py --project projects/<name> --stage complete
```
