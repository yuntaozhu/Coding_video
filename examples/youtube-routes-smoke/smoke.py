#!/usr/bin/env python3
"""Scaffold + render silent smokes for documentary-stills and whiteboard-explainer."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = HERE / "out"


def _run(cmd: list[str]) -> None:
    print("+", " ".join(cmd))
    subprocess.check_call(cmd, cwd=str(ROOT))


def _scene_plan(scenes: list[dict]) -> dict:
    return {
        "delivery_promise": scenes[0].get("promise", "teacher_explainer"),
        "scenes": scenes,
    }


def smoke_doc() -> Path:
    proj = OUT / "doc-smoke"
    if proj.exists():
        shutil.rmtree(proj)
    shutil.copytree(ROOT / "templates" / "documentary-stills", proj)
    _run(
        [
            "uv",
            "run",
            "tools/init_pipeline.py",
            "--project",
            str(proj),
            "--def",
            "documentary-stills",
            "--force",
        ]
    )
    _run(
        [
            "uv",
            "run",
            "tools/documentary_pack.py",
            "research",
            "--project",
            str(proj),
            "--topic",
            "Smoke test night",
            "--apply",
        ]
    )
    # Replace research stub titles so validation is real
    rb = json.loads((proj / "artifacts" / "research_brief.json").read_text(encoding="utf-8"))
    rb["sources"][0]["title"] = "Smoke archive note"
    (proj / "artifacts" / "research_brief.json").write_text(
        json.dumps(rb, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    _run(["uv", "run", "tools/documentary_pack.py", "assets", "--project", str(proj), "--apply"])
    # Write tiny placeholder stills named in manifest
    from PIL import Image

    props = proj / "public" / "props"
    props.mkdir(parents=True, exist_ok=True)
    am = json.loads((proj / "artifacts" / "asset_manifest.json").read_text(encoding="utf-8"))
    for a in am["assets"]:
        Image.new("RGB", (1280, 720), (40, 30, 24)).save(props / a["filename"], quality=85)
        a["source"] = "generated"
        a["source_reference"] = "examples/youtube-routes-smoke/smoke.py"
        a["license"] = "unknown"
        a["license_status"] = "unverified"
        a["status"] = "present"
        a["approval"] = {
            "status": "not_required",
            "reason": "synthetic local smoke fixtures",
        }
    (proj / "artifacts" / "asset_manifest.json").write_text(
        json.dumps(am, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    scenes = []
    for i, a in enumerate(am["assets"][:3]):
        sid = f"s{i+1}"
        a["scene_ids"] = [sid]
        scenes.append(
            {
                "id": sid,
                "title": a["filename"],
                "duration_sec": 2.0,
                "shot_intent": "Ken Burns still",
                "promise": "teacher_explainer",
            }
        )
    (proj / "artifacts" / "asset_manifest.json").write_text(
        json.dumps(am, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (proj / "artifacts" / "scene_plan.json").write_text(
        json.dumps(_scene_plan(scenes), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    out = proj / "out" / "storyfilm.mp4"
    _run(
        [
            "uv",
            "run",
            "templates/documentary-stills/build.py",
            "--project",
            str(proj),
            "--out",
            str(out),
        ]
    )
    return out


def smoke_wb() -> Path:
    proj = OUT / "wb-smoke"
    if proj.exists():
        shutil.rmtree(proj)
    shutil.copytree(ROOT / "templates" / "whiteboard-explainer", proj)
    _run(
        [
            "uv",
            "run",
            "tools/init_pipeline.py",
            "--project",
            str(proj),
            "--def",
            "whiteboard-explainer",
            "--force",
        ]
    )
    scenes = [
        {
            "id": "s1",
            "title": "What is a token?",
            "duration_sec": 3.0,
            "shot_intent": "Hook question on board",
            "bullets": ["A chip of text", "Not a whole word always", "Model currency"],
            "promise": "data_explainer",
        },
        {
            "id": "s2",
            "title": "Next token loop",
            "duration_sec": 3.0,
            "shot_intent": "Mechanism boxes",
            "bullets": ["Read context", "Score next", "Sample and append"],
            "promise": "data_explainer",
        },
    ]
    plan = _scene_plan(scenes)
    plan["delivery_promise"] = "data_explainer"
    (proj / "artifacts" / "scene_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    # Align project.json promise if present
    pj = proj / "project.json"
    if pj.exists():
        data = json.loads(pj.read_text(encoding="utf-8"))
        data["delivery_promise"] = "data_explainer"
        data["render_runtime"] = "ffmpeg"
        pj.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out = proj / "out" / "storyfilm.mp4"
    _run(
        [
            "uv",
            "run",
            "templates/whiteboard-explainer/build.py",
            "--project",
            str(proj),
            "--out",
            str(out),
        ]
    )
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    doc = smoke_doc()
    wb = smoke_wb()
    print(f"OK doc={doc} ({doc.stat().st_size} bytes)")
    print(f"OK wb={wb} ({wb.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as e:
        print(f"smoke failed: {e}", file=sys.stderr)
        raise SystemExit(e.returncode)
