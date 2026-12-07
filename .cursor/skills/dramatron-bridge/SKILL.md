---
name: "dramatron-bridge"
description: "Dramatron-style hierarchical co-writing: logline → title → characters → scenes → places → dialogs, then export to PLAN.md / Fountain for film and animation."
---

# Dramatron bridge

Lane **1 — Generate** (pre-production). Implements Google DeepMind **Dramatron**'s hierarchical co-writing method inside this toolkit.

Upstream (reference only — do not vendor the Colab into git):

- https://github.com/google-deepmind/dramatron (Apache-2.0)
- Paper: https://arxiv.org/abs/2209.14958

Dramatron is **co-writing**, not autonomous full-play generation. Authors use it for world building, alternatives, and material to edit. The toolkit tool does **not** call a hosted LLM; **you** (the agent in Cursor) generate each level, then persist with `dramatron_scaffold.py`.

## Hierarchy (strict order)

```text
0 logline  →  1 title  →  2 characters  →  3 scenes  →  4 places  →  5 dialogs
```

Each scene is `{ place, plot_element, beat }`. Places are unique names from scenes, each with a description. Dialogs are one block per scene index.

## CLI

```bash
uv run tools/dramatron_scaffold.py init --project projects/<name> --logline "…"
uv run tools/dramatron_scaffold.py status --project projects/<name>
# after agent drafts a level:
uv run tools/dramatron_scaffold.py set --project projects/<name> --title "…"
uv run tools/dramatron_scaffold.py set-character --project projects/<name> --name "…" --description "…"
uv run tools/dramatron_scaffold.py add-scene --project projects/<name> --place "…" --plot Beginning --beat "…"
uv run tools/dramatron_scaffold.py set-place --project projects/<name> --name "…" --description "…"
uv run tools/dramatron_scaffold.py set-dialog --project projects/<name> --scene 1 --text "…"
uv run tools/init_pipeline.py --project projects/<name> --def story-film
uv run tools/dramatron_scaffold.py export --project projects/<name> \
  --voiceover --motion --scene-plan
# re-export merges shot craft; wipe with --force-shots if needed
uv run tools/dramatron_scaffold.py list-shots --project projects/<name>
uv run tools/dramatron_scaffold.py set-shot --project projects/<name> \
  --shot SH-001 --engine blender --size "CU, 40mm" --move "slow push-in" --dur 7.5
uv run tools/dramatron_scaffold.py engines --project projects/<name>
uv run tools/dramatron_scaffold.py audio-scenes --project projects/<name>
uv run tools/dramatron_scaffold.py sync-vo --project projects/<name>
uv run tools/dramatron_scaffold.py list-lenses
uv run tools/dramatron_scaffold.py set-lens --project projects/<name> --lens wong_kar_wai
uv run tools/dramatron_scaffold.py apply-lens --project projects/<name>
uv run tools/dramatron_scaffold.py next --project projects/<name>
uv run tools/dramatron_scaffold.py ready --project projects/<name>
uv run tools/dramatron_scaffold.py validate --project projects/<name>
```

Artifacts: `artifacts/dramatron/`, `artifacts/engines/` (incl. optional `DIRECTOR_LENS.md`), `public/audio/scenes/sN.txt`. Teaching lane: `--def teaching-explainer`.

## Agent loop

1. Get or invent a **logline** (one sentence). `init`.
2. Propose **title**; human may rewrite; `set --title`.
3. Propose **characters** (name + one-sentence description each); persist with `set-character`. Pair with `sw-character-*` / `character-bible` for depth.
4. Propose **scenes** as place + plot element + beat; `add-scene` in order. Pair with `sw-story-structure` / `beat-sheet`.
5. Expand each unique **place**; `set-place`.
6. Write **dialog** per scene (visual-first for animation); `set-dialog`. Pair with `sw-dialogue` / `write-screenplay`.
7. `export --motion --scene-plan` (or `shots --motion --scene-plan`) → `copy_lint` →
   `ready` → optional `director-lens-bridge` (one style lens) → `directing-bridge`
   refine stubs → `engines` / `set-shot` →
   `audio-scenes` → toolkit `voiceover.py --scene-dir public/audio/scenes` →
   Blender / handdrawn / Remotion → `pipeline_gate` (`require_dramatron` on story-film).

At every level: offer 1–3 alternatives; never skip levels; allow rewrite of an earlier level (then re-check dependents).

## Prompt shape (per level)

Keep context tight: always include the logline; for scenes include character list; for places/dialogs include the relevant scene beat and prior beat when useful. Prefer present-tense, filmable action. For animation: describe what the audience **sees**, not internal monologue.

## Do not

- Do not treat Dramatron output as a finished film without human edit.
- Do not load vertical short-drama packs on this path.
- Do not skip `copy_lint` on exported narration / on-screen lines.
- Do not call Story-Film ComfyUI stacks unless the user asks — keep toolkit TTS/music/`qc.py`.
