import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from qc import consolidate_region_motion_stops  # noqa: E402

MOVING = 'mandelbrot=s=160x180:r=10'


def make(path: Path, left: str, seconds: int):
    """Two halves side by side: the right always moves, the left is `left` (a filter chain)."""
    subprocess.run(['ffmpeg', '-v', 'error', '-y',
                    '-f', 'lavfi', '-i', left,
                    '-f', 'lavfi', '-i', f'{MOVING},trim=duration={seconds}',
                    '-f', 'lavfi', '-i', f'sine=f=440:d={seconds}',
                    '-filter_complex', '[0][1]hstack', '-t', str(seconds), '-c:v', 'libx264', '-c:a', 'aac',
                    str(path)], check=True)


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg required')
class MotionStopTests(unittest.TestCase):
    def motion_stops(self, video):
        result = subprocess.run([sys.executable, str(ROOT / 'tools/qc.py'), '--render', str(video), '--json'],
                                capture_output=True, encoding='utf-8', timeout=120)
        report = json.loads(result.stdout)
        return [i for i in report['findings'] if i.get('kind') == 'motion_stop']

    def test_a_clip_that_runs_out_and_freezes_is_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            video = Path(d) / 'freeze.mp4'
            make(video, f'{MOVING},trim=duration=6,tpad=stop_mode=clone:stop_duration=8', 14)
            stops = self.motion_stops(video)
            # Left half covers several grid cells; each region reports its own hold.
            self.assertGreaterEqual(len(stops), 1)
            for stop in stops:
                self.assertAlmostEqual(stop['start'], 6, delta=0.5)
                self.assertGreaterEqual(stop['end'] - stop['start'], 2.0)

    def test_motion_that_keeps_going_is_not_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            video = Path(d) / 'moving.mp4'
            make(video, f'{MOVING},trim=duration=14', 14)
            self.assertEqual(self.motion_stops(video), [])

    def test_a_region_that_never_moved_is_not_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            video = Path(d) / 'static.mp4'
            make(video, 'color=c=navy:s=160x180:r=10:d=14', 14)
            self.assertEqual(self.motion_stops(video), [])


class RegionConsolidateTests(unittest.TestCase):
    def test_staggered_short_holds_do_not_union_into_one_long_warning(self):
        # Slide lines that refresh every ~2s across six regions used to merge into ~14s.
        stops = [
            (0.0, 1.9, 0),
            (2.0, 3.9, 1),
            (4.0, 5.9, 2),
            (6.0, 7.9, 3),
            (8.0, 9.9, 4),
            (10.0, 11.9, 5),
        ]
        findings = consolidate_region_motion_stops(stops, rg_r=3, rg_c=4, min_seconds=2.0)
        self.assertEqual(findings, [])

    def test_one_region_past_limit_keeps_its_own_duration(self):
        stops = [
            (0.0, 1.5, 0),
            (1.0, 5.0, 4),  # 4s in one region
            (2.0, 3.5, 1),
        ]
        findings = consolidate_region_motion_stops(stops, rg_r=3, rg_c=4, min_seconds=2.0)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["duration"], 4.0)
        self.assertEqual(findings[0]["region"], 4)

    def test_same_region_adjacent_spans_join(self):
        stops = [(1.0, 2.5, 2), (2.6, 4.0, 2)]
        findings = consolidate_region_motion_stops(
            stops, rg_r=3, rg_c=4, min_seconds=2.0, join_gap=0.25
        )
        self.assertEqual(len(findings), 1)
        self.assertAlmostEqual(findings[0]["duration"], 3.0)


if __name__ == '__main__':
    unittest.main()
