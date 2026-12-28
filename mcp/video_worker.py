# SPDX-License-Identifier: GPL-3.0-only
"""Sequential decoder. Receives only the consent-checked selection from akis_mcp."""
import base64
from collections import deque
from contextlib import ExitStack
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import runpy
import sys

import av
import numpy as np

os.environ["HF_HUB_OFFLINE"] = "1"
audio = runpy.run_path(str(Path(__file__).with_name("audio_worker.py")))
RATE = audio["RATE"]


def frames(stack, config, kind):
    # No playlists, network protocols or external references. Seeking once at
    # the beginning also works for recordings with a sparse TS keyframe index.
    options = {"protocol_whitelist": "file", "enable_drefs": "0",
               "format_whitelist": "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,mpegts,mpeg,avi,asf,flv,ogg,mxf"}
    media = stack.enter_context(av.open(config["source"], options=options))
    stream = getattr(media.streams, kind)[config[kind] - 1]
    stream.codec_context.thread_count = 2
    origin = (media.start_time or 0) / av.time_base
    if config["start"] > 5:
        media.seek(int((origin + config["start"] - 4) * av.time_base), backward=True)
    for frame in media.decode(stream):
        if frame.time is not None:
            yield frame.time - origin, frame


def video_samples(stack, config):
    next_time = config["start"]
    step = .125 if config["detail"] else 1 / 3
    previous = None
    for t, frame in frames(stack, config, "video"):
        if t >= config["end"]:
            break
        if t + .0001 < next_time:
            continue
        next_time += max(1, math.floor((t - next_time) / step) + 1) * step
        ratio = frame.width / frame.height
        width, height = (384, 216) if ratio >= 1 else (234, 416)
        scale = min(width / frame.width, height / frame.height)
        w, h = max(2, int(frame.width * scale)), max(2, int(frame.height * scale))
        rgb = frame.reformat(width=w, height=h, format="rgb24").to_ndarray()
        cell = np.zeros((height, width, 3), dtype=np.uint8)
        x, y = (width - w) // 2, (height - h) // 2
        cell[y:y+h, x:x+w] = rgb
        # Local block differences help small pop-ups compete with camera motion.
        small = cell[::4, ::4].astype(np.int16)
        score = 0
        if previous is not None and previous.shape == small.shape:
            diff = np.abs(small - previous)
            score = float(diff.mean() + .35 * diff.max(axis=2).mean())
        previous = small
        yield t, score, cell


def contact_sheet(samples):
    # Preserve both edges, strong cuts, and coverage of long quieter passages.
    chosen = {0, len(samples) - 1}
    span = samples[-1][0] - samples[0][0]
    for i in sorted(range(len(samples)), key=lambda j: -samples[j][1]):
        if len(chosen) >= 6 or samples[i][1] < 12:
            break
        if min(abs(samples[i][0] - samples[j][0]) for j in chosen) >= max(.35, span / 14):
            chosen.add(i)
    while len(chosen) < min(9, len(samples)):
        def priority(i):
            gap = min(abs(samples[i][0] - samples[j][0]) for j in chosen)
            return gap * (1 + min(1, samples[i][1] / 60))
        chosen.add(max(set(range(len(samples))) - chosen, key=priority))
    selected = [samples[i] for i in sorted(chosen)]
    h, w, _ = selected[0][2].shape
    cols = min(3, len(selected))
    grid = np.zeros((h * math.ceil(len(selected) / cols), w * cols, 3), dtype=np.uint8)
    for i, (_, _, cell) in enumerate(selected):
        row, col = divmod(i, cols)
        if cell.shape != (h, w, 3):
            cell = av.VideoFrame.from_ndarray(cell, format="rgb24").reformat(width=w, height=h).to_ndarray()
        grid[row*h:(row+1)*h, col*w:(col+1)*w] = cell
    encoder = av.CodecContext.create("mjpeg", "w")
    encoder.width, encoder.height = grid.shape[1], grid.shape[0]
    encoder.pix_fmt = "yuvj420p"
    encoder.time_base = Fraction(1, 1)
    image = av.VideoFrame.from_ndarray(grid, format="rgb24").reformat(format="yuvj420p")
    packet = encoder.encode(image)[0]
    return {"frame_seconds": [round(s[0], 3) for s in selected], "columns": cols,
            "sample_count": len(samples), "jpeg": base64.b64encode(bytes(packet)).decode("ascii")}


def audio_blocks(stack, config):
    resampler = av.AudioResampler(format="s16", layout="mono", rate=RATE)
    next_time = 0
    for t, raw in frames(stack, config, "audio"):
        if t > config["end"]:
            break
        t = t if abs(next_time - t) > .05 else next_time
        for frame in resampler.resample(raw):
            pcm = frame.to_ndarray().ravel().astype(np.float32) / 32768
            yield round(t * RATE), pcm
            t += len(pcm) / RATE
        next_time = t
    for frame in resampler.resample(None):
        pcm = frame.to_ndarray().ravel().astype(np.float32) / 32768
        yield round(next_time * RATE), pcm
        next_time += len(pcm) / RATE


def window(blocks, pending, start, end, discard=True):
    left, right = round(start * RATE), round(end * RATE)
    while discard and pending and pending[0][0] + len(pending[0][1]) <= left:
        pending.popleft()
    while not pending or pending[-1][0] + len(pending[-1][1]) < right:
        block = next(blocks, None)
        if block is None:
            break
        if block[0] + len(block[1]) > left:
            pending.append(block)
    result = np.zeros(right - left, dtype=np.float32)
    covered = 0
    for offset, pcm in pending:
        a, b = max(left, offset), min(right, offset + len(pcm))
        if a < b:
            result[a-left:b-left] = pcm[a-offset:b-offset]
            covered += b - a
    return result, min(1, covered / max(1, right - left))


def speech_page(result, start, end):
    """Project a single transcription onto a page without repeating words."""
    page = {key: result[key] for key in ("speaker_status", "retry", "language")}
    rows = []
    for row in result["segments"]:
        words = [(a, b, t) for a, b, t in row["_words"] if start <= (a + b) / 2 < end]
        if not words:
            continue
        item = {k: v for k, v in row.items() if k != "_words"}
        item.update(start=round(max(row["start"], words[0][0], start), 3),
                    end=round(min(row["end"], words[-1][1], end), 3),
                    text="".join(t for _, _, t in words).strip())
        if item["start"] < item["end"] and item["text"]:
            rows.append(item)
    page.update(segments=rows, recovered=sum(1 for r in rows if r.get("recovered")),
                speech_gaps=[(max(a, start), min(b, end)) for a, b in result["speech_gaps"]
                             if a < end and b > start])
    return page


def audio_pages(stack, config):
    """Decode a bounded 30 s block even when the visual pages are shorter."""
    blocks = audio_blocks(stack, config)
    pending = deque()
    speakers = audio["Speakers"]() if config["mode"] != "sounds" else None
    step = config["step"]
    for first in range(0, config["count"], 30 // step):
        start = config["start"] + first * step
        end = min(start + 30, config["end"])
        left = max(start - 2, config["start"])
        pcm, _ = window(blocks, pending, left, end)
        speech, pages = [], []
        for index in range(first, min(first + 30 // step, config["count"])):
            a = config["start"] + index * step
            b = min(a + step, end)
            core, coverage = window(iter(()), pending, a, b, discard=False)
            page = {"audio_coverage": round(coverage, 3)}
            if not core.size or coverage == 0:
                page["no_audio_samples"] = True
            elif np.abs(core).max() < .0001:
                page["silence"] = True
            else:
                events = audio["sounds"](core, a, speech)
                if config["mode"] != "speech":
                    page.update(events)
            pages.append((a, b, page))
        result = None
        for a, b, page in pages:
            if speakers is not None and not (page.get("silence") or page.get("no_audio_samples")):
                if result is None:
                    result = audio["transcript"](pcm, left, config["language"],
                                                 (start, end), speakers, speech, keep_words=True)
                page.update(speech_page(result, a, b))
            yield page


def analyze(stack, config):
    video = video_samples(stack, config) if config["video"] else iter(())
    pages = audio_pages(stack, config) if config["audio"] else None
    upcoming = next(video, None)
    for index in range(config["count"]):
        if sys.stdin.buffer.readline() != b"next\n":
            return
        start = config["start"] + index * config["step"]
        end = min(config["end"], start + config["step"])
        page = {"index": index, "start": start, "end": end}
        if config["video"]:
            samples = []
            while upcoming is not None and upcoming[0] < end:
                samples.append(upcoming)
                upcoming = next(video, None)
            if samples:
                page.update(contact_sheet(samples))
            else:
                page["no_video_samples"] = True
        if pages is not None:
            page.update(next(pages))
        print(json.dumps(page, allow_nan=False, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    with ExitStack() as stack:
        analyze(stack, json.loads(sys.stdin.buffer.readline()))
