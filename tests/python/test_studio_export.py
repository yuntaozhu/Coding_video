"""YouTube Studio CSV parse (impressions / CTR by traffic source)."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.production.studio_export import format_studio_report, parse_studio_export  # noqa: E402

SAMPLE = """\
Table data exported from YouTube Studio
Video title,Video ID,Traffic source,Impressions,Impressions click-through rate,Views
What it costs,abc123,Browse features,"1,200",4.5,54
What it costs,abc123,YouTube search,800,6.2,50
What it costs,abc123,Suggested videos,400,2.1,8
Other video,xyz999,Browse features,100,3.0,3
"""


class StudioExportTest(unittest.TestCase):
    def test_parse_groups_by_video(self):
        data = parse_studio_export(SAMPLE)
        self.assertEqual(data["video_count"], 2)
        first = next(v for v in data["videos"] if v["videoId"] == "abc123")
        self.assertEqual(first["impressions_total"], 2400)
        sources = {s["traffic_source"]: s for s in first["sources"]}
        self.assertEqual(sources["YouTube search"]["ctr"], 6.2)

    def test_cli_studio_export(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "studio.csv"
            path.write_text(SAMPLE, encoding="utf-8")
            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "youtube_stats.py"),
                    "--studio-export",
                    str(path),
                    "--json",
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("abc123", r.stdout)
            text = format_studio_report(parse_studio_export(SAMPLE))
            self.assertIn("impressions total", text)


if __name__ == "__main__":
    unittest.main()
