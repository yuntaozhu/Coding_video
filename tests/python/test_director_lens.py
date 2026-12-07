"""Tests for director lens catalog + dramatron set-lens."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "dramatron_scaffold.py"


class DirectorLensTests(unittest.TestCase):
    def test_resolve_and_write(self) -> None:
        from lib.scripting.director_lens import (
            list_lenses,
            load_director_lens,
            resolve_lens_id,
            write_director_lens,
        )

        self.assertEqual(resolve_lens_id("王家卫"), "wong_kar_wai")
        self.assertEqual(resolve_lens_id("Hitchcock"), "hitchcock")
        with self.assertRaises(KeyError):
            resolve_lens_id("not-a-director")

        rows = list_lenses()
        self.assertEqual(len(rows), 20)
        self.assertTrue(any(r["id"] == "kubrick" for r in rows))

        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "film"
            project.mkdir()
            paths = write_director_lens(project, "王家卫")
            self.assertEqual(len(paths), 2)
            self.assertTrue(paths[0].is_file())
            self.assertTrue(paths[1].is_file())
            loaded = load_director_lens(project)
            assert loaded is not None
            self.assertEqual(loaded["id"], "wong_kar_wai")
            self.assertIn("wong_kar_wai", paths[0].read_text(encoding="utf-8"))
            self.assertIn("shot_craft_hints", loaded)
            # Kubrick module should expose lens kit when installed
            write_director_lens(project, "kubrick")
            loaded_k = load_director_lens(project)
            assert loaded_k is not None
            params = loaded_k.get("params") or {}
            if loaded_k.get("module_present"):
                self.assertIn(18, params.get("lens_kit_mm") or [])
                self.assertTrue((loaded_k.get("shot_craft_hints") or {}).get("move"))

    def test_cli_list_and_set(self) -> None:
        listed = subprocess.run(
            [sys.executable, str(TOOL), "list-lenses", "--json"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        self.assertEqual(listed.returncode, 0, listed.stderr or "")
        payload = json.loads(listed.stdout or "{}")
        self.assertGreaterEqual(len(payload.get("lenses") or []), 20)

        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "film"
            project.mkdir()
            r = subprocess.run(
                [
                    sys.executable,
                    str(TOOL),
                    "set-lens",
                    "--project",
                    str(project),
                    "--lens",
                    "kubrick",
                    "--no-refresh",
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            self.assertEqual(r.returncode, 0, (r.stderr or "") + (r.stdout or ""))
            lens = project / "artifacts" / "engines" / "DIRECTOR_LENS.md"
            jpath = project / "artifacts" / "engines" / "director_lens.json"
            self.assertTrue(lens.is_file())
            self.assertTrue(jpath.is_file())
            self.assertIn("kubrick", lens.read_text(encoding="utf-8"))

            hints = subprocess.run(
                [
                    sys.executable,
                    str(TOOL),
                    "lens-hints",
                    "--project",
                    str(project),
                    "--json",
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            self.assertEqual(hints.returncode, 0, hints.stderr or "")
            hpayload = json.loads(hints.stdout or "{}")
            self.assertTrue(hpayload.get("ok"))
            self.assertEqual(hpayload.get("id"), "kubrick")


if __name__ == "__main__":
    unittest.main()
