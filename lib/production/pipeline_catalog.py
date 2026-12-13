"""Canonical pipeline_defs catalog for doctor / front-door skills.

`pipeline_defs/*.yaml` is the source of names. This table adds the next
command and skill mentions so Cursor front doors stay in sync.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

# name → next CLI / skill for Agent routing (must cover every *.yaml in pipeline_defs/)
PIPELINE_ROUTES: dict[str, dict[str, str]] = {
    "teacher-explainer": {
        "next": "uv run tools/init_pipeline.py --project projects/<name> --def teacher-explainer",
        "bridge": "openmontage-patterns",
        "lane": "1",
    },
    "clean-explainer": {
        "next": "uv run tools/init_pipeline.py --project projects/<name> --def clean-explainer",
        "bridge": "openmontage-patterns",
        "lane": "1",
    },
    "screen-demo": {
        "next": "uv run tools/init_pipeline.py --project projects/<name> --def screen-demo",
        "bridge": "remotion-bridge",
        "lane": "1",
    },
    "hybrid": {
        "next": "uv run tools/init_pipeline.py --project projects/<name> --def hybrid",
        "bridge": "openmontage-patterns",
        "lane": "1",
    },
    "documentary-stills": {
        "next": "uv run tools/documentary_pack.py topics --project projects/<name> --apply",
        "bridge": "documentary-bridge",
        "lane": "1",
    },
    "whiteboard-explainer": {
        "next": "uv run tools/init_pipeline.py --project projects/<name> --def whiteboard-explainer",
        "bridge": "whiteboard-bridge",
        "lane": "1",
    },
    "story-film": {
        "next": "uv run tools/dramatron_scaffold.py init --project projects/<name> --logline \"…\"",
        "bridge": "dramatron-bridge",
        "lane": "1",
    },
    "teaching-explainer": {
        "next": "uv run tools/teaching_scaffold.py from-vo --project projects/<name>",
        "bridge": "teaching-video-bridge",
        "lane": "1",
    },
    "kids-cartoon-short": {
        "next": "uv run tools/cartoon_run.py --project projects/<name>",
        "bridge": "cartoon-story-craft",
        "lane": "1",
    },
    "ltx-segment-film": {
        "next": "uv run tools/ltx_to_scene_plan.py --storyboard <board> --project projects/<name> --force",
        "bridge": "ltx-coding",
        "lane": "1",
    },
    "footage-reel": {
        "next": "uv run tools/init_pipeline.py --project projects/<name> --def footage-reel",
        "bridge": "vibe-editing-bridge",
        "lane": "3",
    },
    "chaptered-longform": {
        "next": "uv run tools/init_pipeline.py --project projects/<name> --def chaptered-longform",
        "bridge": "youtube-longform",
        "lane": "1",
    },
}

# Skills that must list every pipeline def name (substring match).
SKILL_FILES_EXPECTING_DEFS: tuple[Path, ...] = (
    ROOT / ".cursor" / "skills" / "ai-coding-video" / "SKILL.md",
    ROOT / ".cursor" / "skills" / "openmontage-patterns" / "SKILL.md",
)


def list_pipeline_def_names(root: Path | None = None) -> list[str]:
    base = (root or ROOT) / "pipeline_defs"
    if not base.is_dir():
        return []
    return sorted(p.stem for p in base.glob("*.yaml"))


def catalog_report(root: Path | None = None) -> dict[str, Any]:
    """Compare disk defs, PIPELINE_ROUTES, and skill markdown mentions."""
    root = root or ROOT
    on_disk = list_pipeline_def_names(root)
    route_names = sorted(PIPELINE_ROUTES.keys())
    missing_routes = [n for n in on_disk if n not in PIPELINE_ROUTES]
    extra_routes = [n for n in route_names if n not in on_disk]

    skill_gaps: list[dict[str, str]] = []
    for skill_path in SKILL_FILES_EXPECTING_DEFS:
        if not skill_path.is_file():
            skill_gaps.append(
                {
                    "skill": str(skill_path.relative_to(root)),
                    "missing": "(file missing)",
                }
            )
            continue
        text = skill_path.read_text(encoding="utf-8")
        missing = [n for n in on_disk if n not in text]
        if missing:
            skill_gaps.append(
                {
                    "skill": str(skill_path.relative_to(root)),
                    "missing": ", ".join(missing),
                }
            )

    ok = not missing_routes and not extra_routes and not skill_gaps
    return {
        "ok": ok,
        "on_disk": on_disk,
        "routes": route_names,
        "missing_routes": missing_routes,
        "extra_routes": extra_routes,
        "skill_gaps": skill_gaps,
        "routes_detail": {
            n: PIPELINE_ROUTES[n] for n in on_disk if n in PIPELINE_ROUTES
        },
    }


def markdown_route_table() -> str:
    """Generate markdown rows for skill docs."""
    lines = [
        "| Def | Next command | Bridge |",
        "|-----|--------------|--------|",
    ]
    for name in sorted(PIPELINE_ROUTES):
        r = PIPELINE_ROUTES[name]
        lines.append(f"| `{name}` | `{r['next']}` | `{r['bridge']}` |")
    return "\n".join(lines)
