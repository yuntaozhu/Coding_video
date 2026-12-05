# Chunking protocol (long films)

From documentary autopilot practice (ref P3foBOgR3EQ): long sessions corrupt mid-render.
Default `chunk_max_seconds: 120` on `documentary-stills`.

## Rules

1. Split script + VO into parts ≤ `chunk_max_seconds` (default 120).
2. Name audio `part01.mp3`, `part02.mp3`, … or `s1…` within a part folder.
3. Compose each part to `out/partNN.mp4`.
4. Stitch with FFmpeg concat → master:

```bash
uv run tools/chunk_concat.py --parts out/part01.mp4 out/part02.mp4 --out out/storyfilm.mp4
```

5. Run `contact_sheet` + `qc --fix` + `pipeline_gate --stage complete` on the **master**.
6. Prefer **one chat per film**; new film → new chat + re-attach pack / project context.

## Do not

- Attempt a 10-minute Remotion/code compose in one fragile session without checkpoints.
