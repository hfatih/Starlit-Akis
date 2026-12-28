# SPDX-License-Identifier: GPL-3.0-only
"""Local two-source inference. Stream numbers are valid for one window only."""
from difflib import SequenceMatcher
from functools import lru_cache
import os
from pathlib import Path

import numpy as np

RATE = 16000
MODEL = Path(os.environ["LOCALAPPDATA"]) / "Starlit-Akis-MCP/audio-v1/separation/convtasnet_sepnoisy_16k.onnx"


@lru_cache(maxsize=1)
def network():
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.log_severity_level = 3
    options.intra_op_num_threads = 3
    return ort.InferenceSession(str(MODEL), options, providers=["CPUExecutionProvider"])


def sources(mono):
    # Pad the receptive field on very short inputs, then discard the padding.
    length = len(mono)
    padded = np.pad(mono, (0, max(RATE, (length+15)//16*16) - length))
    out = network().run(["sources"], {"mixture": padded[None].astype(np.float32)})[0][0]
    if out.shape[0] != 2 or out.shape[1] < length or not np.isfinite(out).all():
        raise ValueError("invalid separator output")
    return out[:, :length]


def simultaneous(tracks, speech):
    """Require sustained concurrent energy AND speech on both isolated signals."""
    hop = 2560
    n = tracks.shape[1] // hop
    if n < 3:
        return []
    power = np.sqrt(np.mean(tracks[:, :n*hop].reshape(2, n, hop)**2, axis=2))
    strong = np.max(power, axis=0)
    weak = np.min(power, axis=0)
    active = weak > np.maximum(.006, strong * .15)
    if np.count_nonzero(active) < 3:
        return []
    scores = np.minimum(*(speech(x) for x in tracks))
    hits = []
    for i in np.flatnonzero(active):
        t = float(i)*hop/RATE
        if any(prob >= .55 and j*.48 <= t+.08 <= j*.48+.96 for j, prob in enumerate(scores)):
            if not hits or t - hits[-1][-1] > .34:
                hits.append([])
            hits[-1].append(t)
    return [(run[0], run[-1]+hop/RATE) for run in hits if len(run) >= 3]


def read_stream(track, transcribe):
    segments, info = transcribe(track, beam_size=3, temperature=0, word_timestamps=True,
                                condition_on_previous_text=False, vad_filter=False)
    words = [w for s in segments if s.avg_logprob >= -1.15 and s.no_speech_prob < .82
             and s.compression_ratio <= 2.4 for w in (s.words or [])]
    # Short fragments leaking into a second source can decode as an
    # unrelated language. Require a reliable language on both signals.
    return (words if info.language_probability >= .65 else []), info.language


def analyze(mono, start, transcribe, sounds_model):
    if not MODEL.is_file():
        return {"separator_status": "run_setup", "voice_pairs": []}
    pairs = []
    try:
        yam, labels = sounds_model()
        speech_index = labels.index("Speech")

        def speech(track):
            return yam.run(["output_0"], {"waveform": track})[0][:, speech_index]

        for offset in range(0, len(mono), 6*RATE):
            end = min(len(mono), offset + 6*RATE)
            left = max(0, end - 6*RATE)
            piece = mono[left:end]
            if len(piece) < .5*RATE or np.std(piece) < .002:
                continue
            tracks = sources(piece)
            times = [(max(a, (offset-left)/RATE), b) for a, b in simultaneous(tracks, speech)
                     if b - (offset-left)/RATE >= .28]
            if not times:
                continue
            readings = [read_stream(v, transcribe) for v in tracks]
            for a, b in times:
                voices = []
                for words, language in readings:
                    selected = [w for w in words if w.start < b+.12 and w.end > a-.12]
                    text = "".join(w.word for w in selected).strip()
                    if len(text) >= 2 and np.mean([w.probability for w in selected]) >= .35:
                        voices.append(dict(text=text[:260], language=language))
                if len(voices) != 2:
                    continue
                x, y = ("".join(c for c in v["text"].casefold() if c.isalnum()) for v in voices)
                if not x or not y or x in y or y in x or SequenceMatcher(None, x, y).ratio() > .72:
                    continue
                pairs.append(dict(start=round(start+left/RATE+a, 3), end=round(start+left/RATE+b, 3),
                                  source="convtasnet", streams=voices, uncertain=True))
        return {"separator_status": "ready", "voice_pairs": pairs}
    except Exception:
        # Optional analysis must never drop the main transcription.
        return {"separator_status": "model_error", "voice_pairs": pairs}


def compare(page):
    """Attach evidence from independent stereo and mono paths without counting twice."""
    for pair in page.get("voice_pairs", []):
        for stream in pair["streams"]:
            matches = [row for row in page.get("overlaps", [])
                       if row["language"] == stream["language"] and
                       min(pair["end"], row["end"]) - max(pair["start"], row["start"]) >= .1]
            if not matches:
                continue
            def tokens(s):
                return ["".join(c for c in w.casefold() if c.isalnum()) for w in s.split()]
            x = tokens(stream["text"])
            y = tokens(" ".join(r["text"] for r in matches))
            align = SequenceMatcher(None, x, y, autojunk=False)
            words = [x[i:i+n] for i, _, n in align.get_matching_blocks() if n]
            stream["stereo_check"] = dict(
                status="match" if x == y else "partial" if words else "different",
                shared_words=[w for group in words for w in group if w])
