"""layout_boxes_io + layout_boxes_export converter tests."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.production.layout_boxes_io import (  # noqa: E402
    boxes_from_qc_layout,
    layout_doc_from_manim,
    manim_box_from_corners,
)


class LayoutBoxesIoTest(unittest.TestCase):
    def test_qc_layout_mid_frame(self):
        audit = {
            "composition": {"id": "Main", "width": 1000, "height": 500},
            "samples": [0, 15, 30],
            "texts": [
                {"frame": 0, "text": "early", "bbox": [0, 0, 100, 50]},
                {"frame": 15, "text": "Hello Title", "bbox": [100, 50, 500, 150], "product": False},
                {"frame": 15, "text": "cap", "bbox": [100, 400, 400, 450], "product": True},
                {"frame": 30, "text": "late", "bbox": [0, 0, 10, 10]},
            ],
        }
        entry = boxes_from_qc_layout(audit)
        self.assertEqual(entry["engine"], "remotion")
        self.assertEqual(entry["canvas"], [1.0, 1.0])
        self.assertEqual(entry["meta"]["frame"], 15)
        ids = {b["id"] for b in entry["boxes"]}
        self.assertIn("hello_title", ids)
        title = next(b for b in entry["boxes"] if b["id"] == "hello_title")
        self.assertAlmostEqual(title["x"], 0.1)
        self.assertAlmostEqual(title["w"], 0.4)
        cap = next(b for b in entry["boxes"] if "cap" in b["id"])
        self.assertEqual(cap["role"], "caption")

    def test_manim_corners_flip_y(self):
        # Full frame in Manim coords: xmin=-fw/2 … xmax=fw/2, ymin=-fh/2 … ymax=fh/2
        box = manim_box_from_corners(
            xmin=-7.0,
            ymin=-4.0,
            xmax=7.0,
            ymax=4.0,
            frame_width=14.0,
            frame_height=8.0,
            box_id="full",
            role="other",
        )
        self.assertAlmostEqual(box["x"], 0.0, places=5)
        self.assertAlmostEqual(box["y"], 0.0, places=5)
        self.assertAlmostEqual(box["w"], 1.0, places=5)
        self.assertAlmostEqual(box["h"], 1.0, places=5)

    def test_layout_doc_from_manim_mixed(self):
        doc = layout_doc_from_manim(
            [
                {"id": "a", "x": 0.1, "y": 0.2, "w": 0.3, "h": 0.1, "role": "title"},
                {"id": "b", "xmin": -1, "ymin": -1, "xmax": 1, "ymax": 1, "role": "text"},
            ],
            scene_id="Diagram",
            frame_width=14.0,
            frame_height=8.0,
        )
        self.assertIn("Diagram", doc["scenes"])
        self.assertEqual(len(doc["scenes"]["Diagram"]["boxes"]), 2)

    def test_from_qc_json_cli(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "p"
            (project / "artifacts").mkdir(parents=True)
            audit = {
                "composition": {"id": "Demo", "width": 1920, "height": 1080},
                "samples": [10],
                "texts": [{"frame": 10, "text": "One", "bbox": [192, 108, 960, 216]}],
            }
            src = project / "audit.json"
            src.write_text(json.dumps(audit), encoding="utf-8")
            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "layout_boxes_export.py"),
                    "from-qc-json",
                    "--project",
                    str(project),
                    "--input",
                    str(src),
                ],
                capture_output=True,
                text=True,
                cwd=str(ROOT),
                timeout=60,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads((project / "artifacts" / "layout_boxes.json").read_text(encoding="utf-8"))
            box = out["scenes"]["Demo"]["boxes"][0]
            self.assertAlmostEqual(box["x"], 0.1)
            self.assertAlmostEqual(box["y"], 0.1)

    def test_from_manim_cli(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "p"
            (project / "artifacts").mkdir(parents=True)
            manim = {
                "version": "1.0",
                "scenes": {
                    "Flow": {
                        "engine": "manim",
                        "canvas": [1.0, 1.0],
                        "boxes": [{"id": "t", "x": 0.2, "y": 0.1, "w": 0.5, "h": 0.15, "role": "title"}],
                    }
                },
                "source": "manim",
            }
            src = project / "clip.layout.json"
            src.write_text(json.dumps(manim), encoding="utf-8")
            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "layout_boxes_export.py"),
                    "from-manim",
                    "--project",
                    str(project),
                    "--input",
                    str(src),
                    "--merge",
                ],
                capture_output=True,
                text=True,
                cwd=str(ROOT),
                timeout=60,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads((project / "artifacts" / "layout_boxes.json").read_text(encoding="utf-8"))
            self.assertIn("Flow", out["scenes"])
            self.assertEqual(out["scenes"]["Flow"]["boxes"][0]["id"], "t")


if __name__ == "__main__":
    unittest.main()
