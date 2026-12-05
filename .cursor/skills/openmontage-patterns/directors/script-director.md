# Script director

## Inputs
`PLAN.md`, research notes, brand `copy.md`

## Do
1. Write `VOICEOVER-SCRIPT.md` with section ids matching future scenes (`s1`…).
2. Budget ~2.4 words/s (or Mandarin ~2.4 chars/s). Cap total to target duration.
3. `uv run tools/copy_lint.py` on the script (and brand with `--brand` when present).
4. Checkpoint mentally: human approval before MOTION if `human_approval_default: true`.

## Success
- Script clean under copy lint
- Word/char budget fits target runtime
- No claim the brand forbids
