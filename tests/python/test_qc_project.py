import json
import math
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


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
class LectureProjectTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.project = Path(directory.name)
        audio_dir = self.project / "public" / "audio" / "scenes"
        audio_dir.mkdir(parents=True)
        self.audio = audio_dir / "01_intro.mp3"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
             "-t", "2", "-q:a", "9", str(self.audio)],
            check=True,
            capture_output=True,
        )
        self.audio_duration = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(self.audio)],
            text=True,
        ).strip())
        self.captions = [
            {"text": "Hello", "startMs": 100, "endMs": 400},
            {"text": " world.", "startMs": 450, "endMs": 800},
        ]
        self.audio.with_suffix(".txt").write_text("Hello world.", encoding="utf-8")
        self.audio.with_suffix(".captions.json").write_text(json.dumps(self.captions), encoding="utf-8")
        self.video = self.project / "public" / "manim" / "diagram.mp4"
        self.video.parent.mkdir(parents=True)
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=64x36:r=30",
             "-t", "1.5", "-pix_fmt", "yuv420p", str(self.video)],
            check=True,
            capture_output=True,
        )
        self.video_duration = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(self.video)],
            text=True,
        ).strip())
        (self.video.with_suffix(".events.json")).write_text('[{"at":0.5,"what":"hit"}]', encoding="utf-8")
        cast = self.project / "cast"
        cast.mkdir()
        (cast / "presenter.json").write_text(json.dumps({"model": "not-fitted.blend"}), encoding="utf-8")
        self.lecture = self.project / "lecture.json"
        self.lecture_data = {
            "title": "Lecture",
            "presenter": {"cast": "cast/presenter.json"},
            "segments": [{
                "id": "01_intro",
                "heading": "Hello",
                "board": [{"at": "Hello", "pane": {"x": 0, "y": 0, "w": 64, "h": 36,
                                                     "title": "Diagram", "video": "manim/diagram.mp4",
                                                     "out": "world"}}],
            }],
        }
        self.write_lecture()
        self.timeline = self.project / "timeline.json"
        self.timeline_data = {
            "fps": 30,
            "segments": [{
                "id": "01_intro",
                "start": 0,
                "startFrame": 0,
                "dur": round(self.audio_duration, 3),
                "frames": math.ceil(self.audio_duration * 30),
                "words": [
                    {"w": "hello", "f": 3, "e": 12},
                    {"w": "world", "f": 14, "e": 24},
                ],
            }],
            "end": round(self.audio_duration + 1.2, 3),
            "totalFrames": round((self.audio_duration + 1.2) * 30),
            "videos": {"manim/diagram.mp4": math.floor(self.video_duration * 30)},
        }
        self.write_timeline()

    def write_lecture(self):
        self.lecture.write_text(json.dumps(self.lecture_data), encoding="utf-8")

    def write_timeline(self):
        self.timeline.write_text(json.dumps(self.timeline_data), encoding="utf-8")

    def check(self):
        result = subprocess.run(
            [sys.executable, str(TOOL), "--project", str(self.project), "--json", "--skip-loudness"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        return result.returncode, json.loads(result.stdout)

    def test_checks_lecture_timeline_captions_and_referenced_clip_events(self):
        code, report = self.check()
        self.assertEqual(code, 0, report["findings"])
        self.assertEqual(report["template_type"], "lecture")
        self.assertEqual(report["lecture_segments_checked"], 1)
        self.assertEqual(report["scenes_timed"], 1)
        self.assertEqual(report["audio_files_checked"], 1)
        self.assertTrue(any("optional fitted presenter model" in f["message"] for f in report["findings"]
                            if f["level"] == "warn"), report["findings"])

    def test_rejects_stale_timeline_words_and_missing_pane_media(self):
        self.timeline_data["segments"][0]["words"][0]["w"] = "stale"
        self.write_timeline()
        self.video.unlink()
        code, report = self.check()
        self.assertEqual(code, 1)
        errors = [f["message"] for f in report["findings"] if f["level"] == "error"]
        self.assertTrue(any("timeline words differ from captions" in message for message in errors), errors)
        self.assertTrue(any("referenced by 01_intro pane video" in message for message in errors), errors)

    def test_checks_manims_optional_event_sidecar_against_clip_duration(self):
        (self.video.with_suffix(".events.json")).write_text('[{"at":9,"what":"late hit"}]', encoding="utf-8")
        code, report = self.check()
        self.assertEqual(code, 1)
        errors = [f["message"] for f in report["findings"] if f["level"] == "error"]
        self.assertTrue(any("event at 9s exceeds the clip duration" in message for message in errors), errors)

    def test_checks_opening_voice_assets_and_timeline_metadata(self):
        opening_audio = self.audio.parent / "00_hook.mp3"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
             "-t", "1", "-q:a", "9", str(opening_audio)],
            check=True,
            capture_output=True,
        )
        opening_duration = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(opening_audio)],
            text=True,
        ).strip())
        opening_audio.with_suffix(".txt").write_text("Welcome.", encoding="utf-8")
        opening_audio.with_suffix(".captions.json").write_text(
            '[{"text":"Welcome.","startMs":100,"endMs":700}]',
            encoding="utf-8",
        )
        self.lecture_data["opening"] = {"voice": {"id": "00_hook", "at": 1}}
        self.write_lecture()
        segment = self.timeline_data["segments"][0]
        segment.update({"start": 9.5, "startFrame": 285, "words": [
            {"w": "hello", "f": 288, "e": 297},
            {"w": "world", "f": 299, "e": 309},
        ]})
        self.timeline_data.update({
            "roomFrames": 270,
            "end": round(9.5 + self.audio_duration + 1.2, 3),
            "totalFrames": round((9.5 + self.audio_duration + 1.2) * 30),
            "opening": {"fadeFrom": 28, "fadeFrames": 21, "voice": {
                "id": "00_hook", "at": 1, "startFrame": 30,
                "dur": round(opening_duration, 3), "frames": math.ceil(opening_duration * 30),
            }},
        })
        self.write_timeline()
        code, report = self.check()
        self.assertEqual(code, 0, report["findings"])
        self.assertEqual(report["audio_files_checked"], 2)

    def test_requires_segment_audio_and_captions_and_matches_script_text(self):
        audio_bytes = self.audio.read_bytes()
        captions_bytes = self.audio.with_suffix(".captions.json").read_bytes()
        self.audio.unlink()
        self.audio.with_suffix(".captions.json").unlink()
        code, report = self.check()
        self.assertEqual(code, 1)
        errors = [f["message"] for f in report["findings"] if f["level"] == "error"]
        self.assertTrue(any("required lecture audio not found" in message for message in errors), errors)
        self.assertTrue(any("required lecture captions not found" in message for message in errors), errors)

        self.audio.write_bytes(audio_bytes)
        self.audio.with_suffix(".captions.json").write_bytes(captions_bytes)
        self.audio.with_suffix(".txt").write_text("Goodbye world.", encoding="utf-8")
        code, report = self.check()
        self.assertEqual(code, 1)
        errors = [f["message"] for f in report["findings"] if f["level"] == "error"]
        self.assertTrue(any("captions differ from narration text" in message for message in errors), errors)
