# Cartoon pack smoke

Craft JSON + **delivery bridge** (`CartoonFilm` → `CartoonFilmDelivery`).

```bash
uv run tools/cartoon_run.py --project examples/cartoon-pack-smoke --ts
uv run tools/cartoon_selftest.py
uv run tools/cartoon_anim_doctor.py --project examples/cartoon-pack-smoke

cd examples/cartoon-pack-smoke
npm install
npm run still:look          # CartoonFilm look-turn.png
npm run render:preview      # 3s silent out/smoke.silent.mp4
```

Open `artifacts/cartoon/timeline_preview.html` for stick staging.

Delivery uses `lib/remotion-anim/CartoonFilmDelivery` + `GroundedCast` / `ClayStandee` (no Ideogram flat cast). Solid plate children in this example; EP01 wires real empty plates + Blender alphas.
