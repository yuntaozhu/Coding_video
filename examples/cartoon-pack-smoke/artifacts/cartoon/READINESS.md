# Cartoon readiness

- craft_ready: **False**
- ready_for_owner_go_ahead: **False**
- film_regen_allowed: **False**

| Id | OK | Blocker | Detail |
|----|----|---------|--------|
| beat_plan | True | True | artifacts/cartoon/beat_plan.json |
| series_bible | True | True | SERIES_BIBLE.md |
| gates | True | True | GATES.md |
| progress | True | True | progress.json |
| action_timeline | True | True | action_timeline.json |
| placement | True | True | placement.json |
| rig_plan | True | True | rig_plan.json |
| pose_library | True | True | pose_library.json |
| shot_packets | True | False | shot_packets.json |
| story_flow | True | False | story_flow.json |
| lipsync_cues | True | False | lipsync_cues.json |
| timeline_preview | True | False | timeline_preview.html |
| look_still_meta | True | True | look_still.json (frame pick) |
| look_still_capture | True | False | look_still_capture.json (Remotion command) |
| look_still_png | False | True | look-turn.png (real Remotion still; not .placeholder.png) |
| placement_approved | False | True | placement.approved === true |
| shot_packets_approved | False | False | shot_packets.approved === true |

## Next

- Fix blockers listed above
- uv run tools/cartoon_run.py --project … --ts
- Approve placement + capture look-turn.png

