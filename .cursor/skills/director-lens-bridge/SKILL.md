---
name: "director-lens-bridge"
description: "Optional named-director style lenses (Spielberg, Hitchcock, Kubrick, Wong Kar-wai, Nolan, …) via cinematic-director; method overlays only — never authorized copies of shots/plots."
---

# Director lens bridge

Lane **1 — Generate** (pre-vis). Use **after** spine is locked (`dramatron-bridge` / `screenwriting-bridge`) and **with** `directing-bridge`. Applies **one** high-level method lens so shot language, MOTION, and keyframe prompts stay coherent.

Upstream (install into `.agents/skills/`, gitignored — do not vendor the whole tree into git):

- [DirectorSKILL / cinematic-director](https://github.com/wuwangzhang1216/DirectorSKILL) MIT — 20 style modules + production plan steps
- Optional pre-shot thinking: [ai-film-skills `director-agent`](https://github.com/62656456/ai-film-skills) Apache-2.0 — director plan / treatment before shot expansion

## What a “lens” is

A machine-readable overlay (`风格参数`: lens kit, allowed moves, ASL, palette, sound policy). It is **not**:

- a licensed or “authorized” director method
- a license to copy specific shots, dialogue, characters, or plots from real films
- a substitute for Dramatron hierarchy or `shot-director` executable moves

If the user names a director with **no** module: say so, name the nearest axis, offer an **ad-hoc** lens from their references — never silent substitute.

## Pack map

| Need | Skill / path | Notes |
|------|--------------|-------|
| Style overlay (20 directors) | `.agents/skills/cinematic-director/` | Load `SKILL.md` + **one** `references/director_styles/NN_*.md` |
| Compare lenses | `references/director_styles/example_comparisons.md` | Same control scene, many answers |
| Generic camera moves | `shot-director` | Always rewrite stubs into start→end→holds |
| Feature shot docs | `director-book`, `shot-design`, `shooting-script` | Story-Film |
| Pre-shot director plan | `director-agent` (optional) | Treatment / audience plan before storyboard |
| Script corpora (not lenses) | `ozu-screenplay-style`, `chekhov-dramaturgy`, `sw-american-case-studies` | Writing craft; Ozu = script method corpus |
| Animation philosophy (optional) | `miyazaki-skill` | [nuwa-skills/miyazaki-skill](https://github.com/nuwa-skills/miyazaki-skill) MIT — craft/worldview, **not** a shot lens |

## Toolkit CLI

```bash
uv run tools/dramatron_scaffold.py list-lenses
uv run tools/dramatron_scaffold.py set-lens --project projects/<name> --lens wong_kar_wai
# aliases: 王家卫 / hitchcock / 希区柯克 / kubrick …
# writes DIRECTOR_LENS.md + director_lens.json (parsed 风格参数) and refreshes HANDOFF

# Project look from notes (no named director) — e.g. ref_look_notes.md
uv run tools/dramatron_scaffold.py set-lens --project projects/<name> \
  --from-notes artifacts/ref_look_notes.md \
  --adhoc-id my_warm_look --adhoc-label "Warm dense set look"

uv run tools/dramatron_scaffold.py lens-hints --project projects/<name>
uv run tools/dramatron_scaffold.py apply-lens --project projects/<name>
# stubs only: patches size/move/holds; sealed shots skipped unless --force
```

## Available lenses (ids)

`spielberg` · `hitchcock` · `kubrick` · `kurosawa` · `scorsese` · `fellini` · `bergman` · `tarkovsky` · `wong_kar_wai` · `nolan` · `villeneuve` · `fincher` · `refn` · `bi_gan` · `zhang_yimou` · `hou_hsiao_hsien` · `park_chan_wook` · `malick` · `michael_mann` · `coen_brothers`

Quick pick by scene job:

| Scene is about… | Reach for |
|-----------------|-----------|
| Audience knows more than character (suspense) | hitchcock |
| Geometry / cold system pressure | kubrick · fincher · villeneuve |
| Missed connection / neon deferral | wong_kar_wai · hou_hsiao_hsien |
| Time structure the audience solves | nolan |
| Emotional mainstream legibility | spielberg · kurosawa |
| Color mass / ritual iconography | zhang_yimou · refn |
| Interior face / silence | bergman · tarkovsky |

**One lens at a time.** Mixing produces incoherence.

## Default order (toolkit)

1. Story locked → `PLAN.md` / Fountain / Dramatron export ready.
2. Optional: `director-agent` → short `DIRECTOR_PLAN` (audience, image idea, sound/time) without expanding every shot.
3. User names a lens (or ask once):
   `uv run tools/dramatron_scaffold.py set-lens --project projects/<name> --lens <id|alias>`
   → `artifacts/engines/DIRECTOR_LENS.md` (+ HANDOFF refresh when story exists).
4. `dramatron_scaffold.py shots --motion --scene-plan` (stubs) if not already.
5. Load cinematic-director + the one style file → override camera grammar for:
   - `shot-director` rewrites
   - `set-shot --size … --move … --dur …`
   - Story-Film `shot-design` / `storyboard-prompts`
6. Sync: `sync-scene-plan --from-motion` → `engines` → picture bridges.
7. Prefer toolkit Ideogram/FLUX / brands for stills; Beatra only with explicit OK.
8. `copy_lint` → `pipeline_gate` → `qc.py`.

## Install

```bash
git clone --depth 1 https://github.com/wuwangzhang1216/DirectorSKILL.git scratch/DirectorSKILL
# copy → .agents/skills/cinematic-director/ (SKILL.md + references/ + assets/ + LICENSE)

# optional director-agent (sparse — full ai-film-skills repo is huge):
# clone sparse skills/director-agent → .agents/skills/director-agent/

# optional animation craft (philosophy, not a cinematic-director lens id):
# git clone --depth 1 https://github.com/nuwa-skills/miyazaki-skill.git scratch/miyazaki-skill
# copy → .agents/skills/miyazaki-skill/
```

## 提示词速查（中文）

```text
projects/<名> 用 story-film。
分镜阶段设库布里克透镜，然后 apply-lens 只改 stub：
uv run tools/dramatron_scaffold.py set-lens --project projects/<名> --lens 库布里克
uv run tools/dramatron_scaffold.py apply-lens --project projects/<名>
不要抄真实电影镜头；已封镜的镜头不要 --force。
```

儿童向 / 温情动画可先用 `spielberg`、剧本层 `miyazaki-skill`（哲学），或 `--from-notes` 挂项目 look（如奇奇 `ref_look_notes.md`），**不要**对已封镜成片 `--force apply-lens`。

## Do not

- Do not claim an authorized or official director method.
- Do not copy real-film shots, lines, characters, or plots.
- Do not apply two lenses to one scene.
- Do not skip `shot-director` / MOTION / scene_plan when using a lens.
- Do not load short-drama packs on this lane.
- Do not `--force` apply-lens on a sealed picture-first project (e.g. signed-off animatic) without user OK.
