# SPDX-License-Identifier: GPL-3.0-only
"""Local Whisper backend. No GPU requirement for basic playback or analysis."""
from functools import lru_cache
import os
from pathlib import Path
import sys

DLL_HANDLES = []
BACKEND = "unloaded"
FALLBACK = None
SPEECH_MODEL = None
MODEL_ERROR = None
TURBO = "large-v3-turbo"


def cuda_ready():
    if os.name == "nt":
        # Only look inside this interpreter's private environment. Keep handles
        # alive while CTranslate2 lazily loads CUDA operators.
        import ctypes
        root = Path(sys.prefix) / "Lib/site-packages/nvidia"
        dirs = [root / part / "bin" for part in ("cuda_runtime", "cuda_nvrtc", "cublas", "cudnn")]
        if any(not folder.is_dir() for folder in dirs):
            return False
        if not DLL_HANDLES:
            for folder in dirs:
                DLL_HANDLES.append(os.add_dll_directory(str(folder)))
            for name in ("cublasLt64_12.dll", "cublas64_12.dll", "cudnn64_9.dll"):
                DLL_HANDLES.append(ctypes.WinDLL(str(next(d / name for d in dirs if (d / name).is_file()))))
    import ctranslate2
    return ctranslate2.get_cuda_device_count() > 0


def load_whisper(folder, device):
    from faster_whisper import WhisperModel
    import numpy as np
    gpu = device == "cuda"
    engine = WhisperModel(str(folder), device=device, compute_type="float16" if gpu else "int8",
                          cpu_threads=min(4, max(1, (os.cpu_count() or 2) // 2)), local_files_only=True)
    if gpu:
        # Small uses 80 mel bands, Large v3 uses 128. Exercise the actual encoder.
        bands = engine.feature_extractor.mel_filters.shape[0]
        engine.encode(np.zeros((bands, 3000), dtype=np.float32))
    return engine


@lru_cache(maxsize=1)
def model():
    global BACKEND, FALLBACK, SPEECH_MODEL, MODEL_ERROR
    root = Path(os.environ["LOCALAPPDATA"]) / "Starlit-Akis-MCP/audio-v1"
    choice = os.environ.get("AKIS_MODEL", "auto").lower()
    available = all((root / TURBO / f).is_file() for f in (
        "config.json", "preprocessor_config.json", "model.bin", "tokenizer.json", "vocabulary.json"))
    errors = (OSError, TypeError, ImportError, RuntimeError, ValueError, StopIteration, MemoryError)
    if choice == TURBO and not available:
        MODEL_ERROR = "turbo_missing"
    if os.environ.get("AKIS_DEVICE", "auto").lower() != "cpu" and not FALLBACK:
        try:
            if cuda_ready():
                if available and choice in ("auto", TURBO):
                    try:
                        gpu = load_whisper(root / TURBO, "cuda")
                        BACKEND, SPEECH_MODEL = "cuda", TURBO
                        return gpu
                    except errors:
                        MODEL_ERROR = "turbo_initialization"
                gpu = load_whisper(root / "small", "cuda")
                BACKEND, SPEECH_MODEL = "cuda", "small"
                return gpu
            FALLBACK = "cuda_unavailable"
        except errors:
            FALLBACK = "cuda_initialization"
    BACKEND, SPEECH_MODEL = "cpu", "small"
    if available and choice == TURBO and not FALLBACK:
        try:
            cpu = load_whisper(root / TURBO, "cpu")
            SPEECH_MODEL = TURBO
            return cpu
        except errors:
            MODEL_ERROR = "turbo_initialization"
    return load_whisper(root / "small", "cpu")


def transcribe(*args, **kwargs):
    global FALLBACK
    try:
        result, info = model().transcribe(*args, **kwargs)
        return list(result), info
    except (MemoryError, RuntimeError, OSError):
        if BACKEND != "cuda":
            raise
    FALLBACK = "cuda_inference"
    model.cache_clear()
    result, info = model().transcribe(*args, **kwargs)
    return list(result), info


def stats():
    return {"speech_device": BACKEND, "device_fallback": FALLBACK,
            "speech_model": SPEECH_MODEL, "model_fallback": MODEL_ERROR}
