# Research director

Use before scripting any documentary or high-claim film (`require_research_brief: true`
or playbook `documentary-stills`).

## Do

1. Write `artifacts/research_brief.json`:
   - `topic`, optional `thesis`
   - `claims[]` each with `source_ids`
   - `sources[]` with title/url/accessed
   - `open_questions`, `visual_references`
2. Prefer primary/secondary sources over model memory.
3. Mark disputed numbers `confidence: disputed`.
4. Human approval before script when pipeline says so.
5. See reference case: `docs/reference-cases/youtube-documentary-and-whiteboard.md` (video A).

## Success

- Every claim cites ≥1 source id
- No script lines that are not backed by the brief (or flagged as dramatisation)
