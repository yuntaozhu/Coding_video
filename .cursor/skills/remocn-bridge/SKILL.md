---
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
