# QC / complete director

## Do
1. `uv run tools/contact_sheet.py <render>` — sheet must be **newer** than the master.
2. `uv run tools/qc.py --render <mp4> --fix` → `*.loudnorm.mp4`.
3. Optional: `uv run tools/qc.py --project projects/<name> --pipeline-gate complete`
4. Required:
```bash
uv run tools/pipeline_gate.py --project projects/<name> --stage complete
```
5. Only then set `phase: complete` in `project.json`.
6. Gate writes `artifacts/checkpoint_complete.json` on success.

## Fail closed
Missing brand, runtime drift, slideshow fail, old sheet, or no loudnorm → do not complete.
