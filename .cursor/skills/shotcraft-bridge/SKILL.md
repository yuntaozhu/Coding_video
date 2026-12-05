---
name: "shotcraft-bridge"
description: "video-shotcraft: product-page capture and Remotion promo shot recipes. Use for SaaS/marketing demos; QC in this toolkit."
---

# Shotcraft bridge

Lane **1 — Generate**. Product / SaaS promo with shot recipe cards and motion previews.

Upstream: https://github.com/Vincentwei1021/video-shotcraft

## Install

```bash
npx skills add Vincentwei1021/video-shotcraft
```

On this checkout: `.agents/skills/video-shotcraft`.

## Production loop

1. Point at the live product URL or local app.
2. Follow shotcraft skills for capture + Remotion composition.
3. Prefer toolkit brands/colours when the film ships under this repo.
4. `uv run tools/qc.py --render <mp4> --fix`.

## Do not

- Do not skip synthetic-ui-demo when app source is readable and a rebuild is better than capture.
- Do not replace toolkit TTS unless asked.
