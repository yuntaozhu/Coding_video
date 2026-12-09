# LTX storyboard sample

Contract between AI Coding and the LTX render worker (`tools/ltx2.py` on Modal).
Shots may use **`brief`** (compiled to prose) or a finished **`prompt`**.

```bash
# Still gate (I2V inputs)
uv run tools/ltx_still_gate.py --storyboard examples/ltx-storyboard/storyboard.json

# Validate geometry + prompt rules
uv run tools/ltx_storyboard.py validate examples/ltx-storyboard/storyboard.json

# Compile brief → cinematic prose
uv run tools/ltx_storyboard.py compile examples/ltx-storyboard/storyboard.json

# Export scene_plan for pipeline_gate
uv run tools/ltx_to_scene_plan.py --storyboard examples/ltx-storyboard/storyboard.json \
  --project examples/ltx-storyboard --force

# Job state machine (draft → approve → final)
uv run tools/ltx_job.py run examples/ltx-storyboard/storyboard.json \
  --out-dir examples/ltx-storyboard/out --stage draft --dry-run
uv run tools/ltx_job.py run examples/ltx-storyboard/storyboard.json \
  --out-dir examples/ltx-storyboard/out --stage draft
uv run tools/ltx_job.py approve examples/ltx-storyboard/out/job_state.json --shot s01_map_i2v
uv run tools/ltx_job.py run examples/ltx-storyboard/storyboard.json \
  --out-dir examples/ltx-storyboard/out --stage final

# Per-clip preflight (strip + waveform; optional --asr)
uv run tools/ltx_qc_clip.py --clip examples/ltx-storyboard/out/s01_map_i2v.mp4

# Stop-loss retake (dry-run)
uv run tools/ltx_retake.py --input clip.mp4 --start 1.2 --end 3.0 \
  --prompt "Slow push-in, soft ambient room tone" --output clip.retake.mp4 --dry-run
```

See `docs/ltx-coding.md` and `docs/ltx-coding-plan.md` for architecture boundaries
(no Comfy graph generation, Remotion for text, Phase B/C roadmap).
