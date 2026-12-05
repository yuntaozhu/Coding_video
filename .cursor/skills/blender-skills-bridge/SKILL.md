---
name: "blender-skills-bridge"
description: "Blender skill packs (EL4CTEO 28 headless skills + arjun988 curated director/artist/style packs) beside the toolkit's blender tool: modelling, materials, rigging, lighting, export QA."
---

# Blender skills bridge

Lane **1, Generate** (3D plates, props, character clips). Pairs with `.claude/skills/blender/SKILL.md` and `tools/blender_render.py`.

Upstream:
- https://github.com/EL4CTEO/blender-skills: 28 skills, headless `bpy`, tested on Blender 5.2+/5.3.
- https://github.com/arjun988/blender-skills: 94 skills, MCP-driven; a curated subset is installed.

## Install (already done on this checkout)

```bash
# EL4CTEO, all 28 -> .agents/skills/
powershell -ExecutionPolicy Bypass -File <clone>/install/install.ps1 -Agent agents -Project <toolkit root>
# arjun988: copy chosen folders from <clone>/.claude/skills/ into .agents/skills/
```

`.agents/` is gitignored, so nothing here is tracked. Re-run the installer on a fresh checkout.

## Which skill answers what

| Need | Skill |
|------|-------|
| Run `bpy` headless, scene setup, units | `blender-core`, `blender-scene-setup`, `blender-pipeline-automation` |
| Hard surface, sculpt, retopo, UV, geo nodes | `blender-hardsurface-modeling`, `blender-sculpting`, `blender-retopology-uv`, `blender-geometry-nodes` |
| Materials, texturing, baking | `blender-pbr-materials`, `blender-texturing`, `blender-texture-baking` |
| Rig, face, animation, cloth, hair, sim | `blender-character-rigging`, `blender-facial-shapekeys`, `blender-animation`, `blender-clothing`, `blender-hair-grooming`, `blender-simulation` |
| Light, render, look, time of day, weather | `blender-lighting-lookdev`, `blender-rendering`, `blender-stylized-npr`, `blender-time-of-day`, `blender-weather-fx` |
| Environment, video, addon, playbooks | `blender-environment-kits`, `blender-video-editing`, `blender-addon-development`, `blender-workflow-recipes` |
| Export and QA | `blender-export-pipelines`, `blender-game-optimization`, `blender-asset-qa` |
| Plan a whole asset / reference match | arjun988 `blender-director`, `camera-cinematography`, `scene-assembly`, `set-dressing` |
| Cast and props | `character-archetypes`, `character-artist`, `creature-artist`, `prop-artist`, `vehicle-artist`, `vegetation-artist`, `environment-artist` |
| Visual style or mood | `noir-style`, `anime-style`, `cartoon-style`, `lowpoly-style`, `stylized-style`, `realistic-style`, `painterly-style`, `hand-painted-style`, `minimalist-style`, `isometric-style`, `hd-2d-style`, `stop-motion-craft-style`, `neon-retrofuturism`, `cozy-wholesome-mood`, `dark-gritty-mood`, `dream-surreal-mood`, `brutalist-mood` |

## Production loop (feature / animation)

1. Script + shot list via `screenwriting-bridge` / `dramatron-bridge` (`write-screenplay` → `shot-design` / `shooting-script`) before modelling.
2. After directing: `uv run tools/dramatron_scaffold.py engines --project projects/<name>` → start from
   `artifacts/engines/blender_spec.stub.json` (cast + shot durations from Dramatron).
3. Check Blender: `uv run tools/blender_render.py doctor --no-bench` (exit 0 required).
4. Prefer the toolkit's JSON shot spec and libraries (`uv run tools/blender_render.py library`) for characters, sets, cameras, lighting. Reach for these packs when the spec cannot say it: custom modelling, rigging, bakes, game export. Style: `anime-style` / `cartoon-style` / … as needed.
5. Read the matching skill, then script with `blender-core`'s runner (EL4CTEO) or MCP (arjun988). Keep output under `projects/<name>/` or `scratch/`.
6. On Windows where EEVEE/Vulkan crashes, render with `"engine": "cycles"`.
7. Hand the clip to `remotion-bridge` (transparent WebM or MP4 plate), then `qc.py`.

## Do not

- Do not install all 94 arjun988 skills; the skill list becomes unusable. Add folders one at a time.
- Do not use arjun988 MCP-only steps unless a Blender MCP server is connected.
- Do not skip `copy_lint` on any public words.
- Do not commit `.agents/` or the upstream clones.
