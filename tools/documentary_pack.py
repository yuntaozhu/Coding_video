#!/usr/bin/env python3
"""YouTube documentary-autopilot helpers (ref: youtu.be/P3foBOgR3EQ).

Subcommands:
  topics     — print / write a starter topic list
  research   — write artifacts/research_brief.json stub
  assets     — draft artifacts/asset_manifest.json from VOICEOVER-SCRIPT.md cues
  captions   — run local whisper captions on public/audio (needs --extra whisper)
  status     — check research + assets + audio + captions readiness

Usage:
  uv run tools/documentary_pack.py topics --project projects/my-doc --apply
  uv run tools/documentary_pack.py research --project projects/my-doc --topic "Kakori" --apply
  uv run tools/documentary_pack.py assets --project projects/my-doc --apply
  uv run tools/documentary_pack.py captions --project projects/my-doc
  uv run tools/documentary_pack.py status --project projects/my-doc
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DEFAULT_TOPICS = [
    "A single night that changed a city",
    "The invention everyone uses but nobody can name",
    "Two rivals who shared one last letter",
    "How a small number became a national myth",
    "The archive photo that rewrote the story",
]


def _project(path: str) -> Path:
    p = Path(path)
    if not p.is_absolute():
        p = (Path.cwd() / p).resolve()
    return p


def cmd_topics(project: Path, apply: bool) -> int:
    payload = {
        "generated": str(date.today()),
        "instruction": "Pick one topic or ask for a fresh list. Then run research.",
        "topics": [{"id": f"t{i+1}", "title": t} for i, t in enumerate(DEFAULT_TOPICS)],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if apply:
        dest = project / "artifacts"
        dest.mkdir(parents=True, exist_ok=True)
        path = dest / "topic_list.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {path}", file=sys.stderr)
    return 0


def cmd_research(project: Path, topic: str, apply: bool) -> int:
    brief = {
        "topic": topic,
        "thesis": "",
        "claims": [
            {
                "id": "c1",
                "text": f"REPLACE: core factual claim about {topic}",
                "source_ids": ["s1"],
                "confidence": "medium",
            }
        ],
        "sources": [
            {
                "id": "s1",
                "title": "REPLACE with real source title",
                "url": "",
                "accessed": str(date.today()),
                "notes": "Fill before scripting",
            }
        ],
        "open_questions": ["What is disputed?", "What visual archives exist?"],
        "visual_references": [],
    }
    print(json.dumps(brief, ensure_ascii=False, indent=2))
    if apply:
        dest = project / "artifacts"
        dest.mkdir(parents=True, exist_ok=True)
        path = dest / "research_brief.json"
        path.write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {path}", file=sys.stderr)
        print("Edit claims/sources before VOICEOVER-SCRIPT.md", file=sys.stderr)
    return 0


def _cue_words(script: str) -> list[str]:
    # Pull ## headings and short noun-ish phrases as asset ids
    heads = re.findall(r"^##\s+(.+)$", script, flags=re.M)
    words: list[str] = []
    for h in heads:
        slug = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]+", "_", h.strip()).strip("_").lower()
        if slug:
            words.append(slug[:40])
    if not words:
        words = ["cold_open", "context", "turning_point", "aftermath", "close"]
    return words


def cmd_assets(project: Path, apply: bool) -> int:
    script_path = project / "VOICEOVER-SCRIPT.md"
    script = script_path.read_text(encoding="utf-8") if script_path.exists() else ""
    cues = _cue_words(script)
    assets = []
    for i, cue in enumerate(cues):
        filename = f"{i+1:02d}_{cue}.jpg"
        assets.append(
            {
                "id": f"a{i+1:02d}",
                "filename": filename,
                "path": f"public/props/{filename}",
                "role": "still",
                "scene_ids": [f"s{i+1}"],
                "source": "unknown",
                "license": "unknown",
                "license_status": "unverified",
                "prompt": f"Documentary still for beat: {cue}. Period atmosphere, no modern UI, no logos.",
                "search_terms": cue.replace("_", " "),
                "status": "needed",
                "approval": {"status": "pending"},
            }
        )
    manifest = {
        "notes": "Name files exactly as listed. Generate via Ideogram/FLUX or download from archives.",
        "assets": assets,
    }
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    if apply:
        dest = project / "artifacts"
        dest.mkdir(parents=True, exist_ok=True)
        (project / "public" / "props").mkdir(parents=True, exist_ok=True)
        path = dest / "asset_manifest.json"
        path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {path}", file=sys.stderr)
        print(f"drop files into {project / 'public' / 'props'}", file=sys.stderr)
    return 0


def cmd_status(project: Path) -> int:
    from lib.production.validate_artifacts import (
        validate_asset_manifest,
        validate_research_brief,
    )

    errors: list[str] = []
    warnings: list[str] = []
    rb = project / "artifacts" / "research_brief.json"
    am = project / "artifacts" / "asset_manifest.json"
    if not rb.exists():
        errors.append("missing research_brief.json")
    else:
        errors.extend(validate_research_brief(json.loads(rb.read_text(encoding="utf-8"))))
    if not am.exists():
        errors.append("missing asset_manifest.json")
    else:
        manifest = json.loads(am.read_text(encoding="utf-8"))
        errors.extend(validate_asset_manifest(manifest, project))
        assets = manifest.get("assets", []) if isinstance(manifest, dict) else []
        if not isinstance(assets, list):
            assets = []
        for i, asset in enumerate(assets):
            if not isinstance(asset, dict):
                continue
            if asset.get("license_status") == "unverified":
                warnings.append(
                    f"asset {asset.get('id', i)} license declaration is unverified; "
                    "this check does not verify rights"
                )
            approval = asset.get("approval", {})
            if isinstance(approval, dict) and approval.get("status") == "pending":
                warnings.append(f"asset {asset.get('id', i)} approval is pending")
    audio = project / "public" / "audio"
    has_vo = False
    vo_files: list[Path] = []
    if audio.is_dir():
        vo_files = list(audio.glob("*.mp3")) + list(audio.glob("*.wav"))
        scenes = audio / "scenes"
        if scenes.is_dir():
            vo_files.extend(scenes.glob("*.mp3"))
            vo_files.extend(scenes.glob("*.wav"))
        has_vo = bool(vo_files)
    if not has_vo:
        errors.append("no VO under public/audio")
    elif not any(p.with_suffix(".captions.json").is_file() or Path(str(p) + ".captions.json").is_file() or (p.parent / (p.stem + ".captions.json")).is_file() for p in vo_files):
        # captions.py writes sibling <stem>.captions.json
        missing_cap = [p.name for p in vo_files if not (p.parent / f"{p.stem}.captions.json").is_file()]
        if missing_cap:
            errors.append(
                "no word captions yet — run: uv run tools/documentary_pack.py captions --project …"
            )
    for e in errors:
        print(f"  FAIL: {e}")
    for warning in warnings:
        print(f"  WARN: {warning}")
    if not errors:
        if warnings:
            print("  OK — local files and declarations are structurally ready; review warnings")
        else:
            print("  OK — research, assets, audio, and captions look ready")
    return 0 if not errors else 1


def cmd_captions(project: Path) -> int:
    audio = project / "public" / "audio"
    targets: list[Path] = []
    if (audio / "scenes").is_dir():
        targets.append(audio / "scenes")
    for p in sorted(audio.glob("*.mp3")) + sorted(audio.glob("*.wav")):
        targets.append(p)
    if not targets:
        print("error: no audio under public/audio", file=sys.stderr)
        return 1
    # Prefer whispering a scenes dir in one shot when present
    if (audio / "scenes").is_dir() and any((audio / "scenes").iterdir()):
        cmd = [
            "uv",
            "run",
            "tools/captions.py",
            str(audio / "scenes"),
            "--engine",
            "whisper",
        ]
        print("+", " ".join(cmd))
        return subprocess.call(cmd, cwd=str(ROOT))
    rc = 0
    for p in targets:
        cmd = [
            "uv",
            "run",
            "tools/captions.py",
            str(p),
            "--engine",
            "whisper",
        ]
        print("+", " ".join(cmd))
        rc = subprocess.call(cmd, cwd=str(ROOT)) or rc
    return rc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_topics = sub.add_parser("topics")
    p_topics.add_argument("--project", required=True)
    p_topics.add_argument("--apply", action="store_true")

    p_research = sub.add_parser("research")
    p_research.add_argument("--project", required=True)
    p_research.add_argument("--topic", required=True)
    p_research.add_argument("--apply", action="store_true")

    p_assets = sub.add_parser("assets")
    p_assets.add_argument("--project", required=True)
    p_assets.add_argument("--apply", action="store_true")

    p_status = sub.add_parser("status")
    p_status.add_argument("--project", required=True)

    p_cap = sub.add_parser("captions")
    p_cap.add_argument("--project", required=True)

    args = parser.parse_args()
    project = _project(args.project)
    if not project.is_dir():
        print(f"error: not a directory: {project}", file=sys.stderr)
        return 1

    if args.cmd == "topics":
        return cmd_topics(project, args.apply)
    if args.cmd == "research":
        return cmd_research(project, args.topic, args.apply)
    if args.cmd == "assets":
        return cmd_assets(project, args.apply)
    if args.cmd == "captions":
        return cmd_captions(project)
    if args.cmd == "status":
        return cmd_status(project)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
