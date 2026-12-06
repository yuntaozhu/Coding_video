"""Tests for asset provenance declarations and local manifest checks."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import asset_manifest_check  # noqa: E402
import documentary_pack  # noqa: E402
from lib.production.validate_artifacts import validate_asset_manifest  # noqa: E402


def _asset_manifest(status: str = "present", approval: dict | None = None) -> dict:
    return {
        "assets": [
            {
                "id": "still-1",
                "filename": "still.jpg",
                "path": "public/props/still.jpg",
                "role": "still",
                "source": "library",
                "source_reference": "series/shared-library/still.jpg",
                "license": "unknown",
                "license_status": "unverified",
                "status": status,
                "approval": approval or {"status": "approved", "by": "editor", "at": "2026-12-06"},
            }
        ]
    }


class ValidateAssetManifestTests(unittest.TestCase):
    def test_accepts_local_file_and_recorded_approval_without_claiming_rights(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            asset = project / "public" / "props" / "still.jpg"
            asset.parent.mkdir(parents=True)
            asset.write_bytes(b"fixture")

            self.assertEqual(
                validate_asset_manifest(
                    _asset_manifest(), project, require_approval=True
                ),
                [],
            )

    def test_gate_rejects_pending_approval_and_stale_file_status(self):
        manifest = _asset_manifest(approval={"status": "pending"})
        errors = validate_asset_manifest(manifest, require_approval=True)
        self.assertTrue(any("approval is pending" in error for error in errors))

        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            asset = project / "public" / "props" / "still.jpg"
            asset.parent.mkdir(parents=True)
            asset.write_bytes(b"fixture")
            errors = validate_asset_manifest(_asset_manifest("needed"), project)
            self.assertTrue(any("status must be present" in error for error in errors))

    def test_rejects_asset_paths_that_escape_the_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / "project"
            project.mkdir()
            (root / "outside.jpg").write_bytes(b"fixture")
            manifest = _asset_manifest()
            manifest["assets"][0]["path"] = "../outside.jpg"

            errors = validate_asset_manifest(manifest, project)

            self.assertTrue(any("resolve inside the project" in error for error in errors))

    def test_rejects_unverifiable_approval_metadata(self):
        manifest = _asset_manifest(
            approval={"status": "approved", "by": "editor", "at": "yesterday"}
        )
        errors = validate_asset_manifest(manifest)
        self.assertTrue(any("ISO date" in error for error in errors))

    def test_reports_malformed_field_types_without_crashing(self):
        manifest = _asset_manifest()
        asset = manifest["assets"][0]
        asset["source"] = []
        asset["license_status"] = {}
        asset["status"] = []
        asset["approval"]["status"] = []
        asset["path"] = ["not", "a", "path"]

        errors = validate_asset_manifest(manifest, Path("."))

        self.assertTrue(any(".source" in error for error in errors))
        self.assertTrue(any(".license_status" in error for error in errors))
        self.assertTrue(any(".status" in error for error in errors))
        self.assertTrue(any(".approval.status" in error for error in errors))
        self.assertTrue(any(".path" in error for error in errors))

    def test_checker_preserves_manifest_status_and_warns_about_declarations(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            asset = project / "public" / "props" / "still.jpg"
            asset.parent.mkdir(parents=True)
            asset.write_bytes(b"fixture")
            manifest_path = project / "artifacts" / "asset_manifest.json"
            manifest_path.parent.mkdir(parents=True)
            manifest_path.write_text(json.dumps(_asset_manifest()), encoding="utf-8")

            errors, warnings, report = asset_manifest_check.check(project)

            self.assertEqual(errors, [])
            self.assertTrue(any("does not verify rights" in warning for warning in warnings))
            self.assertEqual(report["assets"][0]["status"], "present")
            self.assertEqual(report["assets"][0]["file_status"], "present")
            self.assertEqual(report["assets"][0]["license"], "unknown")

    def test_checker_reports_paths_outside_project_without_following_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / "project"
            project.mkdir()
            (root / "outside.jpg").write_bytes(b"fixture")
            manifest_path = project / "artifacts" / "asset_manifest.json"
            manifest_path.parent.mkdir(parents=True)
            manifest = _asset_manifest()
            manifest["assets"][0]["path"] = "../outside.jpg"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            errors, _, report = asset_manifest_check.check(project)

            self.assertTrue(any("resolve inside the project" in error for error in errors))
            self.assertEqual(report["assets"][0]["file_status"], "outside_project")

    def test_documentary_generator_emits_schema_valid_unknown_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = StringIO()
            with redirect_stdout(output):
                result = documentary_pack.cmd_assets(Path(tmp), apply=False)

            manifest = json.loads(output.getvalue())
            self.assertEqual(result, 0)
            self.assertEqual(validate_asset_manifest(manifest), [])
            asset = manifest["assets"][0]
            self.assertEqual(asset["source"], "unknown")
            self.assertEqual(asset["license_status"], "unverified")
            self.assertEqual(asset["approval"]["status"], "pending")


if __name__ == "__main__":
    unittest.main()
