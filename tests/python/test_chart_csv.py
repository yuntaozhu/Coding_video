"""chart_csv → Remotion DataChart JSON."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.production.chart_csv import convert, load_table  # noqa: E402


class ChartCsvTest(unittest.TestCase):
    def test_two_column_line_dates(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "s.csv"
            path.write_text("date,value\n2026-01-01,10\n2026-01-03,30\n2026-01-02,20\n", encoding="utf-8")
            table = load_table(path)
            self.assertTrue(table["date_axis"])
            self.assertEqual(table["periods"], ["2026-01-01", "2026-01-02", "2026-01-03"])
            payload = convert(path, kind="line")
            self.assertEqual(payload["kind"], "line")
            self.assertEqual([p["y"] for p in payload["points"]], [10, 20, 30])
            self.assertEqual(payload["xTicks"][0]["label"], "2026-01-01")

    def test_bars_and_multi_series(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "m.csv"
            path.write_text(
                "period,series,value\nJan,A,1\nJan,B,2\nFeb,A,3\nFeb,B,4\n",
                encoding="utf-8",
            )
            line = convert(path, kind="line")
            self.assertEqual(len(line["series"]), 2)
            bars = convert(path, kind="bars", series_index=1)
            self.assertEqual(bars["seriesName"], "B")
            self.assertEqual(bars["bars"][0]["value"], 2)

    def test_cli(self):
        sample = ROOT / "examples" / "data-chart-stars" / "data" / "sample_months.csv"
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "bars.json"
            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "chart_csv.py"),
                    "--input",
                    str(sample),
                    "--kind",
                    "bars",
                    "--out",
                    str(out),
                ],
                capture_output=True,
                text=True,
                cwd=str(ROOT),
                timeout=60,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["kind"], "bars")
            self.assertEqual(data["bars"][2]["label"], "Mar")
            self.assertEqual(data["bars"][2]["value"], 512)


if __name__ == "__main__":
    unittest.main()
