# Compose director

## Inputs
Locked `render_runtime`, clips, VO, `scene_plan.json`

## Do
1. Confirm `project.json.render_runtime` == `pipeline.yaml.render_runtime`.
2. Compose **only** on that runtime (no silent FFmpeg swap for a Remotion lock).
3. If runtime changes, update both files and append `artifacts/decision_log.jsonl`
   (`category: render_runtime_selection`).
4. Prefers brand end card over flat colour fill (playbook quality_rules).
5. **Remotion short loop** (when `render_runtime: remotion`): follow
   `remotion-iteration-protocol.md` — Studio up, one motion change per turn,
   never draft the whole film blind. Mark `visual_mode` per scene
   (`code_motion` | `generated_plate` | `hybrid`).
6. Hybrid: generated plates (Ideogram/FLUX/LTX/stills) under `file` /
   `OffthreadVideo`; springs, UI, type, counters stay in React.
7. After render: contact sheet → critique (see `reviewer.md`) → fix → re-render.

## Success
```bash
uv run tools/pipeline_gate.py --project projects/<name> --stage compose
```
