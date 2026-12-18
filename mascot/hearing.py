"""His ears: record the microphone and turn speech into text.

Speech-to-text is Whisper (the faster-whisper library), running on this PC,
so no audio leaves it. While you talk he re-reads the whole recording about
twice a second, which gives the live transcript. When you go quiet he reads
it once more, carefully, for the final text.

The microphone hands us sound in small blocks on its own thread. The heavy
Whisper work runs on another thread, so the animation never stutters. Results
reach the window through Qt signals, which are safe to send between threads.
"""
from __future__ import annotations

import os
import threading
import time
from collections import deque

import numpy as np
from PySide6.QtCore import QObject, Signal

from . import config

# On near-silence Whisper sometimes "hears" one of these. Alone, they count as nothing.
GHOSTS = {"", "you", "thank you", "thanks", "thank you very much", "thanks for watching", "bye", "so", "okay"}

RATE = 16000     # Whisper wants 16,000 samples per second, mono
BLOCK = 1600     # so each block from the mic is 0.1 seconds


def _find_mic() -> int | None:
    """The microphone named in config.MIC_NAME, or None for Windows' default."""
    if not config.MIC_NAME:
        return None
    import sounddevice as sd
    for i, dev in enumerate(sd.query_devices()):
        if dev["max_input_channels"] > 0 and config.MIC_NAME.lower() in dev["name"].lower():
            return i
    return None


class Ears(QObject):
    level = Signal(float)     # how loud the mic is, 0..1, ten times a second
    partial = Signal(str)     # the words so far, while you talk
    final = Signal(str)       # everything you said ("" if he heard nothing)
    failed = Signal(str)      # something went wrong, in words he can say
    interrupted = Signal()    # (watch mode) you started talking while he was

    def __init__(self) -> None:
        super().__init__()
        self.listening = False
        self._model = None
        self._model_lock = threading.Lock()
        self._stream = None
        self._chunks: list[np.ndarray] = []
        self._lock = threading.Lock()
        self._session = 0              # goes up each time; old threads see it changed and quit
        self._finish = threading.Event()
        self._give_up = config.GIVE_UP_AFTER
        self._watch: float | None = None   # watch mode: the loudness that counts as you speaking
        self.watch_peak = 0.0              # the loudest the mic got while watching
        self._recent: deque = deque(maxlen=8)   # the last 0.8 s, so your first words aren't lost
        self._reset()

    def _reset(self) -> None:
        self._elapsed = 0.0            # seconds recorded
        self._noise = 0.0              # background loudness, measured as we go
        self._loud_run = 0             # loud blocks in a row
        self._speech = False           # has he heard you start talking?
        self._quiet = 0.0              # seconds of quiet since you last spoke

    # ---------- the Whisper model ----------

    def warm_up(self) -> None:
        """Load Whisper in the background at start-up, so the first click is quick."""
        threading.Thread(target=self._load_quietly, daemon=True).start()

    def _load_quietly(self) -> None:
        try:
            self._get_model()
        except Exception:
            pass   # reported properly the first time he actually listens

    def _get_model(self):
        with self._model_lock:
            if self._model is None:
                from faster_whisper import WhisperModel   # slow import, so only when needed
                # The first time, this downloads the model (~140 MB for base.en) from Hugging Face.
                self._model = WhisperModel(config.WHISPER_MODEL, device="cpu", compute_type="int8",
                                           cpu_threads=min(8, os.cpu_count() or 4))
            return self._model

    def transcribe(self, audio: np.ndarray, careful: bool = True) -> str:
        segments, _info = self._get_model().transcribe(
            audio, language="en", beam_size=5 if careful else 1, without_timestamps=True,
            condition_on_previous_text=False, vad_filter=False)
        text = " ".join(s.text.strip() for s in segments).strip()
        return "" if text.lower().strip(" .!?,") in GHOSTS else text

    # ---------- listening ----------

    def start(self, give_up: float | None = None, watch_level: float | None = None) -> None:
        """Open the mic. Normally: record until you stop talking, then give the text.
        With watch_level: record nothing, just wait until the mic is louder than that for
        0.3 s (you, talking over him), say so with `interrupted`, then carry on as normal."""
        if self.listening:
            return
        import sounddevice as sd
        self._give_up = give_up or config.GIVE_UP_AFTER
        self._watch = watch_level
        self.watch_peak = 0.0
        self._recent.clear()
        self._session += 1
        self._finish.clear()
        self._reset()
        with self._lock:
            self._chunks = []
        try:
            self._stream = sd.InputStream(device=_find_mic(), samplerate=RATE, channels=1, dtype="float32",
                                          blocksize=BLOCK, callback=self._on_audio)
            self._stream.start()
        except Exception as e:
            self._stream = None
            self.failed.emit(f"I can't open the microphone. ({e})")
            return
        self.listening = True
        if watch_level is None:
            threading.Thread(target=self._work, args=(self._session,), daemon=True).start()

    def stop(self) -> None:
        """You're done talking: stop now and give the final text."""
        self._finish.set()

    def cancel(self) -> None:
        """Stop and throw the recording away."""
        self._session += 1
        self._close()

    def _close(self) -> None:
        self.listening = False
        stream, self._stream = self._stream, None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass

    def _on_audio(self, data, frames, time_info, status) -> None:
        """Runs on the sound card's thread every 0.1 s. Keep it quick."""
        block = data[:, 0].copy()
        rms = float(np.sqrt(np.mean(block * block)))
        if self._watch is not None:                   # watch mode: only waiting for you to speak up
            self._recent.append(block)
            self.watch_peak = max(self.watch_peak, rms)
            self._loud_run = self._loud_run + 1 if rms > self._watch else 0
            if self._loud_run >= 3:                   # 0.3 s louder than his own voice: that's you
                with self._lock:
                    self._chunks = list(self._recent)
                self._watch = None
                self._speech = True
                self._quiet = 0.0
                self._elapsed = 1.0
                self.interrupted.emit()
                threading.Thread(target=self._work, args=(self._session,), daemon=True).start()
            return
        with self._lock:
            self._chunks.append(block)
        dt = len(block) / RATE
        self._elapsed += dt
        if self._elapsed <= 0.3:                      # the first moment: learn the room's background noise
            self._noise = max(self._noise, rms)
        threshold = max(0.008, self._noise * 2.5)
        if rms > threshold:
            self._loud_run += 1
            self._quiet = 0.0
            if self._loud_run >= 2:                   # 0.2 s of sound in a row = you're talking
                self._speech = True
        else:
            self._loud_run = 0
            self._quiet += dt
            self._noise = self._noise * 0.97 + rms * 0.03
        self.level.emit(min(1.0, (rms / 0.12) ** 0.7))

    def _audio(self) -> np.ndarray:
        with self._lock:
            return np.concatenate(self._chunks) if self._chunks else np.zeros(0, np.float32)

    def _work(self, session: int) -> None:
        """Runs on its own thread: live transcripts while you talk, then the final one."""
        last_len = 0
        last_at = 0.0
        try:
            while session == self._session:
                time.sleep(0.05)
                if (self._finish.is_set()
                        or (self._speech and self._quiet >= config.SILENCE_TO_STOP)
                        or (not self._speech and self._elapsed >= self._give_up)
                        or self._elapsed >= config.MAX_LISTEN):
                    break
                if self._speech and time.monotonic() - last_at > 0.5:
                    audio = self._audio()
                    if len(audio) > last_len + RATE // 4:      # at least 0.25 s of new sound
                        text = self.transcribe(audio, careful=False)
                        if session != self._session:
                            return
                        if text:
                            self.partial.emit(text)
                        last_len = len(audio)
                        last_at = time.monotonic()
            if session != self._session:
                return
            self._close()
            text = self.transcribe(self._audio(), careful=True) if self._speech else ""
            if session == self._session:
                self.final.emit(text)
        except Exception as e:
            self._close()
            if session == self._session:
                self.failed.emit(f"My ears aren't working. ({e})")
