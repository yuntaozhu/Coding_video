# Video Toolkit Roadmap

What we're building next for agent-video-toolkit, and what shipped recently. Unscheduled ideas live in
[`BACKLOG.md`](BACKLOG.md), every change in [`CHANGELOG.md`](CHANGELOG.md), and the full inventory (skills, tools,
templates, components, their status) in [`toolkit-registry.json`](toolkit-registry.json).

**Repository:** https://github.com/digitalsamba/agent-video-toolkit

---

## Status

| | |
|---|---|
| **Release** | v0.32.0 (2026-12-11) |
| **Phase** | 4, polish and advanced |
| **Focus** | Release Shorts, cut-down subtitles, Ideogram 4.6 edits, Modal proxy auth; lectures/howto continue; Cursor four-lane ecosystem on this fork |

---

## 2026-12 module collaboration (landed)

Cross-lane contract bus after many bridge additions. Inspired by EcoVid (symbolic TTS
anchors + geometry feedback), VibeVideoBench (repair must re-deliver), and paper-videos /
anything2explainer (per-shot contracts) — methods only; trees stay outside the monorepo.

| Piece | Where | State |
|-------|-------|-------|
| Single `scene_plan` write path | `lib/production/scene_plan_io.py` | Landed; Dramatron / teaching / LTX / cartoon / `motion_to_scene_plan` call it |
| Pipeline def ↔ skill sync | `lib/production/pipeline_catalog.py` + doctor `toolkit:pipeline_catalog` | Landed |
| Sentence timing anchors | `lib/production/timing_anchors.py`, `tools/sync_timing_anchors.py`, `public/audio/timestamps.json` | Landed; compose prefers anchors when present |
| Geometry report | `lib/production/geometry_report.py`, `tools/geometry_probe.py` | Landed; blocks `code_motion` overlap/overflow when report exists |
| Live bbox exporters | `layout_boxes_export remotion` / `from-qc-json` / `from-manim`; Manim `record_box`; `lib/production/layout_boxes_io.py` | Landed |
| Repair / job gate | `validate_render_review` prior_render + geometry check_id; `video_job` fails gated projects without `scene_plan` | Landed |
| Per-shot beat folders | `artifacts/beats/<id>/contract.json` via `--beats` | Landed |
| Manim / teaching / LTX segment / cartoon defs | `pipeline_defs/` + bridges | Landed (earlier); catalog now lists them on the front door |

Landed this fork: music 1–3; translate film; LTX discipline + RunAPI/A2V storyboard; Remotion/Manim layout boxes; `video_job wait`; chaptered long-form (`templates/youtube-longform` + `pipeline_defs/chaptered-longform`).

### 2026-12 vibe-editing → Lane 3 (landed)

Method from [davidcervinka/vibe-editing](https://github.com/davidcervinka/vibe-editing) (MIT); tree stays outside the monorepo.

| Piece | Where | State |
|-------|-------|-------|
| Cross-platform FFmpeg helpers | `tools/vibe_edit.py` (extract/quad/concat/endcard/mux/self-eval/render-edl) | Landed |
| EDL schema | `schemas/artifacts/edl.schema.json` | Landed |
| Docs + bridge | `docs/vibe-editing.md`, `.cursor/skills/vibe-editing-bridge` | Landed |
| Pipeline def | `pipeline_defs/footage-reel.yaml` + catalog / front-door skills | Landed |
| Gotchas + archetypes + QC bridge | `docs/editing-gotchas.md`, `docs/launch-video-archetypes.md`, `docs/qc.md` Lane 3 section | Landed |
| Sample EDL | `examples/vibe-edl/edl.example.json` | Landed |
| MOTION laws + UI-spec | `motion-craft.md` overlay section, `docs/ui-spec-from-code.md` | Landed |
| Generative b-roll recipe | `docs/broll-generative.md` (toolkit first; Higgsfield/Runway opt-in) | Landed |
| Parallel animation brief | `vibe-editing-bridge/animation-slot-brief.md` | Landed |
| Hosted music note | `docs/music-and-sound.md` (ElevenLabs Music only if user asks) | Landed |
| Lane 3 smoke + doctor | `examples/vibe-edl/`, doctor `toolkit:vibe_edit` / bridge / `footage-reel` | Landed |
| Grade + HDR in extract | `lib/production/footage_grade.py` + `vibe_edit extract --grade/--hdr` | Landed |
| Footage-reel compose gate | `pipeline_gate` validates EDL + self-eval; music-led VO `none` | Landed |
| EDL overlays + captions-last | `vibe_edit composite` / `burn-captions`; render-edl order | Landed |
| Inventory + read-model wiring | `vibe_edit inventory`; video-use-bridge pack/timeline paths | Landed |
| Tone + overlay motion tokens | `launch-video-archetypes.md`; `animation-slot-brief.md` tokens | Landed |
| Cut helpers (Could) | `silence-probe`, `source-sheet`; examples/vibe-edl full loop | Landed |

**vibe-editing adaptation track:** Must / Should / high-value Could closed on this fork. Remaining Could (Runway wrapper, `vo_timeline.json`) stay opt-in / deferred.

Synced from upstream **v0.32.0** (2026-12-11): `release_short.py`, cut-down burned subtitles,
Ideogram 4.6 + `--edit`, fireside/drawing_room lecture sets, Modal `requires_proxy_auth`,
howto credits / heard / watch, `docs/thumbnails.md` / `docs/releasing.md`. Fork Cursor gates and
`scene_plan_io` kept on top.

---

## In flight

| What | Where | State |
|------|-------|-------|
| Tutorials for a product: a `screen` scene kind in the `howto` template, `Stage` changes, a brand's house style | `feat/howto-screens` | Built on a sample tutorial series, with an example screen and the series' scripts brought in; waiting on review |
| Thai explainers: a script skill and a `font` and caption language for `concept-explainer-short` | #253 | Split requested |
| Kit design layer (fonts, layouts, motif, logo) | #188 | Parked draft |
| Working in other coding agents | #240 | Name stays. Cursor migration ships (`scripts/migrate_to_cursor.py`, `docs/cursor.md`); same-brief Claude Code vs Codex comparison still open |
| Cursor four-lane ecosystem (OpenMotion Studio, video-use, Timeline MCP bridges) | `docs/cursor-ecosystem.md`, `.cursor/skills/*-bridge` | Bridges + siblings + MCP wired; `cursor_ecosystem_doctor.py` green on required checks; tanqi story proof deferred |

---

## Next up

Roughly in priority order within each group. Each item is sized to one session or one PR.

### Video types

- [ ] **Maths and concept animation with Manim (optional).** Manim Community is the open-source Python library
  behind the chalk-and-geometry explainer look: equations that rewrite themselves, graphs that draw, shapes that
  turn into other shapes. It needs no GPU, and an agent writes its scenes well. The plan follows Blender's: a
  spec or a scene file in, clips out (transparent when asked), every animation landing on a narration word
  through the same cues the charts use, a `doctor` that says what is missing (formulas need LaTeX), and nothing
  else in the toolkit depending on it. First step is a spike: one 60 second explainer from a prompt, narrated,
  with its clips inside a Remotion video and on the lecture board. Then decide between a template and a skill.
  A first set of tests ran on 2026-11-23 (a narrated diagram on cue, a transparent clip in Remotion, idents from
  an SVG with sound, a vertical code listing with a mascot, looping backgrounds, 3D geometry): what worked and what
  bit is in `docs/manim.md`. Built from it: `tools/manim_render.py` (doctor, render), `lib/manim` and two examples.
  Skill for writing scenes: `.claude/skills/manim` + `.cursor/skills/manim-bridge` (landed). Still open before
  a release: a real use in a video (the next sprint review), Linux and Windows installs, formulas (LaTeX), a
  real voice in the diagram example, a clip through `BlenderClip` and on the lecture board, background and 3D
  examples.
- [x] **Tutorial template and batch production.** `templates/howto` (v0.30.0) plus `tools/tutorial_batch.py`
  (one tutorial per project) and `tools/upload_queue.py` (spread `youtube_upload` with `--publish-at` at
  ~6 inserts/day). Example: `examples/tutorial-batch/README.md`.
- [x] **Chaptered long-form template.** `templates/youtube-longform` (16:9 Python/moviepy): chapter field in
  `scenes.json`, chapter-by-chapter cache, one ducked music bed, two-pass loudnorm -14 LUFS, `captions.srt` +
  YouTube description. Pipeline def `chaptered-longform`; skill `.claude/skills/youtube-longform`. Cleaned from
  closed #127 (template only, no project work).
- [x] **Translate a finished video.** `tools/translate_film.py` + `lib/production/translate_pack.py`: locale pack
  from `public/audio/scenes/*.txt`, edit target `.txt`, `voice` via `voiceover.py` (same clone), `activate` into
  the active scenes dir, then `sync_timing` / captions / re-render. Pack reminds synthetic UI films to switch
  rebuilt screens to the app's locale files. No machine-translation API; agents or humans write the target text.
- [x] **Data segments for recurring reviews.** `tools/data_segments.py` + `lib/production/data_segments.py`:
  one JSON per metric under `artifacts/metrics/`, `refresh` from script/JSON, `check` / `list-revoice` when
  narration drifts, `index --zoom monthly|quarterly` for boards. `pipeline_gate` compose/qc/complete fails when
  metrics exist and numbers no longer match listed narration files. Example: `examples/data-segments`.
- [x] **`DataChart` CSV loading.** `tools/chart_csv.py` + `lib/production/chart_csv.py` convert CSV/JSON
  rows to Remotion `points` / `series` / `bars` JSON; `parseChartCsv` in `lib/components/chartCsv.ts`
  for in-memory strings (same columns as `data_video.py`).

### Sound

- [x] **Music that follows the picture (steps 1–3).** `tools/snap_cuts_to_beats.py` + `lib/production/music_beats.py`:
  onset snap (±0.3s); `--fit-bpm` / `--mode bar` for bar-line landings; `--requested-bpm` fidelity vs
  measured tempo; `--apply` rewrites scene_plan. Step 3: `music_gen.py --repaint` (one window or
  `--cuts` / `--project` + `--window`) on Modal and RunPod handlers. Redeploy the endpoint before use.
  Judge by ear with `audition.py`. Pilot: a project with no voice and clear act turns.

### Agents

- [x] **`video_job.py wait`:** block for a few minutes streaming stage lines (`--timeout` / `VIDEO_JOB_WAIT_S`), for agents with a per-call time limit.
- [ ] **Release-notes jobs.** A `ds-release-notes` path in `video_job.py`: scenes as "screen, action, target,
  narration" over the template's screen kits. Build it once a few hand-made release briefs show which scenes recur.
- [ ] **Other coding agents (#240).** Cursor migration is in (`migrate_to_cursor.py`). Still open: run one brief through Claude Code and Codex and write down what differs.

### 3D with Blender (optional)

Blender stays optional: nothing else in the toolkit depends on it.

- [ ] **A brief and a storyboard as tools.** A guided brief (idea, lines, tone, length, what the agent may not
  decide) and a `storyboard` step that builds the board from `check` stills and the timeline, one row per beat.
- [ ] **Rig:** shoulder skinning for a full reach back, arms over the head, and a full sip that stretches a
  fitted sleeve.
- [ ] **Product stage:** props that move, a `text` prop, a tablet and a browser window, and its own exposure range.
- [ ] **Contact shadows on transparent clips**, rendered as a pass and laid under the clip by `BlenderClip`.
- [ ] **Your own `.blend` as a set**, with its objects named as subjects so cameras, checks and clips work on it.
- [ ] **A `script` hook in the spec:** a Python file run after the build and before `check`, so anything `bpy` can
  do is repeatable and still checked.
- [ ] **Imported rigs:** a rigged glTF or FBX whose named actions become verbs.
- [ ] **A `blender` visual kind in `video_job.py`**, casting from a kit's `cast/`, with the ETA from `doctor`.
- [ ] **Platform proof:** a first Windows run and a weekly CI job running `check` on the examples. (Linux on
  Blender 4.2 passes.)
- [ ] **More checks:** face brightness on dark skin; an idle big enough that a held pose doesn't read as a stopped
  clip to `qc.py`; what a shot is for (low angle, a prop in view on a word) as rows `check` tests.
- [ ] **Cloud render on Modal, spike first.** Opt in only, with an estimate and a `--max-usd` cap. Measure one
  EEVEE frame headless on an L4 (it may lack a graphics stack) against Cycles with OptiX; no cost goes in the docs
  until it is measured.
- [ ] **Self-hosted image-to-3D on Modal**, so a fitted character needs no paid vendor key. Read each model's
  licence first.
- [ ] **First real uses:** a video timed with `cue:`, 9:16 framing of the desk, a device reveal in
  `ds-release-notes`.

Ideas from other Blender and AI projects (surveyed 2026-11-14, nothing copied): a strip of frames per acting beat
and a bones view beside the contact sheet; studio light ratios by material and an HDRI world; dropping noisy maps
from generated models and a weights check in the fit; library props by Poly Haven id with a credit file; shot
templates for two people. Not yet: motion capture clips as verbs.

### Parody shorts

- [ ] More context sources (tickets, `git log`, postmortems, calendars, CI), noting which gave a line that landed.
- [ ] A context pass as a step: the agent writes `bible.md`, the person strikes lines before the script.
- [ ] Genre kits: each genre's overlay, fonts, palette and shot helpers as a folder a new project copies.
- [ ] A photo cast kept in a kit, so the next video only re-costumes.
- [ ] Cast members who speak their catchphrase with SoulX.
- [ ] One layout table per shot with 16:9 and 9:16 positions side by side.
- [ ] A public example from the invented cast (check the size budget: about 60 MB of clips).

### Platform and housekeeping

- [x] **`qc.py --project` reads `howto` projects.** It checks active episode scenes against their timing groups,
  phrase audio, narration text and captions, frame alignment, and referenced assets. `--layout` uses the existing
  Remotion audit for the selected composition (`--composition`, or the `npm run render` default); select other
  episode or Short compositions with another invocation. Found on a sample tutorial series, which had only layout
  and render QC.
- [ ] **`qc.py --render` reports stopped motion a region at a time.** Holds in different regions that overlap in
  time are joined into one warning, so a slide that changes every second can read as "13.8s" of stopped motion.
  Report each region's own longest hold, or only warn when one region holds past the limit. Found on a three
  minute film with slides beside a talking circle.
- [ ] **A thumbnail judged among its search neighbours.** `docs/thumbnails.md` says to look at a candidate at 320
  pixels beside the thumbnails that rank for the search it is after; today that is done by hand. A
  `tools/thumb_sheet.py` would take one or more candidates and a title, fetch the neighbours for a query (or
  read a folder of them), and draw the mock search page, light and dark, with lightness contrast measured as
  `mark_sheet.py` does for a logo. `/thumbnail` would then propose the result on the sheet, not alone.
- [ ] **`/thumbnail` builds on a frame of the render.** The command now proposes the result as the picture; the
  path from a chosen frame to the finished thumbnail (the phrase set over it, the real tool logo laid on from a
  file) is still by hand. Also `youtube_stats.py --studio-export file.csv`, to read impressions and
  click-through by traffic source from a Studio export, since the API refuses them.
- [ ] **`release_short.py` reads reporters.** People who reported a bug or proposed an idea are not in the
  commits; today they are added to the credits by hand. Read `Fixes #N` and `reported by @name` from commit
  bodies and pull requests.
- [ ] Qwen3-TTS as the default voiceover provider instead of ElevenLabs.
- [ ] Publish destinations beyond YouTube (LinkedIn, X, an R2 CDN).
- [ ] Multi-format output (WebM, GIF).
- [ ] Monthly engineering-review template: in the tree, not ready to publish.
- [ ] An end-to-end test of project resumption and filesystem reconciliation.
- [ ] Skills for video accessibility and video timing.
- [ ] Push the Qwen3-TTS v0.2 image to RunPod (built; waiting on a registry token).

---

## Shipped

Detail for each release is in [`CHANGELOG.md`](CHANGELOG.md).

| Release | Date | Headline |
|---------|------|----------|
| v0.30.0 | 2026-11-22 | `templates/lecture` and `templates/howto`, a logo in 3D and a brand's ident, `TerminalSession`, `data_video.py`, fitted characters in close shots |
| v0.29.x | 2026-11-14 | Fitted 3D characters that stand, walk, sit and carry a mug; kitchen and lecture hall sets; `reference_capture.py` |
| v0.28.0 | 2026-11-12 | Blender shot specs and `BlenderClip`; `Terminal`; several narrators per brand; `publish_kit.py`; `youtube_upload.py --check` |
| v0.27.0 | 2026-11-09 | `sfx_search.py`, `addmusic.py --duck`, SRT and VTT captions, face-tracked cut-downs, `highlights.py`, `youtube_stats.py`, `copy_lint.py`, the Pages site |
| v0.26.0 | 2026-11-08 | `parody-short` skill, `LivingPhoto`, `ltx_extend.py`, `sync_check.py`, motion-stop QC, agent jobs with the person's own media |
| v0.25.0 | 2026-11-05 | `video-design` with design sources, `DataChart`, `PageTurns`, narration cues, `pick_music.py`, `audition.py`, `contact_sheet.py` |
| v0.20 to v0.24 | 2026-08 to 11 | SoulX talking heads, `qc.py`, burned captions, `cutdown.py`, `/thumbnail`, `modal_setup.py`, synthetic UI demos, clone prosody tools, agent video jobs |

Phases 1 to 3 (foundation, skills and automation, open source release, templates and brands) are complete.

---

## Skill maturity

Each skill's current status is in the registry (`skills[].status`).

| Status | Meaning | To move up |
|--------|---------|------------|
| **draft** | Just created, untested | Verify the examples, test the core path, note issues in `reviews/`, fix the critical ones |
| **beta** | Works, needs real-world use | Use it in a real project, gather feedback, finish the docs, no known critical issues |
| **stable** | Proven and documented | |
