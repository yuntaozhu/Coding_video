#!/usr/bin/env python3
"""Check Cursor four-lane add-ons on this machine (siblings, .agents skills, MCP).

Does not call cloud APIs or print secret values. Exit 0 when every required check
passes; exit 1 when something required is missing.

    uv run tools/cursor_ecosystem_doctor.py
    uv run tools/cursor_ecosystem_doctor.py --json
"""

from __future__ import annotations

import argparse
import json
import shutil
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIBLING_ROOT = ROOT.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _npx() -> str:
    if sys.platform == "win32":
        return shutil.which("npx.cmd") or shutil.which("npx") or "npx"
    return shutil.which("npx") or "npx"


def _run(cmd: list[str], *, cwd: Path | None = None, timeout: float = 60) -> tuple[bool, str]:
    try:
        result = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
        )
        out = (result.stdout or result.stderr or "").strip()
        # Prefer a non-warning line (npm noise on Windows).
        lines = [ln for ln in out.splitlines() if ln.strip() and "npm warn" not in ln.lower()]
        first = (lines[0] if lines else out.splitlines()[0] if out else "")[:200]
        return result.returncode == 0, first
    except FileNotFoundError:
        return False, "not found"
    except subprocess.TimeoutExpired:
        return False, "timeout"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)[:200]


def _env_key_set(env_path: Path, key: str) -> bool:
    if not env_path.is_file():
        return False
    for line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        name, _, value = s.partition("=")
        if name.strip() == key and value.strip().strip("\"'"):
            return True
    return False


def checks() -> list[dict]:
    agents = ROOT / ".agents" / "skills"
    mcp = ROOT / ".cursor" / "mcp.json"
    openkatana = SIBLING_ROOT / "OpenKatana"
    openkatana_py = openkatana / ".venv" / "Scripts" / "python.exe"
    if not openkatana_py.is_file():
        openkatana_py = openkatana / ".venv" / "bin" / "python"
    video_use = SIBLING_ROOT / "video-use"
    video_use_py = video_use / ".venv" / "Scripts" / "python.exe"
    if not video_use_py.is_file():
        video_use_py = video_use / ".venv" / "bin" / "python"

    results: list[dict] = []

    def add(
        name: str,
        *,
        ok: bool,
        detail: str,
        required: bool = True,
        lane: str = "",
    ) -> None:
        results.append(
            {
                "name": name,
                "ok": ok,
                "required": required,
                "lane": lane,
                "detail": detail,
            }
        )

    # Core
    ok, detail = _run(["ffmpeg", "-version"])
    add("ffmpeg", ok=ok, detail=detail or "install FFmpeg", lane="core")
    ok, detail = _run(["node", "--version"])
    add("node", ok=ok, detail=detail or "install Node 22+", lane="core")
    add(
        "toolkit .cursor/mcp.json",
        ok=mcp.is_file(),
        detail=str(mcp) if mcp.is_file() else "copy .cursor/mcp.json.example",
        lane="core",
    )
    if mcp.is_file():
        try:
            servers = json.loads(mcp.read_text(encoding="utf-8")).get("mcpServers", {})
        except json.JSONDecodeError:
            servers = {}
        for key in (
            "video-toolkit",
            "remocn",
            "openmotion",
            "openkatana",
            "cartcut",
            "pireel",
            "openchatcut",
        ):
            if key == "openmotion":
                detail = (
                    "configured; OAuth and cloud reachability not tested"
                    if key in servers
                    else "optional; configure only for OpenMotion Studio work"
                )
            else:
                detail = "configured" if key in servers else "missing from mcp.json"
            add(
                f"mcp:{key}",
                ok=key in servers,
                detail=detail,
                lane="2" if key == "openmotion" else "core",
                required=key in {"video-toolkit", "openkatana"},
            )

    # Lane 1 skills
    for skill in (
        "remotion-best-practices",
        "remocn",
        "story-to-handdrawn-video",
        "anidoodle",
        "video-shotcraft",
        "sw-story-structure",
        "storytelling-methods",
        "story-film-suite",
        "write-screenplay",
        "beat-sheet",
        "shot-design",
        "how-to-make-script",
        "whatif",
        "shot-director",
        "cinematic-director",
        "director-agent",
        "miyazaki-skill",
        "ai-storyboard-generator",
        "ozu-screenplay-style",
        "sw-truby-anatomy",
        "manim",
        "video-production",
        "anime-style",
        "blender-director",
        "camera-cinematography",
    ):
        path = agents / skill
        add(
            f"skill:{skill}",
            ok=path.is_dir() and (path / "SKILL.md").is_file(),
            detail=str(path) if path.is_dir() else f"npx skills add … → .agents/skills/{skill}",
            lane="1",
            required=skill == "remotion-best-practices",
        )

    ok, detail = _run([_npx(), "--yes", "hyperframes", "--version"], timeout=90)
    openmotion = SIBLING_ROOT / "openmotion"
    if not ok:
        local_hf = openmotion / "node_modules" / "@hyperframes" / "core" / "package.json"
        if local_hf.is_file():
            try:
                ver = json.loads(local_hf.read_text(encoding="utf-8")).get("version", "ok")
            except (OSError, json.JSONDecodeError):
                ver = "ok"
            ok = True
            detail = f"local @hyperframes/core {ver} (in openmotion)"
    add("hyperframes CLI", ok=ok, detail=detail or "npx hyperframes", lane="2", required=False)

    # Lane 2
    add(
        "skill:hyperframes",
        ok=(agents / "hyperframes" / "SKILL.md").is_file(),
        detail="optional HTML/CSS/SVG title and layout renderer",
        lane="2",
        required=False,
    )
    add(
        "sibling:openmotion",
        ok=(openmotion / "package.json").is_file(),
        detail=str(openmotion) if openmotion.is_dir() else "clone nexu-io/openmotion",
        lane="2",
        required=False,
    )
    add(
        "skill:openmotion",
        ok=(agents / "openmotion" / "SKILL.md").is_file(),
        detail="Cloud MCP skill",
        lane="2",
        required=False,
    )

    # Lane 3
    add(
        "sibling:video-use",
        ok=(video_use / "SKILL.md").is_file(),
        detail=str(video_use) if video_use.is_dir() else "clone browser-use/video-use",
        lane="3",
    )
    if video_use_py.is_file():
        ok, detail = _run([str(video_use_py), "-c", "import librosa; print('ok')"])
        add("video-use venv", ok=ok, detail=detail or "uv sync in video-use", lane="3")
    else:
        add("video-use venv", ok=False, detail="run uv sync in video-use", lane="3")
    add(
        "video-use ELEVENLABS_API_KEY",
        ok=_env_key_set(video_use / ".env", "ELEVENLABS_API_KEY"),
        detail="set in video-use/.env (value not shown)",
        lane="3",
        required=False,
    )
    add(
        "skill:video-use",
        ok=(agents / "video-use" / "SKILL.md").is_file(),
        detail="junction or copy into .agents/skills/video-use",
        lane="3",
    )
    vibe_edit = ROOT / "tools" / "vibe_edit.py"
    vibe_bridge = ROOT / ".cursor" / "skills" / "vibe-editing-bridge" / "SKILL.md"
    footage_def = ROOT / "pipeline_defs" / "footage-reel.yaml"
    add(
        "toolkit:vibe_edit",
        ok=vibe_edit.is_file(),
        detail=str(vibe_edit.relative_to(ROOT)),
        lane="3",
    )
    add(
        "skill:vibe-editing-bridge",
        ok=vibe_bridge.is_file(),
        detail=str(vibe_bridge.relative_to(ROOT)),
        lane="3",
    )
    add(
        "pipeline_def:footage-reel",
        ok=footage_def.is_file(),
        detail=str(footage_def.relative_to(ROOT)),
        lane="3",
    )

    add(
        "sibling:OpenKatana",
        ok=(openkatana / "pyproject.toml").is_file(),
        detail=str(openkatana) if openkatana.is_dir() else "clone rk0neki/OpenKatana",
        lane="3",
    )
    if openkatana_py.is_file():
        try:
            proc = subprocess.run(
                [str(openkatana_py), "-m", "openkatana", "doctor"],
                cwd=str(openkatana),
                capture_output=True,
                text=True,
                timeout=90,
                check=False,
            )
            payload = json.loads(proc.stdout or "{}")
            ready = bool(payload.get("ready_to_render"))
            detail = "ready_to_render" if ready else json.dumps(payload)[:160]
            add("OpenKatana doctor", ok=ready, detail=detail or "doctor failed", lane="3")
        except Exception as exc:  # noqa: BLE001
            add("OpenKatana doctor", ok=False, detail=str(exc)[:160], lane="3")
    else:
        add(
            "OpenKatana doctor",
            ok=False,
            detail="uv sync --python 3.12 --extra text --extra vision --extra mcp",
            lane="3",
        )
    add(
        "skill:openkatana-video",
        ok=(agents / "openkatana-video" / "SKILL.md").is_file(),
        detail=str(agents / "openkatana-video"),
        lane="3",
    )

    # Lane 4
    openchatcut = SIBLING_ROOT / "OpenChatCut"
    add(
        "sibling:OpenChatCut",
        ok=openchatcut.is_dir() and any(openchatcut.iterdir()),
        detail=str(openchatcut) if openchatcut.is_dir() else "clone 0xsline/OpenChatCut (AGPL)",
        lane="4",
        required=False,
    )
    occ_up = False
    try:
        with socket.create_connection(("127.0.0.1", 5199), timeout=0.4):
            occ_up = True
    except OSError:
        pass
    add(
        "service:openchatcut(5199)",
        ok=occ_up,
        detail="listening on 127.0.0.1:5199" if occ_up else "not running (start OpenChatCut desktop/server for live MCP)",
        lane="4",
        required=False,
    )
    add(
        "skill:pireel",
        ok=(agents / "pireel" / "SKILL.md").is_file(),
        detail="npx skills add pireel/pireel-agent",
        lane="4",
        required=False,
    )

    # Optional cloud keys (presence only)
    # OpenMontage-adapted production gates (local)
    add(
        "toolkit:pipeline_gate",
        ok=(ROOT / "tools" / "pipeline_gate.py").is_file()
        and (ROOT / "lib" / "production" / "slideshow_risk.py").is_file(),
        detail="OpenMontage-adapted gates (lib/production + tools/pipeline_gate.py)",
        lane="1",
        required=True,
    )
    # pipeline_defs ↔ front-door skills stay in sync (module collaboration)
    try:
        from lib.production.pipeline_catalog import catalog_report

        _cat = catalog_report(ROOT)
        _cat_ok = bool(_cat.get("ok"))
        _cat_detail = (
            "pipeline_defs match PIPELINE_ROUTES + ai-coding-video/openmontage skills"
            if _cat_ok
            else (
                f"missing_routes={_cat.get('missing_routes')} "
                f"extra_routes={_cat.get('extra_routes')} "
                f"skill_gaps={_cat.get('skill_gaps')}"
            )
        )
    except Exception as exc:  # noqa: BLE001
        _cat_ok = False
        _cat_detail = f"pipeline_catalog import failed: {exc}"
    add(
        "toolkit:pipeline_catalog",
        ok=_cat_ok
        and (ROOT / "lib" / "production" / "scene_plan_io.py").is_file()
        and (ROOT / "tools" / "geometry_probe.py").is_file(),
        detail=_cat_detail,
        lane="1",
        required=True,
    )
    add(
        "toolkit:style_playbooks",
        ok=(ROOT / "styles" / "teacher-explainer.json").is_file()
        and (ROOT / "styles" / "clean-professional.json").is_file(),
        detail="styles/*.json playbooks",
        lane="1",
        required=False,
    )
    add(
        "toolkit:init_pipeline",
        ok=(ROOT / "tools" / "init_pipeline.py").is_file(),
        detail="scaffold pipeline.yaml + scene_plan stub",
        lane="1",
        required=False,
    )
    add(
        "toolkit:cartoon_anim_pack",
        ok=(ROOT / "tools" / "cartoon_anim_doctor.py").is_file()
        and (
            ROOT / ".agents" / "skills" / "cartoon-story-craft" / "SKILL.md"
        ).is_file()
        and (ROOT / "lib" / "remotion-anim" / "index.ts").is_file()
        and (ROOT / "pipeline_defs" / "kids-cartoon-short.yaml").is_file(),
        detail="kids cartoon pack + remotion-anim + scaffold/compile tools; run cartoon_anim_doctor.py",
        lane="1",
        required=False,
    )
    add(
        "toolkit:cartoon_compile",
        ok=(ROOT / "tools" / "cartoon_compile.py").is_file()
        and (ROOT / "lib" / "cartoon" / "compile_timeline.py").is_file(),
        detail="beat_plan → action_timeline + xsheets (+ optional cues.ts)",
        lane="1",
        required=False,
    )
    add(
        "toolkit:dramatron_scaffold",
        ok=(ROOT / "tools" / "dramatron_scaffold.py").is_file()
        and (ROOT / "lib" / "scripting" / "dramatron.py").is_file()
        and (
            ROOT / ".cursor" / "skills" / "dramatron-bridge" / "SKILL.md"
        ).is_file()
        and (ROOT / "pipeline_defs" / "story-film.yaml").is_file()
        and (ROOT / "pipeline_defs" / "teaching-explainer.yaml").is_file(),
        detail="Dramatron + story-film + teaching-explainer defs + dramatron-bridge",
        lane="1",
        required=False,
    )
    add(
        "toolkit:directing-bridge",
        ok=(ROOT / ".cursor" / "skills" / "directing-bridge" / "SKILL.md").is_file(),
        detail="shot-director / storyboard handoff after screenplay",
        lane="1",
        required=False,
    )
    add(
        "toolkit:director-lens-bridge",
        ok=(ROOT / ".cursor" / "skills" / "director-lens-bridge" / "SKILL.md").is_file(),
        detail="optional cinematic-director style lenses (methods only)",
        lane="1",
        required=False,
    )
    add(
        "toolkit:screenwriting-bridge",
        ok=(ROOT / ".cursor" / "skills" / "screenwriting-bridge" / "SKILL.md").is_file(),
        detail="Dramatron → craft → directing/lens → picture engines",
        lane="1",
        required=False,
    )
    add(
        "toolkit:teaching-video-bridge",
        ok=(ROOT / ".cursor" / "skills" / "teaching-video-bridge" / "SKILL.md").is_file(),
        detail="Manim + video-production teaching lane",
        lane="1",
        required=False,
    )
    add(
        "opt:opentoonz",
        ok=bool(
            shutil.which("opentoonz")
            or shutil.which("OpenToonz")
            or (SIBLING_ROOT / "opentoonz").is_dir()
            or (SIBLING_ROOT / "OpenToonz").is_dir()
        ),
        detail="optional 2D engine (local install / sibling); not vendored",
        lane="1",
        required=False,
    )

    # YouTube documentary / whiteboard routes (2026-12)
    add(
        "toolkit:remotion-iteration-protocol",
        ok=(
            ROOT
            / ".cursor"
            / "skills"
            / "openmontage-patterns"
            / "remotion-iteration-protocol.md"
        ).is_file()
        and (ROOT / ".claude" / "skills" / "remotion" / "kickstart-inventory.md").is_file(),
        detail="Studio short loop + kickstart inventory (Medium Remotion agent practice)",
        lane="1",
        required=False,
    )
    add(
        "toolkit:documentary-stills",
        ok=(ROOT / "templates" / "documentary-stills" / "build.py").is_file()
        and (ROOT / "tools" / "documentary_pack.py").is_file(),
        detail="YouTube P3foBOgR3EQ route (templates + documentary_pack)",
        lane="1",
        required=False,
    )
    add(
        "toolkit:whiteboard-explainer",
        ok=(ROOT / "templates" / "whiteboard-explainer" / "build.py").is_file(),
        detail="YouTube g0x8YZQsgJY route (PIL / Manim boards)",
        lane="1",
        required=False,
    )
    add(
        "toolkit:archive_still_pack",
        ok=(ROOT / "tools" / "archive_still_pack.py").is_file(),
        detail="Wikimedia/Archive hunt checklist from asset_manifest",
        lane="1",
        required=False,
    )
    whisper_ok = False
    whisper_detail = "uv sync --extra whisper"
    try:
        import whisper  # type: ignore

        whisper_ok = True
        whisper_detail = f"openai-whisper {getattr(whisper, '__version__', 'ok')}"
    except Exception:  # noqa: BLE001
        pass
    add(
        "extra:whisper",
        ok=whisper_ok,
        detail=whisper_detail,
        lane="1",
        required=False,
    )
    add(
        "skill:vintage-documentary",
        ok=(agents / "vintage-documentary" / "SKILL.md").is_file(),
        detail="npx skills add kairo-labs-ai/vintage-documentary (HyperFrames evidence board)",
        lane="1",
        required=False,
    )
    if mcp.is_file():
        try:
            servers = json.loads(mcp.read_text(encoding="utf-8")).get("mcpServers", {})
        except json.JSONDecodeError:
            servers = {}
        add(
            "mcp:speedpainter(optional)",
            ok="speedpainter" in servers or "ankon" in servers,
            detail="optional stroke whiteboard SaaS — see docs/reference-cases/youtube-documentary-and-whiteboard.md",
            lane="2",
            required=False,
        )

    toolkit_env = ROOT / ".env"
    add(
        "env:IDEOGRAM_API_KEY",
        ok=_env_key_set(toolkit_env, "IDEOGRAM_API_KEY"),
        detail="optional image text",
        lane="1",
        required=False,
    )
    add(
        "env:DOUBAO_TTS_API_KEY",
        ok=_env_key_set(toolkit_env, "DOUBAO_TTS_API_KEY"),
        detail="optional Doubao TTS (console must grant Seed-TTS)",
        lane="1",
        required=False,
    )

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    args = parser.parse_args()
    results = checks()
    required_failed = [r for r in results if r["required"] and not r["ok"]]
    optional_failed = [r for r in results if not r["required"] and not r["ok"]]

    if args.json:
        print(
            json.dumps(
                {
                    "ok": not required_failed,
                    "root": str(ROOT),
                    "sibling_root": str(SIBLING_ROOT),
                    "checks": results,
                    "required_failed": [r["name"] for r in required_failed],
                    "optional_failed": [r["name"] for r in optional_failed],
                },
                indent=2,
            )
        )
    else:
        print(f"Cursor ecosystem doctor - {ROOT}")
        print(f"Siblings under {SIBLING_ROOT}")
        print()
        for r in results:
            mark = "OK" if r["ok"] else ("MISS" if r["required"] else "opt")
            lane = f"L{r['lane']}" if r["lane"] else "-"
            print(f"  [{mark:4}] {lane:3} {r['name']}: {r['detail']}")
        print()
        if required_failed:
            print(f"Required gaps: {len(required_failed)}")
            for r in required_failed:
                print(f"  - {r['name']}")
        else:
            print("Required checks passed.")
        if optional_failed:
            print(f"Optional gaps: {len(optional_failed)} (see docs/cursor-ecosystem-install.md)")

    return 1 if required_failed else 0


if __name__ == "__main__":
    sys.exit(main())
