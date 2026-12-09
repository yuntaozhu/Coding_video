# AGENTS.md

This is the [agent-video-toolkit](https://github.com/digitalsamba/agent-video-toolkit), an AI-native video production workspace. It started in [Claude Code](https://claude.ai/code), was called claude-code-video-toolkit until v0.31.0, and keeps its guidance in `CLAUDE.md`. Codex and OpenCode have each made a whole video with it unaided (`examples/agent-comparison-manim`).

For full toolkit guidance (workflow, conventions, timing rules, design patterns, tool catalog), read **[CLAUDE.md](./CLAUDE.md)**. Everything in there applies equally to a Cursor, Codex, or other-agent session.

**What can this toolkit make, and which route fits?** [skills/video-toolkit/SKILL.md](./skills/video-toolkit/SKILL.md)
opens with a routes table (a short explainer as a one-prompt `job`; a product walkthrough rebuilt from an app's
source, a data chart, a sprint review or a marketing demo as a working `session` with the skill each names), and
`uv run tools/video_job.py catalog` lists every template, example build, brand and design source from the registry
with demo links.

## Production gates (OpenMontage-adapted)

Session / story projects should use stage gates — not loudnorm alone:

```bash
uv run tools/init_pipeline.py --project projects/<name> --def teacher-explainer
uv run tools/motion_to_scene_plan.py --project projects/<name> --apply   # optional MOTION→scene_plan
uv run tools/pipeline_gate.py --project projects/<name> --stage compose
uv run tools/pipeline_gate.py --project projects/<name> --stage complete
```

Details: [docs/project-pipeline.md](./docs/project-pipeline.md), skill `.cursor/skills/openmontage-patterns`.

**Remotion (Lane 1):** Studio short loop + `visual_mode` on each scene — see
`.cursor/skills/openmontage-patterns/remotion-iteration-protocol.md` and
[docs/reference-cases/remotion-agent-medium.md](./docs/reference-cases/remotion-agent-medium.md).
Fetch Remotion docs as Markdown (`/remotion-docs` or `….md`); do not use the shut-down Remotion MCP.

**Cartoon / kids story sense:** [docs/cartoon-story-craft.md](./docs/cartoon-story-craft.md),
skill `.agents/skills/cartoon-story-craft`, helpers `lib/remotion-anim`,
doctor `uv run tools/cartoon_anim_doctor.py`,
generate via `uv run tools/cartoon_run.py` (timeline/cues/preview; no film).
Episode film regen stays off until look-still + explicit go-ahead
(`references/film-regen-gate.md`).

## Cursor setup

Cursor loads `CLAUDE.md` from this checkout. To add command wrappers and the AI Coding Video front-door rule under
`.cursor/`:

```bash
uv run scripts/migrate_to_cursor.py --force
```

That writes command wrappers into `.cursor/skills/`, the overview skill `ai-coding-video`, always-on routing in
`.cursor/rules/ai-coding-video.mdc`, Remotion project rules, and `.cursor/mcp.json.example`. Domain skills stay in
`.claude/skills/` and are read in place. See [docs/cursor.md](./docs/cursor.md).

Four-lane add-ons (OpenMotion, video-use, OpenKatana, Pireel/OpenChatCut): read
[docs/cursor-ecosystem.md](./docs/cursor-ecosystem.md) and check this machine with
`uv run tools/cursor_ecosystem_doctor.py` (or `uv run tools/verify_setup.py --ecosystem`).

To uninstall the generated Cursor files:

```bash
uv run scripts/migrate_to_cursor.py --reset
```

## Codex setup

Codex can use the toolkit instructions and skills directly from this checkout. If you want the skills and
command wrappers available across workspaces, install them under `~/.codex/skills/`:

```bash
uv run scripts/migrate_to_codex.py --force
```

That installs 25 entries (11 toolkit skills + 13 command wrappers + 1 overview). The script can also sync the full `CLAUDE.md` content into a generated block at the end of this file. Re-run `--force` after editing `CLAUDE.md` to keep the synced block fresh. Manual content above the generated block (i.e. everything you're reading now) is preserved.

To uninstall:

```bash
uv run scripts/migrate_to_codex.py --reset
```

See [README.md § Using with Codex](./README.md#using-with-codex) for details.

If `uv run` fails because the Codex sandbox blocks its cache, use `uv cache dir` to find the cache and
allow that directory in the sandbox's writable roots. If you can't change those settings, run from the
toolkit root and use a cache under the git-ignored `scratch/` directory:

```bash
uv run --cache-dir scratch/uv-cache tools/video_job.py catalog
```

After installing the Python dependencies with `uv sync`, you can check local rendering without service
credentials or network access. From [examples/quick-spot](./examples/quick-spot/README.md), run
`uv run build.py` to render the silent `out.mp4`. If you use a workspace cache, point uv at the same
cache when installing dependencies and running the example.
