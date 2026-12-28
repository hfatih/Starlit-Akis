# SPDX-License-Identifier: GPL-3.0-only
"""Run using the local audio environment. Tests require no videos or model downloads."""
from pathlib import Path
import runpy
import io

import av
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

    def test_short_match_needs_evidence_and_never_creates_a_voice(self):
        voices = audio["Speakers"]()
        voices.status = "ready"
        voices.centers = list(np.eye(2))
        row = dict(start=0, end=.41)
        for emb, expected in ((np.array([.3, .4]), None), (np.array([.51, .50]), None),
                              (np.array([.1, .54]), 2)):
            with patch.dict(voices.label.__globals__, embedding=lambda clip: emb):
                voices.label(np.ones(16000), 0, [row])
                self.assertEqual(row["speaker"], expected)
                self.assertEqual(len(voices.centers), 2)

    def test_overlap_needs_stereo_signal_and_independent_speech(self):
        from types import SimpleNamespace as Obj
        side = audio["side_speech"]
        self.assertEqual(side(None, 0, (0, 1), [])["separation"], "mono")
        self.assertFalse(side(np.zeros(16000), 0, (0, 1), [])["overlaps"])
        word = Obj(start=.25, end=.75, probability=.9, word="Test")
        seg = Obj(no_speech_prob=.1, compression_ratio=1, avg_logprob=-.1, words=[word])
        model = Obj(transcribe=lambda *a, **k: ([seg], Obj(language="en")))
        with patch.dict(side.__globals__, side_intervals=lambda _: [(0, 1)], transcribe=model.transcribe):
            signal = np.sin(np.arange(16000))
            primary = [dict(start=5.1, end=5.7, text="Merhaba")]
            rows = side(signal, 5, (5, 6), primary)["overlaps"]
            self.assertEqual((rows[0]["start"], rows[0]["language"]), (5.25, "en"))
            self.assertTrue(rows[0]["uncertain"])
            self.assertFalse(side(signal, 5, (5, 6), [])["overlaps"])
            primary[0]["text"] = "test!"
            self.assertFalse(side(signal, 5, (5, 6), primary)["overlaps"])

    def test_embedded_captions_follow_delay_and_do_not_overwrite_audio(self):
        captions = worker["captions"]
        data = "1\n00:00:01,000 --> 00:00:02,000\nBu deniz mavi.\n\n".encode()
        with av.open(io.BytesIO(data), format="srt") as media:
            stream = captions["subtitles"](media, media.streams.subtitles[0], 1, 0)
            reader = captions["Captions"](stream)
            row = dict(start=2, end=3, text="Bu temiz mavi.")
            page = dict(start=0, end=2, segments=[dict(start=1, end=2, text="A")])
            reader.compare(page)
            self.assertFalse(page["caption_checks"])
            page.update(start=2, end=3, segments=[row])
            reader.compare(page)
            item = page["caption_checks"][0]
            self.assertEqual(item["status"], "different")
            self.assertEqual(item["caption"], "Bu deniz mavi.")
            captions["cross_check"](page, [{"_words": [(2, 2.3, "Bu"), (2.3, 2.6, "deniz"),
                                                       (2.6, 3, "mavi.")]}])
            self.assertEqual(item["suggestions"][0]["second_pass"], "deniz")
            self.assertEqual(row["text"], "Bu temiz mavi.")

    def test_embedded_cues_split_one_continuous_transcript(self):
        reader = worker["captions"]["Captions"](iter([
            dict(start=0, end=1, text="Soru?"), dict(start=1, end=2, text="Cevap.")]))
        page = dict(start=0, end=2, segments=[dict(start=0, end=2, text="Soru? Cevap.",
                    _timing=[(0, 1, "Soru?"), (1, 2, " Cevap.")])])
        reader.compare(page)
        self.assertEqual([r["status"] for r in page["caption_checks"]], ["match", "match"])
        self.assertNotIn("_timing", page["segments"][0])

    def test_ocr_errors_are_not_corrections(self):
        captions = worker["captions"]
        reader = captions["Captions"]()
        reader.status = "ocr"
        reader.recent.append(dict(start=.4, end=.8, text="Hatalı", score=.97))
        page = dict(start=0, end=1, segments=[dict(start=0, end=1, text="Hata")])
        reader.compare(page)
        captions["cross_check"](page, [])
        self.assertNotIn("suggestions", page["caption_checks"][0])
        self.assertEqual(captions["similarity"]("KIRMIZI!", "kırmızı"), 1)

    def test_tail_flag_does_not_extend_or_invent_words(self):
        page = {"segments": [{"end": 4.75, "text": "A"}], "overlaps": [{"end": 3.0}]}
        audio["mark_tail"](page, 5)
        self.assertTrue(page["segments"][0]["near_audio_end"])
        self.assertNotIn("near_audio_end", page["overlaps"][0])
        self.assertEqual(page["segments"][0]["text"], "A")

    def test_candidate_needs_distinct_sustained_mouth_motion(self):
        choose = worker["Motion"].attach.__globals__["choose"]
        row = dict(start=1, end=2)
        group = [(t, 7, 4, [.1, .1, .2, .2]) for t in (1.1, 1.3, 1.6, 1.8)]
        self.assertIsNone(choose(group[:2], row))
        self.assertIsNone(choose(group + [(t, 8, 3.9, b) for t, _, _, b in group], row))
        result = choose(group, row)
        self.assertTrue(result["uncertain"])
        self.assertEqual(result["track"], 7)

    def test_separation_requires_two_active_sources_and_reliable_language(self):
        from types import SimpleNamespace as Obj
        sep = audio["separate"]
        sound = np.ones((2, 16000), dtype=np.float32)
        self.assertFalse(sep["simultaneous"](sound, lambda _: np.array([.1])))
        self.assertTrue(sep["simultaneous"](sound, lambda _: np.array([.9])))
        sound[1] *= 0
        self.assertFalse(sep["simultaneous"](sound, lambda _: np.array([.9])))
        seg = Obj(avg_logprob=-.2, no_speech_prob=.1, compression_ratio=1, words=["a"])
        for prob, expected in ((.5, []), (.95, ["a"])):
            info = Obj(language="tr", language_probability=prob)
            self.assertEqual(sep["read_stream"](sound[0], lambda *a, **k: ([seg], info))[0], expected)
        analyze = sep["analyze"]
        with patch.dict(analyze.__globals__, MODEL=Obj(is_file=lambda: False)):
            self.assertEqual(analyze(sound[0], 0, None, None)["separator_status"], "run_setup")

    def test_gpu_error_retries_lazy_decoding_once_on_cpu(self):
        from types import SimpleNamespace as Obj
        from unittest.mock import Mock
        def fail():
            raise RuntimeError("GPU")
            yield
        fn = audio["backend"]["transcribe"]
        gpu = Obj(transcribe=lambda: (fail(), None))
        cpu = Obj(transcribe=lambda: (iter(["ok"]), "tr"))
        factory = Mock(side_effect=[gpu, cpu])
        with patch.dict(fn.__globals__, model=factory, BACKEND="cuda", FALLBACK=None):
            self.assertEqual(fn(), (["ok"], "tr"))
            factory.cache_clear.assert_called_once()
            self.assertEqual(fn.__globals__["FALLBACK"], "cuda_inference")

    def test_runtime_rejects_invalid_bundles_and_reloads_on_player_update(self):
        import tempfile
        import zipfile
        import subprocess
        ns = runpy.run_path(str(Path(__file__).with_name("akis_mcp.py")))
        def pack(files):
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as archive:
                for name in files:
                    archive.writestr(name, "def respond(*args): return BUNDLED")
            return data.getvalue()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for names in (["server.py"], ["../failure.py"], ["a.py", "A.py"]):
                with self.assertRaises(ValueError):
                    ns["unpack"](pack(names), root)
            canary = root / "ses.txt"
            canary.write_bytes(b"68")
            rt = ns["Runtime"](root / "mpv.exe")
            try:
                rt.refresh()
                self.assertIsNone(rt.workspace)
                rt.updater.write_bytes(b"fixture")
                result = subprocess.CompletedProcess([], 0, pack(ns["REQUIRED"]))
                with patch.object(subprocess, "run", return_value=result) as invoke:
                    rt.refresh()
                    self.assertTrue(rt.current["respond"]())
                    rt.refresh()
                    invoke.assert_called_once()
                    rt.updater.write_bytes(b"updated fixture")
                    rt.refresh()
                    self.assertEqual(invoke.call_count, 2)
                self.assertEqual(canary.read_bytes(), b"68")
            finally:
                rt.close()

    def test_silence_does_not_load_models(self):
        config = dict(audio=1, start=0, end=34, step=10, count=4, mode="all", language="tr")
        pages = worker["audio_pages"]
        blocks = iter((n * 16000, np.zeros((16000, 2), dtype="float32")) for n in range(34))
        with patch.dict(pages.__globals__, audio_blocks=lambda *_: blocks):
            result = list(pages(None, config))
        self.assertEqual(result, [{"audio_coverage": 1, "silence": True}] * 4)


if __name__ == "__main__":
    unittest.main()
