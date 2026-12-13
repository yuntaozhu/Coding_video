---
name: video-accessibility
description: Captions, contrast, first-frame cover, and layout checks so toolkit videos stay readable and usable.
---

# Video accessibility

Public videos need readable text, captions when speech matters, and a usable first frame on Shorts.

## Must do

- Burn or attach captions when there is narration (`docs/captions.md`; `captions.py`, Remotion caption components).
- Run `uv run tools/qc.py --project … --layout` on Remotion projects: off-canvas text, WCAG AA contrast, min size, overlapping text.
- Keep important content out of the YouTube duration badge (bottom-right of thumbnails and often of the player).
- Vertical/square Shorts: first frame is the cover; avoid empty background-only frame 0 (`qc.py --render` warns).

## Thumbnails

- Prefer a frame of the result + real logo (`thumbnail_compose`), then judge among neighbours (`thumb_sheet.py`).
- High-contrast phrase; change **lightness** if the thumb sinks into a dark or light search page.

## Checklist before publish

1. Captions present (SRT/VTT or burned) and aligned to the script.
2. `--layout` clean (or findings fixed).
3. Loudness: `qc.py --render … --fix` → about -14 LUFS.
4. Thumbnail checked small on light and dark (`thumb_sheet.py`).
