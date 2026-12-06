"""Unit tests for scene_plan visual_mode + slideshow plate_overreliance."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import pipeline_gate  # noqa: E402
from lib.production.slideshow_risk import score_slideshow_risk  # noqa: E402
from frame_purity import hits_in_text, scan_project  # noqa: E402
from lib.production.validate_artifacts import (  # noqa: E402
    LOOKS,
    VISUAL_MODES,
    sha256_file,
    sim_bake_present,
    validate_render_review,
    validate_scene_plan,
)


def _scene(i: int, **kw):
    base = {
        "id": f"s{i}",
        "type": "video",
        "shot_intent": f"intent {i}",
        "duration_sec": 2.0,
    }
    base.update(kw)
    return base


class ValidateScenePlanTests(unittest.TestCase):
    def test_accepts_known_visual_modes(self):
        for mode in sorted(VISUAL_MODES):
            errs = validate_scene_plan(
                {
                    "delivery_promise": "teacher_explainer",
                    "scenes": [_scene(1, visual_mode=mode)],
                }
            )
            self.assertEqual(errs, [], msg=mode)

    def test_rejects_unknown_visual_mode(self):
        errs = validate_scene_plan(
            {
                "delivery_promise": "x",
                "scenes": [_scene(1, visual_mode="ken_burns_only")],
            }
        )
        self.assertTrue(any("visual_mode" in e for e in errs))

    def test_require_visual_mode_opt_in(self):
        errs = validate_scene_plan(
            {
                "delivery_promise": "x",
                "require_visual_mode": True,
                "scenes": [_scene(1)],
            }
        )
        self.assertTrue(any("visual_mode missing" in e for e in errs))

    def test_legacy_without_mode_ok_when_not_required(self):
        errs = validate_scene_plan(
            {"delivery_promise": "x", "scenes": [_scene(1)]}
        )
        self.assertEqual(errs, [])

    def test_accepts_known_looks(self):
        self.assertIn("babylon_3d", LOOKS)
        self.assertIn("pixi_2d", LOOKS)
        for look in sorted(LOOKS):
            errs = validate_scene_plan(
                {
                    "delivery_promise": "x",
                    "scenes": [_scene(1, look=look)],
                }
            )
            self.assertEqual(errs, [], msg=look)

    def test_rejects_unknown_look(self):
        errs = validate_scene_plan(
            {
                "delivery_promise": "x",
                "scenes": [_scene(1, look="pixi")],
            }
        )
        self.assertTrue(any("look" in e for e in errs))


class PlateOverrelianceTests(unittest.TestCase):
    def test_all_plates_high_score(self):
        scenes = [_scene(i, visual_mode="generated_plate") for i in range(4)]
        risk = score_slideshow_risk(scenes)
        plate = risk["dimensions"]["plate_overreliance"]
        self.assertGreaterEqual(plate["score"], 4.0)

    def test_mixed_modes_low_score(self):
        scenes = [
            _scene(1, visual_mode="code_motion"),
            _scene(2, visual_mode="generated_plate"),
            _scene(3, visual_mode="hybrid"),
        ]
        risk = score_slideshow_risk(scenes)
        plate = risk["dimensions"]["plate_overreliance"]
        self.assertLess(plate["score"], 3.0)

    def test_unlabeled_soft_hint(self):
        scenes = [_scene(i) for i in range(3)]
        risk = score_slideshow_risk(scenes)
        plate = risk["dimensions"]["plate_overreliance"]
        self.assertLess(plate["score"], 2.0)


class DeferredVoiceoverGateTests(unittest.TestCase):
    def test_deferred_voiceover_warns_at_compose_and_blocks_at_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "demo"
            (proj / "artifacts").mkdir(parents=True)
            (proj / "public" / "audio").mkdir(parents=True)
            (proj / "public" / "audio" / "vo_full.mp3").write_bytes(b"fake")
            (proj / "pipeline.yaml").write_text("render_runtime: ffmpeg\n", encoding="utf-8")
            (proj / "project.json").write_text(
                json.dumps(
                    {
                        "name": "demo",
                        "brand": "shixing",
                        "render_runtime": "ffmpeg",
                        "audio": {"voiceover": {"status": "deferred"}},
                    }
                ),
                encoding="utf-8",
            )
            (proj / "artifacts" / "scene_plan.json").write_text(
                json.dumps(
                    {
                        "delivery_promise": "teacher_explainer",
                        "scenes": [
                            {
                                "id": "s1",
                                "type": "blender",
                                "start_sec": 0.0,
                                "end_sec": 10.0,
                                "shot_intent": "hook",
                                "narrative_role": "hook",
                                "visual_mode": "code_motion",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            with mock.patch.object(pipeline_gate, "_ffprobe_duration", return_value=5.0):
                errors_c, warnings_c, _ = pipeline_gate.check_project(proj, "compose")
                self.assertEqual(errors_c, [])
                self.assertTrue(any("deferred" in w for w in warnings_c))

                errors_done, _, _ = pipeline_gate.check_project(proj, "complete")
                self.assertTrue(any("drift" in e for e in errors_done))
                self.assertTrue(any("deferred" in e for e in errors_done))


def _gated_remotion(tmp: str, scene: dict, src: str | None = None) -> Path:
    proj = Path(tmp) / "demo"
    (proj / "artifacts").mkdir(parents=True)
    (proj / "pipeline.yaml").write_text("render_runtime: remotion\n", encoding="utf-8")
    (proj / "project.json").write_text(
        json.dumps(
            {
                "name": "demo",
                "brand": "default",
                "render_runtime": "remotion",
                "style_playbook": "teacher-explainer",
            }
        ),
        encoding="utf-8",
    )
    (proj / "artifacts" / "scene_plan.json").write_text(
        json.dumps(
            {
                "delivery_promise": "teacher_explainer",
                "style_playbook": "teacher-explainer",
                "scenes": [scene],
            }
        ),
        encoding="utf-8",
    )
    if src is not None:
        (proj / "src").mkdir()
        (proj / "src" / "Shot.tsx").write_text(src, encoding="utf-8")
    return proj


class AssetManifestGateTests(unittest.TestCase):
    def test_compose_gate_requires_approval_and_labels_license_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = _gated_remotion(tmp, _scene(1))
            project_json = json.loads((project / "project.json").read_text(encoding="utf-8"))
            project_json["require_asset_manifest"] = True
            (project / "project.json").write_text(json.dumps(project_json), encoding="utf-8")
            (project / "pipeline.yaml").write_text(
                "render_runtime: remotion\nrequire_asset_manifest: true\n",
                encoding="utf-8",
            )
            asset = project / "public" / "props" / "still.jpg"
            asset.parent.mkdir(parents=True)
            asset.write_bytes(b"fixture")
            manifest_path = project / "artifacts" / "asset_manifest.json"
            manifest = {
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
                        "status": "present",
                        "approval": {"status": "pending"},
                    }
                ]
            }
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            errors, warnings, report = pipeline_gate.check_project(project, "compose")

            self.assertTrue(any("approval is pending" in error for error in errors))
            self.assertTrue(
                any(
                    "this gate checks declarations and local files, not rights" in warning
                    for warning in warnings
                )
            )
            check = report["checks"]["asset_manifest"]
            self.assertFalse(check["ok"])
            self.assertEqual(check["unverified_license_count"], 1)
            self.assertFalse(check["rights_verified_by_gate"])

            manifest["assets"][0]["approval"] = {
                "status": "approved",
                "by": "editor",
                "at": "2026-12-06",
            }
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            errors, _, report = pipeline_gate.check_project(project, "compose")
            self.assertFalse(any(error.startswith("asset_manifest:") for error in errors))
            self.assertTrue(report["checks"]["asset_manifest"]["ok"])


class RuntimeLockTests(unittest.TestCase):
    def test_optional_editor_runtimes_are_accepted_when_both_locks_match(self):
        for runtime in ("openmotion", "hyperframes"):
            with self.subTest(runtime=runtime), tempfile.TemporaryDirectory() as tmp:
                project = _gated_remotion(tmp, _scene(1))
                project_json = json.loads((project / "project.json").read_text(encoding="utf-8"))
                project_json["render_runtime"] = runtime
                (project / "project.json").write_text(json.dumps(project_json), encoding="utf-8")
                (project / "pipeline.yaml").write_text(f"render_runtime: {runtime}\n", encoding="utf-8")

                errors, _, report = pipeline_gate.check_project(project, "compose")

                self.assertTrue(report["checks"]["runtime"]["ok"])
                self.assertFalse(any("render_runtime" in error for error in errors))

    def test_optional_editor_runtime_drift_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = _gated_remotion(tmp, _scene(1))
            project_json = json.loads((project / "project.json").read_text(encoding="utf-8"))
            project_json["render_runtime"] = "openmotion"
            (project / "project.json").write_text(json.dumps(project_json), encoding="utf-8")
            (project / "pipeline.yaml").write_text("render_runtime: hyperframes\n", encoding="utf-8")

            errors, _, report = pipeline_gate.check_project(project, "compose")

            self.assertFalse(report["checks"]["runtime"]["ok"])
            self.assertTrue(any("render_runtime drift" in error for error in errors))


class FramePurityTests(unittest.TestCase):
    def test_ignores_comments_and_strings(self):
        text = """
        // Date.now() is banned
        const label = "Math.random()";
        const n = random('title');
        """
        self.assertEqual(hits_in_text(text), [])

    def test_flags_call_sites(self):
        text = "const x = Math.random();\nconst y = random(null);\n"
        labels = [label for _, label in hits_in_text(text)]
        self.assertEqual(labels, ["Math.random()", "random(null)"])

    def test_skips_playwright_and_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp)
            (proj / "src").mkdir()
            (proj / "src" / "Shot.tsx").write_text("const f = useCurrentFrame();\n", encoding="utf-8")
            (proj / "src" / "Shot.test.tsx").write_text("Date.now();\n", encoding="utf-8")
            (proj / "playwright").mkdir()
            (proj / "playwright" / "record-interactive.ts").write_text(
                "Date.now();\n", encoding="utf-8"
            )
            self.assertEqual(scan_project(proj), [])

    def test_gate_blocks_math_random(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = _gated_remotion(
                tmp,
                {
                    "id": "s1",
                    "type": "video",
                    "shot_intent": "hook",
                    "start_sec": 0,
                    "end_sec": 4,
                    "visual_mode": "code_motion",
                    "look": "remotion_2d",
                },
                src="export const n = Math.random();\n",
            )
            errors, _, report = pipeline_gate.check_project(proj, "compose")
            self.assertTrue(any("Math.random()" in e for e in errors))
            self.assertFalse(report["checks"]["frame_purity"]["ok"])

    def test_sim_bake_requires_asset(self):
        with tempfile.TemporaryDirectory() as tmp:
            scene = {
                "id": "s1",
                "type": "video",
                "shot_intent": "collapse",
                "start_sec": 0,
                "end_sec": 4,
                "visual_mode": "code_motion",
                "look": "sim_bake",
            }
            proj = _gated_remotion(tmp, scene, src="export const n = 1;\n")
            self.assertFalse(sim_bake_present(proj))
            errors, _, _ = pipeline_gate.check_project(proj, "compose")
            self.assertTrue(any("sim_bake" in e for e in errors))
            (proj / "artifacts" / "sim.json").write_text("{}\n", encoding="utf-8")
            self.assertTrue(sim_bake_present(proj))
            errors_ok, _, _ = pipeline_gate.check_project(proj, "compose")
            self.assertFalse(any("sim_bake" in e for e in errors_ok))

    def test_example_shot_is_frame_pure(self):
        example = ROOT / "examples" / "remotion-three"
        self.assertTrue((example / "src").is_dir())
        self.assertEqual(scan_project(example), [])


class RenderReviewTests(unittest.TestCase):
    def test_accepts_review_of_current_render_and_closed_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            render = project / "out" / "film.mp4"
            render.parent.mkdir()
            render.write_bytes(b"render bytes")
            review = {
                "version": "1.0",
                "render": {
                    "path": "out/film.mp4",
                    "sha256": sha256_file(render),
                },
                "reviewer": "Cursor agent",
                "summary": "The scene order and sound sync are clear.",
                "findings": [
                    {
                        "id": "opening",
                        "timecode": "00:00:03.200",
                        "issue": "The opening title held too long.",
                        "resolution": "fixed",
                        "evidence": "Reduced the title hold and reviewed this render.",
                    }
                ],
            }

            self.assertEqual(validate_render_review(review, project, render), [])

    def test_rejects_stale_render_and_unresolved_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            render = project / "out" / "film.mp4"
            render.parent.mkdir()
            render.write_bytes(b"new render")
            review = {
                "version": "1.0",
                "render": {"path": "out/film.mp4", "sha256": "0" * 64},
                "reviewer": "Human",
                "summary": "Reviewed.",
                "findings": [
                    {
                        "id": "audio",
                        "timecode": "00:00:18.000",
                        "issue": "Music masks the narration.",
                        "resolution": "open",
                        "evidence": "Not fixed yet.",
                    }
                ],
            }

            errors = validate_render_review(review, project, render)

            self.assertTrue(any("does not match the current render" in e for e in errors))
            self.assertTrue(any("resolution must be one of" in e for e in errors))

            review["findings"][0].pop("timecode")
            errors = validate_render_review(review, project, render)
            self.assertTrue(any("findings[0].timecode" in e for e in errors))

    def test_complete_gate_requires_review_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = _gated_remotion(
                tmp,
                {
                    "id": "s1",
                    "type": "video",
                    "shot_intent": "hook",
                    "start_sec": 0,
                    "end_sec": 4,
                    "visual_mode": "code_motion",
                    "look": "remotion_2d",
                },
                src="export const frame = 1;\n",
            )
            out = project / "out"
            out.mkdir()
            render = out / "video.loudnorm.mp4"
            render.write_bytes(b"x" * 2048)
            render.with_suffix(".sheet.png").write_bytes(b"sheet")

            errors, _, report = pipeline_gate.check_project(project, "complete")

            self.assertTrue(any("missing artifacts/render_review.json" in e for e in errors))
            self.assertFalse(report["checks"]["render_review"]["ok"])
            self.assertEqual(report["checks"]["render_sha256"], sha256_file(render))

            (project / "artifacts" / "render_review.json").write_text(
                json.dumps(
                    {
                        "version": "1.0",
                        "render": {
                            "path": "out/video.loudnorm.mp4",
                            "sha256": sha256_file(render),
                        },
                        "reviewer": "test reviewer",
                        "summary": "Reviewed motion, pacing, and sound.",
                        "findings": [],
                    }
                ),
                encoding="utf-8",
            )
            errors_with_review, _, report_with_review = pipeline_gate.check_project(
                project, "complete"
            )

            self.assertTrue(report_with_review["checks"]["render_review"]["ok"])
            self.assertFalse(
                any(error.startswith("render_review:") for error in errors_with_review)
            )


class VideoMcpToolTests(unittest.TestCase):
    def test_video_mcp_gate_and_copy_lint_wrappers(self):
        import types

        fake_mcp = types.ModuleType("mcp")
        fake_server = types.ModuleType("mcp.server")
        fake_fast = types.ModuleType("mcp.server.fastmcp")

        class _FakeFastMCP:
            def __init__(self, *args, **kwargs):
                pass

            def tool(self):
                return lambda fn: fn

        fake_fast.FastMCP = _FakeFastMCP
        with mock.patch.dict(
            sys.modules,
            {
                "mcp": fake_mcp,
                "mcp.server": fake_server,
                "mcp.server.fastmcp": fake_fast,
            },
        ):
            sys.modules.pop("video_mcp", None)
            import video_mcp as vm

            with tempfile.TemporaryDirectory() as tmp:
                project = _gated_remotion(
                    tmp,
                    {
                        "id": "s1",
                        "type": "video",
                        "shot_intent": "hook",
                        "duration_sec": 4,
                        "visual_mode": "code_motion",
                    },
                    src="export const frame = 1;\n",
                )
                project_json_path = project / "project.json"
                project_json = json.loads(project_json_path.read_text(encoding="utf-8"))
                project_json["brand"] = "video-toolkit"
                project_json_path.write_text(
                    json.dumps(project_json), encoding="utf-8"
                )

                gate = vm.video_pipeline_gate(str(project), "compose")
                self.assertTrue(gate["ok"])

            lint_bad = vm.video_copy_lint(text="欢迎来到拾心学堂", brand="shixing")
            self.assertFalse(lint_bad["ok"])
            self.assertTrue(any(f["match"] == "拾心学堂" for f in lint_bad["findings"]))

            lint_ok = vm.video_copy_lint(text="拾心教育做有温度有力量有质量的教育。", brand="shixing")
            self.assertTrue(lint_ok["ok"])


if __name__ == "__main__":
    unittest.main()
