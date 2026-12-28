# SPDX-License-Identifier: GPL-3.0-only
"""Local Whisper backend. No GPU requirement for basic playback or analysis."""
from functools import lru_cache
import os
from pathlib import Path
import sys

DLL_HANDLES = []
BACKEND = "unloaded"
FALLBACK = None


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


@lru_cache(maxsize=1)
def model():
    global BACKEND, FALLBACK
    import numpy as np
    from faster_whisper import WhisperModel
    root = Path(os.environ["LOCALAPPDATA"]) / "Starlit-Akis-MCP/audio-v1/small"
    opts = dict(cpu_threads=min(4, max(1, (os.cpu_count() or 2) // 2)), local_files_only=True)
    if os.environ.get("AKIS_DEVICE", "auto").lower() != "cpu" and not FALLBACK:
        try:
            if cuda_ready():
                gpu = WhisperModel(str(root), device="cuda", compute_type="float16", **opts)
                # A visible device alone does not prove cuBLAS and cuDNN work.
                gpu.encode(np.zeros((80, 3000), dtype=np.float32))
                BACKEND = "cuda"
                return gpu
            FALLBACK = "cuda_unavailable"
        except (OSError, TypeError, ImportError, RuntimeError, ValueError, StopIteration, MemoryError):
            FALLBACK = "cuda_initialization"
    BACKEND = "cpu"
    return WhisperModel(str(root), device="cpu", compute_type="int8", **opts)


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
    return {"speech_device": BACKEND, "device_fallback": FALLBACK}
