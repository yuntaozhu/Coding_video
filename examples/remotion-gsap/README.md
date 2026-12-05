# remotion-gsap

`look: remotion_2d` with **GSAP**, seeked from `useCurrentFrame()`.

```bash
npm install
npm run studio
```

Build a paused timeline once, then `timeline.seek(frame / fps)` every Remotion frame. Never start `gsap.ticker` or `tl.play()` during render. Prefer Remotion springs for new motion; keep GSAP when a shot already depends on a GSAP timeline.
