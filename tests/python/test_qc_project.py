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


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
class HowtoProjectTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.project = Path(directory.name)
        (self.project / "src" / "howto").mkdir(parents=True)
        (self.project / "src" / "howto" / "types.ts").write_text("", encoding="utf-8")
        (self.project / "src" / "howto" / "timeline.ts").write_text("", encoding="utf-8")
        self.episode = self.project / "src" / "episode.ts"
        self.episode.write_text(
            "export const EPISODE: Episode = { music: { file: 'audio/music/bed.mp3' }, "
            "scenes: [{ id: 'intro', kind: 'command' }] }; "
            "export const EPISODES: Episode[] = [EPISODE];",
            encoding="utf-8",
        )
        (self.project / "public" / "audio" / "music").mkdir(parents=True)
        (self.project / "public" / "audio" / "music" / "bed.mp3").write_bytes(b"fixture")
        self.scenes = self.project / "public" / "audio" / "scenes"
        self.scenes.mkdir(parents=True)
        self.audio = self.scenes / "01a_intro.mp3"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
             "-t", "1.0", "-q:a", "9", str(self.audio)],
            check=True,
            capture_output=True,
        )
        duration = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(self.audio)],
            text=True,
        ).strip())
        self.words = [
            {"text": "Hello", "startMs": 100, "endMs": 400},
            {"text": " world.", "startMs": 450, "endMs": 850},
        ]
        self.audio.with_suffix(".txt").write_text("Hello world.", encoding="utf-8")
        self.audio.with_suffix(".captions.json").write_text(json.dumps(self.words), encoding="utf-8")
        phrase_frames = round(duration * 30)
        self.timing = self.project / "src" / "timing.json"
        self.timing.write_text(
            json.dumps({
                "fps": 30,
                "scenes": {
                    "intro": {
                        "frames": 18 + phrase_frames + 30,
                        "phrases": [{
                            "file": "01a_intro",
                            "at": 18,
                            "frames": phrase_frames,
                            "words": self.words,
                        }],
                    },
                },
            }),
            encoding="utf-8",
        )

    def check(self, *args):
        result = subprocess.run(
            [sys.executable, str(TOOL), "--project", str(self.project), "--json", "--skip-loudness", *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        return result.returncode, json.loads(result.stdout)

    def test_checks_howto_phrases_timing_captions_and_scenes(self):
        code, report = self.check()
        self.assertEqual(code, 0, report["findings"])
        self.assertEqual(report["template_type"], "howto")
        self.assertEqual(report["howto_phrases_checked"], 1)
        self.assertEqual(report["scenes_timed"], 1)
        self.assertEqual(report["timing_files_checked"], 2)

    def test_phrase_timing_must_follow_filename_order(self):
        data = json.loads(self.timing.read_text(encoding="utf-8"))
        scene = data["scenes"]["intro"]
        first = scene["phrases"][0]
        phrase_frames = first["frames"]
        second_audio = self.scenes / "01b_intro.mp3"
        shutil.copyfile(self.audio, second_audio)
        second_audio.with_suffix(".txt").write_text("Hello world.", encoding="utf-8")
        second_audio.with_suffix(".captions.json").write_text(json.dumps(self.words), encoding="utf-8")
        second = {**first, "file": "01b_intro"}
        second["at"] = 18
        first["at"] = 18 + phrase_frames + 12
        scene["phrases"] = [second, first]
        scene["frames"] = first["at"] + phrase_frames + 30
        self.timing.write_text(json.dumps(data), encoding="utf-8")
        code, report = self.check()
        self.assertEqual(code, 1)
        self.assertTrue(
            any("phrases are not in filename order" in finding["message"] for finding in report["findings"]),
            report["findings"],
        )

    def test_checks_each_multi_episode_audio_and_timing_group(self):
        phrase_frames = self.timing.read_text(encoding="utf-8")
        phrase_frames = json.loads(phrase_frames)["scenes"]["intro"]["phrases"][0]["frames"]
        self.episode.write_text(
            "const EP1: Episode = { id: 'ep1', scenes: [{ id: 'one', kind: 'command' }] }; "
            "const EP2: Episode = { id: 'ep2', scenes: [{ id: 'two', kind: 'command' }] }; "
            "export const EPISODES: Episode[] = [EP1, EP2];",
            encoding="utf-8",
        )
        timing_episodes = {}
        for episode_id, scene_id in (("ep1", "one"), ("ep2", "two")):
            folder = self.scenes / episode_id
            folder.mkdir()
            phrase_audio = folder / f"01a_{scene_id}.mp3"
            shutil.copyfile(self.audio, phrase_audio)
            phrase_audio.with_suffix(".txt").write_text("Hello world.", encoding="utf-8")
            phrase_audio.with_suffix(".captions.json").write_text(json.dumps(self.words), encoding="utf-8")
            timing_episodes[episode_id] = {"scenes": {
                scene_id: {
                    "frames": 18 + phrase_frames + 30,
                    "phrases": [{
                        "file": f"01a_{scene_id}",
                        "at": 18,
                        "frames": phrase_frames,
                        "words": self.words,
                    }],
                },
            }}
        self.audio.unlink()
        self.audio.with_suffix(".txt").unlink()
        self.audio.with_suffix(".captions.json").unlink()
        self.timing.write_text(
            json.dumps({"fps": 30, "scenes": {}, "episodes": timing_episodes}),
            encoding="utf-8",
        )
        code, report = self.check()
        self.assertEqual(code, 0, report["findings"])
        self.assertEqual(report["howto_phrases_checked"], 2)
        self.assertEqual(report["scenes_timed"], 2)

    def test_missing_phrase_audio_captions_and_referenced_asset_are_errors(self):
        self.audio.unlink()
        self.audio.with_suffix(".captions.json").unlink()
        (self.project / "public" / "audio" / "music" / "bed.mp3").unlink()
        code, report = self.check()
        self.assertEqual(code, 1)
        errors = [f["message"] for f in report["findings"] if f["level"] == "error"]
        self.assertTrue(any("required phrase audio not found" in message for message in errors), errors)
        self.assertTrue(any("required phrase captions not found" in message for message in errors), errors)
        self.assertTrue(any("bed.mp3" in message for message in errors), errors)

    def test_missing_script_and_fallback_font_are_warnings(self):
        self.audio.with_suffix(".txt").unlink()
        (self.project / "src" / "howto" / "theme.ts").write_text(
            "staticFile('fonts/inter/Inter-Regular.woff2')",
            encoding="utf-8",
        )
        code, report = self.check()
        self.assertEqual(code, 0)
        warnings = [f["message"] for f in report["findings"] if f["level"] == "warn"]
        self.assertTrue(any("narration text missing" in message for message in warnings), warnings)
        self.assertTrue(any("Inter-Regular.woff2" in message for message in warnings), warnings)

    def test_rejects_scene_or_caption_timing_drift(self):
        self.episode.write_text(
            "export const EPISODE: Episode = { music: { file: 'audio/music/bed.mp3' }, "
            "scenes: [{ id: 'other', kind: 'command' }] }; "
            "export const EPISODES: Episode[] = [EPISODE];",
            encoding="utf-8",
        )
        data = json.loads(self.timing.read_text(encoding="utf-8"))
        data["scenes"]["intro"]["phrases"][0]["words"][0]["text"] = "stale"
        self.timing.write_text(json.dumps(data), encoding="utf-8")
        code, report = self.check()
        self.assertEqual(code, 1)
        errors = [f["message"] for f in report["findings"] if f["level"] == "error"]
        self.assertTrue(any("episode scene has no timing entry" in message for message in errors), errors)
        self.assertTrue(any("captions differ from src/timing.json" in message for message in errors), errors)
