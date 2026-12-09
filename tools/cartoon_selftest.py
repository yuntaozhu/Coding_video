#!/usr/bin/env python3
"""Self-test for lib/cartoon (no pytest, no film render).

Usage:
    uv run tools/cartoon_selftest.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.cartoon.compile_timeline import compile_beat_plan
from lib.cartoon.contact_frames import contact_frames_from_timeline
from lib.cartoon.gates import check_action_timeline, check_placement, look_still_frame
from lib.cartoon.motion_qa import motion_qa_checklist
from lib.cartoon.placement import draft_placement, validate_placement
from lib.cartoon.pose_draft import draft_pose_library
from lib.cartoon.preview_html import write_timeline_preview
from lib.cartoon.recipes import load_recipe_overrides, merge_plan_recipes
from lib.cartoon.sfx_cues import sfx_cues_from_timeline
from lib.cartoon.still_batch import still_batch_json
from lib.cartoon.to_scene_plan import timeline_to_scene_plan
from lib.cartoon.validate import validate_beat_plan, validate_pose_library, validate_rig_plan
from lib.cartoon.xsheet_ops import expand_xsheet, validate_xsheet
from lib.cartoon.lipsync_cues import lipsync_from_timeline, mouth_from_text
from lib.cartoon.shot_packets import draft_shot_packets, validate_shot_packets
from lib.cartoon.story_flows import list_flows, select_flow, validate_flow_selection
from lib.cartoon.readiness import assess_readiness
from lib.cartoon.look_still_ops import look_still_capture_doc, write_placeholder_png


def _fail(msg: str) -> None:
    print(f"FAIL: {msg}")
    raise SystemExit(1)


def main() -> int:
    example = (
        ROOT
        / ".agents"
        / "skills"
        / "cartoon-story-craft"
        / "templates"
        / "beat_plan.example.json"
    )
    plan = json.loads(example.read_text(encoding="utf-8"))
    errs = validate_beat_plan(plan)
    if errs:
        _fail(f"example beat_plan invalid: {errs}")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        override = {
            "recipes": {
                "bump": [
                    {"at": 0, "dur": 5, "kind": "anticipate", "target": "hero", "pose": "windup"},
                    {"at": 8, "dur": 4, "kind": "perform", "target": "hero", "pose": "bump"},
                    {"at": 12, "dur": 1, "kind": "impact", "fx": ["kick"]},
                    {"at": 20, "dur": 1, "kind": "caption_cue"},
                ]
            }
        }
        ov_path = tmp_path / "recipes.json"
        ov_path.write_text(json.dumps(override), encoding="utf-8")
        recipes = load_recipe_overrides(ov_path)
        if "bump" not in recipes:
            _fail("override missing bump")
        timeline = compile_beat_plan(plan, recipes=merge_plan_recipes(plan, recipes))

    if len(timeline.get("beats") or []) != 8:
        _fail(f"expected 8 beats, got {len(timeline.get('beats') or [])}")
    if int(timeline.get("duration_frames") or 0) != 1800:
        _fail(f"expected 1800f, got {timeline.get('duration_frames')}")

    findings = check_action_timeline(timeline)
    fails = [f for f in findings if f.get("status") == "fail"]
    if fails:
        _fail(f"gates fail: {fails}")

    placement = draft_placement(plan)
    perr = validate_placement(placement)
    if perr:
        _fail(f"placement draft invalid: {perr}")
    pl_findings = check_placement(placement, timeline)
    pl_fails = [f for f in pl_findings if f.get("status") == "fail"]
    if pl_fails:
        _fail(f"placement gates fail: {pl_fails}")

    look = look_still_frame(timeline)
    if look.get("frame") is None:
        _fail("look_still missing frame")

    sfx = sfx_cues_from_timeline(timeline)
    if not sfx.get("cues"):
        _fail("sfx cues empty")

    contact = contact_frames_from_timeline({**timeline, "look_still": look})
    if contact.get("count", 0) < 8:
        _fail("contact frames too few")

    mq = motion_qa_checklist(timeline, contact)
    if any(i.get("status") == "fail" for i in mq["items"]):
        _fail(f"motion qa fail: {mq}")

    # xsheet from first compiled beat
    sheet = {
        "fps": 30,
        "shot_id": "test",
        "from": 0,
        "dur": 60,
        "rows": [
            {"f": 0, "keys": "start"},
            {"f": 20, "keys": "hit", "prop": "impact"},
            {"f": 40, "keys": "settle"},
        ],
    }
    xv = validate_xsheet(sheet)
    if xv.get("result") != "OK":
        _fail(f"xsheet validate: {xv}")
    xe = expand_xsheet(sheet, step=2)
    if xe.get("count", 0) < 5:
        _fail(f"xsheet expand too small: {xe}")

    scene = timeline_to_scene_plan(timeline, project_id="selftest")
    if len(scene.get("scenes") or []) != 8:
        _fail("scene_plan scene count")

    rig = json.loads(
        (
            ROOT
            / ".agents/skills/cartoon-story-craft/templates/rig_plan.example.json"
        ).read_text(encoding="utf-8")
    )
    if validate_rig_plan(rig):
        _fail(f"rig example invalid: {validate_rig_plan(rig)}")
    poses = draft_pose_library(rig)
    if validate_pose_library(poses):
        _fail(f"draft poses invalid: {validate_pose_library(poses)}")
    if "mouth_shapes" not in poses or "expressions" not in poses:
        _fail("pose draft missing mouth_shapes/expressions")

    lips = lipsync_from_timeline(timeline)
    with tempfile.TemporaryDirectory() as tmp:
        html = Path(tmp) / "preview.html"
        write_timeline_preview(timeline, html, placement=placement, lipsync=lips)
        text = html.read_text(encoding="utf-8")
        if "oddDrop" not in text or "placeById" not in text or "onTwos" not in text:
            _fail("preview html missing placement/twos staging")
        if "mouthAt" not in text or "propStateFromActions" not in text:
            _fail("preview html missing mouth/prop state")

    batch = still_batch_json({**contact, "look_still_frame": look.get("frame")})
    if batch.get("count", 0) < 8:
        _fail("still batch too small")

    if mouth_from_text("hello") not in ("narrow", "wide", "round", "smile", "teeth", "rest"):
        _fail(f"mouth_from_text unexpected: {mouth_from_text('hello')}")
    if mouth_from_text("啊哈") != "wide":
        _fail(f"CJK particle mouth: {mouth_from_text('啊哈')}")
    if mouth_from_text("嗯") != "rest":
        _fail(f"CJK rest mouth: {mouth_from_text('嗯')}")
    packets = draft_shot_packets(plan, placement)
    if validate_shot_packets(packets):
        _fail(f"shot packets invalid: {validate_shot_packets(packets)}")
    if len(packets.get("packets") or []) != 8:
        _fail("shot packet count")
    if not {"gag-short", "odd-couple", "token-return"}.issubset(set(list_flows())):
        _fail("story flows catalog incomplete")
    flow = select_flow("gag-short")
    if validate_flow_selection(flow):
        _fail(f"flow invalid: {validate_flow_selection(flow)}")

    smoke = ROOT / "examples" / "cartoon-pack-smoke"
    ready = assess_readiness(smoke)
    if ready.get("film_regen_allowed") is not False:
        _fail("readiness must keep film_regen_allowed false")
    if "look_still_png" not in {c["id"] for c in ready.get("checks") or []}:
        _fail("readiness missing look_still_png check")

    cap = look_still_capture_doc(look)
    if "npx remotion still" not in (cap.get("command") or ""):
        _fail("look still capture command missing")
    with tempfile.TemporaryDirectory() as tmp:
        ph = Path(tmp) / "look-turn.placeholder.png"
        if not write_placeholder_png(ph, frame=int(look.get("frame") or 0), beat_id="t"):
            _fail("placeholder png write failed (Pillow?)")
        if ph.stat().st_size < 1000:
            _fail("placeholder png too small")

    print("cartoon_selftest: PASS")
    print(
        f"  beats=8 duration=1800 look_still={look.get('frame')} "
        f"sfx={len(sfx['cues'])} contact={contact['count']} stills={batch['count']} "
        f"xsheet_frames={xe['count']} lipsync_beats={len(lips.get('beats') or [])} "
        f"packets={len(packets['packets'])} craft_ready={ready.get('craft_ready')}"
    )
    print("film_regen_allowed: false")
    return 0


if __name__ == "__main__":
    sys.exit(main())
