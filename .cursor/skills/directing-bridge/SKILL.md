---
name: "directing-bridge"
description: "Director shot language + storyboard handoff after screenplay: optional director-lens / director-agent, shot-director, Story-Film shot packs, optional Beatra frames, then Blender/handdrawn/Remotion."
---

# Directing bridge

Lane **1 — Generate** (pre-vis / shot planning). Use **after** `dramatron-bridge` / `screenwriting-bridge` have a locked spine (`PLAN.md` or Fountain). Generic camera language — **not** a named-director licensed method; do not paste copyrighted shot-by-shot textbook text.

## Pack map

| Need | Skill / tool | Notes |
|------|--------------|-------|
| Executable camera moves | `shot-director` | [cinematic-skills](https://github.com/AustinZ21/cinematic-skills) MIT — start/end/hold, review format |
| Named-director **method lens** (optional) | `director-lens-bridge` → `cinematic-director` | [DirectorSKILL](https://github.com/wuwangzhang1216/DirectorSKILL) MIT — Spielberg…Coen; **one** lens; methods only |
| Pre-shot director plan (optional) | `director-agent` | [ai-film-skills](https://github.com/62656456/ai-film-skills) Apache-2.0 — treatment before shot expand |
| Still → parallax film | `still-to-film` | Same repo; needs local depth/HyperFrames stack |
| Feature shot docs | `director-book`, `shot-design`, `shooting-script`, `storyboard-prompts`, `continuity-check` | Story-Film-Skills |
| Script → shot list + key frames | `ai-storyboard-generator` | [beatra](https://github.com/beatra-ai/ai-storyboard-generator-skill) MIT-0; **image gen needs Beatra credits** |
| Toolkit MOTION / scene_plan | `MOTION.md`, `artifacts/scene_plan.json` | `motion_to_scene_plan.py`, pipeline gates |
| Premiere-oriented craft (optional) | SPLICE 87 sibling | [splice87](https://github.com/rikilamadrid/splice87) MIT; young; keep outside tree unless user asks |

## Default order (film / animation)

1. Screenplay ready → read `PLAN.md` / Fountain / Dramatron export.
2. Optional: if user wants a director treatment first → `director-agent` → short `DIRECTOR_PLAN`.
3. If user names a director / “in the style of X” → `director-lens-bridge` (record `artifacts/engines/DIRECTOR_LENS.md`; load **one** style module).
4. If scenes exist: `uv run tools/dramatron_scaffold.py shots --project projects/<name> --motion --scene-plan` → stubs in `artifacts/dramatron/SHOT_LIST.md`, `MOTION.md`, and `artifacts/scene_plan.json`.
5. `shot-director`: clocks / beat structure; rewrite each stub (start → end → holds → one main move). Apply active lens grammar if set.
6. Deepen with Story-Film `shot-design` / `shooting-script` / `storyboard-prompts` when IDs and continuity matter.
7. Optional: `ai-storyboard-generator` for 1–4 key frames (only if user accepts Beatra spend). Prefer toolkit Ideogram/FLUX when brand-controlled stills are enough.
8. Edit `MOTION.md` (## SH-… fields / Duration_s) and/or `artifacts/dramatron/shot_list.json`; then
   `uv run tools/dramatron_scaffold.py sync-scene-plan --project projects/<name> --from-motion`
   (or without `--from-motion` if only JSON changed) to refresh `artifacts/scene_plan.json`.
   Clear `exclude_from_vo_sync` after VO. Optional: `motion_to_scene_plan.py --apply` when VO files exist.
9. Continuity pass → `continuity-check`.
10. `uv run tools/dramatron_scaffold.py engines --project projects/<name>` →
   `artifacts/engines/` (Blender spec stub, Remotion TSX + register snippet, HANDOFF.md, design.md if missing).
11. Narrow / seal per shot: `set-engine` or `set-shot --size … --move … --dur … --purpose …`.
12. Picture engines: `blender-skills-bridge` / `handdrawn-bridge` / `remotion-bridge` / `still-to-film`
    (stubs filtered by engine_hint; still boards in `storyboard_prompts.md`, no spend).
13. `copy_lint` → `pipeline_gate --stage compose` → `qc.py`.

## Install

```bash
git clone --depth 1 https://github.com/AustinZ21/cinematic-skills.git scratch/cinematic-skills
# copy scratch/cinematic-skills/skills/* → .agents/skills/
git clone --depth 1 https://github.com/wuwangzhang1216/DirectorSKILL.git scratch/DirectorSKILL
# copy → .agents/skills/cinematic-director/
npx skills add beatra-ai/ai-storyboard-generator-skill -y --agent cursor
# Story-Film shot skills already via screenwriting-bridge install list
# optional: sparse-copy ai-film-skills/skills/director-agent → .agents/skills/director-agent/
```

## Do not

- Do not claim a famous director's authorized method; lenses are high-level grammar only.
- Do not copy specific shots, dialogue, characters, or plots from real films.
- Do not apply two director lenses to one scene.
- Do not start Beatra image spend without explicit user OK.
- Do not skip MOTION / scene_plan before compose gates.
- Do not vendor OpenToonz/Blender binaries into this git tree — engines stay local installs.
