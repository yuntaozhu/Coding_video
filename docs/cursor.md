# Using with Cursor

This toolkit is built around Claude Code assets in `.claude/` and `CLAUDE.md`. For
[Cursor](https://cursor.com/) it ships a migration that turns those workflows into
repo-local skills and rules, so this checkout becomes an AI Coding Video workspace.

```bash
uv run scripts/migrate_to_cursor.py --force
```

This does four things:

1. **Writes command wrappers into `.cursor/skills/`**: one skill per entry in
   `_internal/toolkit-registry.json` → `commands` (`video`, `setup`, `design`, and the rest).
   Each wrapper points at the original `.claude/commands/<name>.md` as the source of
   truth. Upstream command edits flow through without rewriting the wrappers' intent;
   re-run with `--force` after new commands are added to the registry.
2. **Writes `.cursor/skills/ai-coding-video/SKILL.md`**: the Cursor front door
   (routes table pointers, engine choice for Remotion, `video_job.py`, optional
   HyperFrames, FFmpeg, and which wrappers exist).
3. **Writes `.cursor/rules/ai-coding-video.mdc`** (`alwaysApply: true`): a short
   routing rule. Cursor already loads `CLAUDE.md`, so this file is not a full dump.
4. **Writes `.cursor/rules/remotion-projects.mdc` and `.cursor/mcp.json.example`**:
   Remotion conventions when editing projects/templates, and an optional MCP config
   for `tools/video_mcp.py`.

Domain skills stay under `.claude/skills/`. The script does not copy them into
`.cursor/skills/`, so there is one source of truth for Remotion, voice, design, and
the rest.

## Why repo-local (not `~/.cursor/skills`)

Codex and Kiro install into the user home directory so skills work across workspaces.
Cursor is opened on this toolkit checkout: project rules and project skills under
`.cursor/` travel with the repo, which matches "this engineering tree is the video
tool." Personal skills in `~/.cursor/skills/` remain yours; this script does not
touch them.

## Usage

1. Install Node.js 22+, [uv](https://docs.astral.sh/uv/), and FFmpeg.
2. From the toolkit root: `uv sync`
3. Run `uv run scripts/migrate_to_cursor.py --force`
4. Open this repository in Cursor **Agent** mode
5. Ask for a video, or name a workflow (`video`, `setup`, `generate-voiceover`, …)

Claude Code slash commands such as `/video` are not registered as Cursor slash
commands. Say the intent in chat, or ask the agent to follow the matching
`.cursor/skills/<name>` wrapper (which reads `.claude/commands/<name>.md`).

### Four production lanes

Full tables: [cursor-ecosystem.md](./cursor-ecosystem.md). Pipeline stages: [project-pipeline.md](./project-pipeline.md).

| Ask for | Lane | Start with |
|---------|------|------------|
| Short explainer from a brief | Generate | `skills/video-toolkit/SKILL.md` / `video_job.py` |
| Howto, product demo, data story, sprint review | Generate | `.cursor/skills/video` then the template README |
| Template remake, CapCut-like polish | Studio + templates | `.cursor/skills/openmotion-bridge` |
| HTML title motion | Studio | `.cursor/skills/hyperframes-bridge` |
| Talking-head / interview cleanup | Edit footage | `.cursor/skills/video-use-bridge` |
| Multitrack co-edit / PR export | Timeline MCP | `.cursor/skills/pireel-bridge` (hosted) or `.cursor/skills/openchatcut-bridge` (local AGPL) |
| Trim, loudness, captions, stitch | Finish | `.claude/skills/ffmpeg/SKILL.md` + `qc.py` |
| Is this machine's four-lane stack ready? | Setup | `uv run tools/cursor_ecosystem_doctor.py` |
| Generate or edit an image or short clip on this machine | Optional local WanGP | `.cursor/skills/wan2gp-local-images/SKILL.md` |

Motion craft numbers in `.claude/skills/remotion/motion-craft.md` are adapted from
HyperFrames so Remotion and HTML title work share the same timing feel.

### Optional local image generation

The WanGP image and short video provider is a separate local tool for Cursor projects. WanGP's documented CLI accepts a single settings object exported by the UI as JSON with `wgp.py --process settings.json`; media paths in that file are resolved as absolute paths or relative to the WanGP installation. The provider uses the documented Python API with this same exported settings object. Set `WANGP_ROOT`, then run `uv run tools/wan2gp_local.py doctor --discover` to inspect installed image and video models, runtime capabilities, frame bounds, and reported weight availability. Discovery initializes the local runtime and asks for confirmation.

To generate, export one T2I, I2I, T2V, or I2V task from WanGP and run `uv run tools/wan2gp_local.py generate` with the project, settings file, and mode. Video modes are accepted only when the installed model metadata advertises them and the model weights are fully available. Video settings use WanGP's exported integer `video_length` frame count, model-reported frame bounds and FPS, and an exact model-supported resolution. WanGP also accepts duration strings, but this wrapper refuses them so it can bound frames before submission. The default video limits are 97 frames, 4 seconds, 1,280 pixels per side, 921,600 pixels total, and 100 MiB. Video preflight requires at least 23 GiB total and 20 GiB free VRAM on the primary GPU, and `ffprobe` validates the generated clip. These limits can be made stricter with CLI options; GPU readings do not promise model compatibility. Every job needs interactive confirmation, permits one local GPU job at a time, and never falls back to a cloud provider. Candidates go into `generated-assets/` and remain pending review in the project's asset manifest. WanGP and model weights are not installed or downloaded by this toolkit.

Lip Sync is deferred. A future MuAPI Lip Sync path must confirm authorization for source video, audio, likeness, and voice, show a per-job cost and receive explicit approval before upload, and declare a numeric audio/video drift tolerance before generation. Its output must pass measured synchronization checks across the clip and remain pending review. No Lip Sync work is part of the local WanGP provider.

### Start with Remotion

Default picture path. Cursor skill: `.cursor/skills/remotion-bridge`.

1. Official API craft: `.claude/skills/remotion-official/` (synced from [remotion-dev/skills](https://github.com/remotion-dev/skills))
2. Toolkit patterns: `.claude/skills/remotion/` and `motion-craft.md`
3. Optional refresh into `.agents/skills/`: `npx skills add remotion-dev/skills` (gitignored)
4. Sample: `examples/hello-world` → `npm run studio` / `npm run render`
5. Finish: `uv run tools/qc.py --render <mp4> --fix`

### Remocn (Remotion components)

After Remotion basics, use [Remocn](https://github.com/Remocn/remocn) for catalog components and storyboards:

1. Cursor skill: `.cursor/skills/remocn-bridge`
2. Install: `npx skills add Remocn/remocn` (skills under `.agents/skills/`, gitignored)
3. Optional MCP: `https://remocn.dev/mcp` (already in `.cursor/mcp.json.example` as `remocn`)
4. Keep toolkit `/video` lifecycle and `qc.py`; Remocn's own `video` skill is for component compositions only

### Remotion Superpowers (stock and review)

[remotion-superpowers](https://github.com/DojoCodingLabs/remotion-superpowers) adds Pexels, `review-video`, `create-short` and optional ElevenLabs/Replicate wiring:

1. Cursor skill: `.cursor/skills/superpowers-bridge`
2. Install: `npx skills add DojoCodingLabs/remotion-superpowers` (15 skills under `.agents/skills/`)
3. Prefer toolkit voice/music/GPU inside this repo; use Superpowers for stock search and AI review loops
4. Always finish with `uv run tools/qc.py --render <mp4> --fix`

### Better videos (four-engine loop)

Cursor should combine the layers, not treat them as rivals:

1. **Remotion** (default): editable React scenes, synthetic UI, charts; preview with Studio (`remotion-bridge` → `remocn-bridge` → `superpowers-bridge`).
2. **HyperFrames** (optional): HTML/CSS/SVG title or layout motion (`hyperframes-bridge`; skills via `npx skills add heygen-com/hyperframes`).
3. **Agent Video Toolkit**: voice, images, music, brands, `video_job.py`, publish.
4. **FFmpeg** + `qc.py`: concat, trim, loudness (`--fix`), caption prep; extra playbooks via `editing-bridge`.

Always-on quality gates live in `.cursor/rules/video-quality.mdc`. Before shipping:
word budget → design → preview → `copy_lint` → `qc.py --project` → render →
`qc.py --render --fix`.

### More open-source projects

Catalogue of neighbouring AI Coding video repos (Remocn, remotion-superpowers,
givemotion, Motion Canvas, agents-video-editing-skills, ffmpeg-skill, MCP editors,
and more): [cursor-ecosystem.md](cursor-ecosystem.md). Cursor skill:
`.cursor/skills/ai-coding-ecosystem`. Prefer this toolkit first; install add-ons
only for a clear gap, outside this git tree.

### Optional MCP

```bash
uv sync --extra mcp
cp .cursor/mcp.json.example .cursor/mcp.json
```

Edit `--directory` in `.cursor/mcp.json` if the example path is wrong for your
machine. Restart Cursor so it picks up the MCP server. Tools mirror
`docs/agent-video-jobs.md` (`video_estimate`, `video_submit`, `video_status`,
`video_result`, …).

## Keeping it fresh

- After new commands or skills land in the registry: re-run
  `uv run scripts/migrate_to_cursor.py --force`
- Command workflow body edits need no re-run (wrappers read `.claude/commands/` live)
- `CLAUDE.md` edits need no re-run for Cursor (Cursor loads `CLAUDE.md` directly)

## Options

| Flag | Effect |
|------|--------|
| `--force` | Overwrite generated skills and rules |
| `--dry-run` | Print the plan without writing |
| `--reset` | Remove generated `.cursor/skills` wrappers, overview, managed rules, and the MCP example |
| `--map-file` | Override `cursor/migration_map.json` (skip/rename commands) |

## Removing

```bash
uv run scripts/migrate_to_cursor.py --reset
```

`--reset` removes toolkit-generated folders under `.cursor/skills/` (command
wrappers and `ai-coding-video`), the managed rule files it wrote, and
`.cursor/mcp.json.example`. It does not delete a hand-written `.cursor/mcp.json`
or other personal Cursor config.
