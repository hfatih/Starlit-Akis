# SPDX-License-Identifier: GPL-3.0-only
"""Offline speech and sound analysis for 16 kHz mono PCM from Akış."""
import csv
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


@lru_cache(maxsize=1)
def speech_model():
    from faster_whisper import WhisperModel

    return WhisperModel(str(ROOT / "small"), device="cpu", compute_type="int8",
                         cpu_threads=THREADS, local_files_only=True)


def recognize(samples, start, language, bounds, retry=False):
    segments, info = speech_model().transcribe(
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
                          getattr(group[-1], "word", "").rstrip().endswith((".", "?", "!"))):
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


def transcript(samples, start, language, bounds=None, speakers=None, speech=None, keep_words=False):
    bounds = bounds or (start, start + len(samples) / RATE)
    if speech is None:
        speech = []
        sounds(samples, start, speech)
    rows, detected = recognize(samples, start, language, bounds)
    gaps = speech_gaps(rows, speech, bounds)
    if gaps:
        retry, lang = recognize(samples, start, detected if rows and language == "auto" else language,
                                bounds, retry=True)
        for row in retry:
            a, b = row["start"], row["end"]
            if not any(a - .18 <= t <= b + .18 for t in speech):
                continue
            for left, right in gaps:
                if a >= left - .18 and b <= right + .18 and min(b, right) - max(a, left) > .1:
                    row.update(start=max(a, left), end=min(b, right), recovered=True)
                    rows.append(row)
                    if len(rows) == 1:
                        detected = lang
                    break
        rows.sort(key=lambda r: r["start"])
    result = {"language": detected if rows else None, "segments": rows,
              "retry": bool(gaps), "recovered": sum(1 for row in rows if row.get("recovered")),
              "speech_gaps": speech_gaps(rows, speech, bounds)}
    if speakers is None:
        speakers = Speakers()
    result["speaker_status"] = speakers.label(samples, start, rows)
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


def main():
    os.environ["HF_HUB_OFFLINE"] = "1"
    task, offset, language = sys.argv[1:]
    start = float(offset)
    samples = np.frombuffer(sys.stdin.buffer.read(30 * RATE * 2), dtype="<i2").astype(np.float32) / 32768
    if samples.size == 0:
        raise ValueError("empty audio")
    if np.abs(samples).max() < .0001:
        result = {"events": []} if task == "akis_sounds" else {"language": None, "segments": []}
        result["silence"] = True
    elif task == "akis_sounds":
        result = sounds(samples, start)
    else:
        result = transcript(samples, start, language)
    result.update(start=round(start, 3), end=round(start + len(samples) / RATE, 3))
    print(json.dumps(result, ensure_ascii=True, allow_nan=False))


if __name__ == "__main__":
    main()
