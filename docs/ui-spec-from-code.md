# UI spec from product code

Faithful animated product mocks, adapted from [davidcervinka/vibe-editing](https://github.com/davidcervinka/vibe-editing) `MOTION.md` (MIT). Do not invent a fake UI when the product source is readable. Point the agent at the repo / design-system / component library and lift resolved values.

## Checklist

1. Extract theme hexes (page / card / border / text / button / accent) and the **type scale** as tokens (role to rem / weight / line-height), radii, spacing.
2. Capture component anatomy: padding, icon sizes, status-pill semantics (outline vs filled), empty states, real copy.
3. Inline the real icon set SVG paths (stroke width, `currentColor`).
4. **Scale for video:** render at a uniform factor inside a fixed card; keep proportions, multiply px.
5. Port in-product canvas / particle widgets to a **timeline-driven** canvas (deterministic seek), not an unseeded `requestAnimationFrame` loop.

Result: a `UI-SPEC.md` that owns *content*. The motion / Remotion scene owns only *choreography*.

Related toolkit path: synthetic UI demo (`.claude/skills/synthetic-ui-demo`), `Stage` / `Cursor`, and motion numbers in `.claude/skills/remotion/motion-craft.md`.
