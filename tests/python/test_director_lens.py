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

    def test_adhoc_from_notes(self) -> None:
        from lib.scripting.director_lens import load_director_lens, write_adhoc_lens

        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "film"
            project.mkdir()
            (project / "project.json").write_text(
                json.dumps({"name": "film"}), encoding="utf-8"
            )
            notes = project / "artifacts" / "ref_look_notes.md"
            notes.parent.mkdir(parents=True)
            notes.write_text(
                "\n".join(
                    [
                        "# Look",
                        "",
                        "1. **One world**: shared lighting",
                        "2. **Warm key**: golden hour",
                        "3. Dense props",
                    ]
                ),
                encoding="utf-8",
            )
            paths = write_adhoc_lens(
                project,
                notes_path=Path("artifacts/ref_look_notes.md"),
                lens_id="qiqi_warm_look",
                label="Qiqi warm courtyard look",
            )
            self.assertTrue(paths[0].is_file())
            loaded = load_director_lens(project)
            assert loaded is not None
            self.assertEqual(loaded["id"], "qiqi_warm_look")
            self.assertTrue(loaded.get("adhoc"))
            self.assertIn("One world", (loaded.get("params") or {}).get("one_line", ""))
            pj = json.loads((project / "project.json").read_text(encoding="utf-8"))
            self.assertEqual(pj.get("director_lens"), "qiqi_warm_look")

    def test_apply_lens_stubs_only(self) -> None:
        from lib.scripting.director_lens import apply_lens_to_stubs, write_director_lens
        from lib.scripting.dramatron import save_shot_list, shot_is_stub

        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "film"
            project.mkdir()
            (project / "project.json").write_text(
                json.dumps({"name": "film", "phase": "planning"}),
                encoding="utf-8",
            )
            write_director_lens(project, "kubrick")
            stub = {
                "id": "SH-001",
                "size_angle_lens": "MS, eye-level, 35-50mm (stub: refine with shot-director)",
                "move": "hold",
                "holds": "scale reference + screen direction TBD",
                "beat_purpose": "Plant reveal",
                "engine_hint": "undecided",
                "dur_s": 8.0,
            }
            sealed = {
                "id": "SH-002",
                "size_angle_lens": "CU, 40mm",
                "move": "slow push-in",
                "holds": "locked with sealed move",
                "beat_purpose": "Face",
                "engine_hint": "remotion",
                "dur_s": 6.0,
            }
            self.assertTrue(shot_is_stub(stub))
            self.assertFalse(shot_is_stub(sealed))
            save_shot_list(project, [stub, sealed], title="T", logline="L")

            (project / "MOTION.md").write_text(
                "\n".join(
                    [
                        "# MOTION",
                        "",
                        "## SH-001: Desk",
                        "",
                        "- Purpose: Plant reveal",
                        "- Size, angle, lens: MS stub",
                        "- Move: hold",
                        "- Holds: TBD",
                        "- Duration_s: 8",
                        "",
                        "## SH-002: Face",
                        "",
                        "- Purpose: Face",
                        "- Size, angle, lens: CU, 40mm",
                        "- Move: slow push-in",
                        "- Holds: locked",
                        "- Duration_s: 6",
                        "",
                    ]
                ),
                encoding="utf-8",
            )

            report = apply_lens_to_stubs(project, title="T", logline="L")
            self.assertTrue(report["ok"], report)
            self.assertEqual(report["updated"], ["SH-001"])
            self.assertEqual(report["skipped"], ["SH-002"])
            self.assertTrue((report.get("motion_sync") or {}).get("ok"))
            self.assertIn("SH-001", (report.get("motion_sync") or {}).get("synced") or [])

            shots = json.loads(
                (project / "artifacts" / "dramatron" / "shot_list.json").read_text(
                    encoding="utf-8"
                )
            )["shots"]
            by_id = {s["id"]: s for s in shots}
            self.assertNotIn("stub: refine", by_id["SH-001"]["size_angle_lens"].lower())
            self.assertEqual(by_id["SH-001"].get("director_lens"), "kubrick")
            self.assertEqual(by_id["SH-002"]["move"], "slow push-in")
            motion = (project / "MOTION.md").read_text(encoding="utf-8")
            self.assertIn(by_id["SH-001"]["move"], motion)
            self.assertIn("slow push-in", motion)  # SH-002 untouched
            pj = json.loads((project / "project.json").read_text(encoding="utf-8"))
            self.assertEqual(pj.get("director_lens"), "kubrick")


if __name__ == "__main__":
    unittest.main()
