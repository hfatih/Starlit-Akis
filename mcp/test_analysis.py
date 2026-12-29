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
    def test_ocr_ensemble_prefers_clean_stroked_caption(self):
        captions = worker["captions"]
        calls = iter([("garau", .84), ("garaj", .90)])
        with patch.dict(captions["recognize"].__globals__, _recognize_once=lambda _: next(calls)):
            value, score = captions["recognize"](np.full((48, 96), 255, dtype="uint8"))
        self.assertEqual((value, score), ("garaj", .90))

    def test_model_choice_and_cuda_fallback(self):
        import os
        backend = runpy.run_path(str(Path(__file__).with_name("backend.py")))
        choose = backend["model"]
        def load(path, device):
            if path.name == "large-v3-turbo":
                raise RuntimeError("not enough VRAM")
            return path.name, device
        with patch.dict(os.environ, AKIS_MODEL="auto", AKIS_DEVICE="auto"), patch.object(Path, "is_file", return_value=True):
            with patch.dict(backend["stats"].__globals__, cuda_ready=lambda: True, load_whisper=load):
                self.assertEqual(choose(), ("small", "cuda"))
                self.assertEqual(backend["stats"]()["model_fallback"], "turbo_initialization")
                choose.cache_clear()
                os.environ["AKIS_DEVICE"] = "cpu"
                self.assertEqual(choose(), ("small", "cpu"))

    def test_turkish_hint_requires_independent_visible_question(self):
        hint = worker["captions"]["question_hint"]
        words = [dict(start=1, end=1.2, text="sıkıntı", score=.9),
                 dict(start=1.3, end=1.5, text="mi.var", score=.81)]
        self.assertEqual(hint("Bir sıkıntım var.", words)["candidate"], "sıkıntı mı var?")
        self.assertIsNone(hint("Bir sorunum var.", words))
        words[1]["text"] = "var"
        self.assertIsNone(hint("Bir sıkıntım var.", words))

    def test_sync_rejects_flat_audio_and_detects_known_lag(self):
        sync = worker["Motion"].attach.__globals__["sync"]
        levels = np.random.default_rng(8).uniform(0, 6, 120)
        delta = np.abs(np.diff(levels, prepend=levels[0]))
        group = [(i*.05+.16, 1, delta[i-1:i+2].mean()*5, []) for i in range(8, 107, 3)]
        self.assertIsNone(sync(group, np.ones(120), 0))
        self.assertEqual(sync(group, levels, 0)["lag_ms"], 100)

    def test_stereo_check_marks_disagreement_without_rewriting_words(self):
        stream = dict(text="Hello friend", language="en")
        page = dict(voice_pairs=[dict(start=1, end=2, streams=[stream])],
                    overlaps=[dict(start=1, end=2, text="Hello there", language="en")])
        audio["separate"]["compare"](page)
        self.assertEqual(stream["stereo_check"]["shared_words"], ["hello"])
        self.assertEqual(stream["text"], "Hello friend")

    def test_decoder_keeps_phrases_joined_at_commas(self):
        from types import SimpleNamespace as Obj
        words = [Obj(start=0, end=.2, word=" Bir"), Obj(start=.2, end=.4, word=" sıkıntım,"),
                 Obj(start=.4, end=.6, word=" var"), Obj(start=.6, end=.8, word=" mı?")]
        with patch.dict(audio["recognize"].__globals__, transcribe=lambda *a, **k: (
                [Obj(words=words, no_speech_prob=.1, avg_logprob=-.1, compression_ratio=1)], Obj(language="tr"))):
            rows, _ = audio["recognize"](np.zeros(16000), 0, "tr", (0, 1))
        self.assertEqual([r["text"] for r in rows], ["Bir sıkıntım, var mı?"])

    def test_continuity_needs_agreement_and_acoustic_evidence(self):
        voices = audio["Speakers"]()
        voices.status = "ready"
        for last, expected in (([1., 0.], 1), ([0., 1.], None)):
            voices.centers = list(np.eye(2))
            vectors = iter(map(np.array, [[1., 0.], [.26, .12], last]))
            rows = [dict(start=t, end=t+.55) for t in (0, .7, 1.4)]
            with patch.dict(voices.label.__globals__, embedding=lambda _: next(vectors)):
                voices.label(np.ones(32000), 0, rows)
            self.assertEqual(rows[1]["speaker"], expected)

    def test_boundary_review_keeps_missing_words_once(self):
        review = [dict(start=29.7, end=31, text="Nereye gidiyorsun?",
                       _words=[(29.7, 29.95, "Nereye"), (30.1, 31, " gidiyorsun?")])]
        pages = []
        for left in (0, 30):
            rows = []
            audio["bridge"](rows, 30, review, (left, left+30))
            pages += worker["split_rows"](rows, left, left+30)
        self.assertEqual([row["text"] for row in pages], ["Nereye", "gidiyorsun?"])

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

    def test_overlap_support_requires_independent_windows_and_matching_times(self):
        vote = audio["separate"]["_consensus"]
        one = [("hello", .5), ("there", .8), ("guess", 1.1)]
        self.assertIsNone(vote([one]))
        self.assertIsNone(vote([one, [("hello", 2.)]]))
        self.assertIsNone(vote([[("hello", .1), ("hello", .2)], []]))
        shared = vote([one, [("Hello", .55), ("there!", .85), ("tail", 1.1)]])
        self.assertEqual(shared["supported"], "hello there")
        self.assertTrue(shared["uncertain"])
        gap = vote([one, [("hello", .5), ("…", .8), ("guess", 1.1)]])
        self.assertEqual(gap["supported"], "hello … guess")
        self.assertEqual(gap["readings"][-1], "hello … guess")

    def test_overlap_reread_discards_low_confidence_tail_and_respects_language(self):
        from types import SimpleNamespace as Obj
        from unittest.mock import Mock
        sep = audio["separate"]
        row = dict(text="before", start=4.5, end=6)
        side = dict(text="unclear", language="en", start=4.5, end=6)
        pair = dict(start=4.5, end=6, streams=[dict(language="tr"), dict(language="en")])
        page = dict(segments=[row], overlaps=[side], voice_pairs=[pair], language="tr")
        def transcribe(sig, language, **kw):
            t = len(sig)/16000
            word = "yeni" if language == "tr" else "more"
            words = [Obj(start=t-.9, end=t-.6, word=word, probability=.91),
                     Obj(start=t-.6, end=t-.2, word="unreliable", probability=.08)]
            return [Obj(words=words, avg_logprob=-.25, compression_ratio=1, no_speech_prob=.1)], None
        samples = np.ones(6*16000, dtype="float32")
        sep["review"](page, samples, samples, 0, transcribe)
        self.assertEqual(row["text"], "before")
        self.assertEqual(row["overlap_review"]["supported"], "yeni")
        self.assertEqual(side["overlap_review"]["supported"], "more")
        self.assertEqual(pair["streams"][1]["overlap_review"]["channel"], "side")
        silent = Mock()
        sep["review"](dict(segments=[row]), samples, samples, 0, silent)
        sep["review"](page, samples*0, None, 0, silent)
        silent.assert_not_called()

    def test_strict_registration_will_not_serve_a_stale_adjacent_copy(self):
        import tempfile
        import subprocess
        ns = runpy.run_path(str(Path(__file__).with_name("akis_mcp.py")))
        with tempfile.TemporaryDirectory() as folder, patch("time.sleep"):
            rt = ns["Runtime"](Path(folder)/"mpv.exe", require_bundle=True)
            with self.assertRaises(FileNotFoundError):
                rt.refresh()
            rt.updater.touch()
            with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 1, b"")):
                with self.assertRaises(ValueError):
                    rt.refresh()
            self.assertIsNone(rt.current)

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
                    with patch.object(rt, "fingerprint", return_value=()), patch("time.sleep"):
                        with self.assertRaises(FileNotFoundError):
                            rt.refresh()
                    self.assertTrue(rt.current["respond"]())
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
