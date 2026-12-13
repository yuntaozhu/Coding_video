# Remotion iteration protocol (Studio short loop)

From Remotion + coding-agent practice (promo one-shots, Ceccarelli-style sessions):
**the conversation is the edit session; Studio is the timeline.**

## Rules

1. **Studio before mass code.** For Remotion `render_runtime`, open Studio (`npm run studio` / `npx remotion studio`) and leave it running while iterating.
2. **One change per turn.** Prefer a single motion fix (“longer zoom, no zoom-out”) over rewriting the whole composition.
3. **Never “write the whole film then look.”** Scene → preview → feedback → next scene.
4. **Frame language.** Talk in frames / `interpolate` / `spring({ damping, stiffness })`, not vague “more cinematic” alone. Read `motion-craft.md`.
5. **Taste is iteration.** First take is usually wrong; quality tracks how many targeted pushes you make. Cap a scene only after Studio (or a contact-sheet still) looks right.
6. **Docs for agents.** Fetch Remotion docs as Markdown (`….md` URL or `/remotion-docs`). Do **not** use the shut-down Remotion MCP.
7. **Hybrid plates.** Mark each scene `visual_mode`: `code_motion` | `generated_plate` | `hybrid`. Diffusion / LTX / stills are plates; springs and UI motion stay in code.

## Agent checklist (per scene)

```text
[ ] shot_intent + visual_mode set in artifacts/scene_plan.json (via scene_plan_io)
[ ] Read artifacts/geometry_report.json text residuals before asking for screenshots
[ ] Studio preview at in/mid/out frames
[ ] One motion tweak if off
[ ] copy_lint on new on-screen words
[ ] Only then advance to the next scene id
```

## After the cut

```bash
uv run tools/sync_timing_anchors.py --project projects/<name> --beats
uv run tools/geometry_probe.py --project projects/<name>
uv run tools/pipeline_gate.py --project projects/<name> --stage compose
uv run tools/contact_sheet.py projects/<name>/out/storyfilm.mp4
uv run tools/qc.py --render projects/<name>/out/storyfilm.mp4 --fix
uv run tools/pipeline_gate.py --project projects/<name> --stage complete
```
