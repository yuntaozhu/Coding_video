# Reference: Remotion turned coding agents into video tools

Source article (JP Caparas / Medium, Jan 2026): Remotion + Claude Code promo one-shots,
Agent Skills, conversation-as-edit-session, hybrid plates vs code motion.

## Takeaways adopted here (2026-12-02)

| Article idea | Toolkit change |
|--------------|----------------|
| Studio + NL iteration (not Premiere timeline) | `remotion-iteration-protocol.md` + `/video` Review section |
| Official Agent Skills / docs-as-Markdown | `remotion-bridge`: `/remotion-docs`, `.md` URLs; **no** Remotion MCP (shut down 2026-10) |
| Kickstart component pack | `kickstart-inventory.md` → `lib/components` / remocn, not a parallel repo |
| AI art + code precision | `visual_mode` on `scene_plan` + slideshow `plate_overreliance` |
| Taste = iteration count | Protocol forbids whole-film-then-look; contact sheet still required |

## Not adopted (on purpose)

- Remotion-only stack (documentary/whiteboard/ffmpeg routes stay)
- Hosted Remotion MCP
- Vendoring `claude-remotion-kickstart` wholesale
- Lambda as default render (opt-in later for batch/Wrapped)

## Commands

```bash
npx remotion skills update   # inside a Remotion project, or skills CLI at toolkit root
uv run tools/pipeline_gate.py --project projects/<name> --stage compose
```
