# `lib/remotion-anim`

Shared Remotion helpers for **cartoon / kids / gag** films. Pairs with
`.agents/skills/cartoon-story-craft` and `tools/cartoon_compile.py` cues.

```tsx
import {
  CameraKick,
  ContactShadow,
  poseLerp,
  smearStretch,
  arcTravel,
  beatAtFrame,
  breathScale,
  lookAt,
  HitShake,
} from '../../lib/remotion-anim';
```

| Export | Role |
|--------|------|
| `springMoods` | playful / snappy / buttery / heavy / settled |
| `CameraKick` | punch + decaying kick + hold creep wrapper |
| `ContactShadow` | elliptical ground shadow with `lift` |
| `StageDim` / `StageSpot` | staging: quiet the non-hero |
| `anticipationRelease` / `impactSquash` | wind-up and hit deformation |
| `roleEnter` / `RoleTier` | primary / secondary / tertiary enter |
| `movingHold` | 1–2% drift for dead-hold QA |
| `ParallaxLayer` | per-layer creep + seeded idle |
| `ImpactFlash` | hit flash overlay |
| `hitFlashAmount` / `actWipeCover` | safe flash & soft wipe envelopes (never clamp-left to 1) |
| `HitShake` | decaying X shake after impact |
| `volumeLockScale` / `squashY` | squash without losing volume |
| `blinkLid` | asymmetric blink envelope |
| `breathScale` / `breathAmount` | soft idle breath |
| `lookAt` / `lookIdle` | eye/head lead before contact |
| `pivotOrigin` / `clampJoint` | rig_plan pivot → CSS origin; joint clamp |
| `followThrough` / `overshootSettle` | secondary lag + settle after hit |
| `poseLerp` / `jointTransform` | pose_library joint morph |
| `smearStretch` / `smearGhosts` | 1f smear / ghost multiples |
| `arcPoint` / `arcTravel` | quadratic arc paths (P3) |
| `beatAtFrame` / `actionHits` | consume compiled BEATS |
| `beatActionState` | active actions / impact / livingIdle for a frame |
| `ActionStage` | wrapper: kick/flash/shake + living idle from BEATS |
| `CaptionCue` | caption pill on caption_cue actions |
| `CutoutActor` | onTwos + breath + secondary + blink + head takeAmount |
| `oddRuleDrop` | 1,3,5,7… fall spacing |
| `PropActor` | FSM + wag/fall/lock/stick; jumpShadow lift |
| `BeatWipe` | hard wipe at wipe-cam beat starts |
| `PlateStack` | swap parallax plates by beat.plate |
| `CartoonFilmDelivery` | **delivery bridge**: plates + GroundedCast + PropActor + DeskOccluder + CaptionCue |
| `GroundedCast` | placement.json → seated/stand cast (Blender alpha or ClayStandee) |
| `DeskOccluder` | soft tabletop occlusion for living plates |
| `ClayStandee` | same-world clay stand-in (not Ideogram stickers) |
| `placementAt` | placement helpers + ground/seat marks |
| `onTwos` / `onThrees` | character timing on 2s/3s |
| `lineBoil` | seeded outline wobble |
| `secondarySpring` | lag follow for hair/ears/shell |
| `EVAL_ORDER` | base→breath→expr→look→action→blink |
| `ExpressionLayer` | brows/mouth from pose + expression map |
| `takeAmount` | take / double-take look intensity |
| `safeZoneInsets` / `inSafeZone` | dual-aspect safe margins |
| `mouthFromText` / `mouthCuesFromScript` | spelling → mouth id |
| `jumpShadowLift` | height → ContactShadow.lift |
| `mouthAtFrame` | lipsync_cues → mouth id |
| `propStateAt` | prop FSM from action poses |

Deterministic: pure functions of `frame`. Safe for Remotion concurrency.

```bash
uv run tools/cartoon_anim_doctor.py
uv run tools/cartoon_compile.py --project examples/cartoon-pack-smoke --ts
```
