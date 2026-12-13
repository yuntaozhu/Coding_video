# AI Coding video ecosystem (for Cursor)

This toolkit is the hub: Remotion templates, voice/image/music tools, brands, QC and
publish. Cursor pulls in neighbouring open-source projects through **bridge skills**
under `.cursor/skills/`. Prefer the toolkit first; install an add-on only when it
fills a gap.

Catalogue inspiration: [tentenco/awesome-video-agent-skills](https://github.com/tentenco/awesome-video-agent-skills),
[agentcut.dev/ai-video-editors](https://agentcut.dev/ai-video-editors/).
Licences and APIs change; read each project's README before installing.
Install commands for sibling/`.agents` packs: [cursor-ecosystem-install.md](./cursor-ecosystem-install.md).
Stage gates: [project-pipeline.md](./project-pipeline.md).

## Four production lanes

Say which lane you chose before writing scenes.

| Lane | When | Default project | Cursor bridge |
|------|------|-----------------|---------------|
| **1. Generate (code video)** | No footage; brief → editable React/Python film | Remotion templates here | `remotion-bridge`, `remocn-bridge`, `blender` skill |
| **2. Studio + templates** | Template library, reference remake, CapCut-like hand polish | [OpenMotion Cloud](https://motion.open-design.ai/) | `openmotion-bridge`; light titles → `hyperframes-bridge`; layered MCP → `cartcut-bridge` |
| **3. Edit raw footage** | Talking-head / interview takes on disk | [video-use](https://github.com/browser-use/video-use) | `video-use-bridge`; beat-match / reference edit → `openkatana-bridge` |
| **4. Timeline MCP** | Multitrack human+agent co-edit, export PR/Resolve | [Pireel](https://github.com/pireel/pireel) / [OpenChatCut](https://github.com/0xsline/OpenChatCut) | `pireel-bridge` (AGPL sibling only) |

Finish every lane with `uv run tools/qc.py --render <mp4> [--fix]`. Voice, brands and
`copy_lint` stay in this toolkit unless the user asks otherwise.

Upstream v0.32 additions that stay in this hub (not a fifth lane): `release_short.py` +
howto credits, `cutdown.py --subtitles`, Ideogram `--edit` / `--model 4.6`,
`docs/thumbnails.md`, Modal proxy tokens. See `.cursor/skills/ai-coding-video`.

## How Cursor should choose

1. Map the brief to one of the four lanes above (`ai-coding-video` skill).
2. **Conventional code video default**: Remotion via `remotion-bridge` → templates, brands, `qc.py`.
3. Official Remotion API: `.claude/skills/remotion-official/`; optional live copy `npx skills add remotion-dev/skills` → `.agents/skills/`.
4. **Studio/templates**: OpenMotion is an optional editor when they want CapCut-like polish or Motion.md templates; HyperFrames is an optional render path for HTML title and layout motion.
5. Install other packs only for a missing capability; never vendor their trees into this git repo.
6. Always end in FFmpeg join (if mixed) + `qc.py --render --fix`.

The review loop is engine-neutral: inspect a render and contact sheet, record findings, fix or explain each one, render again, and bind the review record to the final file before the complete gate. Superpowers is a reference for that practice, not a required API or service. Motion Canvas and Manim remain optional paths for teaching and scientific animation. Pireel and OpenChatCut remain external collaboration options, not core dependencies.

The generated adapter in this repository is for Cursor. No authoritative Antigravity configuration or tested adapter is present in this checkout, so do not copy `.cursor` files into an assumed Antigravity path or claim that Antigravity loads them. Add a separate adapter only when its official project configuration is verified.

## Lane 1: Frameworks and generate skills

| Project | Licence | Use when | Finish with |
|---------|---------|----------|-------------|
| [Remotion](https://github.com/remotion-dev/remotion) | Remotion License | Default picture engine | Studio + `npm run render` |
| [remotion-dev/skills](https://github.com/remotion-dev/skills) | n/a | Correct Remotion markup | Via remotion-bridge |
| [Remocn](https://github.com/Remocn/remocn) | MIT | Component catalog + storyboard | `remocn-bridge` |
| [remotion-superpowers](https://github.com/DojoCodingLabs/remotion-superpowers) | MIT | Stock, review loop | `superpowers-bridge`; keep toolkit TTS |
| [agents-video-editing-skills](https://github.com/iamaanahmad/agents-video-editing-skills) | MIT | Edit router / platform export | `editing-bridge` |
| [Manim Community](https://github.com/ManimCommunity/manim) | MIT | Maths / diagrams | `tools/manim_render.py` |
| [MoviePy](https://github.com/Zulko/moviepy) | MIT | Python composites | `.claude/skills/moviepy/` |
| [givemotion](https://github.com/givemotion/givemotion) | MIT | Zero-deps motion graphics | Its render → toolkit QC |
| [Motion Canvas](https://github.com/motion-canvas/motion-canvas) | MIT | Vector explainers | Clip → Remotion/`file` |
| [video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft) | check README | Product-page → Remotion promo | `shotcraft-bridge` |
| [Dramatron](https://github.com/google-deepmind/dramatron) | Apache-2.0 | Hierarchical co-writing → MOTION / scene_plan / engines / audio-scenes / sync-vo | `dramatron-bridge` + `story-film` / `teaching-explainer` defs |
| OpenToonz (optional) | — | Local 2D animation engine; not vendored | doctor `opt:opentoonz`; handdrawn bridge sibling |
| [screenwriting-skills](https://github.com/jtydhr88/screenwriting-skills) | check README | Feature craft: three-act, character, dialogue | `screenwriting-bridge` |
| [Story-Film-Skills](https://github.com/badgids/Story-Film-Skills) | Apache-2.0 | Feature film: story, Fountain, bibles, shots, delivery | `screenwriting-bridge` |
| [cinematic-skills](https://github.com/AustinZ21/cinematic-skills) | MIT | Generic shot language + still-to-film (`shot-director`) | `directing-bridge` |
| [DirectorSKILL](https://github.com/wuwangzhang1216/DirectorSKILL) | MIT | 20 named-director **method lenses** (Hitchcock…Coen); `set-lens` / `list-lenses` | `director-lens-bridge` → `.agents/skills/cinematic-director` |
| [ai-film-skills `director-agent`](https://github.com/62656456/ai-film-skills) | Apache-2.0 | Pre-shot director plan / treatment (sparse install only) | `director-lens-bridge` / `directing-bridge` |
| [miyazaki-skill](https://github.com/nuwa-skills/miyazaki-skill) | MIT | Animation craft / worldview (not a shot lens) | optional via `director-lens-bridge` |
| [ai-storyboard-generator-skill](https://github.com/beatra-ai/ai-storyboard-generator-skill) | MIT-0 | Script → shot list + key frames (Beatra credits for images) | `directing-bridge` |
| [how-to-make-script](https://github.com/XucroYuri/how-to-make-script) | check README | Route → generate → self-check screenplay artifacts | `screenwriting-bridge` |
| [formato-skills](https://github.com/angelocastellani/formato-skills) | check README | Faceless / code-drawn short film formats | `screenwriting-bridge` |
| [awesome-story-skills](https://github.com/UnderleveledBuilder/awesome-story-skills) | check README | Pick story/film methods from index | `screenwriting-bridge` (`storytelling-methods`) |
| [manim-skills](https://github.com/iart-ai/manim-skills) / [video-production-skill](https://github.com/speechlab0210/video-production-skill) | MIT | Teaching Manim + lesson pipeline | `teaching-video-bridge` |
| [EL4CTEO/blender-skills](https://github.com/EL4CTEO/blender-skills) / [arjun988/blender-skills](https://github.com/arjun988/blender-skills) | check README | Blender modelling, rigging, export QA | `blender-skills-bridge` |
| [story-to-handdrawn-video](https://github.com/gnipbao/story-to-handdrawn-video) / [anidoodle](https://github.com/alexgreensh/anidoodle) | check README | Illustrated / doodle films | `handdrawn-bridge` |

## Lane 2: Agent + Studio + templates (OpenMotion class)

| Project | Licence | Shape | Role next to this toolkit |
|---------|---------|-------|---------------------------|
| [OpenMotion](https://github.com/nexu-io/openmotion) | Apache-2.0 | HTML project + Studio + ~287 templates + Motion.md + BYOA | Optional editor for reference remake and CapCut-like refine; `openmotion-bridge` |
| [HyperFrames](https://github.com/heygen-com/hyperframes) | Apache-2.0 | HTML → MP4 | Title / layout motion; `hyperframes-bridge` |
| [CartCut](https://github.com/cartesiancs/cartcut) | MIT | Layer editor + live MCP | Motion polish with undo; `cartcut-bridge` |
| [OpenCut](https://github.com/OpenCut-app/OpenCut) | open CapCut-like | Web timeline | Client-facing review surface |
| [mcp-video-editor](https://github.com/AISEO-VirtualabDigital/mcp-video-editor) | check LICENSE | CapCut / OpenCut draft MCP | When a Jianying/CapCut draft already exists |

**Motion.md**: shot order, durations, transitions and on-screen lines in Markdown. Projects
may keep `MOTION.md` beside `PLAN.md`; OpenMotion and agents share that file.

## Lane 3: Edit raw footage

| Project | Licence | Use when | Bridge |
|---------|---------|----------|--------|
| [video-use](https://github.com/browser-use/video-use) | MIT | Filler cuts, grade, burn captions from transcript | `video-use-bridge` |
| [vibe-editing](https://github.com/davidcervinka/vibe-editing) | MIT | Product/UI/multi-cam reel: confirm EDL → normalize → concat → self-eval (method ported; do not vendor) | `vibe-editing-bridge` + `tools/vibe_edit.py` · `docs/vibe-editing.md` |
| [OpenKatana](https://github.com/rk0neki/OpenKatana) | Apache-2.0 | Code timeline, music sync, reference cadence | `openkatana-bridge` |

## Lane 4: Timeline MCP (sibling only if AGPL)

| Project | Licence | Use when | Bridge |
|---------|---------|----------|--------|
| [Pireel](https://github.com/pireel/pireel) + [pireel-agent](https://github.com/pireel/pireel-agent) | AGPL / Agent Apache | Canvas + timeline + export PR/Resolve | `pireel-bridge` |
| [OpenChatCut](https://github.com/0xsline/OpenChatCut) | AGPL | Local-first conversational multitrack | `openchatcut-bridge`; MCP `http://localhost:5199/…` while app runs; do not vendor |
| [UniVA](https://github.com/univa-agent/univa) | open | MCP + OpenCut-family UI | Optional shell |

## Production gates (OpenMontage-adapted)

| Source | In this toolkit |
|--------|-----------------|
| [OpenMontage](https://github.com/OpenMontageInc/OpenMontage) | `lib/production/` + `tools/pipeline_gate.py`; skill `openmontage-patterns`; optional local `_vendor/OpenMontage` (gitignored, non-commercial) |
| Shared scene contract | `lib/production/scene_plan_io.py` (all writers); `pipeline_catalog.py` (doctor sync of `pipeline_defs` ↔ front skills) |
| Sentence TTS anchors | `tools/sync_timing_anchors.py` → `public/audio/timestamps.json` + scene `anchors` |
| Geometry residuals | `tools/geometry_probe.py` → `artifacts/geometry_report.json` (text residuals before screenshot loops) |
| Per-shot contracts | `artifacts/beats/<id>/contract.json` (`--beats`); skip when `cache_key` unchanged |
| YouTube documentary route | `documentary-bridge` + `documentary_pack.py` + `templates/documentary-stills` ([case](reference-cases/youtube-documentary-and-whiteboard.md)) |
| YouTube whiteboard route | `whiteboard-bridge` + `templates/whiteboard-explainer` |
| Remotion + coding agents | `remotion-bridge` + `remotion-iteration-protocol.md` + `visual_mode` ([case](reference-cases/remotion-agent-medium.md)) |
| video-use reading model | Word-level transcript + sparse filmstrips, not every frame |
| vibe-editing method | Confirm EDL before cut; identical beat specs; captions last; self-eval frames + waveform (`docs/vibe-editing.md`) |
| Launch / reel archetypes A–E | `docs/launch-video-archetypes.md` (aspect × duration before EDL) |
| Editing gotchas | `docs/editing-gotchas.md` (concat / duck / captions-last) |
| UI-spec from product code | `docs/ui-spec-from-code.md` |
| Generative b-roll (opt-in) | `docs/broll-generative.md` (LTX/Ideogram first) |
| Parallel overlay Tasks | `vibe-editing-bridge/animation-slot-brief.md` |
| reelbench / Superpowers review | Render → critique → fix → re-render before ship (`prior_render.sha256` must change for `fixed`) |

Do not set `phase: complete` until `uv run tools/pipeline_gate.py --project projects/<name> --stage complete` passes.

## Rules of engagement

- Do not replace toolkit TTS/music/cloud GPU with a second stack unless the user asks.
- Do not copy third-party skill trees into this git tree; install into `.agents/` (gitignored) or a sibling folder.
- Shared motion numbers stay in `.claude/skills/remotion/motion-craft.md`.
- On-screen and narration text still go through `uv run tools/copy_lint.py`.
- Mixed engines always end in FFmpeg concat (or Remotion `<OffthreadVideo>`) then `qc.py --render --fix`.
- AGPL editors (OpenChatCut, Pireel app) stay outside the monorepo; OpenMontage governance is adapted under `lib/production/` for local non-commercial gates.

Cursor skill entrypoint: `.cursor/skills/ai-coding-ecosystem/SKILL.md`.
