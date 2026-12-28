# SPDX-License-Identifier: GPL-3.0-only
"""Per-scan, anonymous voice clusters. No cross-file matching or stored vectors."""
from functools import lru_cache
import os
from pathlib import Path

import numpy as np

MODEL = Path(os.environ["LOCALAPPDATA"]) / "Starlit-Akis-MCP/audio-v1/speaker/voxceleb_resnet34.onnx"
RATE = 16000


@lru_cache(maxsize=1)
def encoder():
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    return ort.InferenceSession(str(MODEL), opts, providers=["CPUExecutionProvider"])


@lru_cache(maxsize=1)
def filters():
    # Kaldi-compatible filter bank, 25 ms frames, 10 ms hop and 80 mel bins.
    freqs = np.log1p(np.fft.rfftfreq(512, 1 / RATE) / 700)
    edges = np.linspace(np.log1p(20 / 700), freqs[-1], 82)
    return np.maximum(0, 1 - abs(freqs[:, None] - edges[1:-1]) / (edges[1] - edges[0])).astype("float32")


def unit(vector):
    return vector / max(float(np.linalg.norm(vector)), 1e-9)


def embedding(samples):
    frames = np.lib.stride_tricks.sliding_window_view(samples, 400)[::160] * 32768.0
    frames -= frames.mean(axis=1, keepdims=True)
    frames[:, 1:] -= .97 * frames[:, :-1]
    frames[:, 0] *= .03
    frames *= np.hanning(400) ** .85
    power = abs(np.fft.rfft(frames, n=512)) ** 2
    features = np.log(np.maximum(power @ filters(), 1.192093e-7)).astype("float32")
    features -= features.mean(axis=0, keepdims=True)
    result = encoder().run(["embs"], {"feats": features[None]})[0][0]
    return unit(result)


class Speakers:
    """Keep a small, bounded set of centroids for this video only."""
    def __init__(self):
        self.centers = []
        self.status = "ready" if MODEL.is_file() else "run_setup"

    def match(self, vector, duration):
        scores = [float(vector @ center) for center in self.centers]
        best = max(scores, default=-1)
        if best < .30:
            if duration < .9 or len(scores) >= 16 or best > .23:
                return None
            self.centers.append(vector)
            return len(self.centers)
        index = scores.index(best)
        if sum(s > best - .055 for s in scores) > 1:
            return None
        if duration >= 1 and best >= .34:
            self.centers[index] = unit(.75 * self.centers[index] + .25 * vector)
        return index + 1

    def label(self, samples, offset, rows):
        pending = []
        for row in rows:
            row["speaker"] = None
            if self.status != "ready":
                continue
            left = max(0, round((row["start"] - offset) * RATE))
            right = min(len(samples), round((row["end"] - offset) * RATE))
            clip = samples[left:right]
            if len(clip) < .32 * RATE or np.abs(clip).max() < .001:
                continue
            try:
                vector = embedding(clip)
                pending.append((row, vector))
                if len(clip) < .65 * RATE:
                    # No new centroid from a short sound. Require a clear margin
                    # over every other known voice, even after a turn change.
                    scores = sorted(((float(vector @ c), i + 1) for i, c in
                                     enumerate(self.centers)), reverse=True)
                    if not scores:
                        continue
                    best, ident = scores[0]
                    margin = best - scores[1][0] if len(scores) > 1 else 0
                    certain = best >= .45 and (len(scores) == 1 or margin >= .14)
                    if not certain and best >= .36 and margin >= .20:
                        # Decoder word boundaries drift on short replies. Confirm
                        # the winner using a second, slightly wider sample.
                        pad = int(.06 * RATE)
                        wider = samples[max(0, left-pad):right+pad]
                        if len(wider) > len(clip):
                            other = embedding(wider)
                            check = [float(other @ c) for c in self.centers]
                            winner = check.pop(ident - 1)
                            certain = winner >= .30 and winner - max(check) >= .15
                    if certain:
                        row["speaker"] = scores[0][1]
                        row["speaker_basis"] = "short_voice_match"
                else:
                    row["speaker"] = self.match(vector, len(clip) / RATE)
            except Exception:
                # A damaged optional model must not discard the transcript.
                self.status = "model_error"
        # Revisit short first utterances once later voices have prototypes.
        # Never propagate a guess solely from proximity to the next line.
        for i, (row, vector) in enumerate(pending):
            if row["speaker"] is not None or len(self.centers) < 2:
                continue
            scores = sorted(((float(vector @ c), n+1) for n, c in enumerate(self.centers)), reverse=True)
            best, label = scores[0]
            margin = best - scores[1][0]
            if best >= .33 and margin >= .17:
                row.update(speaker=label, speaker_basis="voice_recheck")
            elif i and i+1 < len(pending):
                prev, nxt = pending[i-1][0], pending[i+1][0]
                if (prev.get("speaker") == nxt.get("speaker") == label and
                        row["start"]-prev["end"] <= .45 and nxt["start"]-row["end"] <= .45
                        and best >= .22 and margin >= .1):
                    row.update(speaker=label, speaker_basis="turn_continuity", speaker_uncertain=True)
        return self.status
