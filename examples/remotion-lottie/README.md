# remotion-lottie

`look: remotion_2d` with **@remotion/lottie**.

```bash
npm install
npm run studio
```

Uses a tiny local Bodymovin JSON (`src/mark.json`). Remotion drives playback from the composition frame — do not call `lottie-web` `play()` on its own clock. Prefer toolkit marks / idents when a brand already has one; use Lottie when After Effects / IconScout export is the source of truth.
