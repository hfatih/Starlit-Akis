# SPDX-License-Identifier: GPL-3.0-only
"""Short-lived, offline analysis of 16 kHz mono PCM from Akış. Never receives a media path."""
import csv
import json
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(os.environ["LOCALAPPDATA"]) / "Starlit-Akis-MCP" / "audio-v1"
RATE = 16000
THREADS = min(4, max(1, (os.cpu_count() or 2) // 2))


def transcript(samples, start, language):
    from faster_whisper import WhisperModel

    model = WhisperModel(str(ROOT / "small"), device="cpu", compute_type="int8",
                         cpu_threads=THREADS, local_files_only=True)
    segments, info = model.transcribe(
        samples, language=None if language == "auto" else language, beam_size=3,
        condition_on_previous_text=False, vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 450}, temperature=0,
    )
    # Whisper aligns tokens in discrete time steps and may overshoot the cut.
    duration = samples.size / RATE
    rows = []
    for segment in segments:
        left = max(0, segment.start)
        right = min(duration, segment.end)
        if left < right and segment.text.strip() and segment.no_speech_prob < .8:
            rows.append({"start": round(start + left, 3), "end": round(start + right, 3),
                         "text": segment.text.strip()})
    return {"language": info.language if rows else None, "segments": rows}


def sounds(samples, start):
    import onnxruntime as ort

    with (ROOT / "yam/yamnet_class_map.csv").open(encoding="utf-8", newline="") as handle:
        labels = [row["display_name"] for row in csv.DictReader(handle)]
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = THREADS
    model = ort.InferenceSession(str(ROOT / "yam/yamnet.onnx"), opts,
                                 providers=["CPUExecutionProvider"])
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
