#!/usr/bin/env python3
"""Install Cursor-compatible skills and rules from agent-video-toolkit.

Cursor sibling of scripts/migrate_to_codex.py:

1. Writes command-wrapper skills into `.cursor/skills/<name>/SKILL.md`.
   Each wrapper points at the original `.claude/commands/<name>.md` as the
   source of truth. Domain skills stay in `.claude/skills/` (not copied),
   so Cursor agents read them in place and avoid a second drifting copy.
2. Writes a short always-on rule at `.cursor/rules/ai-coding-video.mdc`
   inside a managed marker block. Cursor already loads `CLAUDE.md`, so the
   rule is a front door (routing, engines, hard rules), not a full dump.
3. Writes `.cursor/rules/remotion-projects.mdc` for Remotion project globs.
4. Writes `.cursor/mcp.json.example` for the optional video MCP server.

Installs are repo-local under `.cursor/` so this checkout is the AI Coding
Video workspace when opened in Cursor Agent mode.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from _migrate_common import (
    CommandSpec,
    SkillSpec,
    find_repo_root,
    load_mapping,
    parse_skill_frontmatter,
    write_text,
    ensure_clean_dir,
    remove_dir,
    yaml_quote,
    contains_generated_block,
)

GENERATED_RULE_BEGIN = "<!-- BEGIN GENERATED: claude-to-cursor -->"
GENERATED_RULE_END = "<!-- END GENERATED: claude-to-cursor -->"
OVERVIEW_SKILL_NAME = "ai-coding-video"
HYPERFRAMES_SKILL_NAME = "hyperframes-bridge"
REMOTION_BRIDGE_SKILL_NAME = "remotion-bridge"
REMOCN_BRIDGE_SKILL_NAME = "remocn-bridge"
SUPERPOWERS_BRIDGE_SKILL_NAME = "superpowers-bridge"
EDITING_BRIDGE_SKILL_NAME = "editing-bridge"
ECOSYSTEM_SKILL_NAME = "ai-coding-ecosystem"
RULE_FILE_NAME = "ai-coding-video.mdc"
REMOTION_RULE_FILE_NAME = "remotion-projects.mdc"
QUALITY_RULE_FILE_NAME = "video-quality.mdc"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Install Cursor-compatible skills and rules from agent-video-toolkit."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Toolkit repository root. Auto-detected by default.",
    )
    parser.add_argument(
        "--map-file",
        type=Path,
        default=None,
        help="Optional migration map override file.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing generated skills and rules if they already exist.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned actions without writing files.",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Remove previously generated Cursor skills and managed rule blocks.",
    )
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_registry(repo_root: Path) -> dict[str, Any]:
    return load_json(repo_root / "_internal" / "toolkit-registry.json")


def load_command_specs(
    repo_root: Path, registry: dict[str, Any], mapping: dict[str, Any]
) -> list[CommandSpec]:
    commands: list[CommandSpec] = []
    entries = registry.get("commands", {})
    for original_name, entry in sorted(entries.items()):
        if original_name in mapping["skip_commands"]:
            continue
        command_name = mapping["command_name_overrides"].get(original_name, original_name)
        relative_path = entry.get("path")
        if not relative_path:
            continue
        command_path = repo_root / relative_path
        commands.append(
            CommandSpec(
                name=command_name,
                description=entry.get(
                    "description", f"Cursor wrapper for /{original_name}"
                ),
                path=command_path,
            )
        )
    return commands


def load_skill_specs(repo_root: Path, mapping: dict[str, Any]) -> list[SkillSpec]:
    # Listed for the overview skill only. Domain skills stay under .claude/skills/.
    results: list[SkillSpec] = []
    for skill_md in sorted((repo_root / ".claude" / "skills").glob("*/SKILL.md")):
        source_name, description = parse_skill_frontmatter(skill_md)
        if source_name in mapping["skip_skills"]:
            continue
        skill_name = mapping["skill_name_overrides"].get(source_name, source_name)
        results.append(
            SkillSpec(
                name=skill_name,
                description=description,
                path=skill_md.parent,
            )
        )
    return results


def command_wrapper_content(
    repo_root: Path,
    command: CommandSpec,
    domain_skill_names: list[str],
    toolkit_name: str,
) -> str:
    related = ", ".join(f"`{name}`" for name in domain_skill_names) or "(none)"
    source_rel = command.path.relative_to(repo_root).as_posix()
    return f"""---
name: {yaml_quote(command.name)}
description: {yaml_quote(f"Cursor wrapper for Claude Code `/{command.name}` in `{toolkit_name}`. Use when the user wants: {command.description}")}
---

# /{command.name} for Cursor

This skill is the Cursor entrypoint equivalent of the Claude Code slash command `/{command.name}`.

## Source of Truth

Before acting, read the original workflow document:

`{source_rel}`

Also use these files when relevant:

1. `CLAUDE.md`
2. `_internal/toolkit-registry.json`
3. `docs/cursor.md`
4. `.claude/skills/*` (domain skills stay in place; do not copy them)

## Operating Rules

1. Treat `{source_rel}` as the authoritative workflow.
2. Do not rewrite or replace the original Claude resources just to satisfy Cursor.
3. Read domain skills from `.claude/skills/` when they help the task.
4. If the user request maps directly to this command, follow the original command flow in Cursor Agent mode.
5. Run Python tools from the toolkit root with `uv run tools/...`.

## Related Toolkit Skills

{related}
"""


def overview_skill_content(
    command_names: list[str],
    skill_names: list[str],
    toolkit_name: str,
) -> str:
    commands = ", ".join(f"`{name}`" for name in command_names)
    skills = ", ".join(f"`{name}`" for name in skill_names)
    return f"""---
name: {yaml_quote(OVERVIEW_SKILL_NAME)}
description: {yaml_quote(f"Cursor front door for `{toolkit_name}`: route a brief to Remotion, video_job, HyperFrames or FFmpeg, then run the matching command wrappers and domain skills.")}
---

# AI Coding Video

This skill helps Cursor operate inside `{toolkit_name}` without modifying the original Claude Code resources.

## Source of Truth

1. `README.md`
2. `CLAUDE.md`
3. `skills/video-toolkit/SKILL.md` (routes table)
4. `_internal/toolkit-registry.json`
5. `.claude/commands/*`
6. `.claude/skills/*`
7. `docs/cursor.md`
8. `docs/cursor-ecosystem.md` (four lanes + OpenMotion class)

## Command Equivalents

Generated command-wrapper skills under `.cursor/skills/` cover:

{commands}

## Domain Skills

Read these from `.claude/skills/` (not copied into `.cursor/`):

{skills}

## Four production lanes (say which one first)

| Lane | When | Bridge / path |
|------|------|----------------|
| **1 Generate** | No footage; brief to Remotion/Blender/job | `remotion-bridge`, templates, `video_job.py` |
| **2 Studio + templates** | Template remake, CapCut-like polish | `openmotion-bridge`; `hyperframes-bridge`; `cartcut-bridge` |
| **3 Edit raw footage** | Talking-head / interview / product reel | `video-use-bridge`; `vibe-editing-bridge`; `openkatana-bridge` |
| **4 Timeline MCP** | Multitrack human+agent co-edit | `pireel-bridge` (sibling if AGPL) |

Ask once if Studio refine is wanted when the brief is a brand remake or marketing cut.

### Lane 1 extras

| Brief | Path |
|-------|------|
| Remotion promo with Studio iteration | `remotion-bridge` + `openmontage-patterns/remotion-iteration-protocol.md`; tag `visual_mode` |
| Faceless documentary stills | `documentary-bridge` + `documentary_pack.py` |
| Whiteboard / kinetic diagram | `whiteboard-bridge` |
| Stage gates and final render review | `openmontage-patterns` + `pipeline_gate.py` + `.claude/skills/video-design/render-review.md` |

## Toolkit stack

| Layer | Role | Where |
|-------|------|-------|
| Remotion | Editable React motion, UI demos, charts | `templates/`, remotion skills |
| OpenMotion / HyperFrames | HTML motion + optional visual Studio | bridge skills |
| Toolkit tools | Voice, images, music, jobs, brands, QC | `uv run tools/...` |
| FFmpeg | Stitch, trim, loudness into `qc.py --fix` | `.claude/skills/ffmpeg` |

## Quality loop (do not skip)

1. Name the **lane** and word budget (`docs/timing.md`, ~2.4 words/s) before writing scenes.
2. Design: `.claude/skills/video-design/` and `motion-craft.md`.
3. Remotion: Studio short loop (one motion tweak per turn); `scene_plan` with `shot_intent` + `visual_mode`.
4. Preview (Remotion Studio, OpenMotion Studio, or HyperFrames preview).
5. Voice and music through toolkit tools; duck music under speech.
6. `uv run tools/copy_lint.py` on on-screen text and narration.
7. `uv run tools/pipeline_gate.py --project projects/<name> --stage compose` when story/session.
8. `uv run tools/qc.py --project projects/<name>` then render, then `qc.py --render <mp4> --fix`.
9. For gated projects, use `.claude/skills/video-design/render-review.md` on the final loudnorm master and sheet. Record timecoded findings only after real inspection, fix and recheck them, then record the exact render hash and pass `pipeline_gate --stage complete`. Never create an empty review before watching.

## Neighbouring open source

Read `.cursor/skills/ai-coding-ecosystem`, `docs/cursor-ecosystem.md`, and machine status in `docs/cursor-ecosystem-install.md`. Install add-ons outside this git tree; keep voice, brands and `qc.py` here.

## Usage Rule

If a user request maps closely to one of the command-wrapper skills above, prefer that skill entrypoint first. Say which **lane** (and engine mix) you chose before writing scenes.
"""


def build_rule_body(command_names: list[str]) -> str:
    command_lines = "\n".join(
        f"- `{name}` → read and follow `.claude/commands/{name}.md`"
        for name in command_names
    )
    return f"""# AI Coding Video (Cursor)

This checkout is an AI Coding Video workspace. When the user asks for a video, read `skills/video-toolkit/SKILL.md`, pick a route, then act.

## Command map (Claude `/command` → Cursor)

{command_lines}

Full list: `_internal/toolkit-registry.json` → `commands`.

## Engines (combine, do not pick only one)

1. Remotion: editable React scenes, synthetic UI, charts, Studio preview
2. HyperFrames (optional): HTML title / layout motion → then FFmpeg join (`hyperframes-bridge`)
3. Toolkit tools: voice, images, music, `video_job.py`, brands, publish
4. FFmpeg + `qc.py`: stitch, trim, loudness (`--fix`), captions prep

## Quality gates

- Word budget and `motion-craft.md` before animating
- `video-design` / `design.md` before locking visuals
- Studio or HyperFrames preview before final render
- `copy_lint.py` on public words
- `qc.py --project` then render then `qc.py --render --fix`
- For gated projects, use `.claude/skills/video-design/render-review.md` after the final loudnorm master. Inspect the render and contact sheet, fix and recheck findings, record the exact render hash, and pass `pipeline_gate.py --stage complete`. Do not write an empty review before inspection.

## Hard rules

- Run Python tools from the toolkit root: `uv run tools/...`
- Remotion media: `OffthreadVideo` / `Audio`, never a raw HTML `<video>`
- Before render: `uv run tools/qc.py --project projects/<name>`
- After render: `uv run tools/qc.py --render <mp4> [--fix]`
- Public copy through `uv run tools/copy_lint.py`
- Report the engine mix and reason first; give narration word budgets before generating audio
"""


def build_rule_file_content(command_names: list[str]) -> str:
    body = build_rule_body(command_names).strip()
    return (
        "---\n"
        "description: AI Coding Video front door for Cursor: routing, engines, QC\n"
        "alwaysApply: true\n"
        "---\n\n"
        f"{GENERATED_RULE_BEGIN}\n"
        "Generated by `scripts/migrate_to_cursor.py`. Re-run with `--force` after "
        "commands change in `_internal/toolkit-registry.json`.\n\n"
        f"{body}\n"
        f"{GENERATED_RULE_END}\n"
    )


def remotion_rule_content() -> str:
    return """---
description: Remotion conventions when editing toolkit video projects and templates
globs: projects/**/*.{tsx,ts},templates/**/*.{tsx,ts},examples/**/*.{tsx,ts},lib/components/**/*.{tsx,ts}
alwaysApply: false
---

# Remotion in this toolkit

Primary Cursor skill: `.cursor/skills/remotion-bridge`.

1. Prefer toolkit components in `lib/components/` (`Stage`, `Cursor`, `TerminalSession`, charts).
2. Use `OffthreadVideo` and `Audio` from `remotion`, not a raw HTML `<video>` tag.
3. Timing is voice-driven; see `docs/timing.md` and `uv run tools/sync_timing.py`.
4. Motion defaults: `.claude/skills/remotion/motion-craft.md` (30fps; shared with HyperFrames feel).
5. Framework patterns: `.claude/skills/remotion-official/` (or `.agents/skills/remotion-*` if installed).
6. Toolkit patterns: `.claude/skills/remotion/`.
7. Design: `.claude/skills/video-design/` (colour by act, five type sizes, one data accent).
8. Open Studio without `--no-open` in Cursor so the browser preview appears.
9. After edits: Studio review, then `npm run render`, then `qc.py --render --fix`.
"""


def quality_rule_content() -> str:
    return """---
description: Quality gates so Cursor combines Remotion, OpenMotion/HyperFrames, toolkit tools and FFmpeg into a better finished video
alwaysApply: true
---

# Better videos in Cursor

Stack: Remotion + optional OpenMotion/HyperFrames Studio + toolkit tools + FFmpeg/`qc.py`.
Lanes: Generate | Studio+templates | Edit footage | Timeline MCP (see `docs/cursor-ecosystem.md`).
Machine check: `uv run tools/cursor_ecosystem_doctor.py`.
Production gates: `docs/project-pipeline.md` + `uv run tools/pipeline_gate.py`.

## Before writing scenes

1. Name the **lane** and engine mix (default Generate via `remotion-bridge`; Studio remakes via `openmotion-bridge`).
2. Budget narration (~2.4 words/s); hold on-screen lines 0.5s + 0.3s/word (`motion-craft.md`).
3. Set or update `design.md` via the `design` workflow; story films must add `MOTION.md`, `pipeline.yaml`, and lock `render_runtime` in `project.json`.
4. Write `artifacts/scene_plan.json` with `delivery_promise`, per-shot `shot_intent`, and `visual_mode`
   (`code_motion` | `generated_plate` | `hybrid`) before compose.
5. Remotion: Studio short loop — one motion tweak per turn
   (`.cursor/skills/openmontage-patterns/remotion-iteration-protocol.md`); docs via `/remotion-docs` or `.md` URLs, not Remotion MCP.

## While building

1. Remotion: springs and eases by role; no title drift after land; hard wipe between acts; keep Studio open while iterating.
2. OpenMotion/HyperFrames: polish in Studio or HTML preview; prefer toolkit TTS/brands.
3. Voice and music only through toolkit tools unless the user asks otherwise; duck beds under speech.
4. Lint public copy with `uv run tools/copy_lint.py`.
5. Do not silently swap `render_runtime`; if delivery path changes, update `project.json` and `pipeline.yaml` together.

## Before shipping

1. Preview (Remotion Studio, OpenMotion Studio, HyperFrames, or FFmpeg preview frames).
2. `uv run tools/pipeline_gate.py --project projects/<name> --stage compose`
3. `uv run tools/qc.py --project projects/<name>` (or the example path).
4. Stitch multi-engine clips with FFmpeg concat (see `.claude/skills/ffmpeg`) before the final render.
5. Render, then run `uv run tools/qc.py --render <source.mp4> --fix` and QC the resulting loudnorm master.
6. Follow `.claude/skills/video-design/render-review.md` to inspect the full master and contact sheet across visual, pacing, text, factual, brand, and audio dimensions. Fix and rerender before marking findings fixed.
7. Only after a real review, run `uv run tools/pipeline_gate.py --project projects/<name> --stage complete --json` to identify `checks.render` and `checks.render_sha256`; record those values and the actual findings in `artifacts/render_review.json`. Do not write an empty findings list before review.
8. Rerun `uv run tools/pipeline_gate.py --project projects/<name> --stage complete` — **required before `phase: complete`**.
"""


def remotion_bridge_skill_content() -> str:
    return """---
name: "remotion-bridge"
description: "Primary Remotion path in Cursor for agent-video-toolkit: official API skills, toolkit components, Studio, render and QC. Use when making or editing Remotion videos."
---

# Remotion bridge (start here)

Remotion is the default picture engine in this toolkit. Prefer it over HyperFrames for product UI, charts, multi-scene stories and `TerminalSession`.

## Skill sources (read in this order)

1. **Toolkit conventions**: `.claude/skills/remotion/SKILL.md` (components, transitions, `OffthreadVideo`)
2. **Motion craft**: `.claude/skills/remotion/motion-craft.md` (30fps timings shared with HyperFrames feel)
3. **Official API router**: `.claude/skills/remotion-official/SKILL.md` (synced from remotion-dev/skills)
4. **Optional live install** (Cursor / skills CLI): `npx skills add remotion-dev/skills`  
   Lands in `.agents/skills/remotion-*` (gitignored). Use when you need the newest upstream pages; otherwise trust `remotion-official`.

## Project entry points

| Goal | Path |
|------|------|
| Zero-cloud sample | `examples/hello-world` → `npm run studio` / `npm run render` |
| New toolkit project | `.cursor/skills/video` → `.claude/commands/video.md` |
| Templates | `templates/sprint-review`, `product-demo`, `howto`, `ds-release-notes`, … |
| Shared UI | `lib/components/` (`Stage`, `Cursor`, charts, …) |

## Cursor production loop

1. Edit config or scenes (e.g. `src/config/sprint-config.ts`).
2. Open Studio without `--no-open`: `npx remotion studio` (or `npm run studio`).
3. Load markup guidance from `remotion-official/remotion-markup` when writing animations.
4. Voice via toolkit `generate-voiceover` / `voiceover.py` when needed; sync with `docs/timing.md`.
5. `uv run tools/copy_lint.py` on on-screen text.
6. Render: `npm run render` (or `npx remotion render …`).
7. `uv run tools/qc.py --render <mp4> [--fix]` from the toolkit root.

## Hard rules

- Use `OffthreadVideo` and `Audio` from `remotion`, never a raw HTML `<video>`.
- Templates stay on toolkit media APIs unless a feature needs `@remotion/media`.
- Design: `.claude/skills/video-design/`; scene review: `.cursor/skills/scene-review`.
- Do not replace toolkit brands/QC with a second Remotion-only stack.
- Need ready-made Remotion components or a storyboard with shadcn installs? See `remocn-bridge`.
- Need Pexels stock or an AI review-render loop? See `superpowers-bridge` (prefer toolkit TTS/music here).
"""


def remocn_bridge_skill_content() -> str:
    return """---
name: "remocn-bridge"
description: "Remocn Remotion component library beside this toolkit: storyboard, shadcn install of MIT components, craft bans, hosted MCP. Use after remotion-bridge when you need catalog components."
---

# Remocn bridge

[Remocn](https://github.com/Remocn/remocn) answers "what goes on screen" with 935 MIT Remotion components. Official Remotion skills answer "how to write correct Remotion code". This toolkit answers brands, voice, templates, QC and publish.

## Install (once)

```bash
npx skills add Remocn/remocn
```

Skills land in `.agents/skills/` (`remocn`, `video`, `setup`, `add`, `changelog`). Those names are Remocn's; for toolkit project lifecycle keep using `.cursor/skills/video` → `.claude/commands/video.md`.

Optional hosted MCP (search/plan/preview components, no render):

```json
"remocn": { "url": "https://remocn.dev/mcp" }
```

Add under `.cursor/mcp.json` → `mcpServers` (see `.cursor/mcp.json.example`).

## When to use Remocn vs toolkit templates

| Need | Use |
|------|-----|
| Sprint review / howto / synthetic UI from app source | Toolkit templates + `remotion-bridge` |
| Launch / changelog / promo built from catalog components | Remocn skill + `npx shadcn@latest add @remocn/...` |
| Voice, music, Ideogram/FLUX, `qc.py`, YouTube | Toolkit tools always |

## Loop

1. Plan with Remocn (`plan_video` MCP or its skill) or write a short storyboard.
2. Install components into a Remotion project (new `create-video` folder or a toolkit `projects/<name>` after `remocn` setup).
3. Compose with Remotion; follow Remocn craft bans (no glow halos, no gradient text, one accent, stagger entrances, no `Math.random()`).
4. Match timing to `.claude/skills/remotion/motion-craft.md` when mixing with toolkit scenes.
5. Voice via toolkit if needed; render with Remotion; `uv run tools/qc.py --render <mp4> --fix`.

## Do not

- Do not treat Remocn `.agents/skills/video` as a replacement for toolkit `/video` project lifecycle.
- Do not skip `copy_lint` on on-screen copy.
- Do not invent component props; read the component page or MCP `get_component` first.
"""


def superpowers_bridge_skill_content() -> str:
    return """---
name: "superpowers-bridge"
description: "Remotion Superpowers beside this toolkit: Pexels stock, review-video loop, create-short, optional ElevenLabs/Replicate. Prefer toolkit voice/music/GPU when working inside agent-video-toolkit."
---

# Remotion Superpowers bridge

[remotion-superpowers](https://github.com/DojoCodingLabs/remotion-superpowers) adds stock footage, AI review, short-form presets and a create-video pipeline on top of Remotion official skills. This toolkit already covers voice, music, images, captions and QC with its own tools (often cheaper via Modal/Qwen/ACE-Step).

## Install (done when you ran skills add)

```bash
npx skills add DojoCodingLabs/remotion-superpowers
```

Skills land in `.agents/skills/` (`create-video`, `create-short`, `find-footage`, `review-video`, `add-voiceover`, `add-music`, …). Optional MCP servers and keys are documented in that repo's README (ElevenLabs, Pexels, KIE, TwelveLabs, Replicate).

## Prefer toolkit vs Superpowers

| Job | Prefer |
|-----|--------|
| Toolkit templates, brands, `video_job.py`, Modal/Qwen/FLUX/ACE-Step | This toolkit (`.cursor/skills/video`, `generate-voiceover`, …) |
| Pexels stock search/download into a Remotion `public/` | Superpowers `find-footage` |
| AI watch-render-fix loop on a Remotion project | Superpowers `review-video` (still run `qc.py --render --fix` after) |
| 9:16 hook-first short outside toolkit howto Shorts | Superpowers `create-short` or toolkit `cutdown` / howto Shorts |
| Loudness / still / black-gap QC | Always `uv run tools/qc.py` |

## Loop when mixing

1. Remotion picture via `remotion-bridge` (and Remocn if you need catalog components).
2. Stock or review via Superpowers skills only when the user wants that stack and keys are set.
3. Default audio/images in this repo: toolkit `voiceover.py` / `music.py` / image tools unless the user asks for ElevenLabs Superpowers path.
4. Finish: Remotion render → `uv run tools/qc.py --render <mp4> --fix` → `copy_lint` on public words.

## Do not

- Do not let Superpowers `setup` overwrite toolkit `.env` without asking.
- Do not skip toolkit `qc.py` because `review-video` already ran.
- Do not treat Superpowers `create-video` as a replacement for toolkit project lifecycle in `projects/`.
"""


def hyperframes_bridge_skill_content() -> str:
    return """---
name: "hyperframes-bridge"
description: "Optional HyperFrames HTML/CSS/SVG video engine beside Remotion: when to use it, how to preview/render, and how to join clips with FFmpeg while keeping toolkit voice and QC."
---

# HyperFrames bridge

Use HyperFrames for HTML/CSS/SVG/Canvas title cards and layout motion when the user wants that engine, or when a short motion open/close is faster as HTML than as Remotion. Prefer Remotion for product UI, charts, `TerminalSession`, and long multi-scene stories.

## Install (once, outside this repo or in a sibling folder)

```bash
npx skills add heygen-com/hyperframes
# or: npx hyperframes skills update
```

Needs Node.js 22.19+ and FFmpeg. Docs: https://github.com/heygen-com/hyperframes

## Production loop

1. Keep narration, brand colours, and QC in this toolkit (`voiceover.py`, `brands/`, `qc.py`).
2. Create or open a HyperFrames project; write seekable scenes (GSAP/CSS/WAAPI).
3. Match timing to `.claude/skills/remotion/motion-craft.md` (30fps defaults adapted from HyperFrames).
4. `npx hyperframes preview` then `npx hyperframes render` to MP4.
5. Join with Remotion body or toolkit job output via FFmpeg concat:

```bash
# list.txt lines: file 'intro.mp4' / file 'body.mp4'
ffmpeg -f concat -safe 0 -i list.txt -c:v libx264 -c:a aac out/joined.mp4
```

6. `uv run tools/qc.py --render out/joined.mp4 --fix`

## Do not

- Do not replace toolkit TTS with a second voice stack unless the user asks.
- Do not skip `copy_lint` on on-screen HTML text.
- Do not invent HyperFrames APIs; follow its installed skills when present.
- Skills install: `npx skills add heygen-com/hyperframes` → `.agents/skills/hyperframes` (and related).
"""


def editing_bridge_skill_content() -> str:
    return """---
name: "editing-bridge"
description: "agents-video-editing-skills beside this toolkit: FFmpeg playbooks, platform export, captions, vertical shorts, video QA. Prefer toolkit qc.py and ffmpeg skill for loudness and Remotion prep."
---

# Video editing skills bridge

[agents-video-editing-skills](https://github.com/iamaanahmad/agents-video-editing-skills) is a portable skill pack (router, planning, FFmpeg, captions, voiceover, platform export, QA). This toolkit already ships `.claude/skills/ffmpeg`, `docs/captions.md`, `docs/repurposing.md` and `tools/qc.py`.

## Install

```bash
npx skills add iamaanahmad/agents-video-editing-skills
```

Or their `scripts/install.py` for multi-agent paths. Skills land under `.agents/skills/` when using the skills CLI.

## Prefer toolkit vs editing pack

| Job | Prefer |
|-----|--------|
| Loudness, still/black gaps, project QC | `uv run tools/qc.py` |
| Remotion-oriented FFmpeg (GIF→MP4, even dims) | `.claude/skills/ffmpeg` |
| Platform export matrix / probe helpers | Editing pack `platform-export`, `video-qa` |
| Vertical cut-downs of toolkit renders | Toolkit `cutdown.py` / howto Shorts first; pack `vertical-shorts` as extra |
| Generic FFmpeg trim/join recipes | Either; keep Remotion-compatible flags from toolkit skill |

## Loop

1. Picture from Remotion / HyperFrames / toolkit job.
2. Use editing-pack skills only for gaps (export presets, extra QA probes).
3. Always end with `uv run tools/qc.py --render <mp4> --fix` and `copy_lint` on public words.
"""


def ecosystem_skill_content() -> str:
    return """---
name: "ai-coding-ecosystem"
description: "Four-lane catalogue of open-source AI Coding video projects (Generate, OpenMotion Studio, footage edit, Timeline MCP) and when to plug them into agent-video-toolkit under Cursor."
---

# AI Coding ecosystem

Full tables: `docs/cursor-ecosystem.md`. Inspiration:
[tentenco/awesome-video-agent-skills](https://github.com/tentenco/awesome-video-agent-skills),
[agentcut.dev/ai-video-editors](https://agentcut.dev/ai-video-editors/).

## Default (this toolkit)

Remotion templates, `video_job.py`, brands, voice/image/music tools, Playwright, Blender/Manim optional, FFmpeg + `qc.py`.

## Four lanes (pick one first)

| Lane | Need | Project | Cursor bridge |
|------|------|---------|---------------|
| 1 Generate | Brief to code film | remotion-dev/skills + Remocn | `remotion-bridge`, `remocn-bridge` |
| 2 Studio + templates | CapCut-like polish, template remake | OpenMotion | `openmotion-bridge` |
| 2 Studio | HTML title / layout motion | HyperFrames | `hyperframes-bridge` |
| 2 Studio | Layer editor + live MCP | CartCut | `cartcut-bridge` |
| 3 Edit footage | Talking-head filler cuts | video-use | `video-use-bridge` |
| 3 Edit footage | Product/UI reel (EDL + self-eval) | vibe-editing method | `vibe-editing-bridge` |
| 3 Edit footage | Code timeline / reference cadence | OpenKatana | `openkatana-bridge` |
| 4 Timeline MCP | Canvas + PR/Resolve export | pireel-agent | `pireel-bridge` (AGPL sibling) |
| 1 Generate | Stock + Remotion review loop | remotion-superpowers | `superpowers-bridge` (keep toolkit TTS) |
| 1 Generate | Edit router / platform export | agents-video-editing-skills | `editing-bridge` |
| 1 Generate | Feature film / animation | Dramatron → craft → shot-director / storyboard → engines | `dramatron-bridge` → `directing-bridge` → `blender-skills-bridge` / `handdrawn-bridge` |
| 1 Generate | Teaching / Manim explainer | manim-skills + video-production + toolkit VO | `teaching-video-bridge` |
| 1 Generate | Blender modelling, rigging, export QA | EL4CTEO + arjun988 blender-skills | `blender-skills-bridge` |
| 1 Generate | Illustrated / doodle | story-to-handdrawn / anidoodle | `handdrawn-bridge` |
| 1 Generate | Product-page promo | video-shotcraft | `shotcraft-bridge` |
| Gates | Stage gates + CLI | OpenMontage-adapted | `openmontage-patterns` + `tools/pipeline_gate.py` |

## Rules

1. Prefer toolkit routes from `skills/video-toolkit/SKILL.md` before installing anything.
2. Install third-party skills in `.agents/` (gitignored) or a sibling folder. Do not vendor their trees here.
3. Do not swap toolkit TTS/music/cloud GPU for a second stack unless the user asks.
4. Mixed outputs: FFmpeg concat or Remotion `OffthreadVideo`, then `uv run tools/qc.py --render <mp4> --fix`.
5. Public words: `uv run tools/copy_lint.py`.
6. AGPL apps (OpenChatCut, Pireel studio, OpenMontage) stay outside this git tree.
"""


def mcp_example_content(repo_root: Path) -> str:
    # Portable sibling paths derived from the toolkit checkout location.
    root_hint = repo_root.as_posix()
    sibling_root = repo_root.parent
    katana_dir = sibling_root / "OpenKatana"
    katana_win_py = katana_dir / ".venv" / "Scripts" / "python.exe"
    katana_posix_py = katana_dir / ".venv" / "bin" / "python"
    if katana_win_py.is_file():
        katana_py = katana_win_py
    elif katana_posix_py.is_file():
        katana_py = katana_posix_py
    else:
        katana_py = katana_win_py if sys.platform == "win32" else katana_posix_py
    payload = {
        "mcpServers": {
            "video-toolkit": {
                "command": "uv",
                "args": [
                    "run",
                    "--directory",
                    root_hint,
                    "--extra",
                    "mcp",
                    "tools/video_mcp.py",
                ],
            },
            "remocn": {
                "url": "https://remocn.dev/mcp",
            },
            "cartcut": {
                "command": "npx",
                "args": ["-y", "@cartesiancs/cartcut-mcp"],
            },
            "pireel": {
                "url": "https://pireel.com/api/studio/mcp",
            },
            "openmotion": {
                "url": "https://motion.open-design.ai/mcp",
            },
            "openkatana": {
                "command": katana_py.as_posix(),
                "args": [
                    "-m",
                    "openkatana",
                    "mcp",
                    "--workspace",
                    (katana_dir / "projects").as_posix(),
                ],
            },
            "openchatcut": {
                "url": "http://localhost:5199/api/external-mcp/mcp",
            },
            "speedpainter": {
                "url": "https://api.speedpainter.org/mcp",
            },
        }
    }
    return json.dumps(payload, indent=2) + "\n"


def sync_rule_file(
    repo_root: Path,
    command_names: list[str],
    force: bool,
    dry_run: bool,
) -> None:
    rules_dir = repo_root / ".cursor" / "rules"
    rule_path = rules_dir / RULE_FILE_NAME
    new_content = build_rule_file_content(command_names)
    existing = rule_path.read_text(encoding="utf-8") if rule_path.exists() else ""

    if rule_path.exists() and contains_generated_block(
        existing, GENERATED_RULE_BEGIN, GENERATED_RULE_END
    ):
        # Rebuild whole file: frontmatter + managed body.
        if existing == new_content:
            print("rule_status=up_to_date")
            return
        content = new_content
    elif rule_path.exists() and not force:
        raise SystemExit(
            f"{rule_path.relative_to(repo_root)} exists and has no generated Cursor block. "
            "Re-run with --force to replace it."
        )
    else:
        content = new_content

    print(f"rule_sync={rule_path}")
    if dry_run:
        return
    rules_dir.mkdir(parents=True, exist_ok=True)
    rule_path.write_text(content, encoding="utf-8")


def install_static_rules(repo_root: Path, force: bool, dry_run: bool) -> None:
    rules_dir = repo_root / ".cursor" / "rules"
    static_rules = {
        REMOTION_RULE_FILE_NAME: remotion_rule_content(),
        QUALITY_RULE_FILE_NAME: quality_rule_content(),
    }
    for name, content in static_rules.items():
        path = rules_dir / name
        if path.exists() and not force:
            print(f"rule_skip={path.relative_to(repo_root)}")
            continue
        print(f"rule_write={path}")
        if dry_run:
            continue
        rules_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def install_remotion_bridge(
    dest_root: Path, force: bool, dry_run: bool
) -> Path:
    target = dest_root / REMOTION_BRIDGE_SKILL_NAME
    ensure_clean_dir(target, force=force, dry_run=dry_run)
    write_text(
        target / "SKILL.md",
        remotion_bridge_skill_content(),
        dry_run=dry_run,
    )
    return target


def install_remocn_bridge(
    dest_root: Path, force: bool, dry_run: bool
) -> Path:
    target = dest_root / REMOCN_BRIDGE_SKILL_NAME
    ensure_clean_dir(target, force=force, dry_run=dry_run)
    write_text(
        target / "SKILL.md",
        remocn_bridge_skill_content(),
        dry_run=dry_run,
    )
    return target


def install_superpowers_bridge(
    dest_root: Path, force: bool, dry_run: bool
) -> Path:
    target = dest_root / SUPERPOWERS_BRIDGE_SKILL_NAME
    ensure_clean_dir(target, force=force, dry_run=dry_run)
    write_text(
        target / "SKILL.md",
        superpowers_bridge_skill_content(),
        dry_run=dry_run,
    )
    return target


def install_hyperframes_bridge(
    dest_root: Path, force: bool, dry_run: bool
) -> Path:
    target = dest_root / HYPERFRAMES_SKILL_NAME
    ensure_clean_dir(target, force=force, dry_run=dry_run)
    write_text(
        target / "SKILL.md",
        hyperframes_bridge_skill_content(),
        dry_run=dry_run,
    )
    return target


def install_editing_bridge(
    dest_root: Path, force: bool, dry_run: bool
) -> Path:
    target = dest_root / EDITING_BRIDGE_SKILL_NAME
    ensure_clean_dir(target, force=force, dry_run=dry_run)
    write_text(
        target / "SKILL.md",
        editing_bridge_skill_content(),
        dry_run=dry_run,
    )
    return target


def install_ecosystem_skill(
    dest_root: Path, force: bool, dry_run: bool
) -> Path:
    target = dest_root / ECOSYSTEM_SKILL_NAME
    ensure_clean_dir(target, force=force, dry_run=dry_run)
    write_text(
        target / "SKILL.md",
        ecosystem_skill_content(),
        dry_run=dry_run,
    )
    return target


def install_mcp_example(repo_root: Path, force: bool, dry_run: bool) -> None:
    path = repo_root / ".cursor" / "mcp.json.example"
    if path.exists() and not force:
        print(f"mcp_skip={path.relative_to(repo_root)}")
        return
    print(f"mcp_write={path}")
    if dry_run:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(mcp_example_content(repo_root), encoding="utf-8")


def install_overview_skill(
    dest_root: Path,
    command_names: list[str],
    skill_names: list[str],
    toolkit_name: str,
    force: bool,
    dry_run: bool,
) -> Path:
    target = dest_root / OVERVIEW_SKILL_NAME
    ensure_clean_dir(target, force=force, dry_run=dry_run)
    write_text(
        target / "SKILL.md",
        overview_skill_content(command_names, skill_names, toolkit_name),
        dry_run=dry_run,
    )
    return target


def install_command_wrappers(
    repo_root: Path,
    dest_root: Path,
    commands: list[CommandSpec],
    domain_skill_names: list[str],
    toolkit_name: str,
    force: bool,
    dry_run: bool,
) -> list[Path]:
    installed: list[Path] = []
    for command in commands:
        target = dest_root / command.name
        ensure_clean_dir(target, force=force, dry_run=dry_run)
        write_text(
            target / "SKILL.md",
            command_wrapper_content(
                repo_root, command, domain_skill_names, toolkit_name
            ),
            dry_run=dry_run,
        )
        installed.append(target)
    return installed


def print_plan(
    repo_root: Path,
    dest_root: Path,
    skills: list[SkillSpec],
    commands: list[CommandSpec],
) -> None:
    print(f"repo_root={repo_root}")
    print(f"dest={dest_root}")
    print(f"rule={repo_root / '.cursor' / 'rules' / RULE_FILE_NAME}")
    print(f"domain_skills_referenced={len(skills)} (not copied)")
    for skill in skills:
        print(f"  domain:{skill.name} <- {skill.path.relative_to(repo_root)}")
    print(f"generate_command_wrappers={len(commands)}")
    for command in commands:
        print(f"  command:{command.name} <- {command.path.relative_to(repo_root)}")
    print(f"  skill:{OVERVIEW_SKILL_NAME} <- generated overview")
    print(f"  skill:{REMOTION_BRIDGE_SKILL_NAME} <- Remotion primary path")
    print(f"  skill:{REMOCN_BRIDGE_SKILL_NAME} <- Remocn components")
    print(f"  skill:{SUPERPOWERS_BRIDGE_SKILL_NAME} <- Superpowers assets/review")
    print(f"  skill:{HYPERFRAMES_SKILL_NAME} <- HyperFrames bridge")
    print(f"  skill:{EDITING_BRIDGE_SKILL_NAME} <- FFmpeg/editing pack")
    print(f"  skill:{ECOSYSTEM_SKILL_NAME} <- open-source catalogue")
    print(f"  rule:{REMOTION_RULE_FILE_NAME} <- remotion globs")
    print(f"  rule:{QUALITY_RULE_FILE_NAME} <- quality gates")
    print("  mcp:.cursor/mcp.json.example")


def reset_installed(
    repo_root: Path,
    dest_root: Path,
    commands: list[CommandSpec],
    dry_run: bool,
) -> int:
    removable_names = {command.name for command in commands}
    removable_names.add(OVERVIEW_SKILL_NAME)
    removable_names.add(REMOTION_BRIDGE_SKILL_NAME)
    removable_names.add(REMOCN_BRIDGE_SKILL_NAME)
    removable_names.add(SUPERPOWERS_BRIDGE_SKILL_NAME)
    removable_names.add(HYPERFRAMES_SKILL_NAME)
    removable_names.add(EDITING_BRIDGE_SKILL_NAME)
    removable_names.add(ECOSYSTEM_SKILL_NAME)

    print(f"reset_dest={dest_root}")
    removed_any = False
    for name in sorted(removable_names):
        target = dest_root / name
        removed = remove_dir(target, dry_run=dry_run)
        status = "would_remove" if dry_run else "removed"
        if removed:
            removed_any = True
            print(f"  {status}:{name}")
        else:
            print(f"  missing:{name}")

    rule_path = repo_root / ".cursor" / "rules" / RULE_FILE_NAME
    if rule_path.exists():
        existing = rule_path.read_text(encoding="utf-8")
        if contains_generated_block(existing, GENERATED_RULE_BEGIN, GENERATED_RULE_END):
            # Managed file: remove entirely when generated.
            print(f"rule_reset={rule_path}")
            if not dry_run:
                rule_path.unlink()
            removed_any = True
        else:
            print("rule_status=no_generated_block")
    else:
        print("rule_status=missing")

    for rule_name in (REMOTION_RULE_FILE_NAME, QUALITY_RULE_FILE_NAME):
        rule_extra = repo_root / ".cursor" / "rules" / rule_name
        if rule_extra.exists():
            print(f"rule_reset={rule_extra}")
            if not dry_run:
                rule_extra.unlink()
            removed_any = True

    mcp_path = repo_root / ".cursor" / "mcp.json.example"
    if mcp_path.exists():
        print(f"mcp_reset={mcp_path}")
        if not dry_run:
            mcp_path.unlink()
        removed_any = True

    if not removed_any:
        print("nothing_to_remove")
    return 0


def main() -> int:
    args = parse_args()
    repo_root = find_repo_root(args.repo_root)
    map_file = args.map_file or (repo_root / "cursor" / "migration_map.json")
    mapping = load_mapping(map_file)
    registry = load_registry(repo_root)
    toolkit_name = registry.get("name") or repo_root.name
    commands = load_command_specs(repo_root, registry, mapping)
    skills = load_skill_specs(repo_root, mapping)
    dest_root = (repo_root / ".cursor" / "skills").resolve()
    command_names = [command.name for command in commands]
    skill_names = [skill.name for skill in skills]

    if args.force and args.reset:
        raise SystemExit("--force and --reset cannot be used together.")

    if args.reset:
        return reset_installed(
            repo_root=repo_root,
            dest_root=dest_root,
            commands=commands,
            dry_run=args.dry_run,
        )

    print_plan(repo_root, dest_root, skills, commands)
    if args.dry_run:
        return 0

    if not args.force and dest_root.exists() and any(dest_root.iterdir()):
        # Allow first install into empty tree; require --force to overwrite wrappers.
        existing_wrappers = [
            p.name for p in dest_root.iterdir() if p.is_dir() and (p / "SKILL.md").exists()
        ]
        if existing_wrappers:
            raise SystemExit(
                ".cursor/skills already has skill folders. Re-run with --force to overwrite."
            )

    dest_root.mkdir(parents=True, exist_ok=True)
    sync_rule_file(
        repo_root=repo_root,
        command_names=command_names,
        force=args.force,
        dry_run=False,
    )
    install_static_rules(repo_root=repo_root, force=args.force, dry_run=False)
    install_mcp_example(repo_root=repo_root, force=args.force, dry_run=False)
    install_command_wrappers(
        repo_root=repo_root,
        dest_root=dest_root,
        commands=commands,
        domain_skill_names=skill_names,
        toolkit_name=toolkit_name,
        force=args.force,
        dry_run=False,
    )
    install_overview_skill(
        dest_root=dest_root,
        command_names=command_names,
        skill_names=skill_names,
        toolkit_name=toolkit_name,
        force=args.force,
        dry_run=False,
    )
    install_remotion_bridge(
        dest_root=dest_root, force=args.force, dry_run=False
    )
    install_remocn_bridge(
        dest_root=dest_root, force=args.force, dry_run=False
    )
    install_superpowers_bridge(
        dest_root=dest_root, force=args.force, dry_run=False
    )
    install_hyperframes_bridge(
        dest_root=dest_root, force=args.force, dry_run=False
    )
    install_editing_bridge(
        dest_root=dest_root, force=args.force, dry_run=False
    )
    install_ecosystem_skill(
        dest_root=dest_root, force=args.force, dry_run=False
    )
    print("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
