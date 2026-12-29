# Third-party software

Starlit Akış is licensed under GPL-3.0-only. The [source tree](https://github.com/hfatih/Starlit-Akis/tree/v0.10.1) contains the Rust launcher, Lua interface, GLSL shader, configuration, Windows helpers and installer. Akış launches mpv as a separate process. The Windows binaries of mpv are unmodified.

## Playback engine

- [mpv v0.42.0](https://github.com/mpv-player/mpv/releases/tag/v0.42.0) supplies mpv.exe, mpv.com and LICENSE.GPL from the official x86_64-w64-mingw32-full archive. See the [exact source](https://github.com/mpv-player/mpv/archive/refs/tags/v0.42.0.tar.gz), [copyright and license details](https://github.com/mpv-player/mpv/blob/v0.42.0/Copyright), [Windows build workflow](https://github.com/mpv-player/mpv/blob/v0.42.0/.github/workflows/build.yml) and [build scripts](https://github.com/mpv-player/mpv/tree/v0.42.0/ci).
- The upstream build includes [FFmpeg](https://ffmpeg.org/), [libass](https://github.com/libass/libass), [libplacebo](https://code.videolan.org/videolan/libplacebo) and [LuaJIT](https://luajit.org/). See the upstream distribution for its component licenses. To see build information, run `mpv.com --version` in the installation folder.
- Akış does not include mpv's file association scripts, optional Java archives or any video content. The package script verifies the upstream archive's SHA-256 before extracting it.

## Optional MCP video and audio analysis

The whole-video worker uses [PyAV](https://github.com/PyAV-Org/PyAV) (BSD-3-Clause) to decode video and audio. The Python environment installs it as a dependency of faster-whisper. Its wheels include FFmpeg components subject to their respective licenses.

The player and MCP archives contain no neural-network weights. The optional setup script installs [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT), [ONNX Runtime](https://github.com/microsoft/onnxruntime) (MIT), [NumPy](https://numpy.org/) (BSD-3-Clause) and their dependencies in a user-specific environment.

The installer also fetches [WeSpeaker VoxCeleb ResNet34](https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34/tree/ff1ac5bca8ef11e90662b879aa923979e0bd277b) (Apache-2.0) from the model publisher for local speaker grouping. The model weights are not included in the ZIP.

It downloads [Whisper Small](https://huggingface.co/Systran/faster-whisper-small) (MIT, [OpenAI Whisper](https://github.com/openai/whisper)) and the [YAMNet ONNX conversion and AudioSet labels](https://huggingface.co/zeropointnine/yamnet-onnx) (Apache-2.0, [Google YAMNet](https://github.com/tensorflow/models/tree/master/research/audioset/yamnet)). Revisions and model checksums are pinned in [setup_audio.py](https://github.com/hfatih/Starlit-Akis/blob/v0.10.1/mcp/setup_audio.py).

## Launcher

| Component | License used |
| --- | --- |
| [rfd 0.16.0](https://github.com/PolyMeilex/rfd) | [MIT](licenses/rfd.txt) |
| [log 0.4.35](https://github.com/rust-lang/log) | [MIT](licenses/log.txt) |
| [raw-window-handle 0.6.2](https://github.com/rust-windowing/raw-window-handle) | [MIT](licenses/raw-window-handle.txt) |
| [windows-registry, windows-result, windows-strings, windows-link, windows-sys, windows-targets and windows_x86_64_msvc](https://github.com/microsoft/windows-rs) | [MIT](licenses/windows-rs.txt) |

The Rust standard library is provided under [MIT or Apache-2.0](https://github.com/rust-lang/rust/blob/master/COPYRIGHT). WiX Toolset 3.14.1 is used at build time to generate the MSI. Segoe UI and Segoe Fluent Icons are referenced from Windows and are not bundled.

The optional local subtitle reader downloads [Latin PP-OCRv5 mobile recognition](https://huggingface.co/PaddlePaddle/latin_PP-OCRv5_mobile_rec_onnx/tree/89d3a50e2c27e2e7cceeab0e944c25c807d5db4f) and its character dictionary from PaddlePaddle (Apache-2.0). These files are verified during setup and are not included in release archives.

Optional analysis downloads are separate from player binaries and add-on archives.

- [Conv-TasNet ONNX conversion by iamdgarcia](https://huggingface.co/iamdgarcia/ConvTasNet_Libri2Mix_sepnoisy_16k-onnx) of [JorisCos / ConvTasNet Libri2Mix sepnoisy 16k](https://huggingface.co/JorisCos/ConvTasNet_Libri2Mix_sepnoisy_16k), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Akış uses the published ONNX weights unchanged for two-source separation.
- [OpenCV YuNet face detector](https://huggingface.co/opencv/face_detection_yunet) ([MIT](https://github.com/opencv/opencv_zoo/blob/main/models/face_detection_yunet/LICENSE)) locates facial landmarks. Akış compares mouth motion locally.
- Optional GPU setup downloads CUDA runtime, NVRTC, cuBLAS and cuDNN packages distributed by NVIDIA through PyPI. [CUDA terms](https://docs.nvidia.com/cuda/eula/index.html) and [cuDNN terms](https://docs.nvidia.com/deeplearning/cudnn/backend/latest/reference/eula.html) apply.

- **Optional transcription model** · [Whisper Large-v3 Turbo in CTranslate2 format](https://huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo/tree/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf) by Mobius Labs, derived from [OpenAI Whisper](https://github.com/openai/whisper) (MIT). Turbo-Kur.cmd downloads the model separately and checks all five file digests before installation.
