"""release_notes_brief contract."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.production.release_notes_brief import (  # noqa: E402
    empty_brief,
    scene_stub,
    validate_brief,
)


class ReleaseNotesBriefTest(unittest.TestCase):
    def test_valid_sample(self):
        path = ROOT / "examples" / "release-notes-brief" / "brief.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(validate_brief(data), [])

    def test_missing_target_for_click(self):
        data = empty_brief(release="1")
        data["scenes"].append(
            scene_stub("01", screen="room.x", action="click", target="", narration="Hi")
        )
        errs = validate_brief(data)
        self.assertTrue(any("target" in e for e in errs))

    def test_cli_check(self):
        r = subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools" / "release_notes_brief.py"),
                "check",
                "--brief",
                str(ROOT / "examples" / "release-notes-brief" / "brief.json"),
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_cli_init(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "b.json"
            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "release_notes_brief.py"),
                    "init",
                    "--out",
                    str(out),
                    "--release",
                    "99",
                    "--sample",
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(out.is_file())


if __name__ == "__main__":
    unittest.main()
