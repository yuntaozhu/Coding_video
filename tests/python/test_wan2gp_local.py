"""Offline tests for the optional local WanGP image provider."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import wan2gp_local  # noqa: E402


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x00"


def _image_model(
    *,
    inputs: list[str] | None = None,
    image_roles: dict | None = None,
) -> dict:
    return {
        "model_type": "local-image-model",
        "metadata": {
            "model_type": "local-image-model",
            "name": "Local image model",
            "main_output": ["image"],
            "inputs": inputs if inputs is not None else ["text"],
            "media_inputs": {"image": image_roles or {}},
        },
    }


class Wan2GPLocalTests(unittest.TestCase):
    def test_discovers_t2i_and_i2i_only_from_runtime_metadata(self):
        t2i = _image_model()
        i2i = _image_model(
            inputs=["text", "image"],
            image_roles={"start": True, "reference": False},
        )
        self.assertEqual(wan2gp_local._modes(t2i), ["t2i"])
        self.assertEqual(wan2gp_local._modes(i2i), ["t2i", "i2i"])
        self.assertEqual(wan2gp_local._modes(_image_model(inputs=["image"])), [])
        self.assertEqual(wan2gp_local._modes({"metadata": {"main_output": ["video"], "inputs": ["image", "text"]}}), [])
        availability = wan2gp_local._availability_summary(
            {"available": True, "missing_files": [r"C:\models\private\weights.safetensors"]}
        )
        self.assertEqual(availability, {"available": True, "missing_files": {"count": 1}})

    def test_runtime_model_and_resolution_must_confirm_capability(self):
        class FakeSession:
            requested = None
            availability_requested = False

            def list_model_metadata(self, **filters):
                self.requested = filters
                return [_image_model()]

            def get_model_availability(self, model_type):
                self.availability_requested = model_type == "local-image-model"
                return {"available": True}

        session = FakeSession()
        settings = {"model_type": "local-image-model", "resolution": "1024x1024"}
        self.assertEqual(
            wan2gp_local._validate_model_request(session, settings, "t2i"),
            {"available": True},
        )
        self.assertEqual(session.requested["resolution"], "1024x1024")
        self.assertTrue(session.availability_requested)
        with self.assertRaisesRegex(ValueError, "does not advertise"):
            wan2gp_local._validate_model_request(session, settings, "i2i")

    def test_settings_are_bounded_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            base = {"model_type": "model", "prompt": "a still", "resolution": "1024x1024"}
            path.write_text(json.dumps(base), encoding="utf-8")
            self.assertEqual(wan2gp_local._load_settings(path), base)

            path.write_text(json.dumps({**base, "resolution": "2048x2048"}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "safety cap"):
                wan2gp_local._load_settings(path)
            path.write_text(json.dumps([base]), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "one exported JSON object"):
                wan2gp_local._load_settings(path)

    def test_output_must_be_inside_stage_and_match_its_mime_signature(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage = root / "stage"
            stage.mkdir()
            image = stage / "output.png"
            image.write_bytes(PNG)
            self.assertEqual(
                wan2gp_local._validated_outputs([str(image)], stage),
                [(image, "image/png", ".png")],
            )
            bad = stage / "bad.png"
            bad.write_bytes(b"not an image")
            with self.assertRaisesRegex(ValueError, "signature"):
                wan2gp_local._validated_outputs([str(bad)], stage)
            outside = root / "outside.png"
            outside.write_bytes(PNG)
            with self.assertRaises(ValueError):
                wan2gp_local._validated_outputs([str(outside)], stage)

    def test_project_output_symlink_cannot_escape_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / "project"
            project.mkdir()
            outside = root / "outside"
            outside.mkdir()
            try:
                (project / "generated-assets").symlink_to(outside, target_is_directory=True)
            except OSError:
                self.skipTest("directory symlinks are unavailable on this Windows host")
            with self.assertRaises(ValueError):
                wan2gp_local._safe_resolve(project)

    def test_exclusive_lock_rejects_concurrent_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock_path = Path(tmp) / "provider.lock"
            with mock.patch.object(wan2gp_local, "_lock_path", return_value=lock_path):
                descriptor, path = wan2gp_local._acquire_lock()
                try:
                    with self.assertRaisesRegex(RuntimeError, "already active"):
                        wan2gp_local._acquire_lock()
                finally:
                    import os

                    os.close(descriptor)
                    path.unlink()

    def test_worker_timeout_is_a_failure_not_a_success_shaped_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Path(tmp)
            with mock.patch.object(
                wan2gp_local.subprocess,
                "run",
                side_effect=wan2gp_local.subprocess.TimeoutExpired("python", 5),
            ):
                with self.assertRaisesRegex(TimeoutError, "configured timeout"):
                    wan2gp_local._worker_call(
                        Path(sys.executable),
                        runtime,
                        {"action": "discover", "runtime": str(runtime)},
                        5,
                    )

    def test_generation_is_confirmed_and_records_candidate_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runtime = root / "WanGP"
            runtime.mkdir()
            (runtime / "wgp.py").write_text("# fake install marker", encoding="utf-8")
            project = root / "project"
            project.mkdir()
            source_image = root / "source.png"
            source_image.write_bytes(PNG)
            settings_path = root / "settings.json"
            settings = {
                "model_type": "local-image-model",
                "prompt": "test image",
                "resolution": "1024x1024",
                "num_inference_steps": 8,
                "reference_image": str(source_image),
                "api_token": "must-not-be-recorded",
            }
            settings_path.write_text(json.dumps(settings), encoding="utf-8")
            lock_path = root / "global.lock"
            args = [
                "generate",
                "--project",
                str(project),
                "--settings",
                str(settings_path),
                "--mode",
                "i2i",
                "--runtime-root",
                str(runtime),
                "--python",
                sys.executable,
            ]

            def fake_worker(_python, _runtime, payload, _timeout):
                output_dir = Path(payload["output_dir"])
                output = output_dir / "runtime-output.png"
                output.write_bytes(PNG)
                return {"ok": True, "files": [str(output)]}

            with (
                mock.patch.object(wan2gp_local, "_confirm", return_value=True),
                mock.patch.object(wan2gp_local, "_worker_call", side_effect=fake_worker),
                mock.patch.object(wan2gp_local, "_lock_path", return_value=lock_path),
                mock.patch.object(wan2gp_local, "_gpu_status", return_value={"available": True, "detail": "ok"}),
                mock.patch.object(wan2gp_local, "_gpu_python_jobs", return_value={"available": True, "active_python_jobs": 0}),
                mock.patch.object(wan2gp_local, "_torch_status", return_value={"available": True}),
            ):
                self.assertEqual(wan2gp_local.main(args), 0)

            asset_dir = project / "generated-assets"
            outputs = list(asset_dir.glob("wan2gp-*.png"))
            self.assertEqual(len(outputs), 1)
            manifest = json.loads((project / "artifacts" / "asset_manifest.json").read_text(encoding="utf-8"))
            asset = manifest["assets"][0]
            self.assertEqual(asset["approval"]["status"], "pending")
            self.assertEqual(asset["provider"], "WanGP")
            self.assertEqual(asset["model"], "local-image-model")
            self.assertEqual(asset["path"], f"generated-assets/{outputs[0].name}")
            self.assertNotIn("api_token", json.dumps(asset))
            self.assertTrue(asset["sha256"])
            self.assertEqual(
                asset["source_images"],
                [{"filename": source_image.name, "sha256": wan2gp_local._hash_file(source_image)}],
            )
            self.assertNotIn(str(source_image), json.dumps(asset))
            self.assertEqual(list(asset_dir.glob(".wan2gp-*")), [])
            self.assertFalse(lock_path.exists())

    def test_image_to_image_requires_source_from_exported_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runtime = root / "WanGP"
            runtime.mkdir()
            (runtime / "wgp.py").write_text("", encoding="utf-8")
            project = root / "project"
            project.mkdir()
            settings_path = root / "settings.json"
            settings_path.write_text(
                json.dumps({"model_type": "model", "prompt": "edit", "resolution": "1024x1024"}),
                encoding="utf-8",
            )
            result = wan2gp_local.main(
                [
                    "generate",
                    "--project",
                    str(project),
                    "--settings",
                    str(settings_path),
                    "--mode",
                    "i2i",
                    "--runtime-root",
                    str(runtime),
                    "--python",
                    sys.executable,
                ]
            )
            self.assertEqual(result, 1)
            self.assertFalse((project / "generated-assets").exists())


if __name__ == "__main__":
    unittest.main()
