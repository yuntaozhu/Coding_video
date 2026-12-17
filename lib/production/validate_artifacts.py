"""Lightweight artifact checks against schemas/artifacts (no jsonschema required)."""

from __future__ import annotations

import hashlib
import json
import math
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = ROOT / "schemas" / "artifacts"

# Hybrid Remotion/media split (Medium Remotion+agent practice)
VISUAL_MODES = frozenset(
    {
        "code_motion",
        "generated_plate",
        "hybrid",
        "live_action",
        "static_graphic",
    }
)

# Picture stack for a shot. visual_mode stays the plate/code split.
LOOKS = frozenset(
    {
        "remotion_2d",
        "remotion_3d",
        "babylon_3d",
        "pixi_2d",
        "sim_bake",
        "offline_clip",
        "shader_bg",
        "manim",
        "hyperframes",
    }
)

SCENE_ENGINES = frozenset(
    {
        "remotion",
        "manim",
        "hyperframes",
        "blender",
        "ltx",
        "ffmpeg",
        "openmotion",
    }
)

IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".webp", ".exr"})
SIM_FRAME_DIRS = ("artifacts/sim_frames", "public/sim")


def validate_scene_plan(plan: dict[str, Any]) -> list[str]:
    """Return error strings; empty means structurally OK for compose."""
    errors: list[str] = []
    if not isinstance(plan, dict):
        return ["scene_plan must be an object"]

    scenes = plan.get("scenes")
    if not isinstance(scenes, list):
        return ["scene_plan.scenes must be an array"]
    if not scenes:
        errors.append("scene_plan.scenes is empty")
        return errors

    if "delivery_promise" not in plan:
        errors.append("scene_plan missing delivery_promise")

    ids: set[str] = set()
    labeled_modes = 0
    for i, scene in enumerate(scenes):
        prefix = f"scenes[{i}]"
        if not isinstance(scene, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        sid = scene.get("id")
        if not sid:
            errors.append(f"{prefix}: missing id")
        elif sid in ids:
            errors.append(f"{prefix}: duplicate id {sid!r}")
        else:
            ids.add(str(sid))
        if not scene.get("type"):
            errors.append(f"{prefix}: missing type")
        if not scene.get("shot_intent"):
            errors.append(f"{prefix}: missing shot_intent")
        mode = scene.get("visual_mode")
        if mode is not None and mode != "":
            labeled_modes += 1
            if str(mode) not in VISUAL_MODES:
                errors.append(
                    f"{prefix}: visual_mode {mode!r} not in {sorted(VISUAL_MODES)}"
                )
        look = scene.get("look")
        if look is not None and look != "":
            if str(look) not in LOOKS:
                errors.append(f"{prefix}: look {look!r} not in {sorted(LOOKS)}")
        engine = scene.get("engine")
        if engine is not None and engine != "":
            if str(engine) not in SCENE_ENGINES:
                errors.append(f"{prefix}: engine {engine!r} not in {sorted(SCENE_ENGINES)}")
        anchors = scene.get("anchors")
        if anchors is not None and not isinstance(anchors, list):
            errors.append(f"{prefix}: anchors must be an array")
        elif isinstance(anchors, list):
            for j, a in enumerate(anchors):
                if not isinstance(a, dict):
                    errors.append(f"{prefix}.anchors[{j}]: must be an object")
                    continue
                if not a.get("id"):
                    errors.append(f"{prefix}.anchors[{j}]: missing id")
                for key in ("t_start", "t_end"):
                    if key in a:
                        try:
                            float(a[key])
                        except (TypeError, ValueError):
                            errors.append(f"{prefix}.anchors[{j}].{key} must be a number")
        has_span = ("start_sec" in scene and "end_sec" in scene) or "duration_sec" in scene
        if not has_span and not scene.get("exclude_from_vo_sync"):
            errors.append(f"{prefix}: need start_sec/end_sec or duration_sec")
        if "start_sec" in scene and "end_sec" in scene:
            try:
                if float(scene["end_sec"]) < float(scene["start_sec"]):
                    errors.append(f"{prefix}: end_sec < start_sec")
            except (TypeError, ValueError):
                errors.append(f"{prefix}: start_sec/end_sec must be numbers")

    # Opt-in: set require_visual_mode true (init_pipeline does for new Remotion defs)
    if plan.get("require_visual_mode") and scenes and labeled_modes < len(scenes):
        missing = len(scenes) - labeled_modes
        errors.append(
            f"visual_mode missing on {missing}/{len(scenes)} scenes "
            "(set code_motion | generated_plate | hybrid | live_action | static_graphic)"
        )

    return errors


def sim_bake_present(project: Path) -> bool:
    """True when a sim_bake shot has a pose file or at least one baked frame."""
    if (project / "artifacts" / "sim.json").is_file():
        return True
    for rel in SIM_FRAME_DIRS:
        folder = project / rel
        if not folder.is_dir():
            continue
        for child in folder.iterdir():
            if child.is_file() and child.suffix.lower() in IMAGE_SUFFIXES:
                return True
    return False


def load_schema_doc(name: str) -> dict[str, Any] | None:
    path = SCHEMAS / f"{name}.schema.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def validate_edl(edl: dict[str, Any]) -> list[str]:
    """Structural checks for artifacts/edl.json (footage-reel cut source of truth)."""
    errors: list[str] = []
    if not isinstance(edl, dict):
        return ["edl must be an object"]
    output = edl.get("output")
    if not isinstance(output, dict):
        errors.append("edl.output must be an object")
    else:
        for key in ("width", "height", "fps"):
            if key not in output:
                errors.append(f"edl.output missing {key}")
    timeline = edl.get("timeline")
    if not isinstance(timeline, list) or not timeline:
        errors.append("edl.timeline must be a non-empty array")
        return errors
    allowed = frozenset({"clip", "quad", "endcard", "still"})
    for i, beat in enumerate(timeline):
        prefix = f"timeline[{i}]"
        if not isinstance(beat, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        if not beat.get("beat"):
            errors.append(f"{prefix}: missing beat id")
        btype = beat.get("type")
        if btype not in allowed:
            errors.append(f"{prefix}: type {btype!r} not in {sorted(allowed)}")
            continue
        if btype == "clip":
            if not beat.get("source"):
                errors.append(f"{prefix}: clip needs source")
            if beat.get("start") is None and beat.get("duration") is None:
                errors.append(f"{prefix}: clip needs start/end or duration")
        elif btype == "quad":
            cells = beat.get("cells")
            if not isinstance(cells, list) or len(cells) != 4:
                errors.append(f"{prefix}: quad needs exactly 4 cells")
            if beat.get("duration") is None:
                errors.append(f"{prefix}: quad needs duration")
        elif btype == "endcard" and beat.get("duration") is None:
            errors.append(f"{prefix}: endcard needs duration")
    return errors


def validate_research_brief(brief: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(brief, dict):
        return ["research_brief must be an object"]
    if not brief.get("topic"):
        errors.append("research_brief missing topic")
    claims = brief.get("claims")
    sources = brief.get("sources")
    if not isinstance(claims, list) or not claims:
        errors.append("research_brief.claims must be a non-empty array")
        return errors
    if not isinstance(sources, list) or not sources:
        errors.append("research_brief.sources must be a non-empty array")
        return errors
    source_ids = {s.get("id") for s in sources if isinstance(s, dict)}
    for i, claim in enumerate(claims):
        if not isinstance(claim, dict):
            errors.append(f"claims[{i}] must be an object")
            continue
        if not claim.get("text"):
            errors.append(f"claims[{i}] missing text")
        ids = claim.get("source_ids") or []
        if not ids:
            errors.append(f"claims[{i}] missing source_ids")
        for sid in ids:
            if sid not in source_ids:
                errors.append(f"claims[{i}] cites unknown source_id {sid!r}")
    for i, src in enumerate(sources):
        if not isinstance(src, dict) or not src.get("id") or not src.get("title"):
            errors.append(f"sources[{i}] needs id and title")
    return errors


def validate_asset_manifest(
    manifest: dict[str, Any],
    project: Path | None = None,
    *,
    require_approval: bool = False,
) -> list[str]:
    errors: list[str] = []
    assets = manifest.get("assets") if isinstance(manifest, dict) else None
    if not isinstance(assets, list) or not assets:
        return ["asset_manifest.assets must be a non-empty array"]
    sources = {
        "unknown",
        "user",
        "ideogram",
        "flux",
        "stock",
        "generated",
        "library",
        "series",
        "other",
    }
    for i, a in enumerate(assets):
        if not isinstance(a, dict):
            errors.append(f"assets[{i}] must be an object")
            continue
        for field in ("id", "filename", "role"):
            if not isinstance(a.get(field), str) or not a[field].strip():
                errors.append(f"assets[{i}].{field} is required")
        source = a.get("source")
        if not isinstance(source, str) or source not in sources:
            errors.append(f"assets[{i}].source must identify the asset origin or be 'unknown'")
        elif source in {"stock", "library", "series", "other"} and (
            not isinstance(a.get("source_reference"), str)
            or not a["source_reference"].strip()
        ):
            errors.append(f"assets[{i}].source_reference is required for source '{source}'")
        if not isinstance(a.get("license"), str) or not a["license"].strip():
            errors.append(f"assets[{i}].license is required; use 'unknown' if not recorded")
        license_status = a.get("license_status")
        if not isinstance(license_status, str) or license_status not in {
            "unverified",
            "user_confirmed",
        }:
            errors.append(f"assets[{i}].license_status must be unverified or user_confirmed")
        elif (
            license_status == "user_confirmed"
            and isinstance(a.get("license"), str)
            and a["license"].strip().lower() == "unknown"
        ):
            errors.append(
                f"assets[{i}].license_status cannot be user_confirmed when license is unknown"
            )

        status = a.get("status")
        if not isinstance(status, str) or status not in {"needed", "present", "missing"}:
            errors.append(f"assets[{i}].status must be needed, present, or missing")

        approval = a.get("approval")
        approval_status = approval.get("status") if isinstance(approval, dict) else None
        if not isinstance(approval, dict):
            errors.append(f"assets[{i}].approval must be an object")
        elif not isinstance(approval_status, str) or approval_status not in {
            "pending",
            "approved",
            "not_required",
            "rejected",
        }:
            errors.append(
                f"assets[{i}].approval.status must be pending, approved, not_required, or rejected"
            )
        elif approval_status == "approved":
            if not isinstance(approval.get("by"), str) or not approval["by"].strip():
                errors.append(f"assets[{i}].approval.by is required for approved assets")
            approved_at = approval.get("at")
            if not isinstance(approved_at, str):
                errors.append(f"assets[{i}].approval.at must be an ISO date for approved assets")
            else:
                try:
                    date.fromisoformat(approved_at)
                except ValueError:
                    errors.append(f"assets[{i}].approval.at must be an ISO date for approved assets")
        elif approval_status == "not_required":
            if not isinstance(approval.get("reason"), str) or not approval["reason"].strip():
                errors.append(
                    f"assets[{i}].approval.reason is required when approval is not_required"
                )
        elif approval_status == "rejected":
            errors.append(f"assets[{i}] approval is rejected")
        elif require_approval:
            errors.append(f"assets[{i}] approval is pending")

        if "generation" in a:
            generation = a["generation"]
            prefix = f"assets[{i}].generation"
            if not isinstance(generation, dict):
                errors.append(f"{prefix} must be an object")
            else:
                for field in ("provider", "gateway", "model", "operation", "prompt", "job_id"):
                    if not isinstance(generation.get(field), str) or not generation[field].strip():
                        errors.append(f"{prefix}.{field} must be a non-empty string")
                if generation.get("operation") not in {"text-to-image", "image-to-image", "lip-sync"}:
                    errors.append(
                        f"{prefix}.operation must be text-to-image, image-to-image, or lip-sync"
                    )
                if not isinstance(generation.get("parameters"), dict):
                    errors.append(f"{prefix}.parameters must be an object")
                digest = generation.get("sha256")
                if (
                    not isinstance(digest, str)
                    or len(digest) != 64
                    or any(char not in "0123456789abcdef" for char in digest)
                ):
                    errors.append(f"{prefix}.sha256 must be a lowercase SHA-256 digest")
                if generation.get("rights_review_status") not in {"unreviewed", "reviewed"}:
                    errors.append(f"{prefix}.rights_review_status must be unreviewed or reviewed")
                usage = generation.get("usage")
                if not isinstance(usage, dict):
                    errors.append(f"{prefix}.usage must be an object")
                else:
                    for field in ("estimated_cost_usd", "actual_cost_usd", "currency"):
                        if field not in usage:
                            errors.append(f"{prefix}.usage.{field} is required")
                    estimated = usage.get("estimated_cost_usd")
                    actual = usage.get("actual_cost_usd")
                    if (
                        isinstance(estimated, bool)
                        or not isinstance(estimated, (int, float))
                        or not math.isfinite(float(estimated))
                        or estimated < 0
                    ):
                        errors.append(f"{prefix}.usage.estimated_cost_usd must be non-negative")
                    if actual is not None and (
                        isinstance(actual, bool)
                        or not isinstance(actual, (int, float))
                        or not math.isfinite(float(actual))
                        or actual < 0
                    ):
                        errors.append(f"{prefix}.usage.actual_cost_usd must be null or non-negative")
                    if usage.get("currency") != "USD":
                        errors.append(f"{prefix}.usage.currency must be USD")

        if project is not None:
            rel = (
                a["path"]
                if "path" in a
                else f"public/props/{a.get('filename')}"
            )
            if not isinstance(rel, str) or not rel.strip():
                errors.append(f"assets[{i}].path must be a non-empty local path")
            else:
                full = (project / rel).resolve()
                try:
                    full.relative_to(project.resolve())
                except ValueError:
                    errors.append(f"assets[{i}].path must resolve inside the project: {rel}")
                else:
                    if not full.is_file() or full.stat().st_size == 0:
                        errors.append(f"assets[{i}] file missing or empty: {rel}")
                    elif status != "present":
                        errors.append(
                            f"assets[{i}].status must be present when the local file exists"
                        )
                    generation = a.get("generation")
                    digest = generation.get("sha256") if isinstance(generation, dict) else None
                    if (
                        full.is_file()
                        and isinstance(digest, str)
                        and len(digest) == 64
                        and not any(char not in "0123456789abcdef" for char in digest)
                        and sha256_file(full) != digest
                    ):
                        errors.append(f"assets[{i}].generation.sha256 does not match the local file")
    return errors


def sha256_file(path: Path) -> str:
    """Hash a file without loading the complete render into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_render_review(
    review: dict[str, Any],
    project: Path,
    render: Path,
    render_sha256: str | None = None,
) -> list[str]:
    """Check that the review closes findings against the exact current render."""
    if not isinstance(review, dict):
        return ["render_review must be an object"]

    errors: list[str] = []
    if review.get("version") != "1.0":
        errors.append("version must be '1.0'")

    render_record = review.get("render")
    if not isinstance(render_record, dict):
        errors.append("render must contain path and sha256")
    else:
        try:
            expected_path = render.resolve().relative_to(project.resolve()).as_posix()
        except ValueError:
            expected_path = None
        if not expected_path:
            errors.append("current render must be inside the project directory")
        elif render_record.get("path") != expected_path:
            errors.append(f"render.path must match current render {expected_path!r}")

        digest = render_record.get("sha256")
        if not isinstance(digest, str) or len(digest) != 64:
            errors.append("render.sha256 must be a 64-character SHA-256 hex digest")
        elif any(char not in "0123456789abcdef" for char in digest.lower()):
            errors.append("render.sha256 must be a 64-character SHA-256 hex digest")
        else:
            current_hash = render_sha256 or sha256_file(render)
            if digest.lower() != current_hash:
                errors.append("render.sha256 does not match the current render")

    for field in ("reviewer", "summary"):
        if not isinstance(review.get(field), str) or not review[field].strip():
            errors.append(f"{field} must be a non-empty string")

    findings = review.get("findings")
    if not isinstance(findings, list):
        errors.append("findings must be an array (use [] when the review found no issues)")
    else:
        resolutions = {"fixed", "accepted", "not_a_defect"}
        fixed_ids: list[str] = []
        for index, finding in enumerate(findings):
            prefix = f"findings[{index}]"
            if not isinstance(finding, dict):
                errors.append(f"{prefix} must be an object")
                continue
            for field in ("id", "timecode", "issue", "evidence"):
                if not isinstance(finding.get(field), str) or not finding[field].strip():
                    errors.append(f"{prefix}.{field} must be a non-empty string")
            if finding.get("resolution") not in resolutions:
                errors.append(
                    f"{prefix}.resolution must be one of {sorted(resolutions)}"
                )
            # Prefer machine check_id for repair loop; fall back to finding id.
            check_id = finding.get("check_id")
            if check_id is not None and (
                not isinstance(check_id, str) or not check_id.strip()
            ):
                errors.append(f"{prefix}.check_id must be a non-empty string when set")
            if finding.get("resolution") == "fixed":
                fixed_ids.append(str(check_id or finding.get("id") or ""))

        # VibeVideoBench-style: "fixed" requires the review to bind a new render.
        # If prior_render.sha256 is recorded and equals current, the film was not redelivered.
        prior = review.get("prior_render")
        if fixed_ids and isinstance(prior, dict):
            prior_hash = prior.get("sha256")
            current = None
            render_record = review.get("render")
            if isinstance(render_record, dict):
                current = render_record.get("sha256")
            if (
                isinstance(prior_hash, str)
                and isinstance(current, str)
                and prior_hash.lower() == current.lower()
            ):
                errors.append(
                    "findings marked fixed but prior_render.sha256 equals render.sha256 — "
                    "re-render after the fix, then update the review"
                )

        # Geometry / VO check_ids marked fixed must not still fail in geometry_report
        geom_path = project / "artifacts" / "geometry_report.json"
        if fixed_ids and geom_path.is_file():
            try:
                geom = json.loads(geom_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                geom = None
            if isinstance(geom, dict):
                open_errors = {
                    str(r.get("check_id"))
                    for r in (geom.get("residuals") or [])
                    if isinstance(r, dict)
                    and r.get("severity") == "error"
                    and r.get("check_id")
                }
                still_open = [cid for cid in fixed_ids if cid in open_errors]
                for cid in still_open:
                    errors.append(
                        f"finding check_id {cid!r} marked fixed but still open in geometry_report"
                    )

    return errors
