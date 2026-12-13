"""thumbnail_compose: phrase + logo over a frame."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.production.thumbnail_compose import compose_thumbnail  # noqa: E402


class ThumbnailComposeTest(unittest.TestCase):
    def test_compose_writes_1280x720(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            frame = root / "frame.png"
            logo = root / "mark.png"
            out = root / "thumb.png"
            Image.new("RGB", (1920, 1080), (40, 80, 120)).save(frame)
            Image.new("RGBA", (200, 200), (255, 200, 0, 255)).save(logo)
            report = compose_thumbnail(
                frame,
                phrase="WHAT IT COSTS",
                out=out,
                logo=logo,
            )
            self.assertTrue(out.is_file())
            with Image.open(out) as im:
                self.assertEqual(im.size, (1280, 720))
            self.assertEqual(report["phrase"], "WHAT IT COSTS")

            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "thumbnail_compose.py"),
                    "compose",
                    "--frame",
                    str(frame),
                    "--phrase",
                    "SCREEN SHARE",
                    "--out",
                    str(root / "cli.png"),
                    "--json",
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            data = json.loads(r.stdout)
            self.assertEqual(data["size"], [1280, 720])


if __name__ == "__main__":
    unittest.main()
