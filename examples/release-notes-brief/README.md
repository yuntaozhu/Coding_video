# release-notes-brief

Contract for a synthetic release-notes film before scenes are rebuilt in
`templates/ds-release-notes`: each beat is **screen, action, target, narration**.

```bash
uv run tools/release_notes_brief.py init --out examples/release-notes-brief/brief.json \
  --release 651 --sample --force
uv run tools/release_notes_brief.py check --brief examples/release-notes-brief/brief.json
uv run tools/release_notes_brief.py kits
```

A future `video_job` path will consume this shape over the room / dash / ac kits. Until then, agents
hand-build Remotion scenes from a checked brief (synthetic-ui-demo skill).
