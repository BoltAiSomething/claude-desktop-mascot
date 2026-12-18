"""His sound effects, and the mixer that plays every sound he makes.

Most effects aren't sound files: each one is a short wave built with maths
(a tone that slides in pitch and fades out). A few are real recordings from
the sounds folder (see its CREDITS.md). The mixer adds together whatever is
playing right now, so a "boing" can play over his voice.

The speakers are only held open while something is playing. An audio stream
left open all day would stop Windows from going to sleep.
"""
from __future__ import annotations

import threading
import time

import numpy as np

from . import config

RATE = 44100   # samples per second for everything the mixer plays


def _tone(f0: float, f1: float, dur: float, vol: float = 0.5, decay: float = 5.0, wobble: float = 0.0) -> np.ndarray:
    """A tone sliding from f0 to f1 Hz that fades out. wobble adds a cartoon vibrato."""
    n = int(RATE * dur)
    t = np.arange(n) / RATE
    freq = np.linspace(f0, f1, n)
    if wobble:
        freq = freq * (1 + wobble * np.sin(2 * np.pi * 28 * t))
    phase = 2 * np.pi * np.cumsum(freq) / RATE
    wave = np.sin(phase) + 0.25 * np.sin(2 * phase)          # a little second harmonic: rounder
    env = np.exp(-decay * t / dur) * np.minimum(1.0, t / 0.006)   # 6 ms fade-in avoids a click
    env *= np.minimum(1.0, (dur - t) / 0.01)
    return (wave * env * vol).astype(np.float32)


def _join(*parts: np.ndarray) -> np.ndarray:
    return np.concatenate(parts)


def _gap(dur: float) -> np.ndarray:
    return np.zeros(int(RATE * dur), np.float32)


def _noise(dur: float, vol: float) -> np.ndarray:
    n = int(RATE * dur)
    rng = np.random.default_rng(7)
    t = np.arange(n) / RATE
    return (rng.uniform(-1, 1, n) * np.exp(-9 * t / dur) * vol).astype(np.float32)


def _breath(dur: float, vol: float) -> np.ndarray:
    """Soft airy noise that swells and fades: a hiss, a puff of smoke."""
    n = int(RATE * dur)
    x = np.random.default_rng(3).uniform(-1, 1, n)
    x = np.convolve(x, np.ones(5) / 5, "same")
    return (x * np.sin(np.pi * np.linspace(0, 1, n) ** 0.6) * vol).astype(np.float32)






def _over(under: np.ndarray, top: np.ndarray, at: float) -> np.ndarray:
    """Two sounds at once: `top` starts `at` seconds into `under`."""
    start = int(RATE * at)
    out = np.zeros(max(len(under), start + len(top)), np.float32)
    out[: len(under)] += under
    out[start: start + len(top)] += top
    return out


def _recording(name: str, loudness: float = 0.16) -> np.ndarray | None:
    """A real recording from the sounds folder, tuned for small speakers. None: it can't be read."""
    try:
        import av
        with av.open(str(config.REPO / "sounds" / name)) as box:
            fix = av.AudioResampler(format="flt", layout="mono", rate=RATE)
            x = np.concatenate([part.to_ndarray()[0] for frame in box.decode(audio=0) for part in fix.resample(frame)])
    except Exception as e:
        print(f"sound: can't read {name} ({e})", flush=True)
        return None
    # Most small speakers can't play much below 45 Hz, so what you hear of a low rumble is its
    # overtones. Turn the part nobody hears down and the overtones up. Doing it on the whole
    # recording at once keeps a loop seamless.
    spectrum = np.fft.rfft(x)
    hz = np.fft.rfftfreq(len(x), 1 / RATE)
    gain_db = np.interp(hz, [0, 18, 30, 45, 100, 400, 2000, 6000], [-40, -22, -10, 0, 6, 9, 9, 0])
    x = np.fft.irfft(spectrum * 10 ** (gain_db / 20), len(x))
    x *= loudness / max(1e-6, float(np.sqrt((x * x).mean())))
    return np.tanh(x * 1.5).astype(np.float32) / 1.5          # soft limit: no harsh clipping


def _build() -> dict[str, np.ndarray]:
    return {
        "listen": _join(_tone(660, 660, 0.07, 0.4), _tone(990, 990, 0.11, 0.4)),       # "I'm listening": up
        "heard": _join(_tone(880, 880, 0.07, 0.35), _tone(587, 587, 0.11, 0.35)),      # "got it": down
        "pop": _tone(900, 1500, 0.07, 0.35, decay=6),                                  # bubble pops in
        "boing": _tone(240, 620, 0.22, 0.4, decay=3, wobble=0.06),                     # jump
        "thud": _tone(130, 55, 0.14, 0.6, decay=6),                                    # landing
        "slam": _over(_over(_tone(105, 34, 0.32, 0.95, decay=5), _noise(0.1, 0.55), 0.0), _breath(0.4, 0.12), 0.05),    # hits the floor like a brick
        "bonk": _tone(300, 120, 0.1, 0.5, decay=7),                                    # hits a wall
        "squeak": _join(_tone(1100, 1500, 0.06, 0.3), _tone(1500, 1250, 0.07, 0.3)),   # petted
        "wake": _tone(600, 1250, 0.12, 0.35, decay=3),                                 # "!"
        "shutter": _join(_noise(0.035, 0.5), _gap(0.03), _noise(0.05, 0.4)),           # looks at the screen
        "search": _join(_tone(784, 784, 0.05, 0.25), _gap(0.03), _tone(1047, 1047, 0.05, 0.25),
                        _gap(0.03), _tone(1319, 1319, 0.08, 0.25)),                    # looking something up
        "yawn": _tone(520, 300, 0.5, 0.2, decay=2),
        "poof": _breath(0.35, 0.3),                                                    # switching character
        "doom": _join(_tone(196, 196, 0.2, 0.45, decay=2), _tone(185, 185, 0.2, 0.45, decay=2),
                      _tone(147, 139, 0.55, 0.5, decay=3)),
        "whee": _tone(500, 1100, 0.3, 0.25, decay=2, wobble=0.03),                     # thrown
    }


class Mixer:
    """Plays any number of sounds at once through one output stream."""

    # Sounds that go round and round while on, for skins: name: (recording in sounds/, the made-up sound to
    # fall back on). A recording needs a free licence, credited in sounds/CREDITS.md.
    LOOPS: dict[str, tuple[str, str]] = {}

    def __init__(self) -> None:
        self.volume = 1.0          # 0 = muted (the self-test uses this)
        self._warmed: set[str] = set()
        self.latency = 0.0         # seconds between handing sound to Windows and hearing it
        self._voices: list[list] = []   # each: [samples, position, tag]
        self._loops: dict[str, list] = {}   # name: [samples, position, loudness now, loudness wanted, fade time]
        self._lock = threading.Lock()
        self._stream = None
        self._opening = False      # the speakers are being opened, off to the side
        self._done = True          # the stream has nothing left to play and is shutting itself
        self._began: dict[str, float] = {}   # tag: when the speakers started on the newest sound with it
        self._idle = 0.0
        self._sfx: dict[str, np.ndarray] | None = None

    def sfx(self, name: str) -> None:
        if self._sfx is None:
            self._sfx = _build()
        self.play(self._sfx[name] * config.SOUND_VOLUME, "sfx")

    def play(self, samples: np.ndarray, tag: str = "") -> None:
        self._began.pop(tag, None)
        if self.volume <= 0 or len(samples) == 0:
            return
        with self._lock:
            self._voices.append([samples, 0, tag])
            self._open()

    def since(self, tag: str) -> float | None:
        """Seconds since the speakers started on the newest sound with this tag. None: not yet
        (they are still opening), or sound is off. His mouth keeps time with this."""
        began = self._began.get(tag)
        return None if began is None else time.perf_counter() - began

    def loop(self, name: str, on: bool, fade: float = 0.5) -> None:
        """A sound that goes round and round (one of LOOPS) while `on`, fading in and out."""
        with self._lock:
            playing = self._loops.get(name)
            if playing is not None:
                playing[3], playing[4] = (1.0 if on else 0.0), max(0.05, fade)
                return
        if not on or self.volume <= 0:
            return
        if self._sfx is None:
            self._sfx = _build()
        key = name + " loop"
        if key not in self._sfx:
            file, spare = self.LOOPS[name]
            sound = _recording(file)
            self._sfx[key] = sound if sound is not None else self._sfx[spare]
        samples = self._sfx[key] * config.SOUND_VOLUME
        with self._lock:
            start = int(np.random.default_rng().integers(0, len(samples)))
            self._loops[name] = [samples, start, 0.0, 1.0, max(0.05, fade)]
            self._open()

    def warm(self, name: str) -> None:
        """Get a loop's recording ready ahead of time, off to the side, so the first time it's
        wanted nothing stalls (reading and re-balancing a recording takes about half a second)."""
        def load() -> None:
            if self._sfx is None:
                self._sfx = _build()
            if name + " loop" not in self._sfx:
                file, spare = self.LOOPS[name]
                sound = _recording(file)
                self._sfx[name + " loop"] = sound if sound is not None else self._sfx[spare]

        if name not in self._warmed:
            self._warmed.add(name)
            threading.Thread(target=load, daemon=True).start()

    def _open(self) -> None:
        """Take hold of the speakers, if we haven't. Call with the lock held.
        Opening them takes Windows up to a third of a second. Done here it froze him for that
        long each time a sound broke a silence, so it happens off to the side: what's waiting
        to be played starts the moment they're open."""
        self._idle = 0.0
        if self._opening or not self._done:
            return
        self._opening = True
        threading.Thread(target=self._open_now, daemon=True).start()

    def _open_now(self) -> None:
        import sounddevice as sd
        try:
            if self._stream is not None:
                self._stream.close()
            self._done = False
            stream = sd.OutputStream(samplerate=RATE, channels=1, dtype="float32", blocksize=1024, callback=self._fill)
            stream.start()
            latency = float(stream.latency or 0.0)
        except Exception as e:
            with self._lock:
                self._stream, self._opening, self._done = None, False, True
                self._voices.clear()
                self._loops.clear()
            print(f"sound: can't open the speakers ({e})", flush=True)
            return
        with self._lock:
            self._stream, self.latency, self._opening = stream, latency, False

    def stop(self, tag: str) -> None:
        self._began.pop(tag, None)
        with self._lock:
            self._voices = [v for v in self._voices if v[2] != tag]

    def _fill(self, out, frames, time_info, status) -> None:
        """The sound card calls this every ~23 ms and we fill in the next slice of sound."""
        import sounddevice as sd
        mix = np.zeros(frames, np.float32)
        with self._lock:
            for v in self._voices:
                if v[1] == 0 and v[2]:
                    self._began[v[2]] = time.perf_counter()
                part = v[0][v[1]: v[1] + frames]
                mix[: len(part)] += part
                v[1] += frames
            self._voices = [v for v in self._voices if v[1] < len(v[0])]
            for name, loop in list(self._loops.items()):
                samples, pos, now, want, fade = loop
                step = frames / RATE / fade
                then = min(want, now + step) if want > now else max(want, now - step)
                mix += samples.take(np.arange(pos, pos + frames), mode="wrap") * np.linspace(now, then, frames, dtype=np.float32)
                loop[1], loop[2] = (pos + frames) % len(samples), then
                if then <= 0.0 and want <= 0.0:
                    del self._loops[name]
            if self._voices or self._loops:
                self._idle = 0.0
            else:
                self._idle += frames / RATE
                self._done = self._idle > 0.6
            done = self._done
        out[:, 0] = np.clip(mix * self.volume, -1.0, 1.0)
        if done:
            raise sd.CallbackStop    # nothing to play: let go of the speakers


mixer = Mixer()
