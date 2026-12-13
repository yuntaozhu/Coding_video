# tutorial-batch

Skeleton for a howto-style batch: one tutorial per project, then a YouTube upload
queue that spreads inserts across days (default Cloud quota ≈ 6 `videos.insert` / day).

```bash
# 1. Manifest
uv run tools/tutorial_batch.py init --batch artifacts/tutorial_batch.json --template howto --brand video-toolkit
uv run tools/tutorial_batch.py add --batch artifacts/tutorial_batch.json \
  --id 01 --title "What it costs" --project projects/howto-costs --status draft

# 2. Build each howto project as usual (template howto), then:
uv run tools/tutorial_batch.py set-video --batch artifacts/tutorial_batch.json \
  --id 01 --video projects/howto-costs/out/episode.mp4 --status ready

# 3. Enqueue and plan publish times (UTC)
uv run tools/tutorial_batch.py enqueue --batch artifacts/tutorial_batch.json --queue artifacts/upload_queue.json
uv run tools/upload_queue.py plan --queue artifacts/upload_queue.json --start 2026-12-15 --per-day 6
uv run tools/upload_queue.py status --queue artifacts/upload_queue.json

# 4. Upload when due (dry-run first)
uv run tools/upload_queue.py next --queue artifacts/upload_queue.json
uv run tools/upload_queue.py run-next --queue artifacts/upload_queue.json --dry-run
# after a real upload:
uv run tools/upload_queue.py mark --queue artifacts/upload_queue.json --id 01 --uploaded VIDEO_ID
```

See `docs/youtube-upload.md` (quota) and `templates/howto/README.md` (episode build).
