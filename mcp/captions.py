# SPDX-License-Identifier: GPL-3.0-only
"""Read bright centered burned-in captions locally. Never replace speech with OCR."""
from difflib import SequenceMatcher
from functools import lru_cache
from collections import deque
import os
from pathlib import Path
import re

import av
import numpy as np

ROOT = Path(os.environ["LOCALAPPDATA"]) / "Starlit-Akis-MCP/audio-v1/latin-ocr-v5"


@lru_cache(maxsize=1)
def reader():
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.log_severity_level = 3
    model = ort.InferenceSession(str(ROOT / "inference.onnx"), opts, providers=["CPUExecutionProvider"])
    # This pinned dictionary contains a flat sequence of single characters.
    raw = (ROOT / "inference.yml").read_text("utf8").split("  character_dict:\n", 1)[1]
    chars = [line[4:] for line in raw.splitlines()]
    keys = [""] + [ch[1:-1].replace("''", "'") if len(ch) > 1 else ch for ch in chars] + [" "]
    if len(keys) != model.get_outputs()[0].shape[-1]:
        raise ValueError("OCR dictionary mismatch")
    return model, keys


def _recognize_once(crop):
    model, keys = reader()
    h, w = crop.shape
    width = min(960, round(64 * w / h))
    resized = av.VideoFrame.from_ndarray(crop, format="gray").reformat(width=width, height=48)
    data = np.zeros((1, 3, 48, max(160, width)), np.float32)
    data[0, :, :, :width] = resized.to_ndarray().astype(np.float32) / 127.5 - 1
    scores = model.run(None, {model.get_inputs()[0].name: data})[0][0]
    ids = scores.argmax(1)
    keep = (ids != 0) & (ids != np.r_[-1, ids[:-1]])
    value = "".join(keys[i] for i in ids[keep]).strip()
    return value, round(float(scores[keep].max(1).mean()), 3) if value else 0


def recognize(crop):
    # Thick lettering can join adjacent strokes. Retain the original when
    # the alternative is weaker, and skip the extra pass on clear thin type.
    original = _recognize_once(crop)
    if original[1] >= .95 or crop.shape[0] < 28:
        return original
    thin = crop.copy()
    margin = len(crop)//6
    thin[:margin] = thin[-margin:] = 0
    padded = np.pad(thin, 1)
    h, w = thin.shape
    for y in range(3):
        for x in range(3):
            np.minimum(thin, padded[y:y+h, x:x+w], out=thin)
    if np.count_nonzero(thin) < .04 * thin.size:
        return original
    alternate = _recognize_once(thin)
    return alternate if alternate[1] > original[1] and len(key(alternate[0])) >= 2 else original


def groups(mask, gap):
    indexes = np.flatnonzero(mask)
    if indexes.size:
        for run in np.split(indexes, np.flatnonzero(np.diff(indexes) > gap) + 1):
            yield int(run[0]), int(run[-1] + 1)


def line_crop(frame):
    scale = min(1, 960 / frame.width, 1280 / frame.height)
    img = frame.reformat(width=int(frame.width * scale), height=int(frame.height * scale),
                         format="gray").to_ndarray()
    h, w = img.shape
    # Look below the title area, including the middle of portrait clips.
    img = img[int(.35 * h):int(.98 * h)]
    bright = img > 224
    shadow = img < 84
    step = max(3, min(w, h) // 65)
    bright &= (np.roll(shadow, step, 0) | np.roll(shadow, -step, 0) |
               np.roll(shadow, step, 1) | np.roll(shadow, -step, 1))
    img = (img > 190).astype(np.uint8) * 255
    best, box = 0, None
    for y, bottom in groups(bright.sum(1) > max(6, w * .014), max(2, h // 240)):
        height = bottom - y
        if not max(8, h * .012) <= height <= h * .105:
            continue
        for x, right in groups(bright[y:bottom].sum(0) > height * .13, max(4, height * 3 // 4)):
            width = right - x
            if width < height * .8 or abs(x + right - w) > w * .23:
                continue
            region = img[y:bottom, x:right]
            if (region < 85).mean() < .14 or (region > 208).mean() < .09:
                continue
            score = height * min(width, height * 8) / (1 + abs(x + right - w) / w)
            if score > best:
                best = score
                pad = max(3, height // 4)
                box = img[max(0, y-pad):bottom+pad, max(0, x-pad):right+pad]
    return box


def key(text):
    return "".join(c for c in text.casefold().replace("ı", "i") if c.isalnum())


def similarity(a, b):
    return round(SequenceMatcher(None, key(a), key(b), autojunk=False).ratio(), 3)


class Captions:
    """Bound the lifetime of subtitle state to one scan. Never open sidecar files."""
    def __init__(self, stream=None):
        self.recent = deque(maxlen=512)
        self.previous = None
        self.last_time = -1
        self.pending = None
        self.stream = stream
        self.status = "embedded" if stream is not None else (
            "ocr" if (ROOT / "inference.onnx").is_file() else "run_setup")

    def sample(self, t, frame):
        if self.status != "ocr" or t - self.last_time < .095:
            return
        self.last_time = t
        try:
            crop = line_crop(frame)
            if crop is None:
                self.previous = None
                return
            if (self.previous is not None and crop.shape == self.previous.shape and
                    np.mean(crop != self.previous) < .045):
                self.recent[-1]["end"] = t
                return
            value, score = recognize(crop)
            if score < .66 or len(key(value)) < 2:
                self.previous = None
                return
            self.previous = crop
            if (self.recent and t - self.recent[-1]["end"] < .55 and
                    (similarity(self.recent[-1]["text"], value) > .79 or
                     (t - self.recent[-1]["end"] < .2 and len(key(value)) >= 6 and
                      similarity(self.recent[-1]["text"], value) >= .68))):
                last = self.recent[-1]
                last["end"] = t
                if last["score"] < score:
                    last.update(text=value, score=score)
            else:
                self.recent.append(dict(start=t, end=t, text=value[:160], score=score))
        except Exception:
            self.status = "ocr_error"

    def compare(self, page):
        if self.stream is not None:
            try:
                while True:
                    if self.pending is None:
                        self.pending = next(self.stream, None)
                    if self.pending is None or self.pending["start"] >= page["end"]:
                        break
                    if self.pending["end"] > page["start"]:
                        self.recent.append(self.pending)
                    self.pending = None
            except Exception:
                self.status = "subtitle_error"
                self.stream = None
        page["caption_source"] = self.status
        while self.recent and self.recent[0]["end"] < page["start"] - .5:
            self.recent.popleft()
        page["caption_checks"] = []
        rows = page.get("segments", [])
        timing = [row.pop("_timing", [(row["start"], row["end"], row["text"])]) for row in rows]
        if not rows:
            return
        if self.status == "embedded":
            # One ASR row can span two speakers or cues. Use the words actually
            # spoken during each cue, even if the ASR did not split the row.
            for line in self.recent:
                left = max(page["start"], line["start"])
                right = min(page["end"], line["end"])
                if left >= right:
                    continue
                words = [w.strip() for group in timing for a, b, w in group
                         if left <= (a+b)/2 < right and w.strip()]
                if words:
                    compare_text(page, " ".join(words), line["text"], left, right)
            return
        # A brief OCR word belongs to one utterance.
        matches = {}
        for line in self.recent:
            a, b = line["start"], line["end"]
            if not page["start"] <= (a+b)/2 < page["end"]:
                continue
            def rank(i):
                r = rows[i]
                distance = max(0, a-r["end"], r["start"]-b)
                if distance > .38:
                    return -1
                score = max((similarity(w, line["text"]) for w in r["text"].split()), default=0)
                return score - distance + min(.2, min(b, r["end"])-max(a, r["start"]))
            best = max(range(len(rows)), key=rank)
            indexes = (best,) if rank(best) >= .05 else ()
            if indexes:
                matches.setdefault(indexes, []).append(line)
        for indexes, lines in matches.items():
            spoken = " ".join(rows[i]["text"] for i in indexes)
            caption = " ".join(line["text"] for line in lines)[:512]
            compare_text(page, spoken, caption, rows[indexes[0]]["start"], rows[indexes[-1]]["end"])
            check = page["caption_checks"][-1]
            if page.get("language") == "tr":
                hint = question_hint(spoken, lines)
                if hint:
                    check["question_candidate"] = hint
            if rows[indexes[-1]].get("near_audio_end") and check["status"] != "match":
                check["uncertain_end"] = True


def question_hint(spoken, lines):
    """Flag potential Turkish possessive / question confusion. Preserve both inputs."""
    for match in re.finditer(r"(?i)\b([^\W\d_]{3,}[ıiuü])m\s+(var|yok)\b", spoken):
        noun, verb = match.groups()
        # A possessive ending can flip the meaning of a question. Require
        # an independently read final n plus a visible question particle.
        if len(noun) >= 5 and re.match(r"\s+m[ıiuü]\b", spoken[match.end():], re.I):
            for i, word in enumerate(lines):
                suffix = key(" ".join(v["text"] for v in lines[i+1:i+3]))
                if (suffix.startswith(key(verb)+"m") and word["score"] >= .7 and
                        key(word["text"]).endswith("n") and similarity(word["text"], noun+"n") >= .84):
                    return dict(speech=match.group(), candidate=noun+"n "+verb,
                                caption=word["text"], uncertain=True)
        for prev, line in zip(lines, lines[1:]):
            if min(line["score"], prev["score"]) < .66 or line["start"] - prev["end"] > .5:
                continue
            if similarity(prev["text"], noun) < .76:
                continue
            if key(line["text"]) not in {"mi"+key(verb), "mu"+key(verb), "mü"+key(verb)}:
                continue
            return dict(speech=match.group(), candidate=f"{noun} m{noun[-1]} {verb}?",
                        caption=prev["text"]+" "+line["text"], uncertain=True)


def compare_text(page, spoken, caption, start, end):
    score = similarity(spoken, caption)
    status = "match" if score == 1 else "different"
    if page["caption_source"] == "ocr" and .90 <= score < 1:
        status = "close"
    if page["caption_source"] == "ocr" and (score < .45 or len(key(caption)) < .55 * len(key(spoken))):
        status = "partial"
    page["caption_checks"].append(dict(start=round(start, 3), end=round(end, 3),
                                       speech=spoken, caption=caption, similarity=score, status=status))


def subtitles(media, stream, delay, start):
    origin = (media.start_time or 0) / av.time_base
    if start > 15:
        media.seek(int(max(0, origin + start - delay - 15) * av.time_base), backward=True)
    for packet in media.demux(stream):
        if packet.pts is None or not packet.duration:
            continue
        t = float(packet.pts * packet.time_base) - origin + delay
        end = t + float(packet.duration * packet.time_base)
        if end <= start:
            continue
        for item in packet.decode():
            raw = getattr(item, "dialogue", b"") or getattr(item, "text", b"")
            text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
            text = re.sub(r"\{[^}]*\}|<[^>]*>", "", text[:2048]).replace(r"\N", " ").strip()
            if text:
                yield dict(start=t, end=end, text=text[:512])


def cross_check(page, review):
    """Suggest only changes supported by independent audio and subtitle readings."""
    if not review:
        return
    for check in page["caption_checks"]:
        if check["status"] == "match":
            continue
        heard = check["speech"].split()
        words = [w.strip() for row in review for a, b, w in row["_words"]
                 if check["start"]-.2 <= (a+b)/2 < check["end"]+.2 and w.strip()]
        visible = check["caption"].split()
        if not words or not visible:
            continue
        seq = SequenceMatcher(None, list(map(key, heard)), list(map(key, words)), autojunk=False)
        if seq.ratio() < .45:
            continue
        for op, a, b, c, d in seq.get_opcodes():
            if op != "replace" or not 1 <= b-a <= 2 or not 1 <= d-c <= 2:
                continue
            original, other = " ".join(heard[a:b]), " ".join(words[c:d])
            if len(key(other)) < 3 or key(original) == key(other):
                continue
            evidence = max(visible, key=lambda w: similarity(w, other))
            strength = similarity(evidence, other)
            if strength >= .82 and strength >= similarity(evidence, original) + .12:
                check.setdefault("suggestions", []).append({
                    "speech": original, "second_pass": other, "caption": evidence})
