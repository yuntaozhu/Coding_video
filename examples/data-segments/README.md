# data-segments

Recurring monthly / quarterly KPI reviews: one JSON per metric under
`artifacts/metrics/`, refreshed by a script, gated so spoken numbers still match
the data before compose.

Same idea as howto `facts.json`, split per metric so only lines with numbers are
re-voiced.

```bash
# Scaffold
uv run tools/data_segments.py init --project examples/data-segments
uv run tools/data_segments.py add --project examples/data-segments \
  --id nps --label NPS --value 72 --unit "" \
  --narration public/audio/scenes/kpi.txt --today \
  --source "internal dashboard"

# After the dashboard changes
uv run tools/data_segments.py refresh --project examples/data-segments \
  --from examples/data-segments/sample_refresh.json --today

# Gate (also runs inside pipeline_gate when metrics/*.json exist)
uv run tools/data_segments.py check --project examples/data-segments
uv run tools/data_segments.py list-revoice --project examples/data-segments

# Remotion / OpenMotion board: monthly vs quarterly zoom
uv run tools/data_segments.py index --project examples/data-segments \
  --zoom monthly --out artifacts/metrics_index.json
```

Sample metric files and a matching narration line live in this folder. Change
`nps` via refresh, then `check` / `list-revoice` until the scene text (and TTS)
catch up.
