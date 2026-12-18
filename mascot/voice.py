"""His voice.

Three engines, all free and running on this PC:
- the studio cast (cast.py): the natural and silly ones, on the graphics card, in a
  helper process (studio.py)
- Kokoro: a small model on the processor, through sherpa-onnx. pronounce.py turns the
  words into sounds first
- Windows' built-in voice
If one isn't set up or breaks, he falls back to the next, so he's never mute.

Another engine can plug in too: it needs a make(text, voice, speed) that gives back
(samples, sample rate).

Lip sync: we measure how loud each 1/60 s of the sound is. While it plays,
that loudness sets how wide his mouth opens.
"""
from __future__ import annotations

import base64
import json
import os
import queue
import re
import subprocess
import tempfile
import threading
import time
import wave
from multiprocessing.connection import Client, Connection

import numpy as np
from PySide6.QtCore import QObject, Signal

from . import config, processes
from .sounds import RATE, mixer
from .voices import KOKORO, STUDIO, WINDOWS, choice

LOUDNESS = 0.11    # every voice is brought to this average level, so none is much louder than another

# PowerShell can use .NET's System.Speech, which comes with Windows. Each line it reads is
# "<wav path> <text>", both base64-encoded so no character in them can break anything.
_HELPER = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
if ($env:CHIBI_VOICE) { try { $s.SelectVoice($env:CHIBI_VOICE) } catch { } }
$s.Rate = [int]$env:CHIBI_RATE
[Console]::Out.WriteLine('ready')
while ($true) {
  $line = [Console]::In.ReadLine()
  if ($line -eq $null) { break }
  try {
    $p = $line.Split(' ')
    $path = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($p[0]))
    $text = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($p[1]))
    $s.SetOutputToWaveFile($path)
    $s.Speak($text)
    $s.SetOutputToNull()
    [Console]::Out.WriteLine('ok')
  } catch { [Console]::Out.WriteLine('err') }
}
"""


class Clip:
    """One sentence of speech, ready to play, with its loudness for the mouth."""

    def __init__(self, samples: np.ndarray, rate: int, pitch: float = 1.0) -> None:
        # Playing it `pitch` times faster makes it higher. Resample to the mixer's rate.
        self.samples = _level(_resample(samples, int(len(samples) * RATE / (rate * pitch))))
        self.duration = len(self.samples) / RATE
        hop = RATE // 60
        n = len(self.samples) // hop
        frames = self.samples[: n * hop].reshape(n, hop) if n else np.zeros((1, 1), np.float32)
        rms = np.sqrt((frames * frames).mean(axis=1))
        loud = float(np.percentile(rms, 95)) or 1.0
        self.envelope = np.clip(rms / loud, 0.0, 1.0)
        # How open his mouth is, 60 times a second. Quiet breaths don't open it, a normal
        # syllable opens it well (not only the loudest ones), and a little smoothing stops it
        # fluttering faster than a real jaw can move.
        opening = np.clip((self.envelope - 0.07) / 0.78, 0.0, 1.0) ** 0.6
        self.mouth = np.convolve(opening, [0.2, 0.6, 0.2], "same")

    def level_at(self, t: float) -> float:
        i = int(t * 60)
        return float(self.envelope[i]) if 0 <= i < len(self.envelope) else 0.0

    def mouth_at(self, t: float) -> float:
        """How open his mouth is at this moment of the sound, gliding between the 60 steps."""
        x = t * 60
        i = int(x)
        if x < 0 or i + 1 >= len(self.mouth):
            return 0.0
        return float(self.mouth[i] + (self.mouth[i + 1] - self.mouth[i]) * (x - i))


def _resample(x: np.ndarray, n_out: int) -> np.ndarray:
    """Stretch or squeeze to n_out samples through the frequency domain (no added hiss)."""
    if len(x) < 2 or n_out < 2:
        return np.zeros(1, np.float32)
    spectrum = np.fft.rfft(x)
    out = np.zeros(n_out // 2 + 1, complex)
    keep = min(len(out), len(spectrum))
    out[:keep] = spectrum[:keep]
    return (np.fft.irfft(out, n_out) * (n_out / len(x))).astype(np.float32)


def _level(x: np.ndarray) -> np.ndarray:
    """Bring speech to the same loudness, without letting any peak distort."""
    loud = np.abs(x) > 0.02                       # ignore the silent gaps
    if not loud.any():
        return x
    gain = LOUDNESS / float(np.sqrt((x[loud] ** 2).mean()))
    return x * min(gain, 0.9 / float(np.abs(x).max()))


def speakable(text: str) -> str:
    """Drop things a voice shouldn't read out: web links, markdown marks, emoji."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)      # [words](link) -> words
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[*`#>|]|~~", "", text)
    # _emphasis_ marks go, but a_name_like_this and HEAD~1 keep every character: dropping one
    # from a command he's telling you to type gives you the wrong command.
    text = re.sub(r"(?<![A-Za-z0-9])_+|_+(?![A-Za-z0-9])", "", text)
    text = re.sub(r"[\U0001F000-\U0001FAFF☀-➿♪]", "", text)
    return re.sub(r"\s+", " ", text).strip()


class _Kokoro:
    """The good voices. Used from one background thread only."""

    def __init__(self) -> None:
        import sherpa_onnx
        from .pronounce import Pronouncer
        folder = config.KOKORO_FOLDER
        if not (folder / "model.onnx").exists():
            raise RuntimeError("the Kokoro voices aren't downloaded (python -m mascot.get_voices)")
        self._sherpa = sherpa_onnx
        self._pronounce = Pronouncer()
        # The word list is required to load the model, but we always send sounds, not words.
        model = sherpa_onnx.OfflineTtsKokoroModelConfig(
            model=str(folder / "model.onnx"), voices=str(folder / "voices.bin"),
            tokens=str(folder / "tokens.txt"), lexicon=str(folder / "lexicon-us-en.txt"))
        self._tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(kokoro=model, num_threads=config.VOICE_THREADS, provider="cpu")))

    def make(self, text: str, voice: str, speed: float) -> tuple[np.ndarray, int]:
        job = self._sherpa.GenerationConfig()
        job.sid = KOKORO.index(voice)
        job.speed = speed
        job.phoneme_codepoints = [[ord(c) for c in self._pronounce.sounds(text, british=voice[0] == "b")]]
        audio = self._tts.generate("", job)
        samples = np.array(audio.samples, np.float32)
        if not len(samples):
            raise RuntimeError(f"Kokoro made no sound for {text!r}")
        return samples, audio.sample_rate


class _Studio:
    """The studio cast, through studio.py in its own Python. Starting takes about a quarter of a
    minute, so it happens on the side. It holds roughly 5 GB of graphics memory while open, so all
    the mascots share one: whoever needs it first starts it, the others connect to it."""

    def __init__(self) -> None:
        self.line: Connection | None = None      # our connection, once it's ready to speak
        self.trying = False
        self.turn = 0                            # goes up when we close, so an older attempt knows to stop
        self.ready = threading.Event()           # set when it can speak, or has failed to
        self.failed = 0

    def start(self) -> None:
        if self.failed >= 2 or self.trying or self.line is not None:
            return
        self.trying = True
        self.ready = threading.Event()
        threading.Thread(target=self._connect, args=(self.turn, self.ready), daemon=True).start()

    def _connect(self, turn: int, ready: threading.Event) -> None:
        began, line, head = time.monotonic(), None, {}
        try:
            line = self._reach(turn)
            while line and turn == self.turn and time.monotonic() - began < 180:
                if line.poll(0.25):
                    head = json.loads(line.recv_bytes())
                    break
        except (EOFError, OSError, ValueError) as e:
            head = {"error": f"{type(e).__name__}, see studio.log"}
        if turn != self.turn:                    # closed in the meantime
            if line:
                line.close()
        elif head.get("ready"):
            self.line, self.trying = line, False
            print(f"studio voices ready after {time.monotonic() - began:.0f} s", flush=True)
        else:
            if line:
                line.close()
            self.failed += 1
            self.trying = False
            print(f"studio voices didn't start: {head.get('error', 'it took too long, see studio.log')}", flush=True)
        ready.set()

    def _reach(self, turn: int) -> Connection | None:
        """Connect to the server, and start it if there isn't one."""
        pipe = rf"\\.\pipe\{processes.NAME}-voice"
        group, proc, starts = processes.helpers(), None, 0
        for _ in range(300):
            if turn != self.turn:
                return None
            try:
                return Client(pipe, "AF_PIPE")
            except FileNotFoundError:            # nobody there (or it's still getting up)
                if proc is None or proc.poll() is not None:
                    if starts == 3:
                        return None              # it keeps stopping: studio.log says why
                    starts += 1
                    log_file = config.REPO / "studio.log"
                    big = log_file.exists() and log_file.stat().st_size > 200_000
                    with open(log_file, "w" if big else "a", encoding="utf-8") as log:
                        proc = subprocess.Popen(
                            [str(config.STUDIO_PYTHON), str(config.REPO / "mascot" / "studio.py"), "serve", pipe],
                            stdin=subprocess.DEVNULL, stdout=log, stderr=log, creationflags=subprocess.CREATE_NO_WINDOW)
                    group.add(proc)              # quit, crash or End task: when the last mascot goes, it goes
            time.sleep(0.2)
        return None

    def close(self) -> None:
        """We don't need it any more. When nobody does, it gives the graphics memory back."""
        self.turn += 1
        self.trying = False
        line, self.line = self.line, None
        if line is not None:
            line.close()

    def make(self, text: str, voice: str, speed: float) -> tuple[np.ndarray, int]:
        line = self.line
        line.send_bytes(json.dumps({"text": text, "voice": voice}).encode())
        if not line.poll(75):                    # never hang. (Others may be speaking first, so it's a long wait.)
            processes.helpers().end()
            raise RuntimeError("the studio helper was stuck, so I stopped it")
        head = json.loads(line.recv_bytes())
        if "error" in head:
            raise RuntimeError(head["error"])
        self.failed = 0
        return np.frombuffer(line.recv_bytes(), "<i2").astype(np.float32) / 32768.0, head["rate"]


class _Windows:
    """Windows' built-in voices, through a PowerShell helper. Used from one background
    thread only. Keeping it open saves about half a second a sentence."""

    def __init__(self) -> None:
        self.proc: subprocess.Popen | None = None
        self.voice = ""

    def _start(self, voice: str) -> None:
        self.voice = voice
        env = dict(os.environ, CHIBI_VOICE=voice, CHIBI_RATE="1")
        encoded = base64.b64encode(_HELPER.encode("utf-16-le")).decode()
        self.proc = subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
            env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        if self.proc.stdout.readline().strip() != "ready":
            raise RuntimeError("the voice helper didn't start")

    def close(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            self.proc.kill()
        self.proc = None

    def make(self, text: str, voice: str, speed: float) -> tuple[np.ndarray, int]:
        if self.voice != voice:
            self.close()
        if self.proc is None or self.proc.poll() is not None:
            self._start(voice)
        fd, path = tempfile.mkstemp(prefix="chibi-", suffix=".wav")
        os.close(fd)
        try:
            b64 = lambda s: base64.b64encode(s.encode("utf-8")).decode()
            self.proc.stdin.write(f"{b64(path)} {b64(text)}\n")
            self.proc.stdin.flush()
            if self.proc.stdout.readline().strip() != "ok":
                raise RuntimeError("the voice helper failed")
            with wave.open(path) as w:
                rate, width, channels = w.getframerate(), w.getsampwidth(), w.getnchannels()
                raw = w.readframes(w.getnframes())
            if width != 2:
                raise RuntimeError(f"unexpected WAV format ({width * 8}-bit)")
            samples = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
            if channels > 1:
                samples = samples.reshape(-1, channels).mean(axis=1)
            return samples, rate
        finally:
            try:
                os.remove(path)
            except OSError:
                pass


class Speaker:
    """Turns text into a Clip in the picked voice. Used from one background thread only."""

    def __init__(self) -> None:
        self._kokoro: _Kokoro | None = None
        self._studio = _Studio()
        self._windows = _Windows()
        self._broken = False          # Kokoro couldn't start: don't keep trying
        self.resting = False          # the studio voice gave its memory back, until he's spoken to

    def rest(self) -> None:
        """You're in a game, or away: give the graphics memory back. Being asked something ends it."""
        self.resting = True
        self._studio.close()

    def warm_up(self, voice: str = "") -> None:
        """Load the picked voice's engine now, so his first sentence isn't slow."""
        voice = voice or choice.voice
        if voice in STUDIO:
            self._studio.start()
        elif choice.voice not in STUDIO:
            self._studio.close()
        if voice in KOKORO and self._kokoro is None and not self._broken:
            try:
                self._kokoro = _Kokoro()
            except Exception as e:
                self._broken = True
                print(f"voice: using Windows' voice instead: {e}", flush=True)

    def make(self, text: str, voice: str = "", pitch: float = 0.0, wait: bool = True) -> Clip | None:
        """wait=False: if the voice is still loading, give up (None) instead of waiting for it."""
        voice, pitch = voice or choice.voice, pitch or choice.pitch
        if self.resting and voice in STUDIO and not wait:
            return None                          # small talk isn't worth 5 GB in the middle of a game
        self.resting = False
        self.warm_up(voice)
        if voice in STUDIO:
            if not wait and not self._studio.ready.is_set():
                return None
            self._studio.ready.wait(200)
            if self._studio.line is not None:
                try:
                    return Clip(*self._studio.make(text, voice, 1.0), pitch)
                except Exception as e:
                    print(f"voice: {e}", flush=True)
                    self._studio.close()         # the next sentence starts it again
                    self._studio.failed += 1
            voice = config.VOICE if config.VOICE in KOKORO else KOKORO[0]
            self.warm_up(voice)
        if voice in KOKORO:
            if self._kokoro is not None:
                # Raising the pitch also speeds him up, so make it slower first to cancel that out.
                return Clip(*self._kokoro.make(text, voice, config.VOICE_SPEED / pitch), pitch)
            voice = WINDOWS[0]
        return Clip(*self._windows.make(text, voice, 1.0), pitch)

    def close(self) -> None:
        self._studio.close()
        self._windows.close()


class Voice(QObject):
    ready = Signal(int, object)   # (job number, Clip) or (job number, None) if the voice failed

    def __init__(self) -> None:
        super().__init__()
        self._jobs: queue.Queue = queue.Queue()
        self._skip_before = 0
        threading.Thread(target=self._work, daemon=True).start()

    def prepare(self, job: int, text: str, wait: bool = True) -> None:
        """Turn text into sound in the background. ready(job, clip) fires when it's done.
        wait=False: small talk. If his voice is still loading, he just shows the words."""
        self._jobs.put((job, text, wait))

    def warm_up(self) -> None:
        """The voice changed: get it ready."""
        self._jobs.put((-1, "", False))

    def rest(self) -> None:
        """Let go of the graphics memory for now."""
        self._jobs.put((-2, "", False))

    def forget(self, before_job: int) -> None:
        """Don't bother making sound for jobs older than this (he was interrupted)."""
        self._skip_before = before_job

    def _work(self) -> None:
        speaker = Speaker()
        speaker.warm_up()
        while True:
            job, text, wait = self._jobs.get()
            if job == -1:
                speaker.resting = False
                speaker.warm_up()
                continue
            if job == -2:
                speaker.rest()
                continue
            if job < self._skip_before:
                continue
            clip = None
            words = speakable(text)
            if words:
                try:
                    clip = speaker.make(words, wait=wait)
                except Exception as e:
                    print(f"voice: {e}", flush=True)
            self.ready.emit(job, clip)

    def play(self, clip: Clip) -> None:
        mixer.play(clip.samples, "voice")

    def stop(self) -> None:
        mixer.stop("voice")
