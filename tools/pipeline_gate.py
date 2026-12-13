#!/usr/bin/env python3
"""OpenMontage-style production gates for toolkit projects.

Usage:
    uv run tools/pipeline_gate.py --project projects/shixing --stage compose
    uv run tools/pipeline_gate.py --project projects/shixing --stage complete
    uv run tools/pipeline_gate.py --project projects/shixing --stage complete --json

Exit 0 when all checks for the stage pass; 1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.production.checkpoint import write_checkpoint  # noqa: E402
from lib.production.delivery_promise import (  # noqa: E402
    DeliveryPromise,
    PromiseType,
    cuts_from_scenes,
)
from lib.production.playbook import load_playbook  # noqa: E402
from lib.production.slideshow_risk import score_slideshow_risk  # noqa: E402
from frame_purity import picture_roots, scan_project  # noqa: E402
from lib.production.geometry_report import (  # noqa: E402
    compose_blocking_errors,
    load_report as load_geometry_report,
)
from lib.production.timing_anchors import validate_anchor_coverage  # noqa: E402
from lib.production.data_segments import check_all as check_data_segments  # noqa: E402
from lib.production.validate_artifacts import (  # noqa: E402
    sha256_file,
    sim_bake_present,
    validate_asset_manifest,
    validate_edl,
    validate_research_brief,
    validate_render_review,
    validate_scene_plan,
)

ALLOWED_RUNTIMES = frozenset({"remotion", "openmotion", "hyperframes", "ffmpeg"})
VO_TOLERANCE_SEC = 1.5
MEDIA_AUDIO = (".mp3", ".wav", ".m4a", ".aac")
RENDER_GLOBS = ("*.loudnorm.mp4", "storyfilm*.mp4", "video*.mp4", "*.mp4")


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_yaml(path: Path) -> dict:
    """Load a small subset of YAML used by pipeline.yaml (no PyYAML required).

    Supports top-level scalars, nested one-level maps for delivery_promise,
    and a stages list of maps with scalar fields.
    """
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if isinstance(data, dict):
            return data
    except ImportError:
        pass

    text = path.read_text(encoding="utf-8")
    data: dict = {}
    current_list: list | None = None
    current_list_key: str | None = None
    current_item: dict | None = None
    nest_key: str | None = None
    nest_map: dict | None = None

    def _parse_scalar(raw: str):
        raw = raw.strip()
        if raw.startswith(("'", '"')) and raw.endswith(("'", '"')) and len(raw) >= 2:
            return raw[1:-1]
        if raw.lower() in ("true", "yes"):
            return True
        if raw.lower() in ("false", "no"):
            return False
        if raw.lower() in ("null", "~", ""):
            return None
        try:
            if "." in raw:
                return float(raw)
            return int(raw)
        except ValueError:
            return raw

    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        stripped = line.strip()

        if indent == 0 and stripped.endswith(":") and ":" == stripped[-1] and stripped.count(":") == 1:
            # key:  (start nest or list)
            key = stripped[:-1].strip()
            if current_item is not None and current_list is not None:
                current_list.append(current_item)
                current_item = None
            nest_key = None
            nest_map = None
            if key == "stages":
                current_list = []
                current_list_key = key
                data[key] = current_list
            else:
                nest_key = key
                nest_map = {}
                data[key] = nest_map
                current_list = None
                current_list_key = None
            continue

        if indent == 0 and ":" in stripped:
            if current_item is not None and current_list is not None:
                current_list.append(current_item)
                current_item = None
            current_list = None
            nest_key = None
            nest_map = None
            key, _, rest = stripped.partition(":")
            data[key.strip()] = _parse_scalar(rest)
            continue

        if current_list is not None and stripped.startswith("- "):
            if current_item is not None:
                current_list.append(current_item)
            rest = stripped[2:].strip()
            current_item = {}
            if ":" in rest:
                k, _, v = rest.partition(":")
                current_item[k.strip()] = _parse_scalar(v)
            continue

        if current_item is not None and indent >= 2 and ":" in stripped:
            k, _, v = stripped.partition(":")
            current_item[k.strip()] = _parse_scalar(v)
            continue

        if nest_map is not None and indent >= 2 and ":" in stripped:
            k, _, v = stripped.partition(":")
            nest_map[k.strip()] = _parse_scalar(v)
            continue

    if current_item is not None and current_list is not None:
        current_list.append(current_item)

    if not data:
        raise SystemExit(f"{path}: could not parse pipeline.yaml")
    return data


def _ffprobe_duration(path: Path) -> float | None:
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            text=True,
        ).strip()
        return float(out)
    except (subprocess.CalledProcessError, ValueError, FileNotFoundError):
        return None


def _vo_duration(project: Path) -> float | None:
    audio = project / "public" / "audio"
    if not audio.is_dir():
        audio = project / "audio"
    if not audio.is_dir():
        return None
    for name in ("vo_full.mp3", "vo_full.wav", "vo_full.m4a"):
        full = audio / name
        if full.exists():
            return _ffprobe_duration(full)
    parts = sorted(
        p
        for p in audio.iterdir()
        if p.suffix.lower() in MEDIA_AUDIO and p.stem.startswith("s") and p.stem[1:].isdigit()
    )
    # Prefer one extension when both .mp3 and .wav exist for the same stem
    by_stem: dict[str, Path] = {}
    for p in parts:
        prev = by_stem.get(p.stem)
        if prev is None or p.suffix.lower() == ".mp3":
            by_stem[p.stem] = p
    parts = [by_stem[k] for k in sorted(by_stem, key=lambda s: int(s[1:]))]
    if not parts:
        return None
    total = 0.0
    for p in parts:
        d = _ffprobe_duration(p)
        if d is None:
            return None
        total += d
    return total


def _find_render(project: Path, project_json: dict) -> Path | None:
    declared = project_json.get("render")
    if declared:
        p = project / declared
        if p.exists():
            return p
        loud = p.with_name(p.stem + ".loudnorm" + p.suffix)
        if loud.exists():
            return loud
    out = project / "out"
    if not out.is_dir():
        return None
    candidates: list[Path] = []
    for pattern in RENDER_GLOBS:
        candidates.extend(out.glob(pattern))
    # Prefer loudnorm masters, then newest
    candidates = [c for c in candidates if c.is_file() and c.stat().st_size > 1000]
    if not candidates:
        return None
    loudnorms = [c for c in candidates if "loudnorm" in c.name]
    pool = loudnorms or candidates
    return max(pool, key=lambda p: p.stat().st_mtime)


def _find_final_sheet(project: Path, render: Path | None) -> Path | None:
    out = project / "out"
    names = [
        out / "storyfilm.sheet.png",
        out / "video.sheet.png",
        out / "final.sheet.png",
        out / "contact_sheet_final.png",
    ]
    if render:
        names.insert(0, render.with_suffix(".sheet.png"))
        names.insert(0, Path(str(render) + ".sheet.png"))
    for n in names:
        if n.exists():
            return n
    # Accept *.sheet.png newer than render
    if out.is_dir():
        sheets = list(out.glob("*.sheet.png"))
        if sheets:
            return max(sheets, key=lambda p: p.stat().st_mtime)
    return None


def _scene_span(scenes: list[dict]) -> float:
    total = 0.0
    for s in scenes:
        if s.get("exclude_from_vo_sync") or s.get("type") == "end_card":
            continue
        if "start_sec" in s and "end_sec" in s:
            total += float(s["end_sec"]) - float(s["start_sec"])
        elif "duration_sec" in s:
            total += float(s["duration_sec"])
    return total


def check_project(project: Path, stage: str) -> tuple[list[str], list[str], dict]:
    """Return (errors, warnings, report)."""
    errors: list[str] = []
    warnings: list[str] = []
    report: dict = {"project": str(project), "stage": stage, "checks": {}}

    pj_path = project / "project.json"
    if not pj_path.exists():
        errors.append("missing project.json")
        return errors, warnings, report
    project_json = _load_json(pj_path)
    report["project_json"] = {
        "phase": project_json.get("phase"),
        "brand": project_json.get("brand"),
        "render_runtime": project_json.get("render_runtime"),
    }

    # --- runtime lock ---
    runtime = project_json.get("render_runtime")
    pipe_path = project / "pipeline.yaml"
    pipe: dict = {}
    if not pipe_path.exists():
        errors.append("missing pipeline.yaml (required for gated projects)")
    else:
        pipe = _load_yaml(pipe_path)
        pipe_runtime = pipe.get("render_runtime")
        if runtime is None:
            errors.append("project.json missing render_runtime")
        elif runtime not in ALLOWED_RUNTIMES:
            errors.append(f"invalid render_runtime: {runtime!r}")
        elif pipe_runtime is None:
            errors.append("pipeline.yaml missing render_runtime")
        elif pipe_runtime != runtime:
            errors.append(
                f"render_runtime drift: project.json={runtime!r} "
                f"pipeline.yaml={pipe_runtime!r} (project.json is source of truth)"
            )
    report["checks"]["runtime"] = {
        "project": runtime,
        "pipeline": pipe.get("render_runtime"),
        "ok": not any("render_runtime" in e for e in errors),
    }

    # --- brand ---
    brand = project_json.get("brand")
    if not brand:
        errors.append("project.json missing brand")
    else:
        brand_dir = ROOT / "brands" / brand
        if not brand_dir.is_dir() or not (brand_dir / "brand.json").exists():
            if brand == "video-toolkit":
                warnings.append("brand video-toolkit: ensure design.md locks palette")
            else:
                errors.append(f"missing brands/{brand}/brand.json")
    report["checks"]["brand"] = brand

    require_research = bool(
        pipe.get("require_research_brief")
        or project_json.get("require_research_brief")
        or (project_json.get("style_playbook") == "documentary-stills")
        or (pipe.get("style_playbook") == "documentary-stills")
    )
    require_manifest = bool(
        pipe.get("require_asset_manifest")
        or project_json.get("require_asset_manifest")
        or (project_json.get("style_playbook") == "documentary-stills")
        or (pipe.get("style_playbook") == "documentary-stills")
    )
    require_dramatron = bool(
        pipe.get("require_dramatron")
        or project_json.get("require_dramatron")
        or pipe.get("name") == "story-film"
        or project_json.get("template") == "story-film"
    )

    if stage in ("compose", "qc", "complete") and require_research:
        rb_path = project / "artifacts" / "research_brief.json"
        if not rb_path.exists():
            errors.append(
                "missing artifacts/research_brief.json "
                "(documentary / require_research_brief)"
            )
        else:
            rb_errors = validate_research_brief(_load_json(rb_path))
            for e in rb_errors:
                errors.append(f"research_brief: {e}")
            report["checks"]["research_brief"] = {
                "path": str(rb_path),
                "ok": not rb_errors,
            }

    if stage in ("compose", "qc", "complete") and require_manifest:
        am_path = project / "artifacts" / "asset_manifest.json"
        if not am_path.exists():
            errors.append(
                "missing artifacts/asset_manifest.json "
                "(named asset pack / require_asset_manifest)"
            )
        else:
            manifest = _load_json(am_path)
            am_errors = validate_asset_manifest(
                manifest, project, require_approval=True
            )
            for e in am_errors:
                errors.append(f"asset_manifest: {e}")
            assets = manifest.get("assets", []) if isinstance(manifest, dict) else []
            if not isinstance(assets, list):
                assets = []
            unverified_licenses = sum(
                1
                for asset in assets
                if isinstance(asset, dict)
                and asset.get("license_status") == "unverified"
            )
            if unverified_licenses:
                warnings.append(
                    f"asset_manifest: {unverified_licenses} license declaration(s) "
                    "are unverified; this gate checks declarations and local files, not rights"
                )
            report["checks"]["asset_manifest"] = {
                "path": str(am_path),
                "ok": not am_errors,
                "asset_count": len(assets),
                "unverified_license_count": unverified_licenses,
                "rights_verified_by_gate": False,
            }

    if stage in ("compose", "qc", "complete") and require_dramatron:
        from lib.scripting.dramatron import story_film_readiness

        ready = story_film_readiness(project)
        report["checks"]["dramatron"] = {
            "ok": ready["ok"],
            "errors": ready["errors"],
            "warnings": ready["warnings"],
            "detail": ready.get("checks"),
        }
        for e in ready["errors"]:
            errors.append(f"dramatron: {e}")
        for w in ready["warnings"]:
            # Stub shot language blocks complete; warn earlier
            if stage == "complete" and "stub" in w.lower():
                errors.append(f"dramatron: {w}")
            else:
                warnings.append(f"dramatron: {w}")

    # --- footage-reel EDL (ffmpeg cut source of truth) ---
    pipe_name = str(pipe.get("name") or "")
    edl_path = project / "artifacts" / "edl.json"
    footage_reel = runtime == "ffmpeg" and (
        pipe_name == "footage-reel"
        or edl_path.is_file()
    )
    if footage_reel and stage in ("compose", "qc", "complete"):
        if not edl_path.is_file():
            errors.append(
                "footage-reel / ffmpeg: missing artifacts/edl.json "
                "(confirm the plan, then write the EDL before compose)"
            )
            report["checks"]["edl"] = {"ok": False, "path": str(edl_path)}
        else:
            edl = _load_json(edl_path)
            edl_errors = validate_edl(edl)
            for ee in edl_errors:
                errors.append(f"edl: {ee}")
            report["checks"]["edl"] = {
                "ok": not edl_errors,
                "path": str(edl_path),
                "beats": len(edl.get("timeline") or []) if isinstance(edl, dict) else 0,
                "errors": edl_errors,
            }
        self_eval_path = project / "artifacts" / "vibe_self_eval.json"
        if self_eval_path.is_file():
            report["checks"]["vibe_self_eval"] = {
                "ok": True,
                "path": str(self_eval_path),
            }
        elif stage == "compose":
            warnings.append(
                "missing artifacts/vibe_self_eval.json "
                "(run: uv run tools/vibe_edit.py self-eval --video edit/final.mp4 "
                f"--project {project})"
            )
            report["checks"]["vibe_self_eval"] = {"ok": True, "skipped": True}
        else:
            errors.append(
                "missing artifacts/vibe_self_eval.json "
                "(required before qc/complete for footage reels)"
            )
            report["checks"]["vibe_self_eval"] = {"ok": False, "path": str(self_eval_path)}

    # --- scene_plan ---
    scene_plan_path = project / "artifacts" / "scene_plan.json"
    scenes: list[dict] = []
    plan: dict = {}
    if stage in ("compose", "qc", "complete"):
        if not scene_plan_path.exists():
            if footage_reel:
                errors.append(
                    "missing artifacts/scene_plan.json "
                    "(derive from EDL: vibe_edit render-edl --scene-plan)"
                )
            else:
                errors.append("missing artifacts/scene_plan.json")
        else:
            plan = _load_json(scene_plan_path)
            scenes = plan.get("scenes") or []
            schema_errors = validate_scene_plan(plan)
            for se in schema_errors:
                errors.append(f"scene_plan schema: {se}")
            report["checks"]["scene_plan"] = {
                "path": str(scene_plan_path),
                "scene_count": len(scenes),
                "delivery_promise": plan.get("delivery_promise"),
                "schema_errors": schema_errors,
                "source": plan.get("source"),
            }
            if footage_reel and plan.get("source") not in (None, "vibe_edit_edl"):
                warnings.append(
                    f"footage-reel scene_plan.source={plan.get('source')!r}; "
                    "expected vibe_edit_edl after render-edl --scene-plan"
                )

            # VO sync — sentence anchors replace whole-span ±1.5s when present
            vo_cfg = ((project_json.get("audio") or {}).get("voiceover") or {})
            vo_deferred = str(vo_cfg.get("status") or "").lower() == "deferred"
            # Music-led reels: all beats excluded from VO sync (or explicit deferred)
            music_led = footage_reel and (
                vo_deferred
                or (
                    bool(scenes)
                    and all(
                        isinstance(s, dict)
                        and (s.get("exclude_from_vo_sync") or s.get("type") == "end_card")
                        for s in scenes
                    )
                )
            )
            if music_led and stage == "compose" and not vo_deferred:
                vo_status = str(vo_cfg.get("status") or "").lower()
                if vo_status not in ("none", "skipped"):
                    warnings.append(
                        "footage-reel music-led plan (all beats exclude_from_vo_sync); "
                        "set audio.voiceover.status to none if music-only, or add VO before qc"
                    )
            vo = _vo_duration(project)
            span = _scene_span(scenes)
            anchored = any(
                isinstance(s, dict) and s.get("anchors") for s in scenes
            )
            if anchored:
                anchor_errors = validate_anchor_coverage(plan)
                report["checks"]["vo_anchors"] = {
                    "ok": not anchor_errors,
                    "errors": anchor_errors,
                }
                for ae in anchor_errors:
                    errors.append(f"vo_anchor: {ae}")
                # Still record span drift as warning only when anchors drive timing
                if vo is not None and span > 0:
                    drift = abs(span - vo)
                    report["checks"]["vo_sync"] = {
                        "vo_sec": round(vo, 3),
                        "scene_span_sec": round(span, 3),
                        "drift_sec": round(drift, 3),
                        "deferred": vo_deferred,
                        "mode": "anchors",
                    }
                    if drift > VO_TOLERANCE_SEC:
                        warnings.append(
                            f"VO/scene drift {drift:.1f}s (anchors present; "
                            f"span check is advisory)"
                        )
            elif vo is not None and span > 0:
                drift = abs(span - vo)
                report["checks"]["vo_sync"] = {
                    "vo_sec": round(vo, 3),
                    "scene_span_sec": round(span, 3),
                    "drift_sec": round(drift, 3),
                    "deferred": vo_deferred,
                    "mode": "span",
                }
                if drift > VO_TOLERANCE_SEC:
                    msg = (
                        f"VO/scene drift {drift:.1f}s "
                        f"(vo={vo:.1f}s scene_span={span:.1f}s; "
                        f"tolerance {VO_TOLERANCE_SEC}s)"
                    )
                    if vo_deferred and stage == "compose":
                        warnings.append(f"{msg} [deferred voiceover — align before qc/complete]")
                    else:
                        errors.append(msg)
            elif vo is None:
                vo_status = str(vo_cfg.get("status") or "").lower()
                if music_led:
                    report["checks"]["vo_sync"] = {
                        "vo_sec": None,
                        "scene_span_sec": round(span, 3),
                        "deferred": vo_deferred,
                        "mode": "music_led",
                        "status": vo_status or None,
                    }
                    if vo_deferred and stage == "compose":
                        warnings.append(
                            "footage-reel music-led with voiceover deferred "
                            "(ok for compose; set audio.voiceover.status to none "
                            "or add VO before qc/complete)"
                        )
                    elif vo_deferred:
                        errors.append(
                            "footage-reel: voiceover still 'deferred'; "
                            "set audio.voiceover.status to none (music-only) or generate VO"
                        )
                    elif vo_status in ("none", "skipped"):
                        pass  # intentional music-only / silent picture
                    elif stage == "compose":
                        warnings.append(
                            "footage-reel has no VO under public/audio "
                            "(set audio.voiceover.status to none if music-only)"
                        )
                    else:
                        warnings.append(
                            "footage-reel has no VO under public/audio "
                            "(ok if music-only; otherwise generate VO)"
                        )
                elif vo_deferred and stage == "compose":
                    warnings.append("voiceover deferred (picture-first compose; generate VO before qc/complete)")
                elif vo_deferred:
                    errors.append("voiceover still marked 'deferred' in project.json; generate VO before qc/complete")
                else:
                    warnings.append("could not measure VO duration under public/audio")
            if (
                vo_deferred
                and stage in ("qc", "complete")
                and not any("deferred" in e for e in errors)
            ):
                errors.append("audio.voiceover.status is still 'deferred' in project.json")

            # Geometry residuals (EcoVid-style text report; optional until present)
            geom = load_geometry_report(project)
            if geom is not None:
                geom_errors = compose_blocking_errors(geom, plan)
                report["checks"]["geometry"] = {
                    "path": str(project / "artifacts" / "geometry_report.json"),
                    "summary": geom.get("summary"),
                    "blocking": geom_errors,
                    "ok": not geom_errors,
                }
                for ge in geom_errors:
                    errors.append(ge)
            else:
                report["checks"]["geometry"] = {"ok": True, "skipped": True}

            # slideshow risk
            renderer_family = (
                plan.get("renderer_family")
                or pipe.get("renderer_family")
                or project_json.get("renderer_family")
            )
            risk = score_slideshow_risk(
                scenes,
                renderer_family=renderer_family,
                render_runtime=runtime,
            )
            report["checks"]["slideshow_risk"] = risk
            dims = risk.get("dimensions") or {}
            plate = dims.get("plate_overreliance") or {}
            if plate.get("score", 0) >= 3.0:
                warnings.append(
                    f"plate_overreliance={plate.get('score')}: {plate.get('reason')} "
                    "(tag visual_mode code_motion|generated_plate|hybrid)"
                )
            unlabeled = sum(1 for s in scenes if isinstance(s, dict) and not s.get("visual_mode"))
            if unlabeled and runtime == "remotion":
                warnings.append(
                    f"{unlabeled}/{len(scenes)} scenes missing visual_mode — "
                    "set for Remotion hybrid plate/code split"
                )
            if risk["verdict"] == "fail":
                errors.append(
                    f"slideshow_risk fail (average={risk['average']}): "
                    + "; ".join(
                        f"{k}={v['score']}" for k, v in dims.items()
                    )
                )
            elif risk["verdict"] == "revise":
                warnings.append(
                    f"slideshow_risk revise (average={risk['average']}) — "
                    "fix before marking complete"
                )

            # delivery promise
            promise_data = plan.get("delivery_promise") or pipe.get("delivery_promise")
            if not promise_data:
                errors.append(
                    "missing delivery_promise in artifacts/scene_plan.json "
                    "(or pipeline.yaml)"
                )
            else:
                if isinstance(promise_data, str):
                    promise = DeliveryPromise(
                        promise_type=PromiseType(promise_data),
                        motion_required=promise_data
                        in ("motion_led", "avatar_presenter"),
                        source_required=False,
                        tone_mode="educational",
                        quality_floor="presentable",
                    )
                else:
                    promise = DeliveryPromise.from_dict(promise_data)
                result = promise.validate_cuts(cuts_from_scenes(scenes))
                report["checks"]["delivery_promise"] = {
                    "type": promise.promise_type.value,
                    **result,
                }
                if not result["valid"]:
                    for v in result["violations"]:
                        errors.append(f"delivery_promise: {v}")

            # style playbook (optional but recommended)
            playbook_name = (
                plan.get("style_playbook")
                or project_json.get("style_playbook")
                or pipe.get("style_playbook")
            )
            if playbook_name:
                try:
                    pb = load_playbook(playbook_name, brand_override=brand)
                    report["checks"]["style_playbook"] = {
                        "name": playbook_name,
                        "path": pb.get("_path"),
                        "brand_bridged": pb.get("_brand_bridged"),
                        "quality_rules": pb.get("quality_rules") or [],
                    }
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"style_playbook '{playbook_name}' failed to load: {exc}")
            else:
                warnings.append(
                    "no style_playbook in scene_plan/project.json — "
                    "set e.g. teacher-explainer or clean-professional"
                )

    # Recurring review metrics: when artifacts/metrics/*.json exist, numbers
    # must still appear in the listed narration files (howto facts.json pattern).
    metrics_dir = project / "artifacts" / "metrics"
    if stage in ("compose", "qc", "complete") and metrics_dir.is_dir():
        metric_files = [
            p for p in metrics_dir.glob("*.json") if not p.name.startswith("_")
        ]
        if metric_files:
            ds = check_data_segments(project, metrics_dir)
            report["checks"]["data_segments"] = {
                "ok": ds["ok"],
                "metrics": ds["metrics"],
                "findings": ds["findings"],
                "path": str(metrics_dir),
            }
            for finding in ds["findings"]:
                msg = (
                    f"data_segments [{finding.get('metric')}]: "
                    f"{finding.get('message')}"
                )
                if finding.get("file"):
                    msg += f" ({finding['file']})"
                if finding.get("level") == "error":
                    errors.append(msg)
                else:
                    warnings.append(msg)

    # Picture code must be a function of the frame. Stateful sims are baked.
    if stage in ("compose", "qc", "complete") and runtime == "remotion":
        if not picture_roots(project):
            warnings.append(
                "frame purity: no picture source under remotion/src, src, or lib"
            )
            report["checks"]["frame_purity"] = {"ok": True, "scanned": False, "hits": []}
        else:
            hits = scan_project(project)
            report["checks"]["frame_purity"] = {
                "ok": not hits,
                "scanned": True,
                "hits": hits,
            }
            for hit in hits:
                errors.append(f"frame purity: {hit}")

        sim_scenes = [
            s for s in scenes if isinstance(s, dict) and s.get("look") == "sim_bake"
        ]
        if sim_scenes:
            ready = sim_bake_present(project)
            report["checks"]["sim_bake"] = {
                "scenes": [s.get("id") for s in sim_scenes],
                "ok": ready,
            }
            if not ready:
                errors.append(
                    "look sim_bake needs artifacts/sim.json or an image sequence "
                    "in artifacts/sim_frames or public/sim"
                )

    # --- complete-only: sheet + loudnorm ---
    if stage in ("qc", "complete"):
        render = _find_render(project, project_json)
        report["checks"]["render"] = str(render) if render else None
        if not render:
            errors.append("no finished render found under out/ (or project.json render)")
        else:
            sheet = _find_final_sheet(project, render)
            report["checks"]["contact_sheet"] = str(sheet) if sheet else None
            if not sheet:
                errors.append(
                    "missing final contact sheet (run: "
                    f"uv run tools/contact_sheet.py {render.as_posix()})"
                )
            else:
                if sheet.stat().st_mtime + 1 < render.stat().st_mtime:
                    errors.append(
                        f"contact sheet older than render "
                        f"({sheet.name} vs {render.name}) — regenerate after compose"
                    )
            render_sha256 = None
            if stage == "complete":
                try:
                    render_sha256 = sha256_file(render)
                except OSError as exc:
                    errors.append(f"could not hash current render: {exc}")
                else:
                    report["checks"]["render_sha256"] = render_sha256
            if stage == "complete" and "loudnorm" not in render.name:
                loud = render.with_name(render.stem + ".loudnorm" + render.suffix)
                alt = project / "out" / "storyfilm.loudnorm.mp4"
                if not loud.exists() and not alt.exists():
                    errors.append(
                        "missing loudnorm master — run "
                        f"uv run tools/qc.py --render {render.as_posix()} --fix"
                    )
                else:
                    report["checks"]["loudnorm"] = str(
                        loud if loud.exists() else alt
                    )

            if stage == "complete":
                review_path = project / "artifacts" / "render_review.json"
                if not review_path.exists():
                    errors.append(
                        "missing artifacts/render_review.json — review the final "
                        "render, record findings and resolutions, then rerun complete"
                    )
                    report["checks"]["render_review"] = {
                        "path": str(review_path),
                        "ok": False,
                    }
                else:
                    try:
                        review = _load_json(review_path)
                    except (OSError, ValueError) as exc:
                        errors.append(f"render_review: could not read JSON: {exc}")
                        report["checks"]["render_review"] = {
                            "path": str(review_path),
                            "ok": False,
                        }
                    else:
                        review_errors = (
                            validate_render_review(
                                review,
                                project,
                                render,
                                render_sha256=render_sha256,
                            )
                            if render_sha256
                            else ["current render SHA-256 could not be calculated"]
                        )
                        for review_error in review_errors:
                            errors.append(f"render_review: {review_error}")
                        report["checks"]["render_review"] = {
                            "path": str(review_path),
                            "reviewer": review.get("reviewer")
                            if isinstance(review, dict)
                            else None,
                            "finding_count": len(review.get("findings", []))
                            if isinstance(review, dict)
                            and isinstance(review.get("findings"), list)
                            else None,
                            "ok": not review_errors,
                        }

            if stage == "complete" and project_json.get("phase") == "complete":
                # Soft: phase may already say complete; gate still validates.
                pass

    return errors, warnings, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project",
        required=True,
        help="Project directory, e.g. projects/shixing",
    )
    parser.add_argument(
        "--stage",
        choices=("compose", "qc", "complete"),
        default="compose",
        help="Which gate to enforce (default: compose)",
    )
    parser.add_argument("--json", action="store_true", help="Machine-readable report")
    parser.add_argument(
        "--no-checkpoint",
        action="store_true",
        help="Do not write artifacts/checkpoint_<stage>.json on success",
    )
    args = parser.parse_args()

    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    if not project.is_dir():
        print(f"error: not a directory: {project}", file=sys.stderr)
        return 1

    errors, warnings, report = check_project(project, args.stage)
    report["errors"] = errors
    report["warnings"] = warnings
    report["ok"] = len(errors) == 0

    if not errors and not args.no_checkpoint:
        cp = write_checkpoint(
            project,
            args.stage,
            "completed",
            artifacts={
                "scene_plan": "artifacts/scene_plan.json",
                "pipeline": "pipeline.yaml",
            },
            notes=f"pipeline_gate --stage {args.stage} passed",
            gate_report={
                "warnings": warnings,
                "checks": report.get("checks"),
            },
        )
        report["checkpoint"] = str(cp)

        if args.stage == "complete":
            rr_path = _write_render_report(project, report)
            if rr_path:
                report["render_report"] = str(rr_path)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"pipeline_gate — {project.name} @ {args.stage}")
        for w in warnings:
            print(f"  warn: {w}")
        for e in errors:
            print(f"  FAIL: {e}")
        if not errors:
            print("  OK")
            if report.get("checkpoint"):
                print(f"  checkpoint: {report['checkpoint']}")
            if report.get("render_report"):
                print(f"  render_report: {report['render_report']}")
        else:
            print(f"  {len(errors)} error(s)")

    return 0 if not errors else 1


def _probe_meta(path: Path) -> dict:
    meta = {
        "path": str(path.as_posix()),
        "format": path.suffix.lstrip(".") or "mp4",
        "duration_seconds": _ffprobe_duration(path),
        "file_size_bytes": path.stat().st_size if path.exists() else None,
    }
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height,r_frame_rate,codec_name",
                "-of",
                "json",
                str(path),
            ],
            text=True,
        )
        data = json.loads(out)
        stream = (data.get("streams") or [{}])[0]
        w, h = stream.get("width"), stream.get("height")
        if w and h:
            meta["resolution"] = f"{w}x{h}"
        meta["codec"] = stream.get("codec_name")
        rate = stream.get("r_frame_rate") or "0/1"
        if "/" in rate:
            a, b = rate.split("/", 1)
            meta["fps"] = round(float(a) / float(b), 3) if float(b) else None
    except (subprocess.CalledProcessError, ValueError, FileNotFoundError, json.JSONDecodeError):
        meta.setdefault("resolution", "unknown")
    return meta


def _write_render_report(project: Path, gate_report: dict) -> Path | None:
    """Write OpenMontage-style artifacts/render_report.json after complete gate."""
    pj_path = project / "project.json"
    if not pj_path.exists():
        return None
    project_json = _load_json(pj_path)
    render = _find_render(project, project_json)
    if not render:
        return None

    risk = (gate_report.get("checks") or {}).get("slideshow_risk") or {}
    dims = risk.get("dimensions") or {}
    plate = dims.get("plate_overreliance") or {}
    plan_check = (gate_report.get("checks") or {}).get("scene_plan") or {}
    scenes = []
    plan_path = project / "artifacts" / "scene_plan.json"
    if plan_path.exists():
        try:
            scenes = (_load_json(plan_path).get("scenes") or [])
        except Exception:  # noqa: BLE001
            scenes = []
    mode_counts: dict[str, int] = {}
    for s in scenes:
        if not isinstance(s, dict):
            continue
        mode = str(s.get("visual_mode") or "unlabeled")
        mode_counts[mode] = mode_counts.get(mode, 0) + 1

    payload = {
        "version": "1.0",
        "outputs": [_probe_meta(render)],
        "warnings": gate_report.get("warnings") or [],
        "verification_notes": [
            "pipeline_gate --stage complete passed",
            f"contact_sheet={(gate_report.get('checks') or {}).get('contact_sheet')}",
        ],
        "slideshow_risk_score": {
            "average": risk.get("average"),
            "verdict": risk.get("verdict"),
            "plate_overreliance": {
                "score": plate.get("score"),
                "reason": plate.get("reason"),
            },
            "dimensions": {k: v.get("score") for k, v in dims.items() if isinstance(v, dict)},
        },
        "visual_mode_summary": mode_counts,
        "decision_log_ref": "artifacts/decision_log.jsonl",
        "metadata": {
            "project": project.name,
            "render_runtime": project_json.get("render_runtime"),
            "style_playbook": project_json.get("style_playbook"),
            "delivery_promise": project_json.get("delivery_promise"),
            "scene_count": plan_check.get("scene_count"),
            "gate_checks": {
                k: v
                for k, v in (gate_report.get("checks") or {}).items()
                if k in (
                    "runtime",
                    "vo_sync",
                    "delivery_promise",
                    "style_playbook",
                    "slideshow_risk",
                    "render_review",
                )
            },
        },
    }
    dest = project / "artifacts"
    dest.mkdir(parents=True, exist_ok=True)
    path = dest / "render_report.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    raise SystemExit(main())
