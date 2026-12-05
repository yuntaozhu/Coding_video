# Motion / scene_plan director

## Inputs
`VOICEOVER-SCRIPT.md`, measured VO durations (`public/audio/`), `design.md`, playbook

## Do
1. Lock `style_playbook` (e.g. `teacher-explainer`) in `project.json` and `artifacts/scene_plan.json`.
2. Write `MOTION.md` beats from **measured** VO seconds, not guesses.
3. Fill `artifacts/scene_plan.json`: each scene needs `shot_intent`, `narrative_role`,
   `type`, `start_sec`/`end_sec`, `visual`, and **`visual_mode`**
   (`code_motion` | `generated_plate` | `hybrid` | `live_action` | `static_graphic`).
   End cards use `exclude_from_vo_sync: true`.
   Helper: `uv run tools/motion_to_scene_plan.py --project projects/<name> --apply`
   then hand-edit intents and modes.
4. Set `delivery_promise` (clay teacher films → `teacher_explainer`).
5. Remotion films: keep Studio open; one motion tweak per turn
   (`remotion-iteration-protocol.md`).
6. Run `uv run tools/pipeline_gate.py --project projects/<name> --stage compose`
   early — expect VO sync / slideshow / plate_overreliance warnings; fix structure now.

## Success
- Scene span vs VO within 1.5s
- Slideshow risk not `fail`
- Playbook loads
