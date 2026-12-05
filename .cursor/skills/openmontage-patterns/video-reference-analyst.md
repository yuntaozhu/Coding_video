# Video reference analyst (OpenMontage-adapted)

Use when the user pastes a YouTube/Short/TikTok URL or local clip and wants
**something like this** — not when they want to edit that footage.

## Do

1. Watch / sample the reference (transcript, pacing, keyframes via toolkit tools
   or `contact_sheet.py` on a local file).
2. Present a structured read (not a raw dump):

```
Content: …
Style: …
Structure: N beats / T seconds
Motion: real motion vs stills/Ken Burns ratio
What to keep: hook, pacing, tone
What to change: topic, brand, visuals
Cost / runtime guess: …
```

3. Offer 2–3 differentiated concepts + recommended `pipeline_defs/` + playbook.
4. Lock `render_runtime` with user approval; write `artifacts/decision_log.jsonl`.
5. Scaffold: `uv run tools/init_pipeline.py --project projects/<name> --def <def>`.

## Worked refs (2026-12)

See `docs/reference-cases/youtube-documentary-and-whiteboard.md`.

| URL | Route |
|-----|--------|
| https://youtu.be/P3foBOgR3EQ | `documentary-stills` — research brief + named assets + VO chunks ≤120s |
| https://youtu.be/g0x8YZQsgJY | `whiteboard-explainer` — diagram builds, Manim/Remotion, not clay desk |

## Do not

- Silently animate stills and call it motion-led when the reference is motion-led.
- Skip `taste-direction.md` dials before locking the playbook.
- Skip `research_brief` on documentary-stills.
