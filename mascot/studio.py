"""The voice studio: Qwen3-TTS on the graphics card.

This file runs in its own Python (.voice-env, Python 3.12), because PyTorch's voice packages
don't work with the mascot's newer Python yet. It imports nothing from the mascot except the
cast list.

    python studio.py design [--again] [voice ...]    invent the voices in cast.py
    python studio.py serve PIPE                      speak for the mascots (they start this themselves)

`serve` holds about 5 GB of graphics memory, so all the mascots on the screen share one. They talk to
it over a named pipe. First it says {"ready": true}, once it has loaded. Then, for each sentence,
{"text": ..., "voice": ...} goes in, and out come {"rate": 24000} and the 16-bit sound. Or {"error": "..."}.
It stops by itself when no mascot is connected any more.
"""
from __future__ import annotations

import json
import os
import queue
import sys
import threading
import time
from multiprocessing.connection import Listener
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cast  # noqa: E402

DESIGN_MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
SPEAK_MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"


def _load(name: str):
    from faster_qwen3_tts import FasterQwen3TTS
    return FasterQwen3TTS.from_pretrained(name, local_files_only=True)


def _sound(audio):
    import numpy as np
    parts = audio if isinstance(audio, (list, tuple)) else [audio]
    return np.concatenate([np.asarray(a, dtype=np.float32).reshape(-1) for a in parts])


def pitch(sound, rate: int) -> float:
    """How high a voice is, in Hz (the middle value over the clip). Deep man ~90, woman ~200."""
    import numpy as np
    n, found = int(rate * 0.04), []
    for i in range(0, len(sound) - n, n):
        x = sound[i:i + n] - sound[i:i + n].mean()
        if np.sqrt((x * x).mean()) < 0.03:
            continue                                   # a quiet bit
        same = np.correlate(x, x, "full")[n - 1:]      # how well the sound matches itself, shifted
        lo, hi = rate // 650, rate // 55
        k = lo + int(np.argmax(same[lo:hi]))
        if same[k] > 0.5 * same[0]:
            found.append(rate / k)
    return float(np.median(found)) if len(found) > 3 else 0.0


def design(voices: list[str], again: bool) -> None:
    import soundfile
    todo = [v for v in (voices or cast.CAST) if again or not cast.recording(v).exists()]
    if not todo:
        print("Every voice already has a recording. Use --again to redo them.")
        return
    cast.FOLDER.mkdir(exist_ok=True)
    model = _load(DESIGN_MODEL)
    for v in todo:
        _, name, description, line = cast.CAST[v]
        low, high = cast.PITCH.get(v, (50, 650))
        t, best = time.perf_counter(), None
        for take in range(1, 11):                      # it sometimes ignores "deep" or "squeaky": ask again
            audio, rate = model.generate_voice_design(text=line, instruct=description, language="English")
            sound = _sound(audio)
            hz = pitch(sound, rate)
            miss = max(low / max(hz, 1), hz / high, 1.0)
            if best is None or miss < best[0]:
                best = (miss, hz, sound, rate)
            if miss == 1.0:
                break
        _, hz, sound, rate = best
        soundfile.write(cast.recording(v), sound, rate)
        print(f"{name:10} {hz:4.0f} Hz (wanted {low}-{high}), {take} take(s), {time.perf_counter() - t:4.1f} s", flush=True)


class Speaker:
    def __init__(self) -> None:
        import torch
        self.torch = torch
        self.model = _load(SPEAK_MODEL)
        self.homes: dict[str, float] = {}

    def _home(self, voice: str) -> float:
        """How high this voice is in its own recording."""
        if voice not in self.homes:
            import soundfile
            self.homes[voice] = pitch(*soundfile.read(cast.recording(voice)))
        return self.homes[voice]

    def say(self, text: str, voice: str):
        # A cap on the length, so a glitch can't ramble on: speech is 12 frames a second.
        cap = int(12 * (4 + len(text) * 0.14))
        best = None
        # First copy the whole recording: its acting as well as its sound. Now and then that drifts
        # into somebody else (an old man squeaks), mostly on short lines. If the pitch gives it away,
        # say it again copying only the sound of the voice, which is flatter but steadier.
        for sound_only in (False, True):
            self.torch.manual_seed(7)          # same sentence, same performance
            audio, rate = self.model.generate_voice_clone(
                text=text, language="English", ref_audio=str(cast.recording(voice)), ref_text=cast.CAST[voice][3],
                max_new_tokens=cap, temperature=0.8, xvec_only=sound_only)
            sound = _sound(audio)
            ratio = max(pitch(sound, rate), 1.0) / max(self._home(voice), 1.0)
            miss = max(ratio, 1 / ratio)
            if best is None or miss < best[0]:
                best = (miss, sound, rate)
            if miss < 1.5:
                break
            print(f"{voice} drifted to {ratio:.1f}x on {text[:40]!r}", file=sys.stderr, flush=True)
        return best[1], best[2]


class Counter:
    """Where the mascots come to be served: a named pipe, which is a private line between programs on
    this PC. Only one program can open it, so a second server finds it taken and stops right away,
    before it has loaded anything. One thread for each mascot puts what he wants in the queue."""

    def __init__(self, pipe: str) -> None:
        self.door = Listener(pipe, "AF_PIPE")
        self.queue: queue.Queue = queue.Queue()
        self.visitors: set = set()
        self.empty_since = time.monotonic() + 30        # the first one gets half a minute to come in
        self.hello: bytes | None = None                 # what everybody hears first, once it has loaded
        self.lock = threading.Lock()
        for work in (self._welcome, self._close_up):
            threading.Thread(target=work, daemon=True).start()

    def _welcome(self) -> None:
        while True:
            try:
                line = self.door.accept()
            except OSError:                             # he left while coming in
                continue
            with self.lock:
                self.visitors.add(line)
                if self.hello:
                    self.send(line, self.hello)
            threading.Thread(target=self._listen, args=(line,), daemon=True).start()

    def _listen(self, line) -> None:
        try:
            while True:
                self.queue.put((line, line.recv_bytes()))
        except (EOFError, OSError):                     # he has gone
            with self.lock:
                self.visitors.discard(line)
                self.empty_since = time.monotonic()
            line.close()

    def _close_up(self) -> None:
        """Nobody here for five seconds: give all the memory back. Also while it's still loading."""
        while True:
            time.sleep(0.5)
            if not self.visitors and time.monotonic() - self.empty_since > 5:
                os._exit(0)

    def open(self, hello: dict) -> None:
        with self.lock:
            self.hello = json.dumps(hello).encode()
            for line in self.visitors:
                self.send(line, self.hello)

    @staticmethod
    def send(line, *parts: bytes) -> None:
        try:
            for part in parts:
                line.send_bytes(part)
        except (OSError, ValueError):
            pass                                        # he left before his answer came


def serve(pipe: str) -> None:
    try:
        counter = Counter(pipe)
    except PermissionError:
        print("there is a voice server already, so this one stops", file=sys.stderr)
        return
    import numpy as np
    try:
        speaker = Speaker()
        known = cast.recorded()
        if known:                          # the first sentence is the slow one: get it over with
            for sound_only in (False, True):
                speaker.model.generate_voice_clone(text="Hello there, this is a warm up.", language="English",
                                                   ref_audio=str(cast.recording(known[0])), ref_text=cast.CAST[known[0]][3],
                                                   max_new_tokens=60, xvec_only=sound_only)
    except Exception as e:                 # noqa: BLE001
        print(f"{type(e).__name__}: {e}", file=sys.stderr, flush=True)
        counter.open({"error": f"{type(e).__name__}: {e}"})
        time.sleep(2)                      # let them hear it
        return
    counter.open({"ready": True})
    while True:                            # all the speaking happens here, one sentence at a time
        line, raw = counter.queue.get()
        if line not in counter.visitors:
            continue                       # he left: don't make what he asked for
        try:
            job = json.loads(raw)
            sound, rate = speaker.say(job["text"], job["voice"])
            counter.send(line, json.dumps({"rate": rate}).encode(), (np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes())
        except Exception as e:             # noqa: BLE001
            counter.send(line, json.dumps({"error": f"{type(e).__name__}: {e}"}).encode())


if __name__ == "__main__":
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    args = sys.argv[1:]
    if args[:1] == ["serve"] and len(args) == 2:
        serve(args[1])
    elif args[:1] == ["design"]:
        design([a for a in args[1:] if not a.startswith("--")], "--again" in args)
    else:
        sys.exit(__doc__)
