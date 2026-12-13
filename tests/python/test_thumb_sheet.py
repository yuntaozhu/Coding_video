"""thumb_sheet: luminance sink check + mock search page."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.production.thumb_sheet import (  # noqa: E402
    PAGE_DARK,
    PAGE_LIGHT,
    build_sheet,
    list_neighbour_images,
    measure_candidate,
)


def _solid(path: Path, rgb: tuple[int, int, int], size=(640, 360)) -> None:
    from PIL import Image

    Image.new("RGB", size, rgb).save(path)


class ThumbSheetLibTest(unittest.TestCase):
    def test_dark_thumb_sinks_on_dark_page(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "dark.png"
            _solid(p, (20, 20, 24))
            dark = measure_candidate(p, page_hex=PAGE_DARK)
            light = measure_candidate(p, page_hex=PAGE_LIGHT)
            self.assertTrue(dark["sinks"])
            self.assertFalse(light["sinks"])

    def test_build_sheet_and_cli(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cand = root / "cand.png"
            nb = root / "nb"
            nb.mkdir()
            _solid(cand, (250, 200, 40))
            _solid(nb / "a.png", (40, 40, 80))
            _solid(nb / "b.png", (180, 60, 60))
            out = root / "sheet.png"
            report = build_sheet(
                [("cand", cand)],
                list_neighbour_images(nb),
                title="What it costs",
                query="agent video",
                out=out,
            )
            self.assertTrue(out.is_file())
            self.assertEqual(len(report["neighbours"]), 2)

            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "thumb_sheet.py"),
                    "--candidate",
                    str(cand),
                    "--title",
                    "What it costs",
                    "--neighbours",
                    str(nb),
                    "--out",
                    str(out),
                    "--json",
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            data = json.loads(r.stdout)
            self.assertIn("candidates", data)


if __name__ == "__main__":
    unittest.main()
