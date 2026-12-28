# SPDX-License-Identifier: GPL-3.0-only
"""Short-lived geometric face tracks and local mouth movement. No identity matching."""
from collections import deque
from functools import lru_cache
import os
from pathlib import Path

import numpy as np

MODEL = Path(os.environ["LOCALAPPDATA"]) / "Starlit-Akis-MCP/audio-v1/visual/face_detection_yunet_2023mar.onnx"


@lru_cache(maxsize=1)
def detector():
    import onnxruntime as ort
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.log_severity_level = 3
    return ort.InferenceSession(str(MODEL), opts, providers=["CPUExecutionProvider"])


def faces(img):
    """Decode YuNet's three feature levels on up to two overlapping tiles."""
    h, w = img.shape[:2]
    found = []
    tile = np.zeros((1, 3, 640, 640), np.float32)
    for x, y in sorted({(0, 0), (max(w-640, 0), max(h-640, 0))}):
        src = img[y:y+640, x:x+640]
        tile[0, :, :src.shape[0], :src.shape[1]] = src.transpose(2, 0, 1)
        raw = detector().run(None, {"input": tile})
        for level, stride in enumerate((8, 16, 32)):
            scores = np.sqrt(raw[level][0, :, 0] * raw[level+3][0, :, 0])
            for i in np.flatnonzero(scores >= .8):
                grid = np.array((i % (640//stride), i // (640//stride)))
                box = raw[level+6][0, i]
                size = np.exp(box[2:]) * stride
                center = (grid + box[:2]) * stride + (x, y)
                if size[0] < 18 or np.any(center-size/2 < 0) or np.any(center+size/2 >= (w, h)):
                    continue
                points = (grid + raw[level+9][0, i].reshape(5, 2)) * stride + (x, y)
                found.append((scores[i], center, size, points))
    kept = []
    for _, center, size, pts in sorted(found, key=lambda r: -r[0]):
        if any(np.linalg.norm(center-c) < .6 * max(size[0], s[0]) for c, s in kept):
            continue
        kept.append((center, size))
        yield center, size, pts
        if len(kept) == 8:
            break


def patches(img, pts):
    # Follow eye angle and scale. Compare expression change with the rest of
    # the same face so translating the camera is not itself evidence of speech.
    eyes = pts[1] - pts[0]
    if np.linalg.norm(eyes) < 6:
        return None
    vertical = np.array([-eyes[1], eyes[0]])
    grid = np.linspace(-.48, .48, 16)[:, None] * eyes
    region = grid + np.linspace(-.25, .25, 9)[:, None, None] * vertical
    def sample(center):
        x, y = np.moveaxis(np.rint(region + center).astype(int), -1, 0)
        patch = img[y.clip(0, len(img)-1), x.clip(0, img.shape[1]-1), 1].astype(np.float32)
        return patch - patch.mean()
    lips = (pts[3]+pts[4])/2
    return sample(lips), sample(pts[2] - vertical * .12)


def envelope(samples):
    """50 ms RMS bins. Only scalar features travel between the two local decoders."""
    n = len(samples)//800
    if not n:
        return np.empty(0)
    x = samples[:n*800].reshape(n, 800)
    return np.log1p(100 * np.sqrt(np.mean(x*x, axis=1)))


def sync(group, levels, start):
    """Estimate lip lag from local mouth motion and audio modulation."""
    if levels is None or len(group) < 8 or len(levels) < 16:
        return None
    t = np.array([o[0] for o in group]) - start
    lips = np.maximum([o[2] for o in group], 0)
    # Changes in speech energy track movement better than absolute loudness.
    changes = np.abs(np.diff(levels, prepend=levels[0]))
    candidates = []
    for delay in range(-250, 251, 50):
        k = np.rint((t - .06 - delay / 1000) * 20).astype(int)
        valid = (k >= 1) & (k < len(levels)-1)
        if valid.sum() < max(8, .8*len(group)):
            continue
        idx = k[valid]
        x = lips[valid]
        y = (changes[idx-1] + changes[idx] + changes[idx+1])/3
        if x.std() < .25 or y.std() < .015:
            continue
        corr = float(np.corrcoef(x, y)[0, 1])
        if np.isfinite(corr):
            candidates.append((corr, delay))
    if not candidates:
        return None
    peak, lag = max(candidates)
    rival = max((s for s, d in candidates if abs(lag-d) >= 100), default=1)
    if peak < .55 or peak-rival < .1:
        return None
    return dict(lag_ms=lag, correlation=round(peak, 3), samples=len(group))


def choose(observations, row, levels=None, start=0):
    scores = []
    for ident in {o[1] for o in observations}:
        group = [o for o in observations if o[1] == ident and row["start"] <= o[0] <= row["end"]]
        if len(group) < 3 or group[-1][0] - group[0][0] < .38 * (row["end"] - row["start"]):
            continue
        # Require more than a single noisy frame or scene cut.
        strength = float(np.median([o[2] for o in group]))
        if strength >= 2.0:
            alignment = sync(group, levels, start)
            if alignment:
                strength *= 1 + alignment["correlation"] * .5
            scores.append((strength, ident, group[len(group)//2], alignment))
    scores.sort(reverse=True)
    if not scores or (len(scores) > 1 and scores[0][0] < scores[1][0]*1.45):
        return None
    _, ident, (t, _, _, box), alignment = scores[0]
    return dict(track=ident, at=round(t, 3), box=box, basis="lip_sync" if alignment else "mouth_motion",
                sync=alignment, uncertain=True)


class Motion:
    def __init__(self):
        self.status = "ready" if MODEL.is_file() else "run_setup"
        self.last = {}
        self.counter = 0
        self.observations = deque(maxlen=2400)

    def sample(self, t, frame):
        if self.status != "ready":
            return
        try:
            scale = min(1, 960/max(frame.width, frame.height), 640/min(frame.width, frame.height))
            w, h = max(2, round(frame.width*scale)), max(2, round(frame.height*scale))
            img = frame.reformat(width=w, height=h, format="bgr24").to_ndarray()
            current = {}
            for center, size, pts in faces(img):
                data = patches(img, pts)
                if data is None:
                    continue
                matches = [(float(np.linalg.norm(center-c)/size[0]), k) for k, (prev, c, s, _) in
                           self.last.items() if t-prev < .5 and .70 < size[0]/s[0] < 1.4 and k not in current]
                distance, key = min(matches, default=(2, None))
                if distance > .75:
                    self.counter += 1
                    key = self.counter
                else:
                    old = self.last[key][3]
                    mouth, control = [float(np.abs(a-b).mean()) for a, b in zip(data, old)]
                    lo, hi = np.clip([(center-size/2)/(w, h), (center+size/2)/(w, h)], 0, 1)
                    box = [round(float(v), 4) for v in np.r_[lo, hi-lo]]
                    self.observations.append((t, key, mouth-1.15*control, box))
                current[key] = t, center, size, data
            self.last = current
        except Exception:
            self.status = "model_error"
            self.last.clear()

    def attach(self, page):
        page["visual_speaker_status"] = self.status
        while self.observations and self.observations[0][0] < page["start"]:
            self.observations.popleft()
        levels = page.pop("_levels", None)
        for row in page.get("segments", []):
            # A mixed signal cannot establish which of two speakers owns a face.
            mixed = any(x["start"] < row["end"] and x["end"] > row["start"]
                        for x in page.get("overlaps", []) + page.get("voice_pairs", []))
            row["visual_speaker"] = choose(self.observations, row, None if mixed else levels, page["start"])
