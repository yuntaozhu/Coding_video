"""Tests for Blender reusable character library, action macros, and CJK timeline cues."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib" / "blender"))

import actions  # noqa: E402
import cast  # noqa: E402
import catalog  # noqa: E402
import sound  # noqa: E402
from timeline import SpecError, Timeline  # noqa: E402


class CastLibraryTests(unittest.TestCase):
    def test_library_lists_and_resolves_presets_with_overrides(self):
        items = cast.list_library()
        names = {item["name"] for item in items}
        self.assertTrue({"xiaoan", "doudou", "teacher_lin", "engineer_dev", "maya_presenter", "parent_warm"} <= names)
        self.assertTrue({"student_girl_lilin", "kid_boy_hero", "mentor_su", "grandma_fang",
                         "doctor_lin", "chef_hao", "singer_xia"} <= names)
        self.assertTrue({"detective_mo", "cowboy_lu", "soldier_gang", "farmer_tian", "nurse_bai",
                         "sailor_hai", "astronaut_yu", "knight_kid_qi", "witch_wu", "pirate_chao"} <= names)
        self.assertTrue({"elf_lin", "dwarf_ben", "vampire_xue", "zombie_jiang", "alien_kema",
                         "robot_tie", "ninja_ren", "superhero_chao", "samurai_jun", "clown_koko"} <= names)
        self.assertTrue({"founder_alex", "researcher_wei", "podcast_host_leo", "counselor_yan",
                         "principal_zhao", "programmer_linus", "highschool_mei", "athlete_zhou",
                         "musician_qin", "photographer_su", "cyber_runner_z", "sage_elder"} <= names)
        self.assertTrue({"mecha_pilot_kai", "wizard_archmage_mo", "chef_pastry_mimi", "gamer_streamer_k"} <= names)
        self.assertGreaterEqual(len(names), 60)
        for item in items:
            resolved = cast.resolve({"preset": item["name"]})
            self.assertTrue(resolved["id"])
            self.assertIn("clothes", resolved)

        custom = cast.resolve({"id": "lead", "from": "lib:doudou", "clothes": {"top_color": "#1B5E3B"}})
        self.assertEqual(custom["id"], "lead")
        self.assertEqual(custom["clothes"]["top_color"], "#1B5E3B")
        self.assertEqual(custom["clothes"]["top"], "hoodie")

    def test_unknown_library_preset_names_choices(self):
        with self.assertRaises(SpecError) as ctx:
            cast.resolve({"id": "x", "preset": "nonexistent_role"})
        self.assertIn("library presets:", str(ctx.exception))


class ActionMacroLibraryTests(unittest.TestCase):
    VALID_VERBS = {
        "type", "pose", "expression", "look", "lean", "head_bob", "shake_head",
        "gulp", "blink", "sweat", "tremble", "tap", "celebrate", "hold_arms",
        "settle", "stand_up", "sit_down", "walk", "turn", "wink", "glance",
        "look_at", "reach", "hand", "point", "talk", "blinks", "gesture",
        "dust_hands", "carry", "put_down", "pick_up", "hold", "present",
        "whistle", "sip", "phone", "wag", "lap", "let_go", "alert", "work",
        "done", "confetti", "title",
    }

    def test_all_shipped_macros_expand_cleanly_and_scale_duration(self):
        items = actions.list_library()
        self.assertGreaterEqual(len(items), 58)
        names = {item["name"] for item in items}
        self.assertTrue({"cheer_celebrate", "think_nod", "aha_moment", "confused_shake", "proud_relax", "welcome_wave"} <= names)

        for item in items:
            steps = actions.expand_beats([{"at": "S1", "do": "macro", "action": item["name"]}])
            self.assertTrue(steps, msg=item["name"])
            for st in steps:
                self.assertIn(st["do"], self.VALID_VERBS, msg=f"{item['name']}: {st}")
        self.assertTrue({"focus_type", "shocked_recoil", "celebrate_confetti", "point_present",
                         "calm_breathe", "double_take"} <= names)
        self.assertTrue({"idle_breathe", "idle_wait", "talk_nod", "type_burst",
                         "curious_glance", "anticipate_lean", "sigh_followthrough", "celebrate_loop"} <= names)
        self.assertTrue({"bow_greet", "guard_ready", "point_accuse", "shrug_confused",
                         "raise_hand", "settle_work", "happy_wave", "tired_slump"} <= names)
        self.assertTrue({"eureka_lean_in", "panic_deadline", "nervous_gulp", "playful_wink",
                         "suspicious_squint", "deep_breath_reset", "sprint_finish", "attentive_listen",
                         "shy_look_away", "frustrated_desk_tap", "confident_pitch", "warm_farewell"} <= names)
        self.assertTrue({"applause_cheer", "annoyed_eye_roll", "dramatic_gasp",
                         "explain_enumerate", "skeptical_tilt", "victorious_fist"} <= names)
        self.assertGreaterEqual(len(names), 58)

    def test_all_macros_use_only_universal_verbs(self):
        # macros must not depend on set-specific beats (walk, phone, carry...): those need
        # lecture_hall/kitchen/pub sets and break in a desk_room
        set_only = {"walk", "stand_up", "sit_down", "phone", "carry", "put_down", "pick_up", "hold"}
        for item in actions.list_library():
            for beat in actions.expand_beats([{"at": 0, "do": "macro", "action": item["name"]}]):
                self.assertNotIn(beat["do"], set_only, f"{item['name']}: {beat['do']}")

        # Verify expansion with relative shot offset, dur scaling, and who inheritance
        expanded = actions.expand_beats([
            {"at": "S1+0.5", "do": "macro", "action": "cheer_celebrate", "dur": 5.6, "who": "xiaoan"}
        ])
        self.assertEqual(len(expanded), 5)
        self.assertTrue(all(b.get("who") == "xiaoan" for b in expanded))
        self.assertEqual(expanded[0]["at"], "S1+0.5")
        # default_dur=2.8 -> dur=5.6 doubles offsets: 0.1*2=0.2 -> S1+0.7
        self.assertEqual(expanded[1]["at"], "S1+0.7")
        # until_offset=2.4*2=4.8 -> S1+5.3
        self.assertEqual(expanded[2]["until"], "S1+5.3")

    def test_shift_time_handles_numbers_shots_and_cues(self):
        self.assertEqual(actions.shift_time(1.5, 0.25), 1.75)
        self.assertEqual(actions.shift_time("S2", 0.4), "S2+0.4")
        self.assertEqual(actions.shift_time("S2+0.4", -0.4), "S2")
        self.assertEqual(actions.shift_time("S2.end-0.5", 0.2), "S2.end-0.3")
        self.assertEqual(actions.shift_time("take-2", 0.5), "take-2+0.5")
        self.assertEqual(actions.shift_time("cue:重拾初心", 0.5), "cue:重拾初心+0.5")
        self.assertEqual(actions.shift_time("cue:disk#2+0.1", 0.4), "cue:disk#2+0.5")

    def test_unknown_and_cyclic_macros_raise_spec_error(self):
        with self.assertRaises(SpecError):
            actions.expand_beats([{"at": 0, "do": "macro", "action": "missing_macro"}])

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "a.json").write_text(json.dumps({"steps": [{"offset": 0, "do": "macro", "action": "b"}]}), encoding="utf-8")
            (base / "b.json").write_text(json.dumps({"steps": [{"offset": 0, "do": "macro", "action": "a"}]}), encoding="utf-8")
            with self.assertRaises(SpecError) as ctx:
                actions.expand_beats([{"at": 0, "do": "macro", "action": "a"}], base=base)
            self.assertIn("cyclic", str(ctx.exception))


class CatalogLibraryTests(unittest.TestCase):
    def test_catalog_lists_all_kinds_and_expands_presets(self):
        groups = catalog.list_library()
        self.assertGreaterEqual(len(groups["sets"]), 34)
        self.assertGreaterEqual(len(groups["cameras"]), 36)
        self.assertGreaterEqual(len(groups["props"]), 30)
        self.assertGreaterEqual(len(groups["sounds"]), 31)
        self.assertGreaterEqual(len(groups["lighting"]), 16)

        spec = {
            "set": {"palette_preset": "night_blue", "hdri": {"file": "room.exr", "strength": 1.2}},
            "shots": [{"id": "S1", "preset": "intimate_closeup", "dur": 2.0}],
            "sounds_preset": ["tap_bright"],
            "sounds": {"gulpy": "lib:gulp_soft"},
            "look_preset": "soft_key",
            "look": {"exposure": -0.5},
        }
        catalog.expand_spec(spec)
        self.assertEqual(spec["set"]["kind"], "desk_room")
        self.assertEqual(spec["set"]["palette"]["wall"], "#232D49")
        self.assertEqual(spec["shots"][0]["type"], "closeup")
        self.assertEqual(spec["shots"][0]["lens"], 65)
        self.assertIn("tap", spec["sounds"])
        self.assertEqual(spec["sounds"]["gulpy"][0]["tones"], [220, 180])
        self.assertEqual(spec["look"]["exposure"], -0.5)  # explicit look wins over the preset
        self.assertEqual(spec["look"]["raytracing"], False)
        self.assertEqual(spec["set"]["hdri"]["strength"], 1.2)  # the catalog leaves hdri to the spec

    def test_every_camera_preset_uses_a_known_shot_type(self):
        # cameras.py imports bpy, so read its shot type keys from source instead of importing
        src = (ROOT / "lib" / "blender" / "cameras.py").read_text(encoding="utf-8")
        table = src.split("SHOT_TYPES = {", 1)[1].split("\n}", 1)[0]
        known = set(re.findall(r'^\s+"(\w+)":', table, re.M))
        self.assertTrue({"wide", "medium", "closeup", "push_in", "pull_out", "orbit"} <= known)
        for name in catalog.list_library("cameras")["cameras"]:
            shot = catalog.load("cameras", name)["shot"]
            self.assertIn(shot["type"], known, f"{name}: {shot['type']}")

    def test_unknown_catalog_preset_raises_spec_error(self):
        with self.assertRaises(SpecError):
            catalog.load("sets", "no_such_set")
        with self.assertRaises(SpecError):
            catalog.expand_spec({"set": {"palette_preset": "no_such_set"}})
        with self.assertRaises(SpecError):
            catalog.expand_spec({"shots": [{"id": "S1", "preset": "no_such_cam"}]})


class ChineseTimelineCueTests(unittest.TestCase):
    def test_timeline_supports_chinese_cues_with_macros(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "vo.captions.json").write_text(
                json.dumps([
                    {"text": "重", "startMs": 1000, "endMs": 1200},
                    {"text": "拾", "startMs": 1200, "endMs": 1400},
                    {"text": "初", "startMs": 1400, "endMs": 1600},
                    {"text": "心", "startMs": 1600, "endMs": 1900},
                ], ensure_ascii=False),
                encoding="utf-8",
            )
            tl = Timeline(
                [{"id": "S1", "dur": 6.0, "type": "wide"}],
                24,
                [{"captions": "vo.captions.json", "at": 0.5}],
                folder,
            )
            expanded = actions.expand_beats([{"at": "cue:重拾初心", "do": "macro", "action": "aha_moment"}])
            self.assertAlmostEqual(tl.time(expanded[0]["at"]), 1.5)
            self.assertAlmostEqual(tl.time(expanded[1]["at"]), 1.6)


class CatalogAndSoundLibraryTests(unittest.TestCase):
    def test_all_catalog_presets_load_and_expand(self):
        counts = {k: len(v) for k, v in catalog.list_library().items()}
        for k, n in {"sets": 34, "cameras": 36, "props": 30, "sounds": 31, "lighting": 16}.items():
            self.assertGreaterEqual(counts[k], n, k)

        for name in catalog.list_library("sets")["sets"]:
            spec = {"set": {"palette_preset": name}, "shots": [{"id": "S1", "dur": 2.0, "type": "wide"}]}
            catalog.expand_spec(spec)
            self.assertIn("kind", spec["set"])
            self.assertIsInstance(spec["set"]["palette"], dict)
            self.assertNotIn("palette_preset", spec["set"])

        for name in catalog.list_library("cameras")["cameras"]:
            spec = {"set": {"kind": "desk_room"}, "shots": [{"id": "S1", "dur": 2.0, "preset": name}]}
            catalog.expand_spec(spec)
            self.assertIn("type", spec["shots"][0])
            self.assertNotIn("preset", spec["shots"][0])

        for name in catalog.list_library("props")["props"]:
            spec = {"set": {"kind": "studio", "props": [{"id": "p1", "preset": name}]}, "shots": []}
            catalog.expand_spec(spec)
            self.assertIn("kind", spec["set"]["props"][0])
            self.assertNotIn("preset", spec["set"]["props"][0])

        for name in catalog.list_library("lighting")["lighting"]:
            spec = {"look_preset": name, "set": {"kind": "desk_room"}, "shots": []}
            catalog.expand_spec(spec)
            self.assertIn("exposure", spec["look"])

    def test_overrides_precedence_and_unknown_preset_errors(self):
        spec = {
            "look_preset": "noir",
            "look": {"exposure": -1.2},
            "set": {
                "palette_preset": {"name": "night_blue", "palette": {"rug": "#111111"}},
                "palette": {"desk": "#222222"},
            },
            "shots": [{"id": "S1", "dur": 3.0, "preset": "intimate_closeup", "lens": 85}],
        }
        catalog.expand_spec(spec)
        self.assertEqual(spec["look"]["exposure"], -1.2)
        self.assertTrue(spec["look"]["raytracing"])
        self.assertEqual(spec["set"]["kind"], "desk_room")
        self.assertEqual(spec["set"]["palette"]["rug"], "#111111")
        self.assertEqual(spec["set"]["palette"]["desk"], "#222222")
        self.assertEqual(spec["shots"][0]["type"], "closeup")
        self.assertEqual(spec["shots"][0]["lens"], 85)

        with self.assertRaises(SpecError):
            catalog.expand_spec({"set": {"palette_preset": "missing_set"}})

    def test_sounds_preset_maps_by_event_and_renders_lowpass_tones(self):
        spec = {
            "set": {"kind": "desk_room"},
            "shots": [],
            "sounds_preset": ["tap_bright", "rain_soft"],
            "sounds": {"gulpy": "lib:gulp_soft"},
        }
        catalog.expand_spec(spec)
        # tap_bright -> event "tap"; rain_soft -> event "whoosh"
        self.assertIn("tap", spec["sounds"])
        self.assertIn("whoosh", spec["sounds"])
        self.assertIn("gulpy", spec["sounds"])
        self.assertNotIn("tap_bright", spec["sounds"])

        with tempfile.TemporaryDirectory() as tmp:
            ev_path = Path(tmp) / "events.json"
            wav_path = Path(tmp) / "out.wav"
            ev_path.write_text(
                json.dumps(
                    {
                        "duration": 1.0,
                        "events": [
                            {"t": 0.1, "kind": "tap"},
                            {"t": 0.2, "kind": "whoosh"},
                            {"t": 0.5, "kind": "gulpy"},
                        ],
                        "sounds": spec["sounds"],
                        "mix": {"gain": 0.8},
                    }
                ),
                encoding="utf-8",
            )
            sound.render(ev_path, wav_path)
            with wave.open(str(wav_path), "rb") as w:
                self.assertEqual(w.getframerate(), sound.SR)
                frames = w.readframes(w.getnframes())
                self.assertTrue(any(b != 0 for b in frames))

    def test_cli_library_json_reports_all_7_libraries(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "blender_render.py"), "library", "--json"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        payload = json.loads(proc.stdout)
        self.assertGreaterEqual(len(payload["cast"]), 60)
        self.assertGreaterEqual(len(payload["actions"]), 58)
        self.assertGreaterEqual(len(payload["sets"]), 34)
        self.assertGreaterEqual(len(payload["cameras"]), 36)
        self.assertGreaterEqual(len(payload["props"]), 30)
        self.assertGreaterEqual(len(payload["sounds"]), 31)
        self.assertGreaterEqual(len(payload["lighting"]), 16)

    def test_new_presets_validate_schema_and_render_audio(self):
        new_sets = {
            "shixing_study", "tanqi_playroom", "podcast_booth", "minimal_white", "tech_auditorium", "warm_cafe_pub",
            "anime_classroom", "noir_office", "frutiger_studio", "steampunk_workshop", "nordic_minimal", "liminal_corridor",
        }
        new_cameras = {
            "over_shoulder_wide", "hero_front_low", "tight_reaction", "screen_peek", "orbit_full_360", "product_hero_tight",
            "tele_drama_tight", "dolly_out_relief", "orbit_hero_fast", "wide_dutch_tension", "medium_conversational", "screen_pull_out",
        }
        new_props = {
            "card_portrait", "card_wide_hero", "logo_gloss", "logo_metal", "desk_badge", "laptop_model",
            "hero_camera", "standard_notebook", "background_window_frame",
        }
        new_lighting = {
            "warm_golden", "clay_clean", "dramatic_dark", "flat_ui",
            "blue_hour", "dawn_soft", "sunset_amber", "overcast_neutral", "moonlight_night", "high_key_studio",
        }
        new_sounds = [
            "notification_ping", "celebrate_fanfare", "gulp_deep", "typing_mechanical", "ambient_whoosh_calm", "pop_soft",
            "shutter_click", "page_turn_soft", "error_buzz_soft",
        ]

        groups = catalog.list_library()
        self.assertTrue(new_sets <= set(groups["sets"]))
        self.assertTrue(new_cameras <= set(groups["cameras"]))
        self.assertTrue(new_props <= set(groups["props"]))
        self.assertTrue(new_lighting <= set(groups["lighting"]))
        self.assertTrue(set(new_sounds) <= set(groups["sounds"]))

        for name in new_props:
            spec = {"set": {"kind": "studio", "props": [{"id": "p1", "preset": name}]}, "shots": []}
            catalog.expand_spec(spec)
            pr = spec["set"]["props"][0]
            if pr["kind"] == "logo" and "material" in pr:
                self.assertIn(pr["material"], {"satin", "matte", "gloss", "metal", "flat"})

        spec = {"set": {"kind": "desk_room"}, "shots": [], "sounds_preset": new_sounds}
        catalog.expand_spec(spec)
        with tempfile.TemporaryDirectory() as tmp:
            ev_path = Path(tmp) / "events.json"
            wav_path = Path(tmp) / "out.wav"
            events = [{"t": 0.05 * i, "kind": ev} for i, ev in enumerate(spec["sounds"])]
            ev_path.write_text(
                json.dumps({"duration": 1.5, "events": events, "sounds": spec["sounds"], "mix": {"gain": 0.8}}),
                encoding="utf-8",
            )
            sound.render(ev_path, wav_path)
            with wave.open(str(wav_path), "rb") as w:
                self.assertGreater(w.getnframes(), 0)
                self.assertTrue(any(b != 0 for b in w.readframes(w.getnframes())))


if __name__ == "__main__":
    unittest.main()
