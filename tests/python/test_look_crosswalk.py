"""look_crosswalk maps looks to JS + Blender presets."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from look_crosswalk import check, load  # noqa: E402


class LookCrosswalkTests(unittest.TestCase):
    def test_entries_cover_core_looks(self):
        doc = load()
        looks = {e["look"] for e in doc["entries"]}
        for name in (
            "remotion_2d",
            "remotion_3d",
            "babylon_3d",
            "pixi_2d",
            "sim_bake",
            "offline_clip",
        ):
            self.assertIn(name, looks)

    def test_blender_presets_exist(self):
        errors = check(load())
        self.assertEqual(errors, [], msg=errors)

    def test_gauss_mirror_hooks(self):
        hooks = load()["project_hooks"]["gauss-mirror"]
        shots = {h["shot"] for h in hooks}
        self.assertIn("s02→s03", shots)
        self.assertIn("s04", shots)
        self.assertIn("s09→s10", shots)
        self.assertIn("s12 / s16", shots)


if __name__ == "__main__":
    unittest.main()
