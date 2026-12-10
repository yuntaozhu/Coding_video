"""Optional visual editors must not block the default Remotion lane."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import cursor_ecosystem_doctor  # noqa: E402


class OptionalEditorReadinessTests(unittest.TestCase):
    def test_openmotion_and_hyperframes_are_optional_and_cloud_is_not_probed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cursor = root / ".cursor"
            cursor.mkdir()
            (cursor / "mcp.json").write_text(
                json.dumps({"mcpServers": {"video-toolkit": {}, "openmotion": {}}}),
                encoding="utf-8",
            )

            with (
                mock.patch.object(cursor_ecosystem_doctor, "ROOT", root),
                mock.patch.object(cursor_ecosystem_doctor, "SIBLING_ROOT", root.parent),
                mock.patch.object(cursor_ecosystem_doctor, "_run", return_value=(False, "not found")),
                mock.patch.object(cursor_ecosystem_doctor, "_env_key_set", return_value=False),
                mock.patch("socket.create_connection", side_effect=OSError("offline")),
                mock.patch.dict("os.environ", {"WANGP_ROOT": ""}),
            ):
                checks = cursor_ecosystem_doctor.checks()

            by_name = {item["name"]: item for item in checks}
            for name in (
                "mcp:openmotion",
                "skill:openmotion",
                "hyperframes CLI",
                "skill:hyperframes",
                "mcp:pireel",
                "mcp:openchatcut",
                "sibling:OpenChatCut",
                "service:openchatcut(5199)",
                "skill:pireel",
                "provider:wan2gp-local",
            ):
                self.assertFalse(by_name[name]["required"], name)

            self.assertTrue(by_name["mcp:openmotion"]["ok"])
            self.assertEqual(by_name["mcp:openmotion"]["lane"], "2")
            self.assertIn("not tested", by_name["mcp:openmotion"]["detail"])
            self.assertEqual(by_name["skill:hyperframes"]["lane"], "2")


if __name__ == "__main__":
    unittest.main()
