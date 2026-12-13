# Launch / reel archetypes

Structural specs adapted from [davidcervinka/vibe-editing](https://github.com/davidcervinka/vibe-editing) `REFERENCES.md` (MIT). Study public launches; do not redistribute their media. Pick an archetype before writing `artifacts/edl.json` or a Remotion plan.

## Matrix (aspect × duration × purpose)

| ID | Archetype | Aspect | Duration | Cuts | Use when |
|----|-----------|--------|----------|------|----------|
| **A** | Single-feature demo | 16:9 | 25–50s | 4–8 (~3–6s) | One feature, one screen, one payoff |
| **B** | Multi-step workflow | 16:9 | 60–96s | 10–18 (~4–6s) | Cross-surface job finished end to end |
| **C** | Event teaser | 1:1 | 8–12s | few | Conference / livestream / hackathon |
| **D** | Compilation showcase | 4:5 | ~10s | many / fast | Multiple wins cut together |
| **E** | Live-from-event | 16:9 | 15–20s | few | Punchier than A; stage moment |

**Rules**

1. Horizontal (16:9) = demo. Square / vertical (1:1, 4:5) = event or showcase. Do not mix.
2. Complexity drives duration: single feature ~25–30s; feature + full demo ~50s; workflow 60–90s; event under 20s.

## Beat sheet A (~35s default)

```
0–3s    Cold open: wordmark + one headline line.
3–8s    Real UI. Cursor moves like a person. One context only.
8–18s   Setup: user does the thing. Captions name it plainly.
18–28s  Payoff: output appears (freeze-frame that tells the story).
28–33s  Optional "also…" (cutting at 28s is fine).
33–35s  Static end card: name + availability + short URL. No sting.
```

## Beat sheet B (~75s default)

```
0–10s   Who, what job, the "before".
10–25s  Step 1: input → immediate output (show, do not narrate).
25–40s  Step 2: handoff; context must carry (proof point).
40–55s  Step 3: external surface (doc / deck / export). Job nearly done.
55–65s  "Done" held ~3s.
65–75s  End card: products + availability + URL.
```

For B, the viewer must feel **context preserved** across cuts (same thread, data from step 1 in step 2, persistent cursor). Otherwise it reads as three shorts stuck together.

## Tone (for copy / captions)

- State the news; do not sell it. Prefer verbs like ships, runs, syncs, exports.
- Avoid vague headline verbs; name the concrete action instead.
- Many launch clips carry **no VO**; the post copy is the VO and captions carry the picture.
- One news per launch video. Static end cards: calm wordmark, no flourish.

## Toolkit routes

| Archetype | Lane / tool |
|-----------|-------------|
| A / B with screen recording or synthetic UI | Lane 1 `remotion-bridge` / `screen-demo`, or Lane 3 `vibe-editing-bridge` on captured clips |
| C / D short social | `footage-reel` + `tools/vibe_edit.py`, or vertical Short cut-downs |
| Talking-head filler inside a launch | `video-use-bridge` first, then fold takes into the EDL |

Confirm the plain-English plan (and EDL) before cutting. Self-eval then `qc.py --render --fix`. Details: `docs/vibe-editing.md`, `docs/editing-gotchas.md`.
