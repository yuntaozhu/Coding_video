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
`artifacts/research_brief.json` and `artifacts/asset_manifest.json` before compose.
Whiteboard explainers: `--def whiteboard-explainer`. Reference write-up:
`docs/reference-cases/youtube-documentary-and-whiteboard.md`.

### Story film / animation (`--def story-film`)

`motion_led` promise. Script stage uses `dramatron-bridge`; motion stage uses `directing-bridge`.

```bash
uv run tools/dramatron_scaffold.py init --project projects/<name> --logline "…"
# fill hierarchy, then:
uv run tools/dramatron_scaffold.py export --project projects/<name> \
  --voiceover --motion --scene-plan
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

Teaching / Manim lessons (not feature film): `--def teaching-explainer` + `teaching-video-bridge`.

`story-film` sets `require_dramatron: true`. Compose fails without a complete Dramatron
hierarchy, `MOTION.md` (## SH-…), `shot_list.json`, and `scene_plan.json`. Stub shot
language is a warning at compose and an error at `complete`.

## Default stages

```text
research → script → motion_md → assets → voice → clips → compose → studio_refine → qc → publish
```

| Stage | Typical artifacts | Success |
|-------|-------------------|---------|
| research | notes, source PDF/links | Facts checked |
| script | `VOICEOVER-SCRIPT.md`, `PLAN.md` | `copy_lint` clean; word budget OK |
| motion_md | `MOTION.md`, `artifacts/scene_plan.json` | Beats + VO sync; Remotion Studio short loop; tag `visual_mode` (`code_motion` / `generated_plate` / `hybrid`) |
| assets | `public/sets/`, `public/props/` | Ideogram/PDF/stock present; `brands/<brand>/` exists |
| voice | `public/audio/*.mp3` | Duration measured; drives scene lengths |
| clips | Blender/Manim/LTX under `public/` | `check` / contact sheet OK |
| compose | Locked runtime output | `pipeline_gate --stage compose` |
| studio_refine | Optional CapCut-like pass | Human OK |
| qc | loudnorm mp4 + final `.sheet.png` | sheet newer than render; `qc.py --render --fix` |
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
6. Scene span vs measured VO drifts by more than 1.5s
7. Remotion picture source (`remotion/src`, `src`, or `lib`) calls `Date.now()`, `performance.now()`, `Math.random()`, `useFrame(`, or `random(null)` (`tools/frame_purity.py`)
8. A scene tagged `look: sim_bake` has neither `artifacts/sim.json` nor an image sequence in `artifacts/sim_frames/` or `public/sim/`

Complete additionally requires a final contact sheet newer than the render, and a loudnorm master.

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

## Self-review

After compose: `uv run tools/contact_sheet.py out/storyfilm.mp4`, critique, fix, re-render, then loudness fix. Do not set `phase: complete` until `pipeline_gate --stage complete` passes.
