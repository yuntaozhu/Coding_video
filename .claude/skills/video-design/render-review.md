# Final render review

Use this protocol for the finished render from any engine. It complements, but does not replace:

- `/scene-review`, the Remotion scene review before voiceover;
- `/design critique`, the contact-sheet critique of visual design;
- `qc.py`, the measurable media and layout checks.

The final review is a real watch-through and inspection, not a generated pass status. It needs no external review API.

## Review the final output

1. Finish the compose and run project QC. Make the loudnorm master with `uv run tools/qc.py --render <source.mp4> --fix`, then run `uv run tools/qc.py --render <master.loudnorm.mp4>` and resolve errors.
2. Make a contact sheet from that exact master: `uv run tools/contact_sheet.py <master.loudnorm.mp4>`. Inspect the sheet and watch the full master with picture and sound. Use `--keep-frames` when a contact-sheet frame needs closer inspection.
3. Read the project's `design.md`, brand profile, `artifacts/scene_plan.json`, narration and relevant source material. Check:
   - whether each visual supports the narrated point and whether the story reads in order;
   - pacing, holds, cuts, transitions, and motion across the full timeline;
   - on-screen wording, spelling, legibility, contrast, safe placement, and brand consistency;
   - voice, music, effects, silence, clipping, and sync at the moments they occur;
   - factual claims, names, figures, asset attribution, and the promise made by the project.
4. Record each issue with a stable `id`, a `timecode`, what is wrong, a resolution, and evidence. Use `HH:MM:SS.mmm` or a range for a moment; use `whole-video` for a genuinely global issue. Evidence should identify what is visible or audible, not just say that the change looks better.
5. Fix issues that should be fixed, re-render, redo loudness processing if needed, regenerate the contact sheet, and inspect the new full master. Mark a finding `fixed` only after confirming the correction in that new output. Use `accepted` only with a reason for keeping a known issue; use `not_a_defect` only with evidence for why it is intentional. Do not accept factual errors, copy-lint failures, or QC errors.
6. Repeat until the remaining findings are explicitly resolved. A later render or loudness change invalidates the previous review because the hash changes.

## Record the review

Do not create a review record before watching the output. In particular, do not write `"findings": []` as a placeholder. It means a real review found no issues.

After review, run the complete gate in JSON mode to identify the exact render selected by the pipeline and its SHA-256:

```bash
uv run tools/pipeline_gate.py --project projects/<name> --stage complete --json
```

The command may report that `artifacts/render_review.json` is missing. Read `checks.render` and `checks.render_sha256` from that report; the path must be the final loudnorm master that was inspected. If any other checks fail, fix those first. Create `artifacts/render_review.json` with the project-relative render path using `/`, the reported lowercase hash, and the actual review:

```json
{
  "version": "1.0",
  "render": {
    "path": "out/storyfilm.loudnorm.mp4",
    "sha256": "<reported checks.render_sha256>"
  },
  "reviewer": "Cursor agent",
  "summary": "Reviewed scene clarity, pacing, text, sound, and brand.",
  "findings": [
    {
      "id": "opening-title",
      "timecode": "00:00:03.200",
      "issue": "The title remains after the narration moves to the next point.",
      "resolution": "fixed",
      "evidence": "Shortened the hold; the revised master cuts to the diagram at 00:00:03.200."
    }
  ]
}
```

Every finding requires `id`, `timecode`, `issue`, `resolution`, and `evidence`. Allowed resolutions are `fixed`, `accepted`, and `not_a_defect`. Set `findings` to `[]` only when the actual review found none. The gate checks the path and hash and rejects unresolved or incomplete findings.

Run the gate again and only then set `phase` to `complete`:

```bash
uv run tools/pipeline_gate.py --project projects/<name> --stage complete
```

If you cannot inspect the full render and contact sheet, do not guess, write a review record, or claim completion. Keep the project incomplete and ask the user to review the output.
