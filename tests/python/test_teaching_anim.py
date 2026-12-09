"""Tests for the OpenMAIC teaching-animation compiler."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "teaching_anim.py"
sys.path.insert(0, str(ROOT))

from lib.scripting.teaching_anim import (  # noqa: E402
    build_timeline,
    compile_script,
    import_openmaic,
)

QI_VO = """# 谁在我的桌子上打喷嚏

## 开场 · 现实客厅（约 0:00 - 0:40）

奇奇：谁在那儿？

## 海湾 · 受阻（约 0:40 - 1:40）

奇奇：尾巴掉了！

## 海湾 · 笑点（约 1:40 - 2:05）

小探宝：阿嚏！

## 暂停提问（约 2:05）

旁白：怎样让尾巴稳又能动？

> 课堂搭建 12 - 18 分钟。孩子完成：有稳固底座、可摆尾的小鱼迎宾路牌。

## 恢复 · 验证与收束（约 1:10）

奇奇：我想试一试！
小探宝：接点在这儿。

## 字数核对

口语汉字合计：约 250。
"""

CUES = """
export const BEATS: CartoonBeat[] =
[
  {"id": "b1-meet", "from": 0, "dur": 150, "caption": "蓝色海湾", "actions": []},
  {"id": "b2-bump", "from": 150, "dur": 150, "caption": "是你！", "actions": []},
  {"id": "b3-wag", "from": 300, "dur": 180, "caption": "摆一摆", "actions": []},
  {"id": "b4-fall", "from": 480, "dur": 240, "caption": "尾巴掉了！", "actions": []},
  {"id": "b5-sneeze", "from": 720, "dur": 240, "caption": "阿嚏！", "actions": []},
  {"id": "b6-lock", "from": 960, "dur": 210, "caption": "推回去！", "actions": []},
  {"id": "b7-close", "from": 1170, "dur": 180, "caption": "稳了", "actions": []}
];
"""


class TeachingAnimTests(unittest.TestCase):
    def test_compile_pause_then_verify(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "qiqi"
            project.mkdir()
            (project / "VOICEOVER-SCRIPT.md").write_text(QI_VO, encoding="utf-8")
            cues = project / "src" / "generated"
            cues.mkdir(parents=True)
            (cues / "cartoonCues.ts").write_text(CUES, encoding="utf-8")
            (project / "public" / "audio" / "scenes").mkdir(parents=True)
            (project / "public" / "audio" / "scenes" / "s1.txt").write_text("keep\n", encoding="utf-8")

            proc = subprocess.run(
                [sys.executable, str(TOOL), "compile", "--project", str(project)],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            self.assertEqual(proc.returncode, 0, (proc.stderr or "") + (proc.stdout or ""))
            classroom = json.loads(
                (project / "artifacts" / "teaching" / "classroom.json").read_text(encoding="utf-8")
            )
            roles = [s["anim_role"] for s in classroom["scenes"]]
            self.assertEqual(roles, ["hook", "obstacle", "gag", "pause", "verify"])
            self.assertEqual(classroom["scenes"][0]["playback"]["picture_beats"], [])
            self.assertEqual(
                classroom["scenes"][1]["playback"]["picture_beats"],
                ["b1-meet", "b2-bump", "b3-wag", "b4-fall"],
            )
            pause = classroom["scenes"][3]
            self.assertEqual(pause["type"], "quiz")
            self.assertEqual(pause["content"]["questions"][0]["question"], "怎样让尾巴稳又能动？")
            self.assertIn("可摆尾", pause["playback"]["build_goal"])
            self.assertEqual(pause["actions"][0]["type"], "spotlight")
            self.assertEqual(pause["actions"][0]["elementId"], "hinge")
            verify = classroom["scenes"][4]
            self.assertEqual(verify["type"], "interactive")
            self.assertEqual(verify["playback"]["try_line"], "我想试一试！")
            self.assertGreater(roles.index("verify"), roles.index("pause"))
            self.assertEqual(
                (project / "public" / "audio" / "scenes" / "s1.txt").read_text(encoding="utf-8"),
                "keep\n",
            )
            timeline = json.loads(
                (project / "artifacts" / "teaching" / "timeline.json").read_text(encoding="utf-8")
            )
            ids = [b["id"] for b in timeline["beats"]]
            self.assertEqual(timeline["beats"][0]["scene_id"], "s2")
            self.assertEqual(timeline["beats"][ids.index("b-pause")]["scene_type"], "quiz")
            self.assertLess(ids.index("b5-sneeze"), ids.index("b-pause"))
            self.assertLess(ids.index("b-pause"), ids.index("b6-lock"))
            self.assertEqual(timeline["beats"][ids.index("b6-lock")]["caption"], "我想试一试！")
            self.assertEqual(timeline["duration_frames"], 1350 + 240)

    def test_import_openmaic_quiz(self) -> None:
        raw = {
            "stage": {"id": "room", "name": "Hinge"},
            "scenes": [
                {
                    "id": "q",
                    "type": "quiz",
                    "title": "Pause",
                    "order": 1,
                    "content": {
                        "type": "quiz",
                        "questions": [
                            {
                                "id": "q1",
                                "type": "short_answer",
                                "question": "怎样让尾巴稳又能动？",
                                "commentPrompt": "可摆尾的小鱼迎宾路牌",
                            }
                        ],
                    },
                    "actions": [{"id": "a1", "type": "speech", "text": "怎样让尾巴稳又能动？"}],
                }
            ],
        }
        classroom = import_openmaic(raw, stage_id="room")
        scene = classroom["scenes"][0]
        self.assertEqual(classroom["source"], "openmaic")
        self.assertEqual(scene["type"], "quiz")
        self.assertEqual(scene["anim_role"], "pause")
        self.assertEqual(scene["playback"]["question"], "怎样让尾巴稳又能动？")
        self.assertEqual(scene["playback"]["build_goal"], "可摆尾的小鱼迎宾路牌")
        timeline = build_timeline(classroom, [])
        self.assertEqual(timeline["beats"][0]["id"], "b-pause")
        self.assertEqual(timeline["beats"][0]["caption"], "怎样让尾巴稳又能动？")

    def test_compile_script_helper_skips_wordcount(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "lesson"
            project.mkdir()
            (project / "VOICEOVER-SCRIPT.md").write_text(QI_VO, encoding="utf-8")
            classroom = compile_script(project)
            self.assertEqual(len(classroom["scenes"]), 5)
            self.assertTrue(all(s["type"] in ("slide", "quiz", "interactive", "pbl") for s in classroom["scenes"]))


if __name__ == "__main__":
    unittest.main()
