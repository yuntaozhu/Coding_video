---
name: "screenwriting-bridge"
description: "Feature film and animation screenwriting: craft skills, feature production suite, format gates, then hand off to Blender / handdrawn / Remotion."
---

# Screenwriting bridge

Lane **1 — Generate** (pre-production). Use for **feature films and animation** (not vertical short drama) before locking `VOICEOVER-SCRIPT.md` / `PLAN.md` / `MOTION.md` / screenplay drafts.

## Which pack to load

| Need | Pack (under `.agents/skills/`) | Upstream |
|------|-------------------------------|----------|
| Craft: three-act, character, dialogue, series bible | `sw-*`, `chekhov-dramaturgy`, `ozu-screenplay-style`, `succession-series-writing` | [screenwriting-skills](https://github.com/jtydhr88/screenwriting-skills) |
| Feature film pipeline (story → screenplay → sequences → delivery) | `story-film-suite` | [Story-Film-Skills](https://github.com/badgids/Story-Film-Skills) |
| Route + generate + self-check artifacts (logline, beat sheet, draft) | `how-to-make-script` (+ its `skills/`) | [how-to-make-script](https://github.com/XucroYuri/how-to-make-script) |
| Industry page format / Fountain | `screenplay-formatting` | [a5c-ai/babysitter](https://github.com/a5c-ai/babysitter) |
| Faceless / code-drawn short film formats | `whatif`, `runaway`, `drill`, `field-guide`, `specimen` | [formato-skills](https://github.com/angelocastellani/formato-skills) |
| Pick a method from story-tool index | `storytelling-methods` | [awesome-story-skills](https://github.com/UnderleveledBuilder/awesome-story-skills) |

### Animation picture engines (after the script)

| Look | Bridge / skills |
|------|-----------------|
| 3D character / set film | `blender-skills-bridge` (`blender-director`, `anime-style`, `cartoon-style`, `camera-cinematography`, …) + `tools/blender_render.py` |
| Illustrated / doodle | `handdrawn-bridge` (`story-to-handdrawn-video`, `anidoodle`) |
| Motion-graphics / synthetic UI | `remotion-bridge` / `openmotion-bridge` |

## Default order

1. Ambiguous brief → `storytelling-methods` (confirm feature vs animated short vs code film).
2. Premise / structure / cast → `sw-workflow` + `sw-story-structure` + `sw-character-*` + `sw-dialogue`.
3. Feature-length production state → `story-film-suite`.
4. Gated artifact (beat sheet / draft) → `how-to-make-script`, then `screenplay-formatting`.
5. Picture: Blender / handdrawn / Remotion (see table above). Keep toolkit TTS/music/`qc.py`.

## Install

```bash
npx skills add jtydhr88/screenwriting-skills -y --agent cursor
npx skills add UnderleveledBuilder/awesome-story-skills -y --agent cursor
npx skills add https://github.com/badgids/Story-Film-Skills.git --skill story-film-suite -y --agent cursor
npx skills add https://github.com/a5c-ai/babysitter --skill screenplay-formatting -y --agent cursor
npx skills add angelocastellani/formato-skills -y --agent cursor
git clone --depth 1 https://github.com/XucroYuri/how-to-make-script.git .agents/skills/how-to-make-script
```

On this checkout they live under `.agents/skills/` (gitignored).

## Production loop

1. Brief → feature / animation spine (acts, cast, visual set pieces).
2. Write toolkit artifacts: `projects/<name>/PLAN.md`, screenplay or `VOICEOVER-SCRIPT.md`, optional `MOTION.md`.
3. `uv run tools/copy_lint.py` on narration and on-screen lines.
4. Hand off to `blender-skills-bridge`, `handdrawn-bridge`, `remotion-bridge`, or `openmotion-bridge`.

## Do not

- Do not load vertical short-drama / paywall packs for this lane.
- Do not skip copy_lint on public words.
- Do not start heavy Blender/Remotion work before the story spine is approved.
- Do not vendor these skill trees into the git repo.
- Do not silently swap toolkit TTS/music for a second stack unless the user asks.
