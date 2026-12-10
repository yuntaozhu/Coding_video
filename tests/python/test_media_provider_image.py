"""Offline tests for the optional MuAPI image provider boundary."""
from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import media_provider_image as media  # noqa: E402
from lib.production.validate_artifacts import validate_asset_manifest  # noqa: E402


def _png_bytes() -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (4, 3), "navy").save(output, format="PNG")
    return output.getvalue()


class FakeProvider:
    def __init__(self, *, cost: float = 0.02, result: dict | None = None, submit_error=None):
        self.cost = cost
        self.result_data = result or {
            "status": "completed",
            "outputs": ["https://api.muapi.ai/generated/image.png"],
            "cost": {"amount_usd": cost},
        }
        self.submit_error = submit_error
        self.uploaded = []
        self.estimated = []
        self.submitted = []

    def upload_reference(self, path: Path) -> str:
        self.uploaded.append(path)
        return "https://api.muapi.ai/upload/reference.png"

    def upload_media(self, path: Path) -> str:
        self.uploaded.append(path)
        return f"https://api.muapi.ai/upload/{path.name}"

    def estimate(self, model: str, payload: dict) -> tuple[float, str]:
        self.estimated.append((model, payload))
        return self.cost, "USD"

    def submit(self, model: str, payload: dict) -> str:
        if self.submit_error:
            raise self.submit_error
        self.submitted.append((model, payload))
        return "provider-job-1"

    def result(self, request_id: str) -> dict:
        return self.result_data


def fake_download(url: str, stem: Path, allowed_hosts: set[str]):
    if url != "https://api.muapi.ai/generated/image.png":
        raise AssertionError(url)
    target = stem.with_suffix(".png")
    target.parent.mkdir(parents=True, exist_ok=True)
    data = _png_bytes()
    target.write_bytes(data)
    return target, {
        "bytes": len(data),
        "mime_type": "image/png",
        "width": 4,
        "height": 3,
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def fake_lipsync_download(url: str, stem: Path, allowed_hosts: set[str]):
    if url != "https://api.muapi.ai/generated/lipsync.mp4":
        raise AssertionError(url)
    target = stem.with_suffix(".mp4")
    target.parent.mkdir(parents=True, exist_ok=True)
    data = b"\x00\x00\x00\x18ftypmp42" + b"0" * 32
    target.write_bytes(data)
    return target, {
        "bytes": len(data),
        "mime_type": "video/mp4",
        "sha256": hashlib.sha256(data).hexdigest(),
    }


class MediaProviderImageTests(unittest.TestCase):
    def _project(self, tmp: str) -> Path:
        project = Path(tmp) / "project"
        project.mkdir()
        return project

    def test_curated_payloads_match_the_supported_generation_modes(self):
        model, t2i = media.build_payload("text-to-image", " a scene ", width=1280, height=720)
        self.assertEqual(model, "flux-dev-image")
        self.assertEqual(t2i, {
            "prompt": "a scene",
            "num_images": 1,
            "width": 1280,
            "height": 720,
        })

        model, i2i = media.build_payload(
            "image-to-image",
            "make it dusk",
            reference_url="https://api.muapi.ai/reference.png",
        )
        self.assertEqual(model, "flux-kontext-dev-i2i")
        self.assertEqual(i2i["images_list"], ["https://api.muapi.ai/reference.png"])
        with self.assertRaisesRegex(ValueError, "must be positive"):
            media.build_payload(
                "image-to-image",
                "make it dusk",
                reference_url="https://api.muapi.ai/reference.png",
                aspect_ratio="0:1",
            )

    def test_lipsync_payload_is_video_audio_and_requires_both_urls(self):
        model, payload = media.build_lipsync_payload(
            "https://api.muapi.ai/upload/source.mp4",
            "https://api.muapi.ai/upload/voice.wav",
        )
        self.assertEqual(model, "sync-lipsync")
        self.assertEqual(payload["video_url"], "https://api.muapi.ai/upload/source.mp4")
        self.assertEqual(payload["audio_url"], "https://api.muapi.ai/upload/voice.wav")
        with self.assertRaisesRegex(ValueError, "audio URL"):
            media.build_lipsync_payload("https://api.muapi.ai/upload/source.mp4", "")

    def test_lipsync_requires_separate_preflight_and_submission_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            video = project / "source.mp4"
            video.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 32)
            audio = project / "voice.wav"
            audio.write_bytes(b"RIFF" + b"0" * 32)
            provider = FakeProvider(result={
                "status": "completed",
                "outputs": ["https://api.muapi.ai/generated/lipsync.mp4"],
                "cost": {"amount_usd": 0.05},
            })
            actions = []

            def confirm(action, detail, expected):
                actions.append((action, detail))
                return action == "PREFLIGHT"

            job = media.run_lipsync(
                project,
                video,
                audio,
                provider=provider,
                cost_cap=0.10,
                confirm=confirm,
                allowed_hosts={"api.muapi.ai"},
                poll_interval=0,
                max_wait=1,
                downloader=fake_lipsync_download,
            )

            self.assertEqual(job["phase"], "cancelled")
            self.assertEqual([action for action, _ in actions], ["PREFLIGHT", "SUBMIT"])
            self.assertIn("rights", actions[0][1].lower())
            self.assertIn("consent", actions[0][1].lower())
            self.assertEqual(provider.submitted, [])

    def test_lipsync_records_candidate_and_source_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            video = project / "source.mp4"
            video.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 32)
            audio = project / "voice.wav"
            audio.write_bytes(b"RIFF" + b"0" * 32)
            provider = FakeProvider(result={
                "status": "completed",
                "outputs": ["https://api.muapi.ai/generated/lipsync.mp4"],
                "cost": {"amount_usd": 0.05},
            })
            job = media.run_lipsync(
                project,
                video,
                audio,
                provider=provider,
                cost_cap=0.10,
                confirm=lambda *_: True,
                allowed_hosts={"api.muapi.ai"},
                poll_interval=0,
                max_wait=1,
                downloader=fake_lipsync_download,
            )

            self.assertEqual(job["phase"], "candidate")
            manifest = json.loads((project / "artifacts" / "asset_manifest.json").read_text())
            asset = manifest["assets"][0]
            self.assertEqual(asset["role"], "generated lip-sync candidate")
            self.assertEqual(asset["approval"], {"status": "pending"})
            self.assertEqual(asset["generation"]["operation"], "lip-sync")
            self.assertEqual(asset["generation"]["model"], "sync-lipsync")
            self.assertEqual(asset["generation"]["rights_review_status"], "reviewed")
            self.assertTrue(asset["generation"]["parameters"]["rights_confirmed"])
            self.assertTrue(asset["generation"]["parameters"]["subject_consent_confirmed"])
            self.assertEqual(validate_asset_manifest(manifest, project), [])

    def test_lipsync_cost_cap_blocks_submission_before_upload(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            video = project / "source.mp4"
            video.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 32)
            audio = project / "voice.wav"
            audio.write_bytes(b"RIFF" + b"0" * 32)
            provider = FakeProvider(cost=0.11)
            job = media.run_lipsync(
                project,
                video,
                audio,
                provider=provider,
                cost_cap=0.10,
                confirm=lambda *_: True,
                allowed_hosts={"api.muapi.ai"},
                poll_interval=0,
                max_wait=1,
                downloader=fake_lipsync_download,
            )

            self.assertEqual(job["phase"], "failed")
            self.assertEqual(job["error_code"], "budget_exceeded")
            self.assertEqual(provider.submitted, [])

    def test_lipsync_poll_timeout_is_cancelled_locally(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            video = project / "source.mp4"
            video.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 32)
            audio = project / "voice.wav"
            audio.write_bytes(b"RIFF" + b"0" * 32)
            provider = FakeProvider(result={"status": "processing"})
            job = media.run_lipsync(
                project,
                video,
                audio,
                provider=provider,
                cost_cap=0.10,
                confirm=lambda *_: True,
                allowed_hosts={"api.muapi.ai"},
                poll_interval=0,
                max_wait=0,
                downloader=fake_lipsync_download,
            )

            self.assertEqual(job["phase"], "cancelled")
            self.assertIn("timeout", job["error"])

    def test_cost_cap_blocks_provider_submit_before_any_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            provider = FakeProvider(cost=0.11)
            prompts = []
            job = media.run_generation(
                project,
                "text-to-image",
                "quiet lake",
                provider=provider,
                cost_cap=0.10,
                confirm=lambda action, detail, expected: prompts.append(action) or True,
                allowed_hosts={"api.muapi.ai"},
                downloader=fake_download,
            )

            self.assertEqual(job["phase"], "failed")
            self.assertEqual(job["error_code"], "budget_exceeded")
            self.assertEqual(provider.submitted, [])
            self.assertEqual(prompts, ["PREFLIGHT"])

    def test_invalid_provider_quote_fails_closed_before_submission(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            provider = FakeProvider(cost=-0.01)

            with self.assertRaisesRegex(media.MediaProviderError, "non-negative amount"):
                media.run_generation(
                    project,
                    "text-to-image",
                    "quiet lake",
                    provider=provider,
                    cost_cap=0.10,
                    confirm=lambda *_: True,
                    allowed_hosts={"api.muapi.ai"},
                    downloader=fake_download,
                )

            self.assertEqual(provider.submitted, [])

    def test_generation_requires_separate_submission_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            provider = FakeProvider()
            actions = []

            def confirm(action, detail, expected):
                actions.append((action, detail, expected))
                return action == "PREFLIGHT"

            job = media.run_generation(
                project,
                "text-to-image",
                "quiet lake",
                provider=provider,
                cost_cap=0.10,
                confirm=confirm,
                allowed_hosts={"api.muapi.ai"},
                downloader=fake_download,
            )

            self.assertEqual(job["phase"], "cancelled")
            self.assertEqual([action for action, _, _ in actions], ["PREFLIGHT", "SUBMIT"])
            self.assertTrue(all("quiet lake" in detail for _, detail, _ in actions))
            self.assertEqual(provider.submitted, [])

    def test_generated_asset_stays_pending_and_records_verified_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            provider = FakeProvider()
            job = media.run_generation(
                project,
                "text-to-image",
                "quiet lake",
                provider=provider,
                cost_cap=0.10,
                confirm=lambda *_: True,
                allowed_hosts={"api.muapi.ai"},
                downloader=fake_download,
                poll_interval=0,
                max_wait=1,
            )

            self.assertEqual(job["phase"], "candidate")
            self.assertEqual(
                [event["phase"] for event in job["events"] if event["phase"] in {
                    "preflight", "estimated", "awaiting_human_approval", "submitted",
                    "succeeded", "downloaded_verified", "candidate",
                }],
                ["preflight", "estimated", "awaiting_human_approval", "submitted",
                 "succeeded", "downloaded_verified", "candidate"],
            )
            manifest = json.loads((project / "artifacts" / "asset_manifest.json").read_text())
            asset = manifest["assets"][0]
            self.assertEqual(asset["approval"], {"status": "pending"})
            self.assertEqual(asset["source"], "generated")
            self.assertEqual(asset["generation"]["provider"], "muapi")
            self.assertEqual(asset["generation"]["job_id"], "provider-job-1")
            self.assertEqual(asset["generation"]["usage"]["estimated_cost_usd"], 0.02)
            self.assertEqual(asset["generation"]["usage"]["actual_cost_usd"], 0.02)
            self.assertEqual(asset["generation"]["rights_review_status"], "unreviewed")
            self.assertEqual(validate_asset_manifest(manifest, project), [])
            self.assertTrue(validate_asset_manifest(manifest, project, require_approval=True))

    def test_candidate_handoff_recovers_when_manifest_was_written_before_job_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            provider = FakeProvider()
            original_transition = media._transition
            fail_once = {"candidate": True}

            def transition(project_arg, job_arg, phase, **fields):
                if phase == "candidate" and fail_once["candidate"]:
                    fail_once["candidate"] = False
                    raise OSError("simulated job-state write interruption")
                return original_transition(project_arg, job_arg, phase, **fields)

            with mock.patch.object(media, "_transition", side_effect=transition):
                with self.assertRaisesRegex(OSError, "interruption"):
                    media.run_generation(
                        project,
                        "text-to-image",
                        "quiet lake",
                        provider=provider,
                        cost_cap=0.10,
                        confirm=lambda *_: True,
                        allowed_hosts={"api.muapi.ai"},
                        downloader=fake_download,
                        poll_interval=0,
                        max_wait=1,
                    )

            job_path = next((project / "artifacts" / "media_provider_jobs").glob("*.json"))
            interrupted = json.loads(job_path.read_text(encoding="utf-8"))
            self.assertEqual(interrupted["phase"], "downloaded_verified")
            recovered = media.update_job_status(
                project,
                interrupted["id"],
                provider=None,
                allowed_hosts={"api.muapi.ai"},
            )
            manifest = json.loads((project / "artifacts" / "asset_manifest.json").read_text())

            self.assertEqual(recovered["phase"], "candidate")
            self.assertEqual(len(manifest["assets"]), 1)

    def test_manifest_approval_advances_job_only_after_gate_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            job = media.run_generation(
                project,
                "text-to-image",
                "quiet lake",
                provider=FakeProvider(),
                cost_cap=0.10,
                confirm=lambda *_: True,
                allowed_hosts={"api.muapi.ai"},
                downloader=fake_download,
                poll_interval=0,
                max_wait=1,
            )
            manifest_path = project / "artifacts" / "asset_manifest.json"
            manifest = json.loads(manifest_path.read_text())
            manifest["assets"][0]["approval"] = {
                "status": "approved",
                "by": "editor",
                "at": "2026-12-06",
            }
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            approved = media.update_job_status(
                project,
                job["id"],
                provider=None,
                allowed_hosts={"api.muapi.ai"},
            )

            self.assertEqual(approved["phase"], "approved")

    def test_asset_manifest_rejects_malformed_generation_provenance(self):
        manifest = {
            "assets": [{
                "id": "candidate",
                "filename": "candidate.png",
                "path": "public/props/generated/candidate.png",
                "role": "generated image candidate",
                "source": "generated",
                "license": "unknown",
                "license_status": "unverified",
                "status": "present",
                "approval": {"status": "pending"},
                "generation": {
                    "provider": "muapi",
                    "gateway": "agent-video-toolkit-media-provider",
                    "model": "flux-dev-image",
                    "operation": "text-to-image",
                    "prompt": "quiet lake",
                    "parameters": {"width": 1024, "height": 1024},
                    "job_id": "provider-job-1",
                    "sha256": "not-a-hash",
                    "usage": {
                        "estimated_cost_usd": -0.01,
                        "actual_cost_usd": None,
                        "currency": "USD",
                    },
                    "rights_review_status": "unreviewed",
                },
            }]
        }

        errors = validate_asset_manifest(manifest)

        self.assertTrue(any("generation.sha256" in error for error in errors))
        self.assertTrue(any("estimated_cost_usd" in error for error in errors))

    def test_asset_manifest_hash_must_match_local_generated_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            path = project / "public" / "props" / "generated" / "candidate.png"
            path.parent.mkdir(parents=True)
            path.write_bytes(_png_bytes())
            manifest = {
                "assets": [{
                    "id": "candidate",
                    "filename": path.name,
                    "path": path.relative_to(project).as_posix(),
                    "role": "generated image candidate",
                    "source": "generated",
                    "license": "unknown",
                    "license_status": "unverified",
                    "status": "present",
                    "approval": {"status": "pending"},
                    "generation": {
                        "provider": "muapi",
                        "gateway": "agent-video-toolkit-media-provider",
                        "model": "flux-dev-image",
                        "operation": "text-to-image",
                        "prompt": "quiet lake",
                        "parameters": {},
                        "job_id": "provider-job-1",
                        "sha256": "0" * 64,
                        "usage": {
                            "estimated_cost_usd": 0.02,
                            "actual_cost_usd": None,
                            "currency": "USD",
                        },
                        "rights_review_status": "unreviewed",
                    },
                }]
            }

            errors = validate_asset_manifest(manifest, project)

            self.assertTrue(any("sha256 does not match" in error for error in errors))

    def test_reference_upload_and_signed_url_are_not_persisted_in_state_or_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            reference = project / "source.png"
            reference.write_bytes(_png_bytes())
            provider = FakeProvider()
            provider.upload_reference = lambda path: "https://api.muapi.ai/private/signed-reference"
            job = media.run_generation(
                project,
                "image-to-image",
                "make it dusk",
                provider=provider,
                cost_cap=0.10,
                confirm=lambda *_: True,
                reference=reference,
                allowed_hosts={"api.muapi.ai"},
                downloader=fake_download,
                poll_interval=0,
                max_wait=1,
            )
            state_text = media._job_path(project, job["id"]).read_text(encoding="utf-8")
            manifest_text = (project / "artifacts" / "asset_manifest.json").read_text(encoding="utf-8")

            self.assertEqual(job["phase"], "candidate")
            self.assertIn("https://api.muapi.ai/private/signed-reference", provider.submitted[0][1]["images_list"])
            self.assertNotIn("private/signed-reference", state_text)
            self.assertNotIn("private/signed-reference", manifest_text)
            self.assertEqual(job["parameters"]["reference_sha256"], hashlib.sha256(_png_bytes()).hexdigest())

    def test_reference_path_cannot_escape_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            outside = Path(tmp) / "outside.png"
            outside.write_bytes(_png_bytes())
            provider = FakeProvider()
            with self.assertRaisesRegex(ValueError, "inside the project"):
                media.run_generation(
                    project,
                    "image-to-image",
                    "edit",
                    provider=provider,
                    cost_cap=0.1,
                    confirm=lambda *_: True,
                    reference=outside,
                )
            self.assertEqual(provider.uploaded, [])
            self.assertEqual(provider.submitted, [])

    def test_submit_failure_is_recorded_without_retrying_or_leaking_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            provider = FakeProvider(submit_error=media.MediaProviderError(
                "network failure", outcome_unknown=True
            ))
            with self.assertRaises(media.MediaProviderError):
                media.run_generation(
                    project,
                    "text-to-image",
                    "quiet lake",
                    provider=provider,
                    cost_cap=0.10,
                    confirm=lambda *_: True,
                    allowed_hosts={"api.muapi.ai"},
                    downloader=fake_download,
                )
            job_path = next((project / "artifacts" / "media_provider_jobs").glob("*.json"))
            job = json.loads(job_path.read_text(encoding="utf-8"))
            self.assertEqual(job["phase"], "failed")
            self.assertEqual(job["error_code"], "submission_outcome_unknown")
            self.assertNotIn("MUAPI_API_KEY", job_path.read_text(encoding="utf-8"))

    def test_poll_failure_keeps_job_resumable_and_later_status_check_recovers(self):
        class FlakyProvider(FakeProvider):
            fail_poll = True

            def result(self, request_id):
                if self.fail_poll:
                    raise OSError("temporary network issue")
                return self.result_data

        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            provider = FlakyProvider()
            job = media.run_generation(
                project,
                "text-to-image",
                "quiet lake",
                provider=provider,
                cost_cap=0.10,
                confirm=lambda *_: True,
                allowed_hosts={"api.muapi.ai"},
                downloader=fake_download,
                poll_interval=0,
                max_wait=1,
            )

            self.assertEqual(job["phase"], "submitted")
            self.assertEqual(job["last_error_code"], "poll_failed")
            self.assertEqual(job["last_error"], "MuAPI status check failed")

            provider.fail_poll = False
            recovered = media.update_job_status(
                project,
                job["id"],
                provider,
                allowed_hosts={"api.muapi.ai"},
                downloader=fake_download,
            )

            self.assertEqual(recovered["phase"], "candidate")
            self.assertIsNone(recovered["last_error"])

    def test_provider_adapter_uses_documented_api_paths_and_auth_header(self):
        class Response:
            status_code = 200

            def __init__(self, data):
                self.data = data

            def json(self):
                return self.data

        class Session:
            def __init__(self):
                self.calls = []

            def request(self, method, url, **kwargs):
                self.calls.append((method, url, kwargs))
                if "estimate-cost" in url:
                    return Response({"cost": 0.02, "currency": "USD"})
                if url.endswith("/predictions/request-1/result"):
                    return Response({"status": "completed"})
                return Response({"request_id": "request-1"})

        session = Session()
        provider = media.MuApiProvider("do-not-log-this", session=session)
        model, payload = media.build_payload("text-to-image", "quiet lake")
        self.assertEqual(provider.estimate(model, payload), (0.02, "USD"))
        self.assertEqual(provider.submit(model, payload), "request-1")
        self.assertEqual(provider.result("request-1"), {"status": "completed"})
        self.assertIn("/models/flux-dev-image/estimate-cost", session.calls[0][1])
        self.assertIn("/api/v1/flux-dev-image", session.calls[1][1])
        self.assertIn("/predictions/request-1/result", session.calls[2][1])
        self.assertTrue(all(call[2]["headers"]["x-api-key"] == "do-not-log-this" for call in session.calls))
        with self.assertRaisesRegex(ValueError, "curated"):
            provider.submit("../unlisted-model", payload)
        with self.assertRaisesRegex(ValueError, "request id"):
            provider.result("..")

    def test_output_url_requires_exact_https_host_and_no_redirect_escape(self):
        class Response:
            def __init__(self, status, headers):
                self.status_code = status
                self.headers = headers
                self.closed = False

            def close(self):
                self.closed = True

        redirect = Response(302, {"Location": "https://127.0.0.1/image.png"})
        calls = []

        def get(url, **kwargs):
            calls.append(url)
            return redirect

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(media.MediaProviderError, "trusted host"):
                media.download_verified_image(
                    "https://api.muapi.ai/image.png",
                    Path(tmp) / "result",
                    {"api.muapi.ai"},
                    get=get,
                    resolve=lambda _host: {"8.8.8.8"},
                )
        self.assertEqual(calls, ["https://api.muapi.ai/image.png"])
        self.assertTrue(redirect.closed)
        with self.assertRaisesRegex(media.MediaProviderError, "HTTPS"):
            media._validate_https_url("http://api.muapi.ai/image.png", {"api.muapi.ai"})
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(media.MediaProviderError, "non-public"):
                media.download_verified_image(
                    "https://api.muapi.ai/image.png",
                    Path(tmp) / "private",
                    {"api.muapi.ai"},
                    get=lambda *_args, **_kwargs: self.fail("must reject private DNS"),
                    resolve=lambda _host: {"127.0.0.1"},
                )

    def test_lipsync_download_requires_mp4_mime_signature_and_size_cap(self):
        class Response:
            status_code = 200

            def __init__(self, data, content_type="video/mp4"):
                self.headers = {"Content-Type": content_type, "Content-Length": str(len(data))}
                self.data = data

            def iter_content(self, chunk_size):
                yield self.data

            def close(self):
                pass

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(media.MediaProviderError, "MIME type"):
                media.download_verified_lipsync_video(
                    "https://api.muapi.ai/lipsync.mp4",
                    Path(tmp) / "bad-mime",
                    {"api.muapi.ai"},
                    get=lambda *_args, **_kwargs: Response(b"not mp4", "video/quicktime"),
                    resolve=lambda _host: {"8.8.8.8"},
                )
            with self.assertRaisesRegex(media.MediaProviderError, "MP4"):
                media.download_verified_lipsync_video(
                    "https://api.muapi.ai/lipsync.mp4",
                    Path(tmp) / "bad-file",
                    {"api.muapi.ai"},
                    get=lambda *_args, **_kwargs: Response(b"not mp4"),
                    resolve=lambda _host: {"8.8.8.8"},
                )
            with self.assertRaisesRegex(media.MediaProviderError, "size limit"):
                media.download_verified_lipsync_video(
                    "https://api.muapi.ai/lipsync.mp4",
                    Path(tmp) / "large",
                    {"api.muapi.ai"},
                    get=lambda *_args, **_kwargs: Response(b"\x00\x00\x00\x18ftypmp420000"),
                    resolve=lambda _host: {"8.8.8.8"},
                    max_bytes=4,
                )

    def test_invalid_mime_bytes_and_oversized_downloads_are_rejected(self):
        class Response:
            status_code = 200

            def __init__(self, data, content_type="image/png"):
                self.headers = {"Content-Type": content_type, "Content-Length": str(len(data))}
                self.data = data

            def iter_content(self, chunk_size):
                yield self.data

            def close(self):
                pass

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(media.MediaProviderError, "bytes are invalid"):
                media.download_verified_image(
                    "https://api.muapi.ai/image.png",
                    Path(tmp) / "bad",
                    {"api.muapi.ai"},
                    get=lambda *_args, **_kwargs: Response(b"not an image"),
                    resolve=lambda _host: {"8.8.8.8"},
                )
            with self.assertRaisesRegex(media.MediaProviderError, "size limit"):
                media.download_verified_image(
                    "https://api.muapi.ai/image.png",
                    Path(tmp) / "large",
                    {"api.muapi.ai"},
                    get=lambda *_args, **_kwargs: Response(b"12345"),
                    resolve=lambda _host: {"8.8.8.8"},
                    max_bytes=4,
                )
            with self.assertRaisesRegex(media.MediaProviderError, "MIME type"):
                media.download_verified_image(
                    "https://api.muapi.ai/image.png",
                    Path(tmp) / "mismatch",
                    {"api.muapi.ai"},
                    get=lambda *_args, **_kwargs: Response(_png_bytes(), "image/jpeg"),
                    resolve=lambda _host: {"8.8.8.8"},
                )

    def test_non_interactive_run_cannot_confirm_provider_submission(self):
        with mock.patch.object(media.sys, "stdin", io.StringIO("")), mock.patch.object(
            media.sys, "stdout", io.StringIO("")
        ):
            with self.assertRaisesRegex(media.MediaProviderError, "interactive terminal"):
                media._human_confirmation("SUBMIT", "quote", "SUBMIT job USD 0.02")

    def test_cost_cap_and_trusted_host_configuration_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "MEDIA_PROVIDER_MAX_USD"):
            media.configured_cost_cap(None)
        with self.assertRaisesRegex(ValueError, "positive"):
            media.configured_cost_cap("NaN")
        with self.assertRaisesRegex(ValueError, "wildcards"):
            media.trusted_output_hosts("*.muapi.ai")
        with self.assertRaisesRegex(ValueError, "local or internal"):
            media.trusted_output_hosts("localhost")


if __name__ == "__main__":
    unittest.main()
