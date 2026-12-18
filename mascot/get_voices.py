"""Download the Kokoro voices (once): python -m mascot.get_voices

They come from the sherpa-onnx project's GitHub releases. The file's SHA-256
fingerprint is checked before anything is unpacked, so a broken or swapped
download is refused. They end up in models/, which git ignores (too big).
"""
from __future__ import annotations

import hashlib
import shutil
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

from . import config

NAME = "kokoro-multi-lang-v1_0"
URL = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/{NAME}.tar.bz2"
SHA256 = "60703707bc05ccd48d60e1eb723f38b07d6e474795a0b6a588d7220400e0f7a4"


def main() -> int:
    target = config.KOKORO_FOLDER
    if (target / "model.onnx").exists():
        print(f"Already here: {target}")
        return 0
    target.parent.mkdir(parents=True, exist_ok=True)
    # Work in a new empty folder next to the target, so a half-finished download never looks done.
    work = Path(tempfile.mkdtemp(prefix="download-", dir=target.parent))
    try:
        archive = work / "voices.tar.bz2"
        digest = hashlib.sha256()
        with urllib.request.urlopen(URL, timeout=60) as reply, open(archive, "wb") as out:
            total = int(reply.headers.get("Content-Length") or 0)
            done = shown = 0
            while chunk := reply.read(1 << 20):
                out.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                if total and done * 10 // total > shown:
                    shown = done * 10 // total
                    print(f"downloading: {shown * 10}%", flush=True)
        if digest.hexdigest() != SHA256:
            print("The download's fingerprint is wrong, so I'm not using it. Try again later.")
            return 1
        print("fingerprint OK, unpacking (about a minute)...", flush=True)
        with tarfile.open(archive) as tar:
            tar.extractall(work / "out", filter="data")     # "data" refuses unsafe paths
        shutil.move(str(work / "out" / NAME), str(target))
        print(f"Done: {target}")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
