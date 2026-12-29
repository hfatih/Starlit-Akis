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


def _key(token):
    return "".join(c for c in token.casefold() if c.isalnum())


def _phrase(words):
    # Keep omitted speech visible instead of joining unrelated words.
    out = []
    for token, _ in words:
        if token == "…" and (not out or out[-1] == "…"):
            continue
        out.append(token)
    return " ".join(out).rstrip(" …")


def _consensus(readings):
    """Keep repeated time-aligned words. A single decode never votes twice."""
    choices = {}
    for words in readings:
        if not words:
            continue
        key = tuple(_key(t) for t, _ in words)
        if not any(key):
            continue
        choices.setdefault(key, _phrase(words))
    if len(readings) < 2:
        return None
    best, score = [], 0
    for i, words in enumerate(readings):
        support = [0] * len(words)
        tokens = [_key(t) for t, _ in words]
        for j, other in enumerate(readings):
            if i == j:
                continue
            matcher = SequenceMatcher(None, tokens, [_key(t) for t, _ in other], autojunk=False)
            for x, y, n in matcher.get_matching_blocks():
                for k in range(n):
                    if tokens[x+k] and abs(words[x+k][1]-other[y+k][1]) <= .28:
                        support[x+k] += 1
        count = sum(bool(n) for n in support)
        if count > score:
            score = count
            best = [word if n else ("…", word[1]) for word, n in zip(words, support)]
    if not best:
        return None
    return dict(supported=_phrase(best), readings=list(choices.values())[:3],
                uncertain=True)


def _read_window(signal, start, language, transcribe, reference):
    peak = float(np.max(np.abs(signal)))
    if peak < .002:
        return []
    segments, _ = transcribe(signal * (.85/peak), language=language, beam_size=5,
                             condition_on_previous_text=False, word_timestamps=True,
                             temperature=0, vad_filter=False)
    result = []
    for seg in segments:
        words = seg.words or []
        if (seg.avg_logprob < -1.1 or seg.no_speech_prob >= .8 or seg.compression_ratio > 2.4
                or len(words) > 9*len(signal)/RATE + 2):
            continue
        for w in words:
            # A clipped last syllable often produces a confident sentence and
            # a very low probability last word. Gate each word separately.
            if w.end <= w.start or not _key(w.word):
                continue
            threshold = .55
            if reference is not None:
                threshold = .45 if _key(w.word) in reference else .80
            token = w.word.strip() if w.probability >= threshold else "…"
            result.append((token, start + (w.start+w.end)/2))
    return result


def review(page, mono, side, start, transcribe):
    """Review only concurrent speech, bounded to short windows per page."""
    spans = sorted((r["start"], r["end"]) for r in
                   page.get("overlaps", []) + page.get("voice_pairs", []))
    if not spans:
        return
    groups = []
    for a, b in spans:
        if groups and a <= groups[-1][1]+.65 and b-groups[-1][0] <= 9:
            groups[-1][1] = max(groups[-1][1], b)
        else:
            groups.append([a, b])
    # Limit additional decoding on long recordings with continuous crosstalk.
    for signal, rows, channel in ((mono, page["segments"], "main"),
                                  (side, page.get("overlaps", []), "side")):
        if signal is None or not rows:
            continue
        nonzero = np.flatnonzero(signal)
        if not len(nonzero):
            continue
        end = int(nonzero[-1])+1
        # Preserve nearby background dialogue as context. Decoding one
        # faint interjection in isolation tends to invent unrelated words.
        intervals = []
        for a, b in groups:
            if (channel == "side" and intervals and a-intervals[-1][1] <= 2.5
                    and b-intervals[-1][0] <= 8):
                intervals[-1][1] = b
            else:
                intervals.append([a, b])
        for a, b in intervals[:3]:
            targets = [r for r in rows if min(b, r["end"])-max(a, r["start"]) >= .15]
            if not targets:
                continue
            lang = targets[0].get("language") or page.get("language")
            if not lang or lang == "auto":
                continue
            stop = min(b+1., max(b, targets[-1]["end"]))
            right = min(end, round((stop+.35-start)*RATE))
            shortest = max(3, stop-a+.6)
            widths = (shortest, shortest+1, shortest+3.5)
            reference = None
            if channel == "side":
                # Retain a short pass for the final reply even when two
                # background turns share a longer window.
                widths = (3, 6, 8, 10)
                reference = {_key(t) for r in targets for t in r["text"].split()}
            limits = sorted({max(0, right-round(n*RATE)) for n in widths if n <= 12})
            if len(limits) < 2:
                continue
            try:
                windows = [_read_window(signal[left:right], start+left/RATE, lang, transcribe, reference)
                           for left in limits]
            except (ValueError, RuntimeError, OSError):
                continue
            for row in targets:
                if row.get("language", lang) != lang:
                    continue
                votes = [[(t, pos) for t, pos in result if row["start"] <= pos < row["end"]]
                         for result in windows]
                # A word can shift over the previous turn's boundary by
                # one timestamp tick. Do not assign that word to both voices.
                index = rows.index(row)
                if index and rows[index-1]["end"] >= row["start"]-.12:
                    prev = rows[index-1]["text"].split()
                    for vote in votes:
                        if (prev and vote and vote[0][1] < row["start"]+.12
                                and _key(vote[0][0]) == _key(prev[-1])
                                and _key(vote[0][0]) != _key(row["text"].split()[0])):
                            vote.pop(0)
                review = _consensus(votes)
                if not review:
                    continue
                row["overlap_review"] = review
                for pair in page.get("voice_pairs", []):
                    if min(pair["end"], row["end"])-max(pair["start"], row["start"]) < .1:
                        continue
                    streams = [s for s in pair["streams"] if s["language"] == lang]
                    if len(streams) == 1:
                        hit = _consensus([[(t, pos) for t, pos in vote
                                           if pair["start"]-.08 <= pos < pair["end"]+.08]
                                          for vote in votes])
                        if hit:
                            streams[0]["overlap_review"] = dict(hit, channel=channel)
