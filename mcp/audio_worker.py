# SPDX-License-Identifier: GPL-3.0-only
"""Offline speech and sound analysis for 16 kHz PCM from Akış."""
import csv
from difflib import SequenceMatcher
from functools import lru_cache
import json
import os
import runpy
from pathlib import Path
import sys

import numpy as np

ROOT = Path(os.environ["LOCALAPPDATA"]) / "Starlit-Akis-MCP" / "audio-v1"
Speakers = runpy.run_path(str(Path(__file__).with_name("speakers.py")))["Speakers"]
RATE = 16000
THREADS = min(4, max(1, (os.cpu_count() or 2) // 2))


backend = runpy.run_path(str(Path(__file__).with_name("backend.py")))
separate = runpy.run_path(str(Path(__file__).with_name("separate.py")))


def transcribe(*args, **kwargs):
    return backend["transcribe"](*args, **kwargs)


def recognize(samples, start, language, bounds, retry=False):
    segments, info = transcribe(
        samples, language=None if language == "auto" else language, beam_size=5 if retry else 3,
        condition_on_previous_text=False, vad_filter=not retry, word_timestamps=True,
        no_speech_threshold=None if retry else .6,
        vad_parameters={"min_silence_duration_ms": 450}, temperature=0,
    )
    rows = []
    for segment in segments:
        if retry:
            if segment.avg_logprob < -1 or segment.compression_ratio > 2.4:
                continue
        elif segment.no_speech_prob >= .8:
            continue
        # Split long phrases at sentence breaks and acoustic pauses before
        # assigning voices. Each word belongs to one page by its midpoint.
        words = segment.words or [segment]
        group = []
        for word in words:
            if not bounds[0] <= start + (word.start + word.end) / 2 < bounds[1]:
                continue
            if group and (word.start - group[-1].end > .48 or
                          getattr(group[-1], "word", "").rstrip().endswith((".", "?", "!", ";", ":")) or
                          (len(group) >= 3 and group[-1].end - group[0].start >= .8 and
                           getattr(group[-1], "word", "").rstrip().endswith(",") and
                           word.start - group[-1].end >= .22)):
                append_row(rows, group, start, bounds)
                group = []
            group.append(word)
        if group:
            append_row(rows, group, start, bounds)
    return rows, info.language


def append_row(rows, words, start, bounds):
    left = round(max(bounds[0], start + words[0].start), 3)
    right = round(min(bounds[1], start + words[-1].end), 3)
    text = "".join(w.word if hasattr(w, "word") else w.text for w in words).strip()
    if left < right and text and len(text.split()) <= 9 * (right - left) + 1:
        rows.append({"start": left, "end": right, "text": text,
                     "_words": [(start + w.start, start + w.end, w.word if hasattr(w, "word") else w.text)
                                for w in words]})


def speech_gaps(rows, speech, bounds):
    # Only retry sustained voiced intervals, never fill silence from context.
    gaps = []
    cursor = bounds[0]
    for row in [*rows, {"start": bounds[1], "end": bounds[1]}]:
        end = row["start"]
        hits = [t for t in speech if cursor <= t < end]
        if end - cursor >= .9 and any(b - a <= .55 for a, b in zip(hits, hits[1:])):
            gaps.append((cursor, end))
        cursor = max(cursor, row["end"])
    return gaps


def recover(rows, candidates, speech, bounds):
    """Fill only unoccupied voiced time. A second decode cannot duplicate a turn."""
    for row in candidates:
        a, b = row["start"], row["end"]
        if not any(a - .18 <= t <= b + .18 for t in speech):
            continue
        for left, right in speech_gaps(rows, speech, bounds):
            if a < left - .18 or b > right + .18 or min(b, right) - max(a, left) <= .1:
                continue
            near = [r["text"] for r in rows if r["end"] >= a-.35 and r["start"] <= b+.35]
            if duplicate(row["text"], near):
                continue
            rows.append(dict(row, start=max(a, left), end=min(b, right), recovered=True))
            rows.sort(key=lambda r: r["start"])
            break


def bridge(rows, edge, review, bounds):
    """Use the same complete utterance on both sides of a decoder boundary."""
    for row in review:
        a, b = row["start"], row["end"]
        if not a < edge < b or not row.get("_words"):
            continue
        # Keep the entire time span for voice embedding. speech_page assigns
        # words by midpoint so neither page can repeat the other's syllables.
        retained = []
        for old in rows:
            if old["start"] >= b or old["end"] <= a:
                retained.append(old)
                continue
            words = [w for w in old["_words"] if not a <= (w[0]+w[1])/2 < b]
            if words:
                # Whisper sometimes stretches the first timestamp of a
                # neighbouring word into the recovered clause.
                retained.append(dict(old, start=max(bounds[0], words[0][0]), end=min(bounds[1], words[-1][1]),
                                     text="".join(w[2] for w in words).strip(), _words=words))
        if any(bounds[0] <= (w[0]+w[1])/2 < bounds[1] for w in row["_words"]):
            retained.append(dict(row, boundary_review=True))
        rows[:] = sorted(retained, key=lambda r: r["start"])
        return


def transcript(samples, start, language, bounds=None, speakers=None, speech=None, keep_words=False,
               edges=(), context=None):
    bounds = bounds or (start, start + len(samples) / RATE)
    if speech is None:
        speech = []
        sounds(samples, start, speech)
    rows, detected = recognize(samples, start, language, bounds)
    # Merge a clipped interjection with its continuation before extracting
    # voice features. A very short shushing noise cannot identify a voice.
    for i in range(len(rows)-2, -1, -1):
        part, nxt = rows[i:i+2]
        if ("_words" in part and "_words" in nxt and nxt["start"]-part["end"] <= .10
                and len(part["text"].strip("!.")) <= 3 and part["text"].endswith("!")
                and part["end"]-part["start"] <= .65 and nxt["end"]-nxt["start"] < 1):
            nxt.update(start=part["start"], text=part["text"]+" "+nxt["text"],
                       _words=part["_words"]+nxt["_words"])
            rows.pop(i)
    chosen = detected if rows and language == "auto" else language
    for edge, review in edges:
        bridge(rows, edge, review, bounds)
    gaps = speech_gaps(rows, speech, bounds)
    if gaps:
        retry, lang = recognize(samples, start, chosen, bounds, retry=True)
        recover(rows, retry, speech, bounds)
        if language == "auto" and chosen == "auto" and rows:
            detected = lang
        # Changing the decoding window can recover a clipped reply even
        # when disabling VAD in the original window made no difference.
        for a, b in speech_gaps(rows, speech, bounds)[:3]:
            right = min(bounds[1], max(a+4, b+1))
            left = max(start, min(a-1, right-6))
            if right-left < 2 or (left == start and right == start+len(samples)/RATE):
                continue
            clip = samples[round((left-start)*RATE):round((right-start)*RATE)]
            extra, _ = recognize(clip, left, chosen, (left, right), retry=True)
            recover(rows, extra, speech, bounds)
    result = {"language": detected if rows else None, "segments": rows,
              "retry": bool(gaps), "recovered": sum(1 for row in rows if row.get("recovered")),
              "speech_gaps": speech_gaps(rows, speech, bounds)}
    if speakers is None:
        speakers = Speakers()
    result["speaker_status"] = speakers.label(samples if context is None else context, start, rows)
    if not keep_words:
        for row in rows:
            row.pop("_words", None)
    return result


@lru_cache(maxsize=1)
def sounds_model():
    import onnxruntime as ort

    with (ROOT / "yam/yamnet_class_map.csv").open(encoding="utf-8", newline="") as handle:
        labels = [row["display_name"] for row in csv.DictReader(handle)]
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = THREADS
    model = ort.InferenceSession(str(ROOT / "yam/yamnet.onnx"), opts,
                                 providers=["CPUExecutionProvider"])
    return model, labels


def sounds(samples, start, speech=None):
    model, labels = sounds_model()
    scores = model.run(["output_0"], {"waveform": samples})[0]
    # YAMNet produces 0.96 s windows with a 0.48 s hop. Merge consecutive
    # detections and cap noisy results rather than labelling every instant.
    events = []
    last = {}
    for i, row in enumerate(scores):
        left = start + i * .48
        right = min(start + len(samples) / RATE, left + .96)
        if left >= right:
            break
        for index in np.argsort(-row)[:3]:
            score = float(row[index])
            if score < .2:
                break
            label = labels[index]
            if speech is not None and label == "Speech" and score >= .4:
                speech.append((left + right) / 2)
            if label not in last or last[label]["end"] + .01 < left:
                last[label] = {"label": label, "start": round(left, 2), "score": 0}
                events.append(last[label])
            event = last[label]
            event["end"] = round(right, 2)
            event["score"] = max(event["score"], round(score, 3))
    top = sorted(events, key=lambda e: -e["score"])[:24]
    return {"events": sorted(top, key=lambda e: e["start"])}


def side_intervals(signal):
    """Gate a separate pass on sustained speech, including neighboring quiet syllables."""
    model, labels = sounds_model()
    scores = model.run(["output_0"], {"waveform": signal})[0][:, labels.index("Speech")]
    runs = []
    for i in np.flatnonzero(scores >= .18):
        t = int(i) * .48
        if not runs or t - runs[-1][-1] > 1.45:
            runs.append([])
        runs[-1].append(t)
    for hits in runs:
        if len(hits) < 2 or max(scores[round(t / .48)] for t in hits) < .50:
            continue
        yield max(0, hits[0] - .1), min(len(signal) / RATE, hits[-1] + 1.4)


def duplicate(text, nearby):
    def key(s):
        return "".join(c for c in s.casefold() if c.isalnum())
    a, b = key(text), key(" ".join(nearby))
    return not a or a in b or any(SequenceMatcher(None, a, key(t)).ratio() > .76 for t in nearby)


def side_speech(side, offset, bounds, main):
    """Isolate stereo difference and decode independently of the main language."""
    if side is None:
        return {"separation": "mono", "overlaps": []}
    if not len(side) or float(np.std(side)) < .0005:
        return {"separation": "no_side_signal", "overlaps": []}
    # Avoid feeding the ASR synthetic zero padding at the end of a short audio track.
    nonzero = np.flatnonzero(side)
    signal = np.clip(side[:nonzero[-1]+1] * 5, -1, 1)
    rows = []
    if len(signal) < RATE // 3:
        return {"separation": "no_side_signal", "overlaps": []}
    for a, b in side_intervals(signal):
        piece = signal[round(a * RATE):round(b * RATE)]
        segments, info = transcribe(
            piece, language=None, beam_size=5, condition_on_previous_text=False,
            word_timestamps=True, temperature=0, no_speech_threshold=None, vad_filter=False)
        for seg in segments:
            if (seg.avg_logprob < -1.2 or seg.compression_ratio > 2.4 or
                    seg.no_speech_prob > .85 or not seg.words):
                continue
            words = [w for w in seg.words if bounds[0] <= offset + a + (w.start+w.end)/2 < bounds[1]]
            if not words:
                continue
            start = round(max(bounds[0], offset + a + words[0].start), 3)
            end = round(min(bounds[1], offset + a + words[-1].end), 3)
            text = "".join(w.word for w in words).strip()
            nearby = [r["text"] for r in main if r["start"] < end and r["end"] > start]
            confidence = float(np.mean([w.probability for w in words]))
            if not nearby or end <= start or confidence < .38 or duplicate(text, nearby):
                continue
            rows.append(dict(start=start, end=end, text=text, language=info.language,
                             speaker=None, source="stereo_difference", uncertain=True,
                             word_score=round(confidence, 3),
                             _words=[(offset+a+w.start, offset+a+w.end, w.word) for w in words]))
    return {"separation": "stereo_difference", "overlaps": rows}


def mark_tail(page, audio_end):
    """Avoid implying that the final word is complete at a media or query boundary."""
    for rows in (page.get("segments"), page.get("overlaps")):
        if rows and audio_end - rows[-1]["end"] <= .30:
            rows[-1]["near_audio_end"] = True


def main():
    os.environ["HF_HUB_OFFLINE"] = "1"
    task, offset, language = sys.argv[1:]
    start = float(offset)
    channels = 2 if task == "stereo_transcribe" else 1
    samples = np.frombuffer(sys.stdin.buffer.read(30 * RATE * 2 * channels),
                            dtype="<i2").astype(np.float32) / 32768
    side = None
    if channels == 2:
        pair = samples.reshape(-1, 2)
        samples = pair.mean(axis=1)
        side = (pair[:, 0] - pair[:, 1]) * .5
    if samples.size == 0:
        raise ValueError("empty audio")
    if np.abs(samples).max() < .0001:
        result = {"events": []} if task == "akis_sounds" else {"language": None, "segments": []}
        result["silence"] = True
    elif task == "akis_sounds":
        result = sounds(samples, start)
    else:
        result = transcript(samples, start, language)
        if channels == 2:
            result.update(side_speech(side, start, (start, start + len(samples)/RATE), result["segments"]))
            for row in result["overlaps"]:
                row.pop("_words", None)
    result.update(start=round(start, 3), end=round(start + len(samples) / RATE, 3))
    if channels == 2 and not result.get("silence"):
        result.update(separate["analyze"](samples, start, transcribe, sounds_model))
        separate["review"](result, samples, side, start, transcribe)
        separate["compare"](result)
        result.update(backend["stats"]())
    mark_tail(result, result["end"])
    print(json.dumps(result, ensure_ascii=True, allow_nan=False))


if __name__ == "__main__":
    main()
