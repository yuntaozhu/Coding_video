"""render_engines_doctor reports JS + Python stacks."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from render_engines_doctor import build_report  # noqa: E402


class RenderEnginesDoctorTests(unittest.TestCase):
    def test_report_has_js_and_python_engines(self):
        report = build_report()
        engines = report["engines"]
        for key in (
            "three_js",
            "react_three_fiber",
            "babylon_js",
            "pixi_js",
            "rapier_bake",
            "tone_offline",
            "lottie",
            "gsap",
            "p5_js",
            "anime_js",
            "konva_js",
            "zdog_js",
            "two_js",
            "d3_js",
            "paper_js",
            "svg_js",
            "rough_js",
            "blender_bpy",
            "manim",
        ):
            self.assertIn(key, engines)
            self.assertIn("ok", engines[key])
            self.assertIn("look", engines[key])
        cw = report["crosswalk"]
        self.assertIsInstance(cw, dict)
        self.assertTrue(cw["ok"], msg=cw.get("errors"))
        self.assertEqual(cw["path"], "lib/production/look_crosswalk.json")

    def test_three_sample_detected(self):
        report = build_report()
        three = report["engines"]["three_js"]
        self.assertTrue(three["ok"], msg=three)
        self.assertTrue(
            any("remotion-three" in p for p in three["package_json"]),
            msg=three["package_json"],
        )

    def test_new_js_samples_listed(self):
        report = build_report()
        self.assertEqual(report["engines"]["pixi_js"]["sample"], "examples/remotion-pixi")
        self.assertEqual(report["engines"]["rapier_bake"]["sample"], "examples/remotion-sim-bake")
        self.assertEqual(report["engines"]["tone_offline"]["sample"], "examples/tone-offline")
        self.assertEqual(report["engines"]["lottie"]["sample"], "examples/remotion-lottie")
        self.assertEqual(report["engines"]["gsap"]["sample"], "examples/remotion-gsap")
        self.assertEqual(report["engines"]["p5_js"]["sample"], "examples/remotion-p5")
        self.assertEqual(report["engines"]["anime_js"]["sample"], "examples/remotion-anime")
        self.assertEqual(report["engines"]["konva_js"]["sample"], "examples/remotion-konva")
        self.assertEqual(report["engines"]["zdog_js"]["sample"], "examples/remotion-zdog")
        self.assertEqual(report["engines"]["two_js"]["sample"], "examples/remotion-two")
        self.assertEqual(report["engines"]["d3_js"]["sample"], "examples/remotion-d3")
        self.assertEqual(report["engines"]["paper_js"]["sample"], "examples/remotion-paper")
        self.assertEqual(report["engines"]["svg_js"]["sample"], "examples/remotion-svg")
        self.assertEqual(report["engines"]["rough_js"]["sample"], "examples/remotion-rough")


if __name__ == "__main__":
    unittest.main()
