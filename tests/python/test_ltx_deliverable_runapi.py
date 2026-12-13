"""LTX deliverable checks + RunAPI helpers (no network)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.ltx.deliverable import verify_video_file  # noqa: E402
from lib.ltx import runapi  # noqa: E402


class DeliverableTest(unittest.TestCase):
    def test_missing_file(self):
        r = verify_video_file("/no/such/clip.mp4")
        self.assertFalse(r["ok"])
        self.assertIn("missing", r["errors"][0])

    def test_tiny_file_fails(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.mp4"
            p.write_bytes(b"tiny")
            r = verify_video_file(p, min_bytes=1024)
            self.assertFalse(r["ok"])


class RunapiHelpersTest(unittest.TestCase):
    def test_resolve_model(self):
        self.assertEqual(
            runapi.resolve_model("text_to_video", "fast"),
            "ltx-2.5-fast-text-to-video",
        )
        with self.assertRaises(ValueError):
            runapi.resolve_model("audio_to_video", "pro")

    def test_api_key_empty(self):
        self.assertIsNone(runapi.api_key({}))

    def test_first_video_url(self):
        url = runapi.first_video_url({"videos": [{"url": "https://x/a.mp4"}]})
        self.assertEqual(url, "https://x/a.mp4")

    def test_resume_skips_create(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "o.mp4"
            task = Path(td) / "o.mp4.task.json"
            task.write_text(json.dumps({"id": "tsk_1", "status": "processing"}), encoding="utf-8")

            completed = {
                "id": "tsk_1",
                "status": "completed",
                "videos": [{"url": "https://file.example/v.mp4"}],
                "usage": {"cost": 0.07},
            }

            def fake_get(url, **kwargs):
                r = mock.Mock()
                r.status_code = 200
                r.json.return_value = completed
                r.raise_for_status = mock.Mock()
                r.iter_content = lambda chunk_size: [b"\x00" * 2048]
                # For download stream context manager
                r.__enter__ = lambda self: self
                r.__exit__ = lambda *a: None
                return r

            with mock.patch.object(runapi, "api_key", return_value="k"):
                with mock.patch.object(runapi.requests, "get", side_effect=fake_get):
                    with mock.patch.object(runapi.requests, "post") as post:
                        with mock.patch.object(
                            runapi,
                            "verify_video_file",
                            return_value={"ok": True, "errors": [], "bytes": 2048},
                        ):
                            result = runapi.run_and_download(
                                "text_to_video",
                                {"model": "ltx-2.5-fast-text-to-video", "prompt": "x"},
                                out,
                                task_json=task,
                            )
                        post.assert_not_called()
            self.assertEqual(result["task_id"], "tsk_1")
            self.assertTrue(out.is_file())


class LtxRunapiCliTest(unittest.TestCase):
    def test_dry_run_no_key(self):
        import subprocess

        r = subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools" / "ltx_runapi.py"),
                "t2v",
                "--output",
                "out.mp4",
                "--dry-run",
                "--json",
                "--prompt",
                "mist over water",
            ],
            capture_output=True,
            text=True,
            cwd=str(ROOT),
            env={**__import__("os").environ, "RUNAPI_API_KEY": ""},
            timeout=60,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertEqual(data["operation"], "text_to_video")


if __name__ == "__main__":
    unittest.main()
