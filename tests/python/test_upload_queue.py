"""upload_queue + tutorial_batch tests."""
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.production.upload_queue import (  # noqa: E402
    add_item,
    empty_queue,
    mark_item,
    next_item,
    plan_publish_times,
    summary,
    youtube_upload_argv,
)


class UploadQueueTest(unittest.TestCase):
    def test_plan_spreads_across_days(self):
        q = empty_queue(quota_per_day=2)
        for i in range(5):
            add_item(q, title=f"T{i}", video=f"out/{i}.mp4", item_id=f"t{i}")
        planned = plan_publish_times(q, start=date(2026, 12, 15), hour=15, per_day=2)
        self.assertEqual(len(planned), 5)
        days = {p["publish_at"][:10] for p in planned}
        self.assertEqual(days, {"2026-12-15", "2026-12-16", "2026-12-17"})
        self.assertEqual(summary(q)["counts"]["scheduled"], 5)

    def test_next_and_mark(self):
        q = empty_queue()
        add_item(q, title="A", video="a.mp4", item_id="a")
        add_item(q, title="B", video="b.mp4", item_id="b")
        plan_publish_times(q, start=date(2026, 1, 1), per_day=6)
        nxt = next_item(q)
        self.assertEqual(nxt["id"], "a")
        mark_item(q, "a", status="uploaded", video_id="vid1")
        nxt2 = next_item(q)
        self.assertEqual(nxt2["id"], "b")
        argv = youtube_upload_argv(nxt2, dry_run=True)
        self.assertIn("--publish-at", argv)
        self.assertIn("--dry-run", argv)

    def test_cli_init_plan(self):
        with tempfile.TemporaryDirectory() as td:
            queue = Path(td) / "q.json"
            video = Path(td) / "v.mp4"
            video.write_bytes(b"x")
            r = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "upload_queue.py"), "init", "--queue", str(queue)],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "upload_queue.py"),
                    "add",
                    "--queue",
                    str(queue),
                    "--title",
                    "Hello",
                    "--video",
                    str(video),
                    "--id",
                    "h1",
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "upload_queue.py"),
                    "plan",
                    "--queue",
                    str(queue),
                    "--start",
                    "2026-12-20",
                    "--per-day",
                    "6",
                    "--json",
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads(r.stdout)
            self.assertEqual(out["planned"][0]["id"], "h1")


class TutorialBatchTest(unittest.TestCase):
    def test_batch_enqueue(self):
        with tempfile.TemporaryDirectory() as td:
            batch = Path(td) / "batch.json"
            queue = Path(td) / "queue.json"
            video = Path(td) / "ep.mp4"
            video.write_bytes(b"x")
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "tutorial_batch.py"),
                    "init",
                    "--batch",
                    str(batch),
                    "--template",
                    "howto",
                ],
                cwd=str(ROOT),
                check=True,
                capture_output=True,
                timeout=60,
            )
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "tutorial_batch.py"),
                    "add",
                    "--batch",
                    str(batch),
                    "--id",
                    "01",
                    "--title",
                    "What it costs",
                    "--project",
                    "projects/howto-01",
                    "--status",
                    "ready",
                    "--video",
                    str(video),
                ],
                cwd=str(ROOT),
                check=True,
                capture_output=True,
                timeout=60,
            )
            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "tutorial_batch.py"),
                    "enqueue",
                    "--batch",
                    str(batch),
                    "--queue",
                    str(queue),
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            q = json.loads(queue.read_text(encoding="utf-8"))
            self.assertEqual(len(q["items"]), 1)
            self.assertEqual(q["items"][0]["id"], "01")


if __name__ == "__main__":
    unittest.main()
