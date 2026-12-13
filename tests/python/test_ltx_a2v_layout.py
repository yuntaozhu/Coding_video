"""A2V storyboard + layout_boxes_export tests."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.ltx.compile import compile_shot_prompt  # noqa: E402
from lib.ltx.runapi_limits import check_runapi_shot, nearest_duration  # noqa: E402
from lib.ltx.storyboard import validate_storyboard  # noqa: E402


class A2vStoryboardTest(unittest.TestCase):
    def test_compile_a2v(self):
        prose = compile_shot_prompt(
            {
                "mode": "a2v",
                "brief": {
                    "action": "hands clap on the beat",
                    "camera": "steady frame",
                    "audio": "locks to the kick drum",
                },
            }
        )
        self.assertIn("hands clap", prose.lower())
        self.assertIn("kick", prose.lower())

    def test_validate_a2v_example(self):
        path = ROOT / "examples" / "ltx-storyboard" / "a2v.example.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        hits = validate_storyboard(data)
        errs = [h for h in hits if h.level == "error"]
        self.assertEqual(errs, [], [f"{h.rule}: {h.message}" for h in errs])

    def test_a2v_missing_audio_errors(self):
        hits = validate_storyboard(
            {
                "version": "1.0",
                "shots": [
                    {
                        "id": "x",
                        "mode": "a2v",
                        "width": 768,
                        "height": 448,
                        "num_frames": 121,
                        "prompt": "Camera holds as hands tap the rhythm of the beat.",
                    }
                ],
            }
        )
        self.assertTrue(any("audio_url" in h.message for h in hits if h.level == "error"))

    def test_nearest_duration(self):
        self.assertEqual(nearest_duration(9.5, operation="text_to_video", tier="fast"), 10)

    def test_check_runapi_limits(self):
        problems = check_runapi_shot(
            {
                "mode": "a2v",
                "fps": 24,
                "duration_seconds": 10,
                "output_resolution": "1080p",
                "audio_url": "https://x/a.mp3",
            },
            operation="audio_to_video",
        )
        self.assertEqual(problems, [])


class LayoutBoxesExportTest(unittest.TestCase):
    def test_from_json_normalizes(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "p"
            (project / "artifacts").mkdir(parents=True)
            raw = {
                "scenes": {
                    "s1": {
                        "engine": "remotion",
                        "canvas": [1920, 1080],
                        "boxes": [
                            {"id": "t", "left": 100, "top": 50, "width": 800, "height": 120, "role": "title"}
                        ],
                    }
                }
            }
            src = project / "raw.json"
            src.write_text(json.dumps(raw), encoding="utf-8")
            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "layout_boxes_export.py"),
                    "from-json",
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
            box = out["scenes"]["s1"]["boxes"][0]
            self.assertEqual(box["x"], 100)
            self.assertEqual(box["w"], 800)


if __name__ == "__main__":
    unittest.main()
