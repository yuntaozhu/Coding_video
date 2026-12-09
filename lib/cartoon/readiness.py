"""Aggregate cartoon craft readiness (never silently opens film regen)."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def _exists(path: Path) -> bool:
    return path.is_file()


def assess_readiness(project: Path) -> dict[str, Any]:
    cartoon = project / "artifacts" / "cartoon"
    checks: list[dict[str, Any]] = []

    def add(cid: str, ok: bool, detail: str, *, blocker: bool = True) -> None:
        checks.append(
            {
                "id": cid,
                "ok": ok,
                "blocker": blocker,
                "detail": detail,
            }
        )

    add("beat_plan", _exists(cartoon / "beat_plan.json"), "artifacts/cartoon/beat_plan.json")
    add("series_bible", _exists(cartoon / "SERIES_BIBLE.md"), "SERIES_BIBLE.md")
    add("gates", _exists(cartoon / "GATES.md"), "GATES.md")
    add("progress", _exists(cartoon / "progress.json"), "progress.json")
    add(
        "action_timeline",
        _exists(cartoon / "action_timeline.json"),
        "action_timeline.json",
    )
    add("placement", _exists(cartoon / "placement.json"), "placement.json")
    add("rig_plan", _exists(cartoon / "rig_plan.json"), "rig_plan.json")
    add("pose_library", _exists(cartoon / "pose_library.json"), "pose_library.json")
    add(
        "shot_packets",
        _exists(cartoon / "shot_packets.json"),
        "shot_packets.json",
        blocker=False,
    )
    add(
        "story_flow",
        _exists(cartoon / "story_flow.json"),
        "story_flow.json",
        blocker=False,
    )
    add(
        "lipsync_cues",
        _exists(cartoon / "lipsync_cues.json"),
        "lipsync_cues.json",
        blocker=False,
    )
    add(
        "timeline_preview",
        _exists(cartoon / "timeline_preview.html"),
        "timeline_preview.html",
        blocker=False,
    )
    add(
        "look_still_meta",
        _exists(cartoon / "look_still.json"),
        "look_still.json (frame pick)",
    )
    add(
        "look_still_capture",
        _exists(cartoon / "look_still_capture.json"),
        "look_still_capture.json (Remotion command)",
        blocker=False,
    )
    look_png = cartoon / "look-turn.png"
    add(
        "look_still_png",
        _exists(look_png),
        "look-turn.png (real Remotion still; not .placeholder.png)",
        blocker=True,
    )

    placement_approved = False
    place_path = cartoon / "placement.json"
    if place_path.is_file():
        try:
            import json

            placement_approved = bool(
                json.loads(place_path.read_text(encoding="utf-8")).get("approved")
            )
        except (OSError, ValueError, TypeError):
            placement_approved = False
    add(
        "placement_approved",
        placement_approved,
        "placement.approved === true",
        blocker=True,
    )

    packets_approved = False
    pkt_path = cartoon / "shot_packets.json"
    if pkt_path.is_file():
        try:
            import json

            packets_approved = bool(
                json.loads(pkt_path.read_text(encoding="utf-8")).get("approved")
            )
        except (OSError, ValueError, TypeError):
            packets_approved = False
    add(
        "shot_packets_approved",
        packets_approved,
        "shot_packets.approved === true",
        blocker=False,
    )

    try:
        from lib.cartoon.delivery_checks import delivery_checks

        checks.extend(delivery_checks(project))
    except Exception as exc:  # noqa: BLE001 — keep readiness resilient
        checks.append(
            {
                "id": "delivery_checks",
                "ok": False,
                "blocker": True,
                "detail": f"delivery_checks failed: {exc}",
            }
        )

    blockers = [c for c in checks if c["blocker"] and not c["ok"]]
    soft = [c for c in checks if not c["blocker"] and not c["ok"]]
    craft_ok = len(blockers) == 0

    # Never auto-open regen; owner must still say 重新生成
    return {
        "version": "1.0",
        "project": str(project),
        "craft_ready": craft_ok,
        "ready_for_owner_go_ahead": craft_ok,
        "film_regen_allowed": False,
        "blockers": [{"id": c["id"], "detail": c["detail"]} for c in blockers],
        "soft_gaps": [{"id": c["id"], "detail": c["detail"]} for c in soft],
        "checks": checks,
        "next": (
            [
                "Owner must explicitly ask to regenerate / 重新生成 / 开片",
                "Then follow kids-cartoon-short compose stages",
            ]
            if craft_ok
            else [
                "Fix blockers listed above",
                "uv run tools/cartoon_run.py --project … --ts",
                "Approve placement + capture look-turn.png",
            ]
        ),
        "note": "film_regen_allowed stays false until owner go-ahead even when craft_ready.",
    }


def readiness_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Cartoon readiness",
        "",
        f"- craft_ready: **{report.get('craft_ready')}**",
        f"- ready_for_owner_go_ahead: **{report.get('ready_for_owner_go_ahead')}**",
        f"- film_regen_allowed: **{report.get('film_regen_allowed')}**",
        "",
        "| Id | OK | Blocker | Detail |",
        "|----|----|---------|--------|",
    ]
    for c in report.get("checks") or []:
        lines.append(
            f"| {c.get('id')} | {c.get('ok')} | {c.get('blocker')} | {c.get('detail')} |"
        )
    lines.extend(["", "## Next", ""])
    for n in report.get("next") or []:
        lines.append(f"- {n}")
    lines.extend(["", ""])
    return "\n".join(lines)
