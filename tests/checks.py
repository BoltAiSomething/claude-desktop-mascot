r"""Lip sync, petting, and how hard the computer works. About 45 seconds, silent.

    .venv\Scripts\python.exe tests\checks.py

Plays him a pretend sentence (8 beeps with a pause in the middle) and checks his mouth opens on
each one, shuts in the pause and never jumps; pets him and checks the speakers open without holding up a frame;
and measures frames a second and processor use standing still, talking and being carried.
"""
import math
import time
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))    # so "import mascot" works from anywhere

import numpy as np
from PySide6.QtCore import QPointF, QTimer
from PySide6.QtWidgets import QApplication

app = QApplication(sys.argv)
from mascot import characters, voice
from mascot.sounds import mixer
import mascot.window as W

w = W.MascotWindow(characters.CHARACTERS["claude"], test_mode=True)
w.wander = False
w.show()
ok = []


def check(name, good, detail=""):
    ok.append(good)
    print(("PASS " if good else "FAIL ") + name + ("  " + str(detail) if detail else ""), flush=True)


# A pretend sentence: 8 syllables of 150 ms with 70 ms gaps, a 350 ms pause after the fourth.
rate, parts, marks, t = 24000, [], [], 0.0
for k in range(8):
    n = int(rate * 0.15)
    tone = np.sin(2 * np.pi * 180 * np.arange(n) / rate) * np.hanning(n) ** 0.5 * (0.6 + 0.4 * (k % 3 == 0))
    parts.append(tone)
    marks.append((t, t + 0.15))
    gap = 0.35 if k == 3 else 0.07
    parts.append(np.zeros(int(rate * gap)))
    t += 0.15 + gap
clip = voice.Clip(np.concatenate(parts).astype(np.float32), rate)

trace, ticks = [], [0]
real_step = w.rig.step


def step(dt, win):
    ticks[0] += 1
    if w.clip is clip:
        trace.append((w.clip_t, w.mouth))
    real_step(dt, win)


w.rig.step = step
cpu = {}


def measure(name, seconds, then):
    c0, t0, n0 = time.process_time(), time.perf_counter(), ticks[0]

    def done():
        wall = time.perf_counter() - t0
        cpu[name] = (100 * (time.process_time() - c0) / wall, (ticks[0] - n0) / wall)
        print(f"     {name}: {cpu[name][0]:.1f}% of one processor core, {cpu[name][1]:.0f} frames a second", flush=True)
        then()
    QTimer.singleShot(int(seconds * 1000), done)


def start():
    talk()


def talk():
    w.text, w.shown, w.bubble_alpha, w.hold = "Roll for initiative, you fool.", 99.0, 1.0, 9.0
    w._voice_playing = lambda: True
    w.clip, w.clip_t = clip, 0.0
    measure("talking", clip.duration + 0.3, talked)


def talked():
    w.clip, w.text = None, ""
    del w._voice_playing
    lead = 0.04 - mixer.latency
    at = lambda a, b: [m for tt, m in trace if a <= tt + lead <= b]
    peaks = [max(at(a, b) or [0]) for a, b in marks]
    check("his mouth opens on every syllable", min(peaks) > 0.3, [round(p, 2) for p in peaks])
    pause = at(marks[3][1] + 0.2, marks[4][0] - 0.03)
    check("it shuts in the pause", pause and max(pause) < 0.08, f"widest {max(pause or [9]):.2f}")
    between = at(marks[0][1] + 0.02, marks[1][0])
    check("between quick syllables it only half closes (no flapping)", between and 0.03 < min(between) < peaks[0], f"{min(between or [9]):.2f}")
    jump = max(abs(b[1] - a[1]) for a, b in zip(trace, trace[1:]))
    check("no pops: it never jumps far in one frame", jump < 0.27, f"biggest step {jump:.2f} of fully open, over {len(trace)} frames")
    pet()


def pet():
    mixer.volume = 0.0005                 # far too quiet to hear, but not "off"
    t0 = time.perf_counter()
    w.poke()
    w._tick()
    took = 1000 * (time.perf_counter() - t0)
    check("the frame after a pet isn't held up", took < 100, f"{took:.0f} ms")
    waited = time.perf_counter()

    def petted():
        if mixer.latency <= 0 and time.perf_counter() - waited < 2.0:    # the first time takes a moment
            QTimer.singleShot(50, petted)
            return
        check("the squeak opened the speakers, off to the side", mixer.latency > 0,
              f"delay to the speakers {1000 * mixer.latency:.0f} ms, after {time.perf_counter() - waited:.2f} s")
        mixer.volume = 0.0
        measure("standing still", 4, carry)
    QTimer.singleShot(200, petted)


def carry():
    w.hand_test = QPointF(w.x_pos + W.MID_X, w.y_pos + W.GROUND - 100)
    w._grab(QPointF(W.MID_X, W.GROUND - 100))
    x0, y0, t0 = w.hand_test.x() - 500, w.hand_test.y() - 400, time.perf_counter()

    def move():
        if w.mode != "drag":
            return
        tt = time.perf_counter() - t0
        w.hand_test = QPointF(x0 + 250 * math.sin(tt * 4), y0 + 60 * math.sin(tt * 2.3))
        QTimer.singleShot(3, move)
    move()
    measure("being carried and swung", 4, finish)


def finish():
    w.let_go_of_him()
    print(f"screen refresh {w.screen().refreshRate():.0f} Hz, fast frame every {w.fast_ms} ms", flush=True)
    import os
    check("standing still is cheap", cpu["standing still"][0] < 18, f"{cpu['standing still'][0]:.0f}% of one of {os.cpu_count()} cores")
    check("carrying runs at the screen's speed", cpu["being carried and swung"][1] > 0.8 * min(160, 1000 / w.fast_ms), f"{cpu['being carried and swung'][1]:.0f} fps")
    check("...without hogging a processor core", cpu["being carried and swung"][0] < 55)
    print(f"{sum(ok)} of {len(ok)} checks passed", flush=True)
    app.quit()


QTimer.singleShot(17000, start)
QTimer.singleShot(60000, lambda: (print("TIMEOUT"), app.quit()))
app.exec()
