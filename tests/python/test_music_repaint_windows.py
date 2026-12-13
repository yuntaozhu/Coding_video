"""Unit tests for act-cut repaint window planning (no GPU)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.production.music_beats import repaint_windows  # noqa: E402


class RepaintWindowsTest(unittest.TestCase):
    def test_clamps_to_duration(self):
        wins = repaint_windows([1.0, 28.0], duration=30.0, window=2.0)
        self.assertEqual(wins[0]["start"], 0.0)
        self.assertEqual(wins[0]["end"], 3.0)
        self.assertEqual(wins[-1]["start"], 26.0)
        self.assertEqual(wins[-1]["end"], 30.0)

    def test_merges_overlapping(self):
        wins = repaint_windows([5.0, 6.0], duration=30.0, window=2.0)
        self.assertEqual(len(wins), 1)
        self.assertEqual(wins[0]["start"], 3.0)
        self.assertEqual(wins[0]["end"], 8.0)

    def test_empty_when_no_cuts(self):
        self.assertEqual(repaint_windows([], duration=30.0), [])
        self.assertEqual(repaint_windows([40.0], duration=30.0), [])


if __name__ == "__main__":
    unittest.main()
