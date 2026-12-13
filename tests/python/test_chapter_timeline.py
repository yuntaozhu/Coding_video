"""chapter_timeline helpers for youtube-longform."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.production.chapter_timeline import (  # noqa: E402
    build_timeline,
    fmt_srt,
    fmt_ts,
    youtube_chapter_notes,
)


class ChapterTimelineTest(unittest.TestCase):
    def test_fmt_ts(self):
        self.assertEqual(fmt_ts(0), "0:00")
        self.assertEqual(fmt_ts(65), "1:05")
        self.assertEqual(fmt_ts(3661), "1:01:01")

    def test_fmt_srt(self):
        self.assertEqual(fmt_srt(1.5), "00:00:01,500")

    def test_example_scenes_group(self):
        scenes = json.loads(
            (ROOT / "templates" / "youtube-longform" / "scenes.json").read_text(encoding="utf-8")
        )["scenes"]
        # Copy so mutation does not dirty the fixture file in memory for other tests
        scenes = [dict(s) for s in scenes]
        chapters, total = build_timeline(scenes, {}, fps=30)
        titles = [c["title"] for c in chapters]
        self.assertEqual(
            titles,
            [
                "Intro",
                "Time Is Distance",
                "Why Four Satellites",
                "Einstein's Correction",
                "Recap",
            ],
        )
        self.assertEqual(chapters[0]["start"], 0.0)
        self.assertGreater(total, 60)
        notes = youtube_chapter_notes(chapters)
        # Example is short; YouTube rules warn under 10s chapters is expected on estimate-only
        self.assertIsInstance(notes, list)

    def test_youtube_notes_count(self):
        notes = youtube_chapter_notes(
            [{"index": 1, "title": "A", "duration": 5.0}, {"index": 2, "title": "B", "duration": 12.0}]
        )
        self.assertTrue(any("at least 3" in n for n in notes))
        self.assertTrue(any("A" in n for n in notes))


if __name__ == "__main__":
    unittest.main()
