# blender-remotion-handoff

Association recipe (no new `render_runtime`): Blender plate → Remotion JS look.

## Blender half

```json
{
  "set": {"palette_preset": "remotion_handoff_desk"},
  "look_preset": "remotion_match_bone",
  "sounds_preset": ["whoosh_to_hud"],
  "shots": [
    {
      "id": "H1",
      "dur": 2.0,
      "preset": "remotion_plate_lock",
      "beats": [
        {"at": 0.0, "do": "macro", "action": "hold_for_matchcut", "who": "lead"}
      ]
    }
  ],
  "props": [{"id": "slate", "preset": "hero_matchcut_slate"}]
}
```

```bash
uv run tools/blender_render.py check path/to/spec.json
uv run tools/blender_render.py render path/to/spec.json --clips --alpha --to projects/<name>/public/blender
```

## Remotion half

| After Blender hold | JS look | Example |
|--------------------|---------|---------|
| Match-cut / HUD | `remotion_2d` | `examples/remotion-anime`, MatchCut |
| Chalkboard reveal | `remotion_2d` | `examples/remotion-two` (`board_to_remotion` + `reveal_board_hold`) |
| Custom chart path | `remotion_2d` | `examples/remotion-d3`（日常柱线仍用 toolkit DataChart） |
| Screen HUD / radar | `remotion_2d` | `examples/remotion-konva` (`hud_screen_lock` + `point_to_hud`) |
| GIS sand table → map | `remotion_2d` / `remotion_3d` | Konva / Three (`gis_aerial_overview` → `gis_to_remotion_pull`) |
| Flat product mark | `remotion_2d` | `examples/remotion-zdog` |
| Bezier stroke / SVG mark | `remotion_2d` | `examples/remotion-paper` / `examples/remotion-svg`（`mark_plate_lock` + `ident_dark_stage`） |
| Chalk rough strokes | `remotion_2d` | `examples/remotion-rough`（`board_to_remotion` + `chalk_stroke_draw`） |
| Extruded SVG ident | `offline_clip` | `examples/blender-ident` |
| Chalk dust / particles | `pixi_2d` | `examples/remotion-pixi` |
| Sketch overlay | `remotion_2d` | `examples/remotion-p5` |
| Starfield / Bloom | `remotion_3d` | `examples/remotion-three` |

Mount with `BlenderClip` / `OffthreadVideo` under an AbsoluteFill, then the JS layer. Canonical map: `lib/production/look_crosswalk.json`.

```bash
uv run tools/look_crosswalk.py
uv run tools/look_crosswalk.py --check
uv run tools/look_crosswalk.py --project projects/gauss-mirror
```
