# Reference cases: documentary autopilot + whiteboard explainer

Analyzed 2026-12-02 (updated same day) against toolkit + this machine’s ecosystem doctor.

| ID | URL | What it sells |
|----|-----|----------------|
| A | https://youtu.be/P3foBOgR3EQ | Claude Code **Faceless Doc Studio** Drive zip → viral historical documentary |
| B | https://youtu.be/g0x8YZQsgJY | Cursor + **remote whiteboard MCP** (SpeedPainter / Ankon class) → After School–style explainers |

## A — Documentary (P3foBOgR3EQ)

**Content:** Tutorial wrapping a faceless history film (Kakori-style).  
**Style:** Cinematic VO, dusk/period atmosphere, stills + kinetic type, serious music bed.  
**Structure:** Hook cold-open → time jump → characters → heist → aftermath → moral close.  
**Motion:** Directed stills / light motion graphics (not pure stock montage).  
**Pipeline lessons:**

1. **Research before script** — dates, names, sources; refuse hallucinated history.
2. **Named asset pack** — agent lists exact filenames; user supplies/generates; zip/folder upload.
3. **VO drives assemble** — script → TTS → upload audio → compose.
4. **Chunk long films** — ~2 min parts, then FFmpeg/CapCut concat (session safety).
5. **One chat / one film** — avoids context rot and token blowups.
6. **Targeted revise** — fix colour/SFX/transitions without full rewrite.

**Map to toolkit:** `pipeline_defs/documentary-stills` + `styles/documentary-stills` + `require_research_brief` + `artifacts/asset_manifest.json` + `tools/documentary_pack.py` + `templates/documentary-stills/build.py` + `tools/chunk_concat.py` + `.cursor/skills/documentary-bridge`.

**Open cousin (not the Drive zip):** [kairo-labs-ai/vintage-documentary](https://github.com/kairo-labs-ai/vintage-documentary) — HyperFrames evidence-board skill; word-cued stamps/labels. Use as **optional sibling skill**, do not vendor into this repo.

## B — Whiteboard explainer (g0x8YZQsgJY)

**Content:** Tutorial wrapping an “how AI thinks / tokens” whiteboard short.  
**Style:** Clean whiteboard / kinetic diagrams, short punchy narration, educational.  
**Structure:** Hook question → tokenise → intent → next-token loop → payoff.  
**Motion:** Diagram builds + **hand-drawn stroke** metaphor (true whiteboard grammar).  
**Pipeline lessons:**

1. **Content-first explainers** win more than clay desk clones for idea channels.
2. **Cursor-native skill / MCP** path matters (install inside the IDE).
3. **Promise type** is `data_explainer` / teacher, not cinematic clay.
4. Keep **information density mid–high**, motion intensity moderate.

**Map to toolkit:** `pipeline_defs/whiteboard-explainer` + `styles/whiteboard-explainer` + `templates/whiteboard-explainer/build.py` + `.cursor/skills/whiteboard-bridge` (Manim optional under `public/manim/`).

**SaaS cousins the video class installs:** [SpeedPainter MCP](https://api.speedpainter.org/mcp) · [Ankon AI MCP](https://ankonai.com/docs) (credits). Optional OSS-ish: Claude Motion whiteboard-explainer, gooseworks render-whiteboard-explainer.

## External tools matrix (what you still need)

Legend: **Have** = already on this machine / in toolkit · **Need** = quality gap for matching the YouTube look · **Skip** = tutorial upsell; toolkit substitute exists.

### Shared (both routes)

| External piece | Tutorial uses | This checkout | Verdict |
|----------------|---------------|---------------|---------|
| Agent IDE | Claude Code / Cursor | Cursor + this toolkit | **Have** |
| FFmpeg + Node | Required | Doctor OK (ffmpeg 9, Node 26) | **Have** |
| Production gates | Plugin-internal linters | `pipeline_gate` + playbooks | **Have** |
| Chinese / brand VO | Often ElevenLabs | Doubao Seed-TTS (`DOUBAO_TTS_*`) + `voiceover.py` | Prefer toolkit; ElevenLabs only if you want that timbre |
| Music bed | Stock / plugin | ACE-Step (Modal) or local bed + duck | **Need** Modal ACE-Step *or* drop a licensed bed into `public/audio/` |
| Karaoke / word cues | Whisper / Fosscribe / Scribe | `uv sync --extra whisper` + `captions.py --engine whisper` | **Need** whisper extra for free word timing |
| CapCut / Jianying polish | Manual concat & colour | OpenMotion / CartCut / FFmpeg | **Skip** CapCut unless you prefer it; OpenMotion already sibling-OK |
| Cloud image GPU | Midjourney etc. | Ideogram key optional; FLUX/LTX via Modal | Ideogram **Have** (doctor); Modal FLUX/LTX **Need** if you want generated period B-roll |

### Documentary-only

| External piece | Tutorial uses | Toolkit substitute | Verdict |
|----------------|---------------|--------------------|---------|
| Faceless Doc Studio Drive zip | Closed plugin | `documentary-stills` + `documentary_pack` | **Skip** Drive zip |
| Archive stills | Wikimedia / public-domain pack | Manual download into `public/props/` per `asset_manifest.json` | **Need** a still source (free archives OK) |
| HyperFrames vintage board | vintage-documentary skill | HyperFrames CLI **Have**; skill not installed | Optional: `npx skills add kairo-labs-ai/vintage-documentary` into `.agents/` for evidence-board look |
| Word-cued kinetic type | Plugin cues to transcript | Captions + Remotion/HyperFrames overlays | **Need** whisper (or Scribe) then wire cues — current moviepy build is scene-level Ken Burns only |
| Fact-check / research web | ChatGPT + sources | `research_brief.json` + human sources | **Need** real citations (tooling won’t invent archives) |

### Whiteboard-only

| External piece | Tutorial uses | Toolkit substitute | Verdict |
|----------------|---------------|--------------------|---------|
| SpeedPainter / Ankon MCP | One-shot narrated stroke video | PIL boards + Manim diagrams | **Optional SaaS** if you want true marker-hand strokes; otherwise stay OSS |
| Manim | — | `manim_render.py` doctor OK (0.22.1); no LaTeX | **Have** for diagram grammar |
| Marker squeak SFX | Bundled in SaaS | Stock SFX / ACE-Step one-shots | **Need** a small SFX pack if matching that polish |

### Do **not** install just because the video said so

1. **Faceless Doc Studio / ProvenTube Drive zip** — duplicates `documentary-stills`; closed, hard to QC.
2. **CapCut as required** — `chunk_concat.py` + OpenMotion cover concat/polish.
3. **Ankon/SpeedPainter as the only whiteboard path** — locks VO/captions/brand outside toolkit; use MCP only for a stroke-look pilot, then re-QC with `qc.py`.

## Recommended install order (this machine)

1. **Free, high leverage** — done when doctor shows `extra:whisper` OK
   ```bash
   uv sync --extra whisper
   uv run tools/documentary_pack.py captions --project projects/<name>
   ```
2. **Music + optional FLUX stills** (if you want generated beds/B-roll):
   ```bash
   uv sync --extra modal
   uv run tools/modal_setup.py music_gen   # ACE-Step 1.5; and/or flux2
   ```
3. **Archive still workflow**
   ```bash
   uv run tools/archive_still_pack.py --project projects/<name> --apply
   ```
   Open `artifacts/archive_hunt.md`, download into `public/props/` with exact filenames.
4. **Optional HyperFrames vintage look** — skill installs to `.agents/skills/vintage-documentary`
   ```bash
   npx skills add kairo-labs-ai/vintage-documentary
   ```
   Keep renders; finish with toolkit `qc.py --render --fix`.
5. **Optional true stroke whiteboard** — `speedpainter` stub is in `.cursor/mcp.json.example`; merge into live `mcp.json` only if you accept SaaS credits. Prefer OSS Manim/PIL for 拾心 / 探奇.

## What to keep vs change for 拾心 / 探奇

| Keep from refs | Change for our brands |
|----------------|------------------------|
| Research brief + named assets | Brand palette / Chinese house style |
| VO-anchored timing + chunking | Doubao TTS + `pipeline_gate` |
| Cold-open + moral/creed close | Local story facts, not Kakori |
| Whiteboard grammar for concepts | Prefer toolkit Manim/Remotion/PIL over locked SaaS |

## Taste dials (suggested)

| Path | variance | motion | density |
|------|----------|--------|---------|
| Documentary stills | 5 | 4 | 6 |
| Whiteboard explainer | 3 | 5 | 7 |

## Runnable smoke

```bash
uv run examples/youtube-routes-smoke/smoke.py
```
