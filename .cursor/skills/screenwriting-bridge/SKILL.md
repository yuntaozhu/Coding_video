---
name: "screenwriting-bridge"
description: "Film/animation script lane: Dramatron → craft → directing/storyboard → Blender/handdrawn/Remotion; teaching explainers route via teaching-video-bridge."
---

# Screenwriting bridge

Lane **1 — Generate** (pre-production). Default: **feature film / animation**. Teaching explainers → `teaching-video-bridge`. Not vertical short drama.

There is **no** single OSS project that covers idea → script → directing → finished feature. This toolkit **composes** verified packs.

## End-to-end map

```text
logline
  → dramatron-bridge (hierarchy)
  → craft (sw-* / Story-Film bibles / write-screenplay / how-to-make-script)
  → optional director-agent (DIRECTOR_PLAN) + director-lens-bridge (one style lens)
  → directing-bridge (shot-director + shot-design + optional storyboard frames)
  → MOTION.md / scene_plan.json
  → picture: blender-skills-bridge | handdrawn-bridge | remotion-bridge | still-to-film
  → toolkit TTS / music / qc.py / pipeline_gate
```

Teaching fork: brief → `teaching-video-bridge` (Manim + toolkit VO) → qc.

## Pack map

| Stage | Skills / tools | Upstream |
|-------|----------------|----------|
| Hierarchical co-writing | `dramatron-bridge` + `tools/dramatron_scaffold.py` | [Dramatron](https://github.com/google-deepmind/dramatron) |
| Route → artifact | `how-to-make-script` | [how-to-make-script](https://github.com/XucroYuri/how-to-make-script) |
| Craft / dramaturgy | `sw-*`, `ozu-screenplay-style`, `chekhov-dramaturgy`, corpora | [screenwriting-skills](https://github.com/jtydhr88/screenwriting-skills) |
| Feature docs | `story-film-suite`, `write-story`, bibles, `write-screenplay` | [Story-Film-Skills](https://github.com/badgids/Story-Film-Skills) |
| Pre-shot director plan | `director-agent` (optional) | [ai-film-skills](https://github.com/62656456/ai-film-skills) |
| Named-director **method lens** | `director-lens-bridge` → `cinematic-director` + `set-lens` | [DirectorSKILL](https://github.com/wuwangzhang1216/DirectorSKILL) MIT |
| Animation craft (optional) | `miyazaki-skill` | [miyazaki-skill](https://github.com/nuwa-skills/miyazaki-skill) MIT — worldview, not shot copy |
| Directing / shots | `directing-bridge` → `shot-director`, `still-to-film`, Story-Film shot packs, optional `ai-storyboard-generator` | cinematic-skills · beatra · Story-Film |
| Code / faceless short | `whatif`, `runaway`, … | formato-skills |
| Method picker | `storytelling-methods` | awesome-story-skills |
| Teaching | `teaching-video-bridge` | manim-skills · video-production |

## Picture engines

| Look | Bridge |
|------|--------|
| 3D character / set | `blender-skills-bridge` + `tools/blender_render.py` (OpenToonz = optional local 2D install, not vendored) |
| 2D illustrated / doodle | `handdrawn-bridge` |
| Still → parallax | `still-to-film` (via `directing-bridge`) |
| Motion graphics / UI | `remotion-bridge` / `openmotion-bridge` |
| Math / science diagrams | `teaching-video-bridge` + `manim_render.py` |

## Default order (film / animation)

1. Route unclear → `storytelling-methods`.
2. Scaffold: `uv run tools/init_pipeline.py --project projects/<name> --def story-film`
3. **Dramatron** → `dramatron_scaffold init --logline "…"` → fill levels →
   `export --voiceover --motion --scene-plan` (`PLAN.md` + Fountain + MOTION + scene_plan).
4. Craft polish → `how-to-make-script` / `sw-*` / Story-Film `write-screenplay` / `revise-screenplay`.
   Script corpora when tone fits: `ozu-screenplay-style`, `chekhov-dramaturgy`, `sw-american-case-studies`.
5. Optional: `director-agent` treatment; if user names a director → `director-lens-bridge` (**one** lens).
6. **Directing** → `directing-bridge` (`shot-director` first; Beatra frames only with user OK).
7. Edit `MOTION.md` / `shot_list.json` → `sync-scene-plan [--from-motion]` → `copy_lint`.
8. Picture engines → toolkit VO/music → `pipeline_gate` → `qc.py`.

## Watchlist (not default)

| Project | Why sidelined |
|---------|----------------|
| [SPLICE 87](https://github.com/rikilamadrid/splice87) | Premiere-oriented; young maturity |
| [OpenToonz](https://github.com/opentoonz/opentoonz) | Engine only; install locally if needed |
| [Storyboard AI](https://github.com/yogendra-yatnalkar/storyboard-ai) | GPL-3.0 + Gemini lock-in |
| [Topic2Manim](https://github.com/mateolafalce/topic2manim) | Optional sibling for teaching |
| Full [ai-film-skills](https://github.com/62656456/ai-film-skills) tree | Huge; install only `director-agent` (sparse) unless user asks |

## Install (script + directing core)

```bash
# Dramatron is toolkit-native (tools/dramatron_scaffold.py)
npx skills add jtydhr88/screenwriting-skills -y --agent cursor
npx skills add https://github.com/badgids/Story-Film-Skills.git --skill story-film-suite --skill write-screenplay --skill revise-screenplay --skill write-story --skill beat-sheet --skill character-bible --skill world-bible --skill visual-bible --skill shot-design --skill storyboard-prompts --skill shooting-script --skill director-book --skill continuity-check --skill adapt-screenplay --skill story-architecture -y --agent cursor
git clone --depth 1 https://github.com/AustinZ21/cinematic-skills.git scratch/cinematic-skills
# copy scratch/cinematic-skills/skills/* → .agents/skills/
git clone --depth 1 https://github.com/wuwangzhang1216/DirectorSKILL.git scratch/DirectorSKILL
# copy → .agents/skills/cinematic-director/
# optional sparse: ai-film-skills/skills/director-agent → .agents/skills/director-agent/
npx skills add beatra-ai/ai-storyboard-generator-skill -y --agent cursor
npx skills add iart-ai/manim-skills -y --agent cursor
npx skills add speechlab0210/video-production-skill -y --agent cursor
```

## Do not

- Do not load short-drama paywall packs on this lane.
- Do not claim a famous director's authorized method or copy Shot-by-Shot textbook prose/figures.
- Do not copy real-film shots, dialogue, characters, or plots when using a style lens.
- Do not spend Beatra / Gemini credits without explicit user OK.
- Do not start heavy Blender/Remotion before story + shot intent are approved.
- Prefer toolkit TTS/music/`qc.py` over third-party audio stacks unless asked.
