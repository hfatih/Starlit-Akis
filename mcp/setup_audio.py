# SPDX-License-Identifier: GPL-3.0-only
"""One-time optional local model installation. No access to media or MCP settings."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import venv

ROOT = Path(os.environ["LOCALAPPDATA"]) / "Starlit-Akis-MCP" / "audio-v1"
TURBO = ("mobiuslabsgmbh/faster-whisper-large-v3-turbo", "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf", {
    "config.json": "b0253ea6c0d3bea6b1e19e91a02acfd3b53f4467362efcb5a3e6b16c9b3a9b7e",
    "preprocessor_config.json": "7ccc62c6f2765af1f3b46c00c9b5894426835a05021c8b9c01eecb6dfb542711",
    "tokenizer.json": "297b13372ac43916285644fb9687add3cc62ee2a1adb60da3dc25cc94c1871fd",
    "vocabulary.json": "c69260f2ab26d659b7c398f9a2b2b48ed0df16c3b47d7326782fd9cba71690c1",
    "model.bin": "e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da",
})
MODELS = {
    "separation": ("iamdgarcia/ConvTasNet_Libri2Mix_sepnoisy_16k-onnx", "da34e6715813c8825f2b238977b35ebdf21e3c7e", {
        "convtasnet_sepnoisy_16k.onnx": "3fa85c7bb2537ced4bb7acb2ea91255c7d6b222fd3d0fae5088e8a3999a963fd",
    }),
    "visual": ("opencv/face_detection_yunet", "3cc26e7f1014a5ee5d74a42acee58bafc9d0a310", {
        "face_detection_yunet_2023mar.onnx": "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    }),
    "latin-ocr-v5": ("PaddlePaddle/latin_PP-OCRv5_mobile_rec_onnx", "89d3a50e2c27e2e7cceeab0e944c25c807d5db4f", {
        "inference.onnx": "7888113072263cb471b93f66dd5e2ad70548dc526fa1ace760d0d973dd121498",
        "inference.yml": "0bbe984570f597af3638e50bdf2e8276f3ab26a61966096538b3b0d1849f5c84",
    }),
    "small": ("Systran/faster-whisper-small", "536b0662742c02347bc0e980a01041f333bce120", {
        "model.bin": "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
        "config.json": "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828",
        "tokenizer.json": "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
        "vocabulary.txt": "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
    }),
    "speaker": ("Wespeaker/wespeaker-voxceleb-resnet34", "ff1ac5bca8ef11e90662b879aa923979e0bd277b", {
        "voxceleb_resnet34.onnx": "9fea6516d7ad6bf0a76c7689f5a49b65d330fad6dde96c91bb4435ffbfe056a1",
    }),
    "yam": ("zeropointnine/yamnet-onnx", "ac2ca3bd45d12ec1f19f1144205ea529b4e9dedf", {
        "yamnet.onnx": "1510041dce24a2e9e84ec546807ac408ae496da6d1ed41bc3ccba649623f8e19",
        "yamnet_class_map.csv": "cdf24d193e196d9e95912a2667051ae203e92a2ba09449218ccb40ef787c6df2",
    }),
}


def verified(path, digest):
    if not path.is_file():
        return False
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest() == digest


def install():
    if not (3, 11) <= sys.version_info[:2] <= (3, 13) or sys.maxsize <= 2**32:
        sys.exit("Ses kurulumu için Python 3.11–3.13 x64 gerekir.")
    env = ROOT / "venv"
    python = env / "Scripts/python.exe"
    if not python.exists():
        venv.create(env, with_pip=True)
    subprocess.run([python, "-I", "-B", "-m", "pip", "install", "--disable-pip-version-check",
                    "--only-binary=:all:", "faster-whisper==1.2.1", "onnxruntime==1.23.2",
                    "numpy==2.3.5", "av==19.1.0"], check=True)
    if "--gpu" in sys.argv:
        subprocess.run([python, "-I", "-B", "-m", "pip", "install", "--only-binary=:all:",
                        "--disable-pip-version-check", "nvidia-cublas-cu12==12.9.2.10",
                        "nvidia-cudnn-cu12==9.14.0.64", "nvidia-cuda-runtime-cu12==12.9.79",
                        "nvidia-cuda-nvrtc-cu12==12.9.86"], check=True)
    models = dict(MODELS)
    if "--turbo" in sys.argv:
        models["large-v3-turbo"] = TURBO
    for name, (repo, revision, files) in models.items():
        folder = ROOT / name
        folder.mkdir(exist_ok=True)
        for filename, digest in files.items():
            dst = folder / filename
            if not verified(dst, digest):
                print(f"İndiriliyor: {repo}/{filename}", flush=True)
                url = f"https://huggingface.co/{repo}/resolve/{revision}/{filename}"
                with tempfile.TemporaryDirectory(dir=folder) as staging:
                    temp = Path(staging) / filename
                    with urllib.request.urlopen(url, timeout=180) as response, temp.open("wb") as out:
                        shutil.copyfileobj(response, out, 1024 * 1024)
                    if not verified(temp, digest):
                        sys.exit(f"SHA-256 eşleşmedi: {filename}")
                    temp.replace(dst)
            print(f"SHA-256 OK: {filename}")
    subprocess.run([python, "-I", "-B", "-c", "import av, faster_whisper, onnxruntime, numpy"], check=True)
    print("Akış ses modelleri hazır. Akış > Ayarlar > Yapay zekâ > Ses analizine izin ver.")


if __name__ == "__main__":
    install()
