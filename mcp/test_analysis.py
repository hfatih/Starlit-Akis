# SPDX-License-Identifier: GPL-3.0-only
"""Run using the local audio environment. Tests require no videos or model downloads."""
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

import numpy as np

worker = runpy.run_path(str(Path(__file__).with_name("video_worker.py")))
audio = worker["audio"]


class AnalysisChecks(unittest.TestCase):
    def test_recovery_requires_speech_and_does_not_duplicate_text(self):
        original = {"start": 0, "end": 1, "text": "Bir"}
        missing = {"start": 1.1, "end": 2.8, "text": "İki"}
        false_alarm = {"start": 3.5, "end": 4.5, "text": "Üç"}
        run = audio["transcript"]
        voices = audio["Speakers"]()
        voices.status = "run_setup"
        with patch.dict(run.__globals__, recognize=lambda *args, retry=False: (
                [original.copy(), missing.copy(), false_alarm] if retry else [original.copy()], "tr")):
            result = run(np.zeros(80000), 0, "tr", speakers=voices, speech=[1.3, 1.78, 2.26])
            self.assertTrue(result["retry"])
            self.assertEqual(result["recovered"], 1)
            self.assertEqual([s["text"] for s in result["segments"]], ["Bir", "İki"])
            self.assertEqual(result["speech_gaps"], [])
            self.assertTrue(all(s["speaker"] is None for s in result["segments"]))
            self.assertFalse(run(np.zeros(80000), 0, "tr", speakers=voices, speech=[])["retry"])

    def test_unresolved_speech_remains_visible(self):
        self.assertEqual(audio["speech_gaps"]([], [2.1, 2.58], (2, 4)), [(2, 4)])
        self.assertEqual(audio["speech_gaps"]([], [2.1, 3.6], (2, 4)), [])

    def test_voice_ids_are_local_and_ambiguous_audio_is_unknown(self):
        one, two = np.eye(2)
        speakers = audio["Speakers"]()
        self.assertEqual(speakers.match(one, 2), 1)
        self.assertEqual(speakers.match(two, 2), 2)
        self.assertEqual(speakers.match(one, 1), 1)
        self.assertIsNone(speakers.match((one + two) / np.sqrt(2), 2))
        self.assertEqual(audio["Speakers"]().match(two, 2), 1)

    def test_boundary_does_not_repeat_a_word_or_lose_its_speaker(self):
        result = {"speaker_status": "ready", "language": "tr", "retry": False, "speech_gaps": [],
                  "segments": [{"start": 9, "end": 11, "speaker": 2,
                                "_words": [(9, 9.25, "Bir"), (9.75, 10.25, " iki")]}]}
        rows = [worker["speech_page"](result, a, a + 10)["segments"][0] for a in (0, 10)]
        self.assertEqual([(r["text"], r["speaker"]) for r in rows], [("Bir", 2), ("iki", 2)])
        self.assertNotIn("_words", rows[0])

    def test_silence_does_not_load_models(self):
        config = dict(audio=1, start=0, end=34, step=10, count=4, mode="all", language="tr")
        pages = worker["audio_pages"]
        blocks = iter((n * 16000, np.zeros(16000, dtype="float32")) for n in range(34))
        with patch.dict(pages.__globals__, audio_blocks=lambda *_: blocks):
            result = list(pages(None, config))
        self.assertEqual(result, [{"audio_coverage": 1, "silence": True}] * 4)


if __name__ == "__main__":
    unittest.main()
