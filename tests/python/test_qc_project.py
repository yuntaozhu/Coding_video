import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[2] / "tools/qc.py"


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
class StandaloneProjectTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.project = Path(directory.name)

    def check(self, *args):
        result = subprocess.run([sys.executable, str(TOOL), "--project", str(self.project), "--json", *args],
                                capture_output=True, text=True, encoding="utf-8")
        return result.returncode, json.loads(result.stdout)

    def test_checks_narration_captions_and_manims_event_times(self):
        phrases = self.project / "public/audio/phrases/intro"
        phrases.mkdir(parents=True)
        wav = phrases / "intro.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=330:duration=5", str(wav)],
                       check=True, capture_output=True)
        wav.with_suffix(".txt").write_text("Pick a lower gear before the hill and pedal lightly through the shift.", encoding="utf-8")
        captions = self.project / "captions"
        captions.mkdir()
        (captions / "intro.captions.json").write_text('[{"text":"Pick","startMs":4500,"endMs":5500}]', encoding="utf-8")
        (self.project / "diagram.events.json").write_text('[{"at":1.4,"what":"pan"}]', encoding="utf-8")
        (self.project / "timeline.json").write_text('{"segments":[{"start":0,"dur":5}],"end":5}', encoding="utf-8")
        code, report = self.check()
        self.assertEqual(code, 1)
        self.assertEqual(report["template_type"], "standalone")
        self.assertEqual(report["pacing_measured"], 1)
        self.assertIn("public/audio/phrases/intro/intro.wav", report["scene_loudness"])
        self.assertEqual(report["timing_files_checked"], 2)
        errors = [f["message"] for f in report["findings"] if f["level"] == "error"]
        self.assertEqual(len(errors), 1, report["findings"])
        self.assertIn("caption ends after", errors[0])

    def test_explains_skips_for_an_empty_project(self):
        code, report = self.check()
        self.assertEqual(code, 0)
        self.assertEqual(report["audio_files_checked"], 0)
        notes = [f for f in report["findings"] if f["level"] == "info" and "skipped" in f["message"]]
        self.assertEqual({f["check"] for f in notes}, {"assets", "timing", "pacing"})

    def test_an_explicit_missing_config_is_an_error(self):
        code, report = self.check("--config", str(self.project / "missing.ts"))
        self.assertEqual(code, 1)
        self.assertIn("config file not found", report["findings"][0]["message"])

    def test_scene_plan_project_checks_assets_timing_and_chinese_pacing(self):
        (self.project / "artifacts").mkdir()
        (self.project / "public" / "audio").mkdir(parents=True)
        (self.project / "public" / "blender").mkdir(parents=True)
        (self.project / "public" / "blender" / "room.mp4").write_bytes(b"fake")
        wav = self.project / "public" / "audio" / "s1.wav"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=330:duration=2", str(wav)],
            check=True,
            capture_output=True,
        )
        (self.project / "VOICEOVER-SCRIPT.md").write_text(
            "## 01 开场\n重拾初心，有温度有力量有质量。\n",
            encoding="utf-8",
        )
        (self.project / "artifacts" / "scene_plan.json").write_text(
            json.dumps(
                {
                    "delivery_promise": "teacher_explainer",
                    "scenes": [
                        {
                            "id": "s1",
                            "type": "blender",
                            "start_sec": 0.0,
                            "end_sec": 1.0,
                            "shot_intent": "hook",
                            "visual": "public/blender/room.mp4",
                            "vo": "public/audio/s1.wav",
                        },
                        {
                            "id": "end",
                            "type": "end_card",
                            "start_sec": 1.0,
                            "end_sec": 4.0,
                            "shot_intent": "brand",
                            "visual": "brand",
                        },
                    ],
                }
            ),
            encoding="utf-8",
        )
        code, report = self.check("--skip-loudness")
        self.assertEqual(code, 1)
        self.assertEqual(report["template_type"], "scene_plan")
        self.assertEqual(report["scenes_timed"], 1)
        self.assertEqual(report["pacing_measured"], 1)
        errors = [f["message"] for f in report["findings"] if f["level"] == "error"]
        self.assertTrue(any("will be cut off" in m for m in errors), errors)
