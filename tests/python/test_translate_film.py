"""Translate-film locale pack tests (no TTS)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.production.translate_pack import (  # noqa: E402
    activate_locale,
    check_pack,
    init_pack,
    load_pack,
    locale_scenes_dir,
    refresh_scene_status,
    scenes_dir,
)


class TranslatePackTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = Path(self.tmp.name) / "proj"
        active = scenes_dir(self.project)
        active.mkdir(parents=True)
        (active / "01_hook.txt").write_text("Hello world.\n", encoding="utf-8")
        (active / "02_body.txt").write_text("We ship the cut.\n", encoding="utf-8")
        (self.project / "project.json").write_text(
            json.dumps({"name": "proj", "audio": {"voiceover": {"status": "absent"}}}),
            encoding="utf-8",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_init_copies_locales(self):
        pack = init_pack(self.project, target_lang="zh", source_lang="en")
        self.assertEqual(pack["target_lang"], "zh")
        self.assertTrue((locale_scenes_dir(self.project, "en") / "01_hook.txt").is_file())
        self.assertTrue((locale_scenes_dir(self.project, "zh") / "01_hook.txt").is_file())
        self.assertTrue(all(e["identical_to_source"] for e in pack["scenes"].values()))

    def test_check_fails_until_translated(self):
        pack = init_pack(self.project, target_lang="de")
        problems = check_pack(self.project, pack)
        self.assertTrue(problems)
        zh = locale_scenes_dir(self.project, "de")
        (zh / "01_hook.txt").write_text("Hallo Welt.\n", encoding="utf-8")
        (zh / "02_body.txt").write_text("Wir liefern den Schnitt.\n", encoding="utf-8")
        refresh_scene_status(self.project, pack)
        self.assertEqual([], check_pack(self.project, pack))
        self.assertEqual(pack["scenes"]["01_hook.txt"]["status"], "translated")

    def test_activate_swaps_active_scenes(self):
        pack = init_pack(self.project, target_lang="zh")
        zh = locale_scenes_dir(self.project, "zh")
        (zh / "01_hook.txt").write_text("你好世界。\n", encoding="utf-8")
        (zh / "02_body.txt").write_text("我们发出成片。\n", encoding="utf-8")
        (zh / "01_hook.mp3").write_bytes(b"ID3fake")
        (zh / "02_body.mp3").write_bytes(b"ID3fake")
        refresh_scene_status(self.project, pack)
        result = activate_locale(self.project, pack, lang="zh")
        self.assertEqual(result["active_lang"], "zh")
        self.assertIn("你好", (scenes_dir(self.project) / "01_hook.txt").read_text(encoding="utf-8"))
        # Source archive kept
        self.assertIn("Hello", (locale_scenes_dir(self.project, "en") / "01_hook.txt").read_text(encoding="utf-8"))
        pj = json.loads((self.project / "project.json").read_text(encoding="utf-8"))
        self.assertEqual(pj["audio"]["voiceover"]["locale"], "zh")


class TranslateFilmCliTest(unittest.TestCase):
    def test_init_status_check_via_cli(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "cli-proj"
            active = project / "public" / "audio" / "scenes"
            active.mkdir(parents=True)
            (active / "a.txt").write_text("One line.\n", encoding="utf-8")
            (project / "project.json").write_text('{"name":"cli-proj"}', encoding="utf-8")

            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "translate_film.py"),
                    "init",
                    "--project",
                    str(project),
                    "--lang",
                    "fr",
                    "--json",
                ],
                capture_output=True,
                text=True,
                cwd=str(ROOT),
                timeout=60,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            data = json.loads(r.stdout)
            self.assertEqual(data["target_lang"], "fr")

            r2 = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "translate_film.py"),
                    "check",
                    "--project",
                    str(project),
                    "--json",
                ],
                capture_output=True,
                text=True,
                cwd=str(ROOT),
                timeout=60,
            )
            self.assertEqual(r2.returncode, 1)
            self.assertFalse(json.loads(r2.stdout)["ok"])


if __name__ == "__main__":
    unittest.main()
