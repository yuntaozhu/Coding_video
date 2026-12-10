"""Offline tests for the optional local WanGP image provider."""
from __future__ import annotations

import json
import os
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


def _video_model(
    *,
    capabilities: dict | None = None,
    image_start: bool = True,
) -> dict:
    return {
        "model_type": "local-video-model",
        "metadata": {
            "model_type": "local-video-model",
            "name": "Local video model",
            "main_output": ["video"],
            "outputs": ["video"],
            "inputs": ["text", "image"],
            "media_inputs": {"image": {"start": image_start}},
            "capabilities": capabilities
            if capabilities is not None
            else {"text_to_video": True, "image_to_video": image_start},
        },
    }


class FakeVideoSession:
    def __init__(self, record: dict | None = None, availability: dict | None = None):
        self.record = record or _video_model()
        self.availability = availability or {"available": True, "status": "available"}
        self.query = None

    def list_model_metadata(self, **filters):
        self.query = filters
        return [self.record]

    def get_model_availability(self, model_type):
        return self.availability

    def get_model_schema(self, model_type):
        return {
            "metadata": {
                "model_type": model_type,
                "fps": 24,
                "frames_minimum": 5,
                "frames_maximum": 97,
            }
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

    def test_video_modes_require_runtime_capabilities_and_start_image_role(self):
        model = _video_model()
        self.assertEqual(wan2gp_local._modes(model), ["t2v", "i2v"])
        self.assertEqual(wan2gp_local._modes(_video_model(image_start=False)), ["t2v"])
        self.assertEqual(
            wan2gp_local._modes(_video_model(capabilities={"text_to_video": False, "image_to_video": False})),
            [],
        )

    def test_video_discovery_reports_runtime_availability_and_frame_limits(self):
        model = wan2gp_local._discover_models(FakeVideoSession())[0]
        self.assertEqual(model["modes"], ["t2v", "i2v"])
        self.assertEqual(model["availability"]["available"], True)
        self.assertEqual((model["fps"], model["frames_minimum"], model["frames_maximum"]), (24, 5, 97))

    def test_video_request_uses_runtime_frame_bounds_and_short_clip_caps(self):
        session = FakeVideoSession()
        settings = {
            "model_type": "local-video-model",
            "prompt": "test clip",
            "resolution": "1280x720",
            "video_length": 97,
            "force_fps": 24,
            "repeat_generation": 1,
        }
        with tempfile.TemporaryDirectory() as tmp:
            request = wan2gp_local._video_request(
                session,
                settings,
                "t2v",
                Path(tmp),
                max_video_seconds=4,
                max_video_pixels=wan2gp_local.MAX_VIDEO_PIXELS,
            )
        self.assertEqual(request["frames"], 97)
        self.assertEqual(request["duration_seconds"], 4)
        self.assertEqual(session.query["main_output"], "video")
        self.assertEqual(request["availability"]["available"], True)

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "allows"):
                wan2gp_local._video_request(
                    session,
                    {**settings, "video_length": 121},
                    "t2v",
                    Path(tmp),
                    max_video_seconds=4,
                    max_video_pixels=wan2gp_local.MAX_VIDEO_PIXELS,
                )
            with self.assertRaisesRegex(ValueError, "integer frame count"):
                wan2gp_local._video_request(
                    session,
                    {**settings, "video_length": "4s"},
                    "t2v",
                    Path(tmp),
                    max_video_seconds=4,
                    max_video_pixels=wan2gp_local.MAX_VIDEO_PIXELS,
                )
            with self.assertRaisesRegex(ValueError, "resolution exceeds"):
                wan2gp_local._video_request(
                    session,
                    {**settings, "resolution": "1280x768"},
                    "t2v",
                    Path(tmp),
                    max_video_seconds=4,
                    max_video_pixels=wan2gp_local.MAX_VIDEO_PIXELS,
                )

    def test_video_model_must_be_ready_and_i2v_requires_exported_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "start.png"
            source.write_bytes(PNG)
            settings = {
                "model_type": "local-video-model",
                "prompt": "animate this",
                "resolution": "1280x720",
                "video_length": 49,
                "image_start": str(source),
            }
            request = wan2gp_local._video_request(
                FakeVideoSession(),
                settings,
                "i2v",
                root,
                max_video_seconds=4,
                max_video_pixels=wan2gp_local.MAX_VIDEO_PIXELS,
            )
            self.assertEqual(request["source_images"], [source.resolve()])
            with self.assertRaisesRegex(ValueError, "weights are not fully available"):
                wan2gp_local._video_request(
                    FakeVideoSession(availability={"available": False, "status": "missing"}),
                    settings,
                    "i2v",
                    root,
                    max_video_seconds=4,
                    max_video_pixels=wan2gp_local.MAX_VIDEO_PIXELS,
                )
            with self.assertRaisesRegex(ValueError, "requires an image_start"):
                wan2gp_local._video_request(
                    FakeVideoSession(),
                    {key: value for key, value in settings.items() if key != "image_start"},
                    "i2v",
                    root,
                    max_video_seconds=4,
                    max_video_pixels=wan2gp_local.MAX_VIDEO_PIXELS,
                )
            video_source = root / "source.mp4"
            video_source.write_bytes(b"\x00\x00\x00\x18ftypisom")
            with self.assertRaisesRegex(ValueError, "video-source and video-to-video inputs are refused"):
                wan2gp_local._video_request(
                    FakeVideoSession(),
                    {key: value for key, value in settings.items() if key != "image_start"}
                    | {"video_source": str(video_source)},
                    "t2v",
                    root,
                    max_video_seconds=4,
                    max_video_pixels=wan2gp_local.MAX_VIDEO_PIXELS,
                )

    def test_video_gpu_preflight_checks_reported_memory_not_device_name(self):
        gpu = {
            "available": True,
            "device_memory": [
                {"name": "arbitrary device name", "memory_total_mib": 24576, "memory_free_mib": 20480}
            ],
        }
        self.assertEqual(wan2gp_local._video_gpu_preflight(gpu, 23, 20)["name"], "arbitrary device name")
        with self.assertRaisesRegex(RuntimeError, "total VRAM"):
            wan2gp_local._video_gpu_preflight(
                {**gpu, "device_memory": [{**gpu["device_memory"][0], "memory_total_mib": 10240}]},
                23,
                20,
            )
        with self.assertRaisesRegex(RuntimeError, "free VRAM"):
            wan2gp_local._video_gpu_preflight(
                {**gpu, "device_memory": [{**gpu["device_memory"][0], "memory_free_mib": 19000}]},
                23,
                20,
            )

    def test_video_output_requires_signature_probe_and_caps(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            output = stage / "clip.mp4"
            output.write_bytes(b"\x00\x00\x00\x18ftypisom")
            details = {"duration_seconds": 4.04, "width": 1280, "height": 720}
            with mock.patch.object(wan2gp_local, "_probe_video", return_value=details):
                result = wan2gp_local._validated_videos(
                    [str(output)],
                    stage,
                    max_bytes=wan2gp_local.MAX_VIDEO_BYTES,
                    max_seconds=4,
                    max_pixels=wan2gp_local.MAX_VIDEO_PIXELS,
                    frame_rate=24,
                )
            self.assertEqual(result[0][1:], ("video/mp4", ".mp4", details))
            with mock.patch.object(
                wan2gp_local,
                "_probe_video",
                return_value={**details, "duration_seconds": 5.0},
            ):
                with self.assertRaisesRegex(ValueError, "configured maximum"):
                    wan2gp_local._validated_videos(
                        [str(output)],
                        stage,
                        max_bytes=wan2gp_local.MAX_VIDEO_BYTES,
                        max_seconds=4,
                        max_pixels=wan2gp_local.MAX_VIDEO_PIXELS,
                        frame_rate=24,
                    )
            outside = stage.parent / "outside.mp4"
            outside.write_bytes(b"\x00\x00\x00\x18ftypisom")
            with self.assertRaises(ValueError):
                wan2gp_local._validated_videos(
                    [str(outside)],
                    stage,
                    max_bytes=wan2gp_local.MAX_VIDEO_BYTES,
                    max_seconds=4,
                    max_pixels=wan2gp_local.MAX_VIDEO_PIXELS,
                    frame_rate=24,
                )

    def test_video_generation_records_pending_candidate_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runtime = root / "WanGP"
            runtime.mkdir()
            (runtime / "wgp.py").write_text("# fake install marker", encoding="utf-8")
            project = root / "project"
            project.mkdir()
            settings_path = root / "settings.json"
            settings_path.write_text(
                json.dumps(
                    {
                        "model_type": "local-video-model",
                        "prompt": "test short clip",
                        "resolution": "1280x720",
                        "video_length": 97,
                        "force_fps": 24,
                        "duration_seconds": 4,
                        "repeat_generation": 1,
                        "api_token": "must-not-be-recorded",
                    }
                ),
                encoding="utf-8",
            )
            lock_path = root / "global.lock"
            args = [
                "generate",
                "--project",
                str(project),
                "--settings",
                str(settings_path),
                "--mode",
                "t2v",
                "--runtime-root",
                str(runtime),
                "--python",
                sys.executable,
            ]

            def fake_worker(_python, _runtime, payload, _timeout):
                output_dir = Path(payload["output_dir"])
                output = output_dir / "runtime-output.mp4"
                output.write_bytes(b"\x00\x00\x00\x18ftypisom")
                return {"ok": True, "files": [str(output)], "video_info": {"fps": 24}}

            gpu = {
                "available": True,
                "detail": "ok",
                "device_memory": [
                    {"name": "test device", "memory_total_mib": 24576, "memory_free_mib": 22528}
                ],
            }
            with (
                mock.patch.object(wan2gp_local, "_confirm", return_value=True),
                mock.patch.object(wan2gp_local, "_worker_call", side_effect=fake_worker),
                mock.patch.object(wan2gp_local, "_probe_video", return_value={"duration_seconds": 4.04, "width": 1280, "height": 720}),
                mock.patch.object(wan2gp_local, "_ffprobe_available", return_value=True),
                mock.patch.object(wan2gp_local, "_lock_path", return_value=lock_path),
                mock.patch.object(wan2gp_local, "_gpu_status", return_value=gpu),
                mock.patch.object(wan2gp_local, "_gpu_python_jobs", return_value={"available": True, "active_python_jobs": 0}),
                mock.patch.object(wan2gp_local, "_torch_status", return_value={"available": True}),
            ):
                self.assertEqual(wan2gp_local.main(args), 0)

            outputs = list((project / "generated-assets").glob("wan2gp-*.mp4"))
            self.assertEqual(len(outputs), 1)
            manifest = json.loads((project / "artifacts" / "asset_manifest.json").read_text(encoding="utf-8"))
            asset = manifest["assets"][0]
            self.assertEqual(asset["approval"]["status"], "pending")
            self.assertEqual(asset["role"], "generated-video-candidate")
            self.assertEqual(asset["mode"], "t2v")
            self.assertEqual(asset["source_images"], [])
            self.assertEqual(asset["settings"]["video_length"], 97)
            self.assertEqual(asset["duration_seconds"], 4.04)
            self.assertNotIn("api_token", json.dumps(asset))
            self.assertNotIn("test short clip", json.dumps(asset))
            self.assertTrue(asset["sha256"])
            self.assertEqual(asset["path"], f"generated-assets/{outputs[0].name}")
            self.assertFalse(lock_path.exists())

    @unittest.skipUnless(os.environ.get("WAN2GP_VIDEO_SMOKE") == "1", "set WAN2GP_VIDEO_SMOKE=1 to opt in")
    def test_explicit_real_video_smoke(self):
        runtime, python, errors = wan2gp_local.resolve_runtime(None, None)
        if errors or runtime is None or python is None:
            self.skipTest("WanGP runtime is not configured.")
        settings_value = os.environ.get("WAN2GP_VIDEO_SETTINGS")
        if not settings_value:
            self.skipTest("Set WAN2GP_VIDEO_SETTINGS to one exported short-clip settings file.")
        settings = wan2gp_local._load_settings(Path(settings_value))
        mode = os.environ.get("WAN2GP_VIDEO_MODE", "t2v")
        gpu = wan2gp_local._gpu_status()
        try:
            wan2gp_local._video_gpu_preflight(gpu, wan2gp_local.MIN_VIDEO_TOTAL_VRAM_GB, wan2gp_local.MIN_VIDEO_FREE_VRAM_GB)
        except RuntimeError as exc:
            self.skipTest(str(exc))
        gpu_jobs = wan2gp_local._gpu_python_jobs()
        if not gpu_jobs.get("available"):
            self.skipTest("GPU process status is unavailable.")
        if gpu_jobs.get("active_python_jobs"):
            self.skipTest("Another Python/WanGP GPU process is active.")
        if not wan2gp_local._torch_status(python, runtime).get("available"):
            self.skipTest("PyTorch/CUDA runtime is unavailable.")
        if not sys.stdin.isatty():
            self.skipTest("Interactive smoke confirmation was not granted.")
        if not wan2gp_local._confirm("Initialize WanGP and run the explicitly opted-in local GPU smoke job?"):
            self.skipTest("Interactive smoke confirmation was not granted.")
        descriptor, lock = wan2gp_local._acquire_lock()
        try:
            discovery = wan2gp_local._worker_call(
                python,
                runtime,
                {"action": "discover", "runtime": str(runtime), "output_dir": None},
                300,
            )
            models = discovery.get("models", [])
            selected = next((model for model in models if model.get("model_type") == settings["model_type"]), None)
            if selected is None or mode not in selected.get("modes", []):
                self.skipTest("Installed WanGP runtime does not advertise this video model and mode.")
            if selected.get("availability", {}).get("available") is not True:
                self.skipTest("Selected WanGP model weights are not fully installed.")
            with tempfile.TemporaryDirectory() as tmp:
                generated = Path(tmp) / "generated-assets"
                generated.mkdir()
                stage = Path(tempfile.mkdtemp(prefix=".wan2gp-smoke-", dir=generated)).resolve()
                try:
                    response = wan2gp_local._worker_call(
                        python,
                        runtime,
                        {
                            "action": "generate",
                            "runtime": str(runtime),
                            "output_dir": str(stage),
                            "settings": settings,
                            "mode": mode,
                            "timeout": 900,
                            "max_video_seconds": wan2gp_local.MAX_VIDEO_SECONDS,
                            "max_video_pixels": wan2gp_local.MAX_VIDEO_PIXELS,
                        },
                        1020,
                    )
                    self.assertEqual(
                        len(
                            wan2gp_local._validated_videos(
                                response.get("files"),
                                stage,
                                max_bytes=wan2gp_local.MAX_VIDEO_BYTES,
                                max_seconds=wan2gp_local.MAX_VIDEO_SECONDS,
                                max_pixels=wan2gp_local.MAX_VIDEO_PIXELS,
                                frame_rate=24,
                            )
                        ),
                        1,
                    )
                finally:
                    import shutil

                    shutil.rmtree(stage, ignore_errors=True)
        finally:
            os.close(descriptor)
            lock.unlink(missing_ok=True)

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
