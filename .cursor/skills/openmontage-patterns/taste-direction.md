# Taste direction (OpenMontage-adapted)

Use before locking playbook / design.md / scene families.

## taste_profile

Write into `artifacts/scene_plan.json` (or proposal notes):

```json
{
  "design_read": "Warm education film: clear guide, low ornament, trust over hype.",
  "visual_variance": 4,
  "motion_intensity": 3,
  "information_density": 5,
  "palette_discipline": "Neutral/cream base, one brand accent on narrated numbers.",
  "anti_patterns": ["purple gradients", "glow cards", "flat colour end cards"],
  "quality_gates": ["Every scene has shot_intent", "VO drives duration"]
}
```

Dials are 1–10:

| Dial | Low | High |
|------|-----|------|
| `visual_variance` | Repeated grammar | Distinct mode per beat |
| `motion_intensity` | Calm holds | Kinetic / frequent moves |
| `information_density` | One idea/frame | Dense layered callouts |

## Process

1. Write a specific design read (audience + promise + feel).
2. Set the three dials before concepts.
3. Pick `styles/<playbook>.json` that fits the dials.
4. Carry `taste_profile` into scene_plan; reviewer checks anti_patterns on contact sheet.
