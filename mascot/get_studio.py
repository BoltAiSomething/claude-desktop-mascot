"""Set up the studio voices: python -m mascot.get_studio

They need an NVIDIA graphics card with about 6 GB of memory free, and 15 GB of disk. This makes
a private Python 3.12 in .voice-env (your own Python isn't touched), installs the voice engine
there, and downloads Qwen3-TTS from Qwen's own page on Hugging Face. Safe to run again: it
skips what's already done.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import config

ENV = config.REPO / ".voice-env"
TORCH = ["torch==2.14.1", "torchaudio==2.11.0"]
TORCH_INDEX = "https://download.pytorch.org/whl/cu130"
# Newer transformers versions (5.24 for one) break the engine: "property 'upsample' has no setter".
ENGINE = ["faster-qwen3-tts==0.5.4", "transformers==5.15.1"]
MODELS = ["Qwen/Qwen3-TTS-12Hz-1.7B-Base"]
DESIGN = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"       # only for inventing new voices


def main() -> int:
    uv = Path(sys.executable).with_name("uv.exe")
    if not uv.exists():
        sys.exit("uv is missing: .venv\\Scripts\\python.exe -m pip install uv")
    if shutil.which("nvidia-smi") is None:
        sys.exit("No NVIDIA graphics card found. Use the Kokoro voices instead.")
    env = dict(os.environ, UV_PYTHON_INSTALL_DIR=str(ENV / "python"), UV_LINK_MODE="copy", VIRTUAL_ENV=str(ENV / "venv"))

    def run(*cmd) -> None:
        print(">", *cmd, flush=True)
        subprocess.run([str(c) for c in cmd], env=env, check=True)

    if not config.STUDIO_PYTHON.exists():
        run(uv, "venv", "--managed-python", "--python", "3.12", ENV / "venv")
    run(uv, "pip", "install", "--index-url", TORCH_INDEX, *TORCH)
    run(uv, "pip", "install", *ENGINE)
    models = MODELS + ([DESIGN] if "--design" in sys.argv else [])
    run(config.STUDIO_PYTHON, "-c", "import sys; from huggingface_hub import snapshot_download as get; [print(get(m)) for m in sys.argv[1:]]", *models)
    print("Done. Restart the mascot, then right-click him -> Voice.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
