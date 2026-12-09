---
name: cartoon-story-craft
description: >-
  Cursor bridge for cartoon / kids / gag story craft. Use when a Remotion film
  feels flat or sticker-like, when building 30–90s shorts, or when expanding
  animation staging knowledge. Reads the canonical skill under .agents/skills.
  Film regeneration stays off until doctor + look-still + explicit owner go-ahead.
---

# Cartoon story craft (Cursor)

Canonical skill and references:

`.agents/skills/cartoon-story-craft/SKILL.md`

Code helpers:

`lib/remotion-anim/`

Docs index:

`docs/cartoon-story-craft.md`

Capability check (no film render):

```bash
uv run tools/cartoon_anim_doctor.py
```

Generate timeline (still no film):

```bash
uv run tools/cartoon_run.py --project projects/<name> --ts
```

Remotion when regen opens: `ActionStage`, `CaptionCue`, `CutoutActor`, `PropActor`, `ExpressionLayer`, `BeatWipe`, `PlateStack` + `BEATS`.
Helpers: `onTwos`, `takeAmount`, `mouthFromText`, `mouthAtFrame`, `safeZone`, `jumpShadowLift`, `propStateAt`.
CLI: `cartoon_story_flow` / `cartoon_placement` / `cartoon_look_still` / `cartoon_shot_packet` / `cartoon_lipsync` / `cartoon_readiness` / `cartoon_motion_qa`.
Open `artifacts/cartoon/timeline_preview.html` for stick staging (facing/scale/expr/mouth/prop state/twos).
`READINESS.json` reports craft_ready; film_regen_allowed stays false. Placeholder look PNG does not approve.
Override recipes via `artifacts/cartoon/recipes.json`.
Composition stub: `templates/CartoonFilm.tsx`.
Self-test: `uv run tools/cartoon_selftest.py`.

Pipeline scaffold:

```bash
uv run tools/init_pipeline.py --project projects/<name> --def kids-cartoon-short
```

## When to load

- User says the picture has no story sense / 画面没故事感
- Building or repairing a 60s interaction-led cartoon
- Hybrid clay + Ideogram plates need grounding / staging
- Expanding animation system capability (not episode film work)

## Operating rule

Read the canonical `SKILL.md` and the reference page for the job
(`story-spine`, `production-pipeline`, `layering-depth`, `staging-camera`,
`grounding-hybrid`, `gag-timing`, `acting-qa-gates`, or `film-regen-gate`)
before editing scenes. Prefer `lib/remotion-anim` over one-off transforms.

**Do not regenerate episode films** while building the pack. See
`references/film-regen-gate.md`.
