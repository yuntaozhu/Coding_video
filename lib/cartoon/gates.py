"""Structural acting/physics gates on a compiled action_timeline (no pixels)."""

from __future__ import annotations

from typing import Any


def check_action_timeline(timeline: dict[str, Any]) -> list[dict[str, Any]]:
    """Return gate findings: {id, status: pass|fail|warn, beat, detail}."""
    findings: list[dict[str, Any]] = []
    beats = timeline.get("beats") or []
    if not beats:
        findings.append(
            {
                "id": "R0",
                "status": "fail",
                "beat": None,
                "detail": "action_timeline has no beats",
            }
        )
        return findings

    for beat in beats:
        bid = beat.get("id")
        dur = int(beat.get("dur") or 0)
        actions = beat.get("actions") or []
        kinds = [a.get("kind") for a in actions]

        # A6: thought → act needs anticipate before perform/impact
        if "perform" in kinds or "impact" in kinds:
            if "anticipate" not in kinds and beat.get("interaction") not in (
                "stick_close",
                "hide_reveal",
            ):
                findings.append(
                    {
                        "id": "A6",
                        "status": "warn",
                        "beat": bid,
                        "detail": "perform/impact without anticipate",
                    }
                )

        # R5: caption after impact
        impacts = [a for a in actions if a.get("kind") == "impact"]
        captions = [a for a in actions if a.get("kind") == "caption_cue"]
        if impacts and captions:
            if int(captions[0].get("at", 0)) < int(impacts[0].get("at", 0)) + 8:
                findings.append(
                    {
                        "id": "R5",
                        "status": "fail",
                        "beat": bid,
                        "detail": "caption_cue sooner than impact+8f",
                    }
                )
        elif impacts and not captions and beat.get("caption"):
            findings.append(
                {
                    "id": "R5",
                    "status": "warn",
                    "beat": bid,
                    "detail": "caption text set but no caption_cue action",
                }
            )

        # A3: living_idle or settle near end
        if dur >= 90:
            has_idle = any(a.get("kind") == "living_idle" for a in actions)
            has_settle = any(a.get("kind") == "settle" for a in actions)
            if not has_idle and not has_settle:
                findings.append(
                    {
                        "id": "A3",
                        "status": "fail",
                        "beat": bid,
                        "detail": "long beat lacks living_idle/settle",
                    }
                )

        # A2: secondary should not share start with primary perform
        starts: dict[int, list[str]] = {}
        for a in actions:
            if a.get("kind") in ("perform", "react", "look"):
                at = int(a.get("at") or 0)
                starts.setdefault(at, []).append(str(a.get("target") or "?"))
        for at, targets in starts.items():
            if len(set(targets)) > 1:
                findings.append(
                    {
                        "id": "A2",
                        "status": "warn",
                        "beat": bid,
                        "detail": f"multiple targets start at local {at}f ({targets})",
                    }
                )

        # R2: settle/perform holds
        for a in actions:
            if a.get("kind") in ("settle", "react") and int(a.get("dur") or 0) < 6:
                findings.append(
                    {
                        "id": "R2",
                        "status": "warn",
                        "beat": bid,
                        "detail": f"{a.get('kind')} hold {a.get('dur')}f < 6",
                    }
                )

        # A3: dead hold gaps (>15f with no action covering the span)
        if dur >= 45 and actions:
            spans = sorted(
                (
                    int(a.get("at") or 0),
                    int(a.get("at") or 0) + max(1, int(a.get("dur") or 1)),
                )
                for a in actions
            )
            cursor = 0
            for start, end in spans:
                gap = start - cursor
                if gap > 15:
                    findings.append(
                        {
                            "id": "A3",
                            "status": "warn",
                            "beat": bid,
                            "detail": f"dead gap {gap}f before local {start} (want living_idle/movingHold)",
                        }
                    )
                cursor = max(cursor, end)
            if dur - cursor > 15 and not any(
                a.get("kind") == "living_idle" for a in actions
            ):
                findings.append(
                    {
                        "id": "A3",
                        "status": "warn",
                        "beat": bid,
                        "detail": f"tail gap {dur - cursor}f without living_idle",
                    }
                )

        # A4: eye lead — look should start before head perform/react on same target
        looks = [a for a in actions if a.get("kind") == "look"]
        heads = [
            a
            for a in actions
            if a.get("kind") in ("perform", "react")
            and a.get("target") in (None, "hero", "secondary")
        ]
        for look in looks:
            la = int(look.get("at") or 0)
            for head in heads:
                ha = int(head.get("at") or 0)
                if 0 <= ha - la < 2 and head.get("target") == look.get("target"):
                    findings.append(
                        {
                            "id": "A4",
                            "status": "warn",
                            "beat": bid,
                            "detail": "look/head start <2f apart (eyes should lead 2-3f)",
                        }
                    )

        # A1 structural twinning proxy: identical pose on two targets same frame
        pose_at: dict[tuple[int, str], list[str]] = {}
        for a in actions:
            pose = a.get("pose")
            if not pose or a.get("kind") not in ("perform", "react", "look"):
                continue
            key = (int(a.get("at") or 0), str(pose))
            pose_at.setdefault(key, []).append(str(a.get("target") or "?"))
        for (at, pose), targets in pose_at.items():
            if len(set(targets)) > 1:
                findings.append(
                    {
                        "id": "A1",
                        "status": "warn",
                        "beat": bid,
                        "detail": f"pose twinning '{pose}' at {at}f on {targets}",
                    }
                )

        # Staging: one hero field
        if not beat.get("hero"):
            findings.append(
                {
                    "id": "R3",
                    "status": "fail",
                    "beat": bid,
                    "detail": "missing hero",
                }
            )
        if not beat.get("ground"):
            findings.append(
                {
                    "id": "R4",
                    "status": "fail",
                    "beat": bid,
                    "detail": "missing ground",
                }
            )

        findings.append(
            {
                "id": "BEAT",
                "status": "pass",
                "beat": bid,
                "detail": f"{beat.get('interaction')} · {len(actions)} actions",
            }
        )

    # Turn beat preference: fall / sneeze / lock somewhere
    interactions = {b.get("interaction") for b in beats}
    if not interactions.intersection({"fall", "sneeze_chain", "lock", "land"}):
        findings.append(
            {
                "id": "SPINE",
                "status": "warn",
                "beat": None,
                "detail": "no fall/sneeze_chain/lock/land interaction in plan",
            }
        )

    return findings


def gates_markdown(findings: list[dict[str, Any]]) -> str:
    lines = [
        "# Cartoon acting gates (structural)",
        "",
        "Generated by `tools/cartoon_gates.py`. Pixel QA still needs contact sheets.",
        "",
        "| Id | Status | Beat | Detail |",
        "|----|--------|------|--------|",
    ]
    for f in findings:
        lines.append(
            f"| {f.get('id')} | {f.get('status')} | {f.get('beat') or '-'} | {f.get('detail')} |"
        )
    fails = sum(1 for f in findings if f.get("status") == "fail")
    warns = sum(1 for f in findings if f.get("status") == "warn")
    lines.extend(
        [
            "",
            f"Summary: **{fails} fail**, **{warns} warn**.",
            "",
            "film_regen_allowed: false",
            "",
        ]
    )
    return "\n".join(lines)


def check_placement(
    placement: dict[str, Any] | None,
    timeline: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Animatic placement gate (warn if missing; fail if incomplete vs beats)."""
    findings: list[dict[str, Any]] = []
    if not placement:
        findings.append(
            {
                "id": "PL0",
                "status": "warn",
                "beat": None,
                "detail": "missing placement.json (draft with cartoon_placement.py before look-still)",
            }
        )
        return findings

    beats = placement.get("beats")
    if not isinstance(beats, list) or not beats:
        findings.append(
            {
                "id": "PL1",
                "status": "fail",
                "beat": None,
                "detail": "placement.beats empty",
            }
        )
        return findings

    ids: set[str] = set()
    for i, row in enumerate(beats):
        if not isinstance(row, dict):
            findings.append(
                {
                    "id": "PL1",
                    "status": "fail",
                    "beat": None,
                    "detail": f"beats[{i}] not an object",
                }
            )
            continue
        bid = row.get("beat_id")
        if not bid:
            findings.append(
                {
                    "id": "PL1",
                    "status": "fail",
                    "beat": None,
                    "detail": f"beats[{i}] missing beat_id",
                }
            )
        else:
            ids.add(str(bid))
        for key in ("hero_xy", "facing", "scale"):
            if key not in row:
                findings.append(
                    {
                        "id": "PL2",
                        "status": "fail",
                        "beat": bid,
                        "detail": f"missing {key}",
                    }
                )
        facing = row.get("facing")
        if facing is not None and facing not in ("left", "right", "camera"):
            findings.append(
                {
                    "id": "PL2",
                    "status": "fail",
                    "beat": bid,
                    "detail": f"bad facing {facing!r}",
                }
            )
        xy = row.get("hero_xy")
        if isinstance(xy, list) and len(xy) == 2:
            try:
                x, y = float(xy[0]), float(xy[1])
                if not (0 <= x <= 1 and 0 <= y <= 1):
                    findings.append(
                        {
                            "id": "PL2",
                            "status": "warn",
                            "beat": bid,
                            "detail": "hero_xy outside 0-1 (normalized stage)",
                        }
                    )
                # 9:16 safe band (toonflow dual aspect)
                if not (0.28 <= x <= 0.72):
                    findings.append(
                        {
                            "id": "PL5",
                            "status": "warn",
                            "beat": bid,
                            "detail": "hero_xy.x outside 9:16 safe band 0.28-0.72",
                        }
                    )
            except (TypeError, ValueError):
                findings.append(
                    {
                        "id": "PL2",
                        "status": "fail",
                        "beat": bid,
                        "detail": "hero_xy must be numbers",
                    }
                )

    if timeline:
        for b in timeline.get("beats") or []:
            bid = b.get("id")
            if bid and bid not in ids:
                findings.append(
                    {
                        "id": "PL3",
                        "status": "warn",
                        "beat": bid,
                        "detail": "timeline beat missing from placement",
                    }
                )

    if not placement.get("approved"):
        findings.append(
            {
                "id": "PL4",
                "status": "warn",
                "beat": None,
                "detail": "placement.approved is false (approve before look-still)",
            }
        )
    else:
        findings.append(
            {
                "id": "PL4",
                "status": "pass",
                "beat": None,
                "detail": "placement approved",
            }
        )
    return findings


def look_still_frame(timeline: dict[str, Any]) -> dict[str, Any]:
    """Pick composition frame for TURN look-still (mid of turn-ish beat)."""
    beats = timeline.get("beats") or []
    prefer = ("fall", "sneeze_chain", "lock", "land")
    chosen = None
    for want in prefer:
        for b in beats:
            if b.get("interaction") == want:
                chosen = b
                break
        if chosen:
            break
    if chosen is None and beats:
        # middle beat
        chosen = beats[len(beats) // 2]
    if chosen is None:
        return {"frame": 0, "beat_id": None, "reason": "empty timeline"}
    frame = int(chosen["from"]) + int(chosen["dur"]) // 2
    # Prefer impact frame if present
    for a in chosen.get("actions") or []:
        if a.get("kind") == "impact":
            frame = int(chosen["from"]) + int(a["at"])
            break
    return {
        "frame": frame,
        "beat_id": chosen.get("id"),
        "interaction": chosen.get("interaction"),
        "reason": "impact or mid-turn beat",
        "remotion_still": (
            f"npx remotion still src/index.ts CartoonFilm "
            f"artifacts/cartoon/look-turn.png --frame={frame}"
        ),
    }
