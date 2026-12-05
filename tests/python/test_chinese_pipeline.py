"""Tests for Chinese (CJK) pacing, caption alignment, template fonts, and Ken Burns."""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import captions  # noqa: E402
import pacing  # noqa: E402


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ChinesePacingTests(unittest.TestCase):
    def test_english_count_words_unchanged(self):
        self.assertEqual(pacing.count_words("Hello world, [pause 1.0s] it's great."), 4)

    def test_chinese_count_words_ignores_markup_and_punct(self):
        text = "[tone: warm]\n重拾初心，有温度、有力量！[pause 0.5s]"
        self.assertEqual(pacing.count_words(text), 10)

    def test_mixed_chinese_english_count_words(self):
        # 3 CJK chars ("用", "写", "行") + 2 non-CJK tokens ("Python", "106")
        self.assertEqual(pacing.count_words("用 Python 写 106 行。"), 5)

    def test_chinese_pace_labels(self):
        text = "欢迎来到拾心教育，这里有温度有力量有质量。"  # 19 CJK chars
        # 19 chars in 7.5s -> 152.0 cpm -> ok
        wpm, label = pacing.pace_label(text, 7.5)
        self.assertEqual(wpm, 152.0)
        self.assertEqual(label, "ok")

        # 19 chars in 4.0s -> 285.0 cpm -> fast
        wpm_fast, label_fast = pacing.pace_label(text, 4.0)
        self.assertEqual(wpm_fast, 285.0)
        self.assertEqual(label_fast, "fast")

        # 19 chars in 12.0s -> 95.0 cpm -> slow
        wpm_slow, label_slow = pacing.pace_label(text, 12.0)
        self.assertEqual(wpm_slow, 95.0)
        self.assertEqual(label_slow, "slow")


class ChineseCaptionAlignmentTests(unittest.TestCase):
    def test_norm_preserves_cjk_and_arabic(self):
        self.assertEqual(captions.norm("“拾心”，"), "拾心")
        self.assertEqual(captions.norm("Python_3!"), "python3")
        self.assertEqual(captions.norm("It's"), "it's")
        self.assertEqual(captions.norm("مرحبا"), "مرحبا")

    def test_tokenize_script_chinese_and_mixed(self):
        tokens = captions.tokenize_script("重拾初心，用 Python 3 吧！")
        self.assertEqual(tokens, ["重", "拾", "初", "心，", "用", "Python", "3", "吧！"])
        self.assertEqual(captions.tokenize_script("Hello world."), ["Hello", "world."])

    def test_align_chinese_against_multichar_heard_chunks(self):
        script_words = captions.tokenize_script("重拾初心，拾心教育。")
        heard = [
            {"w": "重拾", "s": 0.0, "e": 0.6},
            {"w": "初心", "s": 0.6, "e": 1.2},
            {"w": "拾心教育", "s": 1.3, "e": 2.5},
        ]
        aligned, ratio = captions.align(script_words, heard)
        self.assertEqual(ratio, 1.0)
        self.assertEqual(len(aligned), len(script_words))
        self.assertAlmostEqual(aligned[0]["s"], 0.0, places=3)
        self.assertAlmostEqual(aligned[-1]["e"], 2.5, places=3)

        rem = captions.to_remotion(aligned)
        self.assertEqual([c["text"] for c in rem], ["重", "拾", "初", "心，", "拾", "心", "教", "育。"])
        srt = captions.export_subtitles(rem, max_words=10)
        self.assertIn("重拾初心，拾心教育。", srt)

    def test_align_preserves_caller_chunk_count_when_split_used(self):
        script_words = ["重拾初心，", "拾心教育。"]
        heard = [
            {"w": "重", "s": 0.0, "e": 0.2},
            {"w": "拾", "s": 0.2, "e": 0.4},
            {"w": "初", "s": 0.4, "e": 0.6},
            {"w": "心", "s": 0.6, "e": 0.8},
            {"w": "拾心", "s": 0.9, "e": 1.5},
            {"w": "教育", "s": 1.5, "e": 2.1},
        ]
        aligned, ratio = captions.align(script_words, heard)
        self.assertEqual(ratio, 1.0)
        self.assertEqual(len(aligned), 2)
        self.assertAlmostEqual(aligned[0]["s"], 0.0, places=3)
        self.assertAlmostEqual(aligned[0]["e"], 0.8, places=3)
        self.assertAlmostEqual(aligned[1]["s"], 0.9, places=3)
        self.assertAlmostEqual(aligned[1]["e"], 2.1, places=3)

    def test_mixed_cjk_latin_subtitle_spacing(self):
        words = [
            {"w": "用", "s": 0.0, "e": 0.2},
            {"w": "Python", "s": 0.2, "e": 0.6},
            {"w": "写。", "s": 0.6, "e": 0.9},
        ]
        rem = captions.to_remotion(words)
        self.assertEqual([c["text"] for c in rem], ["用", " Python", " 写。"])
        srt = captions.export_subtitles(rem, max_words=5)
        self.assertIn("用 Python 写。", srt)


class TemplateChineseAndKenBurnsTests(unittest.TestCase):
    def test_documentary_font_ken_burns_and_duration(self):
        doc_mod = _load_module(
            "doc_stills_build",
            ROOT / "templates" / "documentary-stills" / "build.py",
        )
        font = doc_mod._font(40, "重拾初心")
        draw = ImageDraw.Draw(Image.new("RGBA", (400, 100)))
        bbox = draw.textbbox((0, 0), "重拾初心", font=font)
        self.assertGreater(bbox[2] - bbox[0], 40)
        self.assertGreater(bbox[3] - bbox[1], 10)

        self.assertEqual(doc_mod._scene_duration({"start_sec": 1.5, "end_sec": 5.0}), 3.5)
        self.assertEqual(doc_mod._scene_duration({"duration_sec": 6.2}), 6.2)
        self.assertEqual(doc_mod._join_phrase(["重", "拾", "Python", "吧"]), "重拾 Python 吧")

        with tempfile.TemporaryDirectory() as tmp:
            img_path = Path(tmp) / "portrait.png"
            # Non-16:9 image verifies cover-fit + pre-scale path
            Image.new("RGB", (800, 1200), (40, 80, 120)).save(img_path)
            clip = doc_mod._ken_burns(img_path, duration=2.0, zoom_in=True)
            f0 = clip.get_frame(0.0)
            f1 = clip.get_frame(1.5)
            self.assertEqual(f0.shape, (doc_mod.H, doc_mod.W, 3))
            self.assertEqual(f1.shape, (doc_mod.H, doc_mod.W, 3))
            clip.close()

    def test_whiteboard_cjk_board_and_duration(self):
        wb_mod = _load_module(
            "wb_explainer_build",
            ROOT / "templates" / "whiteboard-explainer" / "build.py",
        )
        self.assertEqual(wb_mod._scene_duration({"start_sec": 2.0, "end_sec": 7.5}), 5.5)
        img = wb_mod.draw_board("重拾初心", ["生活教育", "因材施教"], 0.85)
        self.assertEqual(img.size, (wb_mod.W, wb_mod.H))


if __name__ == "__main__":
    unittest.main()
