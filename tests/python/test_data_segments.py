"""data_segments: metric JSON, narration number check, refresh, CLI."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.production.data_segments import (  # noqa: E402
    check_all,
    index_payload,
    lines_needing_revoice,
    load_metrics_dir,
    metric_stub,
    parse_refresh_payload,
    refresh_from_values,
    spoken_forms_match,
)


class DataSegmentsLibTest(unittest.TestCase):
    def test_spoken_match_digit_and_spoken(self):
        m = metric_stub("nps", label="NPS", value=72, spoken="72")
        self.assertTrue(spoken_forms_match("NPS landed at 72 this month.", m))
        self.assertFalse(spoken_forms_match("NPS landed at 68 this month.", m))

    def test_spoken_match_percent(self):
        m = metric_stub("act", label="A", value=41, unit="%", spoken="41 %")
        self.assertTrue(spoken_forms_match("Activation is 41 percent.", m))

    def test_check_and_revoice(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            narr = root / "public" / "audio" / "a.txt"
            narr.parent.mkdir(parents=True)
            narr.write_text("Revenue hit 12 million.", encoding="utf-8")
            metrics = root / "artifacts" / "metrics"
            metrics.mkdir(parents=True)
            stub = metric_stub(
                "rev",
                label="Revenue",
                value=12,
                spoken="12",
            )
            stub["narration_files"] = ["public/audio/a.txt"]
            (metrics / "rev.json").write_text(
                json.dumps(stub, indent=2) + "\n", encoding="utf-8"
            )
            report = check_all(root, metrics)
            self.assertTrue(report["ok"])

            stub["value"] = 15
            stub["spoken"] = "15"
            (metrics / "rev.json").write_text(
                json.dumps(stub, indent=2) + "\n", encoding="utf-8"
            )
            report2 = check_all(root, metrics)
            self.assertFalse(report2["ok"])
            rows = lines_needing_revoice(root, metrics)
            self.assertEqual(rows[0]["file"], "public/audio/a.txt")

    def test_refresh_and_index(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            stub = metric_stub("nps", label="NPS", value=70)
            stub["zoom"] = {"monthly": True, "quarterly": False}
            (folder / "nps.json").write_text(json.dumps(stub) + "\n", encoding="utf-8")
            updated = refresh_from_values(folder, parse_refresh_payload('{"nps": 80}'), checked="2026-12-13")
            self.assertEqual(updated, ["nps"])
            metrics = load_metrics_dir(folder)
            self.assertEqual(metrics[0]["value"], 80)
            self.assertEqual(metrics[0]["checked"], "2026-12-13")
            monthly = index_payload(metrics, zoom="monthly")
            quarterly = index_payload(metrics, zoom="quarterly")
            self.assertEqual(len(monthly["metrics"]), 1)
            self.assertEqual(len(quarterly["metrics"]), 0)


class DataSegmentsCliTest(unittest.TestCase):
    def test_cli_example_check(self):
        example = ROOT / "examples" / "data-segments"
        r = subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools" / "data_segments.py"),
                "check",
                "--project",
                str(example),
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)

    def test_cli_refresh_then_revoice(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            narr = root / "scenes" / "line.txt"
            narr.parent.mkdir(parents=True)
            narr.write_text("Score is 10.", encoding="utf-8")
            metrics = root / "artifacts" / "metrics"
            metrics.mkdir(parents=True)
            stub = metric_stub("score", label="Score", value=10, spoken="10")
            stub["narration_files"] = ["scenes/line.txt"]
            (metrics / "score.json").write_text(json.dumps(stub) + "\n", encoding="utf-8")
            refresh = root / "new.json"
            refresh.write_text('{"score": 11}', encoding="utf-8")
            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "data_segments.py"),
                    "refresh",
                    "--project",
                    str(root),
                    "--from",
                    str(refresh),
                    "--today",
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            r2 = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "data_segments.py"),
                    "list-revoice",
                    "--project",
                    str(root),
                    "--json",
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(r2.returncode, 1, r2.stdout)
            rows = json.loads(r2.stdout)
            self.assertEqual(rows[0]["metric"], "score")


if __name__ == "__main__":
    unittest.main()
