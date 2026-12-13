---
name: "openmontage-patterns"
description: "OpenMontage-adapted stage gates and hard CLI checks for agent-video-toolkit projects. Local non-commercial extract of AGPL governance ideas."
---

# OpenMontage production gates

Adapted from https://github.com/OpenMontageInc/OpenMontage (AGPL). This checkout
may keep `_vendor/OpenMontage` locally (gitignored). Runtime gates live in
`lib/production/` and `tools/pipeline_gate.py` — **do not mark a project complete
without passing them**.

## Stages

Use `projects/<name>/pipeline.yaml` (see `docs/project-pipeline.md`):

```text
research → script → motion_md → assets → voice → clips → compose → studio_refine → qc → publish
```

Each stage lists: artifact paths, success criteria, whether human approval is required.

## Runtime lock

At proposal, lock **one** render runtime (`remotion` | `openmotion` | `hyperframes` | `ffmpeg`)
in **both** `project.json` and `pipeline.yaml`. `project.json` is source of truth; drift fails
the gate. Do not silently swap engines mid-build.

## Required artifacts before compose

1. `artifacts/scene_plan.json` with `delivery_promise` and per-scene `shot_intent`
2. Measured VO under `public/audio/` aligned to scene span (±1.5s)
3. `brands/<brand>/brand.json` (or brand `video-toolkit` + palette in `design.md`)

## Commands

```bash
uv run tools/pipeline_gate.py --project projects/<name> --stage compose
uv run tools/contact_sheet.py projects/<name>/out/storyfilm.mp4
uv run tools/qc.py --render projects/<name>/out/storyfilm.mp4 --fix
uv run tools/pipeline_gate.py --project projects/<name> --stage complete
```

Slideshow risk `fail` or delivery-promise violations **block compose**. Final contact sheet
must be newer than the render before `phase: complete`.

## Style playbooks

Under `styles/` (`teacher-explainer`, `clean-professional`). Set
`style_playbook` in `project.json` / `scene_plan.json`. Loader:
`lib/production/playbook.py` (JSON preferred; brand from `project.json` bridges palette).

Before locking look: `taste-direction.md`.

Remotion Lane 1 loop: `remotion-iteration-protocol.md` + kickstart inventory under
`.claude/skills/remotion/kickstart-inventory.md`. Tag `visual_mode` on scenes
(`code_motion` / `generated_plate` / `hybrid`). Slideshow risk includes `plate_overreliance`.

## Pipeline defs

`pipeline_defs/` (keep in sync with `lib/production/pipeline_catalog.py` and
`ai-coding-video`): `teacher-explainer`, `clean-explainer`, `screen-demo`,
`hybrid`, `documentary-stills`, `whiteboard-explainer`, `story-film`,
`teaching-explainer`, `kids-cartoon-short`, `ltx-segment-film`, `footage-reel`,
`chaptered-longform`.

| Def | Next command | Bridge |
|-----|--------------|--------|
| `teacher-explainer` | `uv run tools/init_pipeline.py --project projects/<name> --def teacher-explainer` | this skill |
| `clean-explainer` | `uv run tools/init_pipeline.py --project projects/<name> --def clean-explainer` | this skill |
| `screen-demo` | `uv run tools/init_pipeline.py --project projects/<name> --def screen-demo` | `remotion-bridge` |
| `hybrid` | `uv run tools/init_pipeline.py --project projects/<name> --def hybrid` | this skill |
| `documentary-stills` | `uv run tools/documentary_pack.py topics --project projects/<name> --apply` | `documentary-bridge` |
| `whiteboard-explainer` | `uv run tools/init_pipeline.py --project projects/<name> --def whiteboard-explainer` | `whiteboard-bridge` |
| `story-film` | `uv run tools/dramatron_scaffold.py init --project projects/<name> --logline "…"` | `dramatron-bridge` |
| `teaching-explainer` | `uv run tools/teaching_scaffold.py from-vo --project projects/<name>` | `teaching-video-bridge` |
| `kids-cartoon-short` | `uv run tools/cartoon_run.py --project projects/<name>` | `cartoon-story-craft` |
| `ltx-segment-film` | `uv run tools/ltx_to_scene_plan.py --storyboard <board> --project projects/<name> --force` | `ltx-coding` |
| `footage-reel` | `uv run tools/init_pipeline.py --project projects/<name> --def footage-reel` | `vibe-editing-bridge` |
| `chaptered-longform` | `uv run tools/init_pipeline.py --project projects/<name> --def chaptered-longform` | `youtube-longform` |

Reference-driven routes: `video-reference-analyst.md` +
`docs/reference-cases/youtube-documentary-and-whiteboard.md`.

Optional MOTION → plan / timing anchors / geometry:

```bash
uv run tools/motion_to_scene_plan.py --project projects/<name> --apply
uv run tools/sync_timing_anchors.py --project projects/<name> --beats
uv run tools/geometry_probe.py --project projects/<name>
```

Documentary packs (YouTube autopilot route):

```bash
uv run tools/documentary_pack.py topics --project projects/<name> --apply
uv run tools/documentary_pack.py research --project projects/<name> --topic "…" --apply
uv run tools/documentary_pack.py assets --project projects/<name> --apply
uv run tools/archive_still_pack.py --project projects/<name> --apply
uv run tools/documentary_pack.py captions --project projects/<name>
uv run tools/documentary_pack.py status --project projects/<name>
uv run tools/asset_manifest_check.py --project projects/<name>
uv run templates/documentary-stills/build.py --project projects/<name>
```

Whiteboard explainers:

```bash
uv run tools/init_pipeline.py --project projects/<name> --def whiteboard-explainer
uv run templates/whiteboard-explainer/build.py --project projects/<name>
```

Story / teaching checkpoints (same stage names): script lock → measured VO /
anchors → per-shot sources under `artifacts/beats/<id>/` → geometry + QC.

Long films: `chunking-protocol.md` (≤120s parts) + `tools/chunk_concat.py`.

Complete gate also writes `artifacts/render_report.json`. Findings marked
`fixed` must re-deliver a new render hash (`prior_render.sha256` ≠ current).

## New project scaffold

```bash
uv run tools/init_pipeline.py --project projects/<name> --def teacher-explainer
# or:
uv run tools/init_pipeline.py --project projects/<name> --runtime ffmpeg --playbook teacher-explainer
```

## Stage directors

Read when executing a stage:

- `directors/script-director.md`
- `directors/motion-director.md`
- `directors/compose-director.md`
- `directors/qc-director.md`
- `reviewer.md`
- `taste-direction.md`

## Checkpoints

Successful `pipeline_gate` writes `artifacts/checkpoint_<stage>.json`.
Runtime locks and major choices go to `artifacts/decision_log.jsonl`.

## Review loop

Render → contact sheet / critique → fix → re-render → loudness
`uv run tools/qc.py --render <mp4> --fix`.
