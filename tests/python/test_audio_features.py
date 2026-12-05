"""Band energy baking. librosa is optional; the FFT split is numpy-only."""
from __future__ import annotations

import sys
import unittest
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from audio_features import bands_for_frames, build_document, write_features  # noqa: E402


def _tone(freq: float, sr: int = 22050, seconds: float = 1.0) -> np.ndarray:
    t = np.arange(int(sr * seconds)) / sr
    return np.sin(2 * np.pi * freq * t).astype(np.float64)


class BandEnergyTests(unittest.TestCase):
    def test_empty_is_silent(self):
        rows = bands_for_frames(np.zeros(0), 22050, 30)
        self.assertEqual(rows, [{"low": 0.0, "mid": 0.0, "high": 0.0}])

    def test_low_tone_beats_high_band(self):
        rows = bands_for_frames(_tone(80), 22050, 30)
        low = sum(r["low"] for r in rows) / len(rows)
        high = sum(r["high"] for r in rows) / len(rows)
        self.assertGreater(low, 0.5)
        self.assertLess(high, 0.2)

    def test_high_tone_beats_low_band(self):
        rows = bands_for_frames(_tone(8000), 22050, 30)
        low = sum(r["low"] for r in rows) / len(rows)
        high = sum(r["high"] for r in rows) / len(rows)
        self.assertGreater(high, 0.5)
        self.assertLess(low, 0.2)

    def test_document_shape(self):
        doc = build_document(_tone(440), 22050, 30, onsets=[0.5], analyzer="numpy")
        self.assertEqual(doc["fps"], 30)
        self.assertEqual(doc["onsets_sec"], [0.5])
        self.assertGreater(len(doc["frames"]), 20)
        self.assertEqual(doc["analyzer"], "numpy")


class LibrosaRoundtripTests(unittest.TestCase):
    def test_wav_file(self):
        try:
            import librosa  # noqa: F401
        except ImportError:
            self.skipTest("uv sync --extra audio")
        import tempfile

        sr = 22050
        samples = (_tone(100, sr, 0.5) * 16000).astype(np.int16)
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "tone.wav"
            out = Path(tmp) / "audio_features.json"
            with wave.open(str(wav), "w") as handle:
                handle.setnchannels(1)
                handle.setsampwidth(2)
                handle.setframerate(sr)
                handle.writeframes(samples.tobytes())
            doc = write_features(wav, out, fps=30, sr=sr)
            self.assertTrue(out.is_file())
            self.assertEqual(doc["analyzer"], "librosa")
            self.assertGreater(doc["frames"][0]["low"], doc["frames"][0]["high"])


if __name__ == "__main__":
    unittest.main()
