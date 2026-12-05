from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import migrate_to_cursor  # noqa: E402


class CursorRenderReviewRoutingTests(unittest.TestCase):
    def test_generated_cursor_front_doors_link_shared_review_protocol(self):
        outputs = (
            migrate_to_cursor.overview_skill_content([], [], "agent-video-toolkit"),
            migrate_to_cursor.build_rule_file_content(["video", "publish"]),
            migrate_to_cursor.quality_rule_content(),
        )

        for content in outputs:
            with self.subTest(content=content[:40]):
                self.assertIn(".claude/skills/video-design/render-review.md", content)

    def test_generated_quality_rule_requires_observed_hash_and_real_review(self):
        content = migrate_to_cursor.quality_rule_content()

        self.assertIn("checks.render_sha256", content)
        self.assertIn("Do not write an empty findings list before review", content)
        self.assertIn("--stage complete", content)


if __name__ == "__main__":
    unittest.main()
