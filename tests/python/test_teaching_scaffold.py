"""Tests for teaching_scaffold (Manim / VO explainer path)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "teaching_scaffold.py"


class TeachingScaffoldTests(unittest.TestCase):
    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(TOOL), *args],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )

    def test_from_vo_manim_next(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "lesson"
            project.mkdir()
            (project / "VOICEOVER-SCRIPT.md").write_text(
                "\n".join(
                    [
                        "# Lesson",
                        "",
                        "## Scene 1: Cache hit",
                        "",
                        "A cache hit returns the value without hitting the disk.",
                        "",
                        "## Scene 2: Cache miss",
                        "",
                        "A miss loads from disk and fills the cache for next time.",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            r = self._run("from-vo", "--project", str(project), "--force")
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            plan = json.loads((project / "artifacts" / "scene_plan.json").read_text(encoding="utf-8"))
            self.assertEqual(len(plan["scenes"]), 2)
            self.assertEqual(plan["scenes"][0]["id"], "s1")
            self.assertEqual(plan["scenes"][0]["type"], "teaching_beat")
            self.assertEqual(plan["delivery_promise"]["promise_type"], "data_explainer")
            sys.path.insert(0, str(ROOT))
            from lib.production.validate_artifacts import validate_scene_plan

            self.assertEqual(validate_scene_plan(plan), [])
            motion = (project / "MOTION.md").read_text(encoding="utf-8")
            self.assertIn("Duration_s:", motion)
            self.assertNotIn("Duration_s: TBD", motion)
            self.assertTrue((project / "public" / "audio" / "scenes" / "s1.txt").is_file())
            stubs = project / "public" / "manim" / "teaching_stubs.py"
            self.assertTrue(stubs.is_file())
            body = stubs.read_text(encoding="utf-8")
            self.assertIn("ToolkitScene", body)
            self.assertIn("class CacheHit", body)
            self.assertIn('Brand("default")', body)
            self.assertIn('B.c("textDark")', body)

            nxt = self._run("next", "--project", str(project), "--json")
            self.assertEqual(nxt.returncode, 0, nxt.stderr)
            payload = json.loads(nxt.stdout)
            self.assertGreaterEqual(len(payload["steps"]), 1)


if __name__ == "__main__":
    unittest.main()
