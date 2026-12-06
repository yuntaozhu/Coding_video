"""Tests for Dramatron-inspired hierarchical scaffold."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "dramatron_scaffold.py"


class DramatronScaffoldTests(unittest.TestCase):
    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(TOOL), *args],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )

    def test_init_fill_export_validate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "film"
            project.mkdir()
            r = self._run(
                "init",
                "--project",
                str(project),
                "--logline",
                "A lonely robot finds a plant and teaches a ship to care.",
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            story_path = project / "artifacts" / "dramatron" / "story.json"
            self.assertTrue(story_path.is_file())

            self.assertEqual(
                self._run("set", "--project", str(project), "--title", "Green Signal").returncode,
                0,
            )
            self.assertEqual(
                self._run(
                    "set-character",
                    "--project",
                    str(project),
                    "--name",
                    "R0",
                    "--description",
                    "A waste-compacting robot who keeps treasures.",
                ).returncode,
                0,
            )
            self.assertEqual(
                self._run(
                    "add-scene",
                    "--project",
                    str(project),
                    "--place",
                    "City dump",
                    "--plot",
                    "Beginning",
                    "--beat",
                    "R0 finds a living plant in the trash.",
                ).returncode,
                0,
            )
            self.assertEqual(
                self._run(
                    "set-place",
                    "--project",
                    str(project),
                    "--name",
                    "City dump",
                    "--description",
                    "Mountains of compacted trash under a hazy sky.",
                ).returncode,
                0,
            )
            self.assertEqual(
                self._run(
                    "set-dialog",
                    "--project",
                    str(project),
                    "--scene",
                    "1",
                    "--text",
                    "R0\nBeep?\n\nHe cradles the plant.",
                ).returncode,
                0,
            )

            status = self._run("status", "--project", str(project), "--json")
            payload = json.loads(status.stdout)
            self.assertTrue(payload["complete"])
            self.assertIsNone(payload["next_level"])

            exp = self._run(
                "export",
                "--project",
                str(project),
                "--voiceover",
                "--motion",
                "--scene-plan",
            )
            self.assertEqual(exp.returncode, 0, exp.stderr)
            self.assertTrue((project / "PLAN.md").is_file())
            self.assertTrue(
                (project / "artifacts" / "dramatron" / "screenplay.fountain").is_file()
            )
            self.assertTrue((project / "VOICEOVER-SCRIPT.md").is_file())
            self.assertTrue((project / "MOTION.md").is_file())
            self.assertTrue(
                (project / "artifacts" / "dramatron" / "SHOT_LIST.md").is_file()
            )
            self.assertTrue(
                (project / "artifacts" / "dramatron" / "shot_list.json").is_file()
            )
            plan = json.loads((project / "artifacts" / "scene_plan.json").read_text(encoding="utf-8"))
            self.assertEqual(plan["delivery_promise"]["promise_type"], "motion_led")
            self.assertEqual(len(plan["scenes"]), 1)
            self.assertEqual(plan["scenes"][0]["id"], "sh-001")
            self.assertEqual(plan["scenes"][0]["visual_mode"], "code_motion")
            self.assertTrue(plan["scenes"][0]["shot_intent"])
            self.assertIn("shot_language", plan["scenes"][0])

            shots_path = project / "artifacts" / "dramatron" / "shot_list.json"
            shots_payload = json.loads(shots_path.read_text(encoding="utf-8"))
            shots_payload["shots"][0]["dur_s"] = 12.5
            shots_payload["shots"][0]["beat_purpose"] = "Plant reveal, slow push-in"
            shots_payload["shots"][0]["visual_mode"] = "hybrid"
            shots_payload["shots"][0]["engine_hint"] = "remotion"
            shots_path.write_text(
                json.dumps(shots_payload, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            sync = self._run("sync-scene-plan", "--project", str(project))
            self.assertEqual(sync.returncode, 0, sync.stderr)
            synced = json.loads((project / "artifacts" / "scene_plan.json").read_text(encoding="utf-8"))
            self.assertEqual(synced["scenes"][0]["duration_sec"], 12.5)
            self.assertEqual(synced["scenes"][0]["shot_intent"], "Plant reveal, slow push-in")
            self.assertEqual(synced["scenes"][0]["visual_mode"], "hybrid")
            self.assertEqual(synced["scenes"][0]["look"], "remotion_2d")

            motion = (project / "MOTION.md").read_text(encoding="utf-8")
            self.assertIn("| t (s) | id |", motion)
            self.assertIn("## SH-001", motion)
            motion = motion.replace("- Duration_s: TBD", "- Duration_s: 9.0", 1)
            motion = motion.replace(
                "- Purpose: R0 finds a living plant in the trash.",
                "- Purpose: Close on seedling, dirt falls away.",
                1,
            )
            (project / "MOTION.md").write_text(motion, encoding="utf-8")
            from_m = self._run(
                "sync-scene-plan",
                "--project",
                str(project),
                "--from-motion",
            )
            self.assertEqual(from_m.returncode, 0, from_m.stderr)
            after = json.loads((project / "artifacts" / "scene_plan.json").read_text(encoding="utf-8"))
            self.assertEqual(after["scenes"][0]["duration_sec"], 9.0)
            self.assertIn("seedling", after["scenes"][0]["shot_intent"].lower())

            ready = self._run("ready", "--project", str(project), "--json")
            self.assertEqual(ready.returncode, 0, ready.stderr)
            ready_payload = json.loads(ready.stdout)
            self.assertTrue(ready_payload["ok"])
            self.assertTrue(ready_payload["checks"]["hierarchy"]["complete"])
            # Stub markers remain until directing refine
            self.assertTrue(
                any("stub" in w.lower() for w in ready_payload.get("warnings") or [])
            )

            eng = self._run("engines", "--project", str(project))
            self.assertEqual(eng.returncode, 0, eng.stderr)
            self.assertTrue(
                (project / "artifacts" / "engines" / "blender_spec.stub.json").is_file()
            )
            self.assertTrue(
                (project / "artifacts" / "engines" / "remotion_scenes.stub.json").is_file()
            )
            self.assertTrue((project / "artifacts" / "engines" / "HANDOFF.md").is_file())
            self.assertTrue((project / "design.md").is_file())
            bspec = json.loads(
                (project / "artifacts" / "engines" / "blender_spec.stub.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertTrue(bspec.get("_stub"))
            self.assertEqual(len(bspec["shots"]), 1)
            self.assertEqual(len(bspec["cast"]), 1)
            # Dialog word hint should fill dur_s
            shots_after = json.loads(
                (project / "artifacts" / "dramatron" / "shot_list.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertIsNotNone(shots_after["shots"][0].get("dur_s"))
            remotion_dir = project / "artifacts" / "engines" / "remotion"
            self.assertTrue(remotion_dir.is_dir())
            self.assertTrue((remotion_dir / "register.snippet.tsx").is_file())
            self.assertTrue(any(remotion_dir.glob("SH*.tsx")) or any(remotion_dir.glob("*.tsx")))

            se = self._run(
                "set-engine",
                "--project",
                str(project),
                "--shot",
                "SH-001",
                "--engine",
                "blender",
            )
            self.assertEqual(se.returncode, 0, se.stderr)
            shots_eng = json.loads(
                (project / "artifacts" / "dramatron" / "shot_list.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(shots_eng["shots"][0]["engine_hint"], "blender")
            handoff = (project / "artifacts" / "engines" / "HANDOFF.md").read_text(
                encoding="utf-8"
            )
            self.assertIn("blender", handoff.lower())
            self.assertTrue(
                (project / "artifacts" / "engines" / "storyboard_prompts.md").is_file()
            )

            ss = self._run(
                "set-shot",
                "--project",
                str(project),
                "--shot",
                "SH-001",
                "--size",
                "CU, low angle, 35mm",
                "--move",
                "slow push-in 0.4m over 3s",
                "--purpose",
                "Seedling fills frame as dirt falls",
                "--dur",
                "7.5",
                "--engine",
                "blender",
            )
            self.assertEqual(ss.returncode, 0, ss.stderr)
            patched = json.loads(
                (project / "artifacts" / "dramatron" / "shot_list.json").read_text(
                    encoding="utf-8"
                )
            )["shots"][0]
            self.assertEqual(patched["dur_s"], 7.5)
            self.assertIn("push-in", patched["move"])
            self.assertIn("CU", patched["size_angle_lens"])
            motion_txt = (project / "MOTION.md").read_text(encoding="utf-8")
            self.assertIn("slow push-in", motion_txt)
            # Blender stub should include the blender shot; remotion may still have undecided only
            b2 = json.loads(
                (project / "artifacts" / "engines" / "blender_spec.stub.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertTrue(any(s.get("dramatron_shot") == "SH-001" for s in b2["shots"]))

            listed = self._run("list-shots", "--project", str(project), "--json")
            self.assertEqual(listed.returncode, 0, listed.stderr)
            listed_payload = json.loads(listed.stdout)
            self.assertEqual(listed_payload["count"], 1)

            audio = self._run("audio-scenes", "--project", str(project), "--force")
            self.assertEqual(audio.returncode, 0, audio.stderr)
            s1 = project / "public" / "audio" / "scenes" / "s1.txt"
            self.assertTrue(s1.is_file())
            s1_text = s1.read_text(encoding="utf-8")
            self.assertNotIn("\nR0\n", "\n" + s1_text)  # character cue stripped
            self.assertTrue(len(s1_text.strip()) > 0)
            ready2 = self._run("ready", "--project", str(project), "--json")
            ready2_payload = json.loads(ready2.stdout)
            self.assertGreaterEqual(ready2_payload["checks"]["audio_scenes"]["count"], 1)

            # Synthetic VO for sync-vo (no real TTS)
            import wave

            mp3_dir = project / "public" / "audio" / "scenes"
            wav_path = mp3_dir / "s1.wav"
            fr = 24000
            nframes = int(fr * 2.5)
            with wave.open(str(wav_path), "w") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(fr)
                w.writeframes(b"\x00\x00" * nframes)
            svo = self._run("sync-vo", "--project", str(project), "--json")
            self.assertEqual(svo.returncode, 0, svo.stderr)
            svo_payload = json.loads(svo.stdout)
            self.assertGreaterEqual(svo_payload["measured"], 1)
            plan_after = json.loads(
                (project / "artifacts" / "scene_plan.json").read_text(encoding="utf-8")
            )
            self.assertFalse(plan_after["scenes"][0].get("exclude_from_vo_sync"))
            self.assertAlmostEqual(plan_after["scenes"][0]["duration_sec"], 2.5, places=1)

            from lib.scripting.dramatron import shot_is_stub

            self.assertFalse(
                shot_is_stub(
                    {
                        "size_angle_lens": "CU, 40mm",
                        "move": "slow push-in",
                        "holds": "locked with sealed move",
                        "start_end": "start: seedling; end: leaf fill",
                    }
                )
            )
            self.assertTrue(
                shot_is_stub(
                    {
                        "size_angle_lens": "MS (stub: refine with shot-director)",
                        "move": "static",
                        "holds": "ok",
                        "start_end": "a to b",
                    }
                )
            )

            nxt = self._run("next", "--project", str(project), "--json")
            self.assertEqual(nxt.returncode, 0, nxt.stderr)
            nxt_payload = json.loads(nxt.stdout)
            self.assertGreaterEqual(len(nxt_payload["steps"]), 1)
            self.assertTrue(nxt_payload["steps"][0]["cmd"])

            # Re-export must preserve directing craft (dur may already be VO-synced)
            before = json.loads(
                (project / "artifacts" / "dramatron" / "shot_list.json").read_text(
                    encoding="utf-8"
                )
            )["shots"][0]
            re_exp = self._run(
                "export",
                "--project",
                str(project),
                "--motion",
                "--scene-plan",
                "--no-audio-scenes",
            )
            self.assertEqual(re_exp.returncode, 0, re_exp.stderr)
            preserved = json.loads(
                (project / "artifacts" / "dramatron" / "shot_list.json").read_text(
                    encoding="utf-8"
                )
            )["shots"][0]
            self.assertEqual(preserved["dur_s"], before["dur_s"])
            self.assertEqual(preserved["engine_hint"], "blender")
            self.assertIn("push-in", preserved["move"])


if __name__ == "__main__":
    unittest.main()
