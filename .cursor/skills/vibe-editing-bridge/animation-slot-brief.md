# Parallel animation slot brief (Cursor Task)

Adapted from browser-use/video-use Hard Rule 10 + "Parallel sub-agent brief". One Task = one overlay slot. Spawn N tasks in parallel; wall time ≈ slowest slot.

Copy this into each Task prompt. Fill every `<…>` field. Subagents have no parent context.

```
Build ONE animation overlay. Nothing else.

OUTPUT (absolute path):
  <edit>/animations/slot_<id>/render.mp4
  Also write: brief.md (this spec), and any source in the same folder.

TECH SPEC:
  - resolution: <W>x<H>
  - fps: <30>
  - duration_sec: <N>
  - codec: libx264, pix_fmt yuv420p, CRF 18
  - (alpha overlay: ProRes 4444 MOV or WebM with alpha; verify with ffprobe)

ENGINE (pick one):
  - HyperFrames HTML/GSAP  OR  Remotion  OR  PIL PNG sequence  OR  Manim
  Scaffold and render only inside the slot folder. Do not touch the video-use / toolkit repo root.

STYLE:
  - palette: <hex list; one hero accent>
  - fonts: <absolute paths + sizes>
  - brand / product: <one line>

TIMELINE (frame or seconds, with easing):
  - 0.00–… : <what happens>
  - … : payoff lands on narration word "<word>" at t=<master_sec> (start reveal earlier by reveal_duration)

ANTI-LIST:
  - no chrome, no extra titles, no watermarks unless specified
  - no Math.random / Date.now in the render loop
  - never linear easing except ambient drift
  - never parallel-reveal two independent elements

CHECKLIST before you stop:
  1. render.mp4 exists
  2. ffprobe duration matches duration_sec (±1 frame)
  3. one sample frame from the payoff moment looks correct
  4. report absolute path + duration in your final message

Do not ask questions. If anything is ambiguous, pick the most obvious interpretation and proceed.
```

## Overlay motion tokens (scope: animation slots only)

Do not use `linear` except ambient drift. Prefer ≥3 different eases per slot.

| Token | Typical ease | Use |
|-------|--------------|-----|
| reveal | power3.out / Remotion `Easing.out(Easing.cubic)` | content pop, word reveal |
| settle | expo.out / `Easing.out(Easing.exp)` | big fly-in lands flat |
| exit | power2.in / `Easing.in(Easing.poly(4))` | leave into a cut |
| snap | power4.out | short snappy entrance |
| glide | power2.inOut | cursor / push-zoom |
| ambient | sine.inOut or none | slow push-in `1→1.014` on hold |

Durations: micro 0.15–0.20s · snap 0.30–0.50s · reveal 0.50–0.80s · settle 1.30–1.90s · exit 0.25–0.38s.  
Stagger: chars 0.04–0.08s · words 0.12–0.18s. Exit completes ~0.05s before the window ends.  
Shared Remotion defaults: `.claude/skills/remotion/motion-craft.md`.

After all slots finish: point EDL overlays at each `render.mp4`, composite with PTS shift (`setpts=PTS-STARTPTS+offset/TB`), burn captions **last**, then `vibe_edit self-eval` / video-use self-eval and `qc.py --fix`.
