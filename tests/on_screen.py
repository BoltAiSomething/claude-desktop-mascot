r"""On the real screen: does he stay in front of other apps, stand on windows, ride them, fall off
them, and hang from the spot he's grabbed by?

    .venv\Scripts\python.exe tests\on_screen.py claude SCREENSHOT_FOLDER

It opens a few plain windows of its own (tests/helper_window.py, a separate program, so they count
as "another app"), moves a pretend hand, and prints PASS or FAIL for each check. About 40 seconds.
Silent. Don't use the computer while it runs: clicking another window can bury the test windows.
"""
import math
import subprocess
import time
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))    # so "import mascot" works from anywhere

from PySide6.QtCore import QPointF, Qt, QTimer, QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

app = QApplication(sys.argv)
from mascot import characters, desk
import mascot.window as W

who, out = sys.argv[1], Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
helper = subprocess.Popen([sys.executable, str(Path(__file__).with_name("helper_window.py"))], stdin=subprocess.PIPE, text=True)


def tell(text):
    helper.stdin.write(text + "\n")
    helper.stdin.flush()


w = W.MascotWindow(characters.CHARACTERS[who], test_mode=True)
w.wander = False
w.show()
G, M = W.GROUND, W.MID_X
area = w._area()
bottom = area.y() + area.height()
right = area.x() + area.width()
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS " if ok else "FAIL ") + name + ("  " + str(detail) if detail else ""), flush=True)


def covered():
    """Is one of the test's own windows stacked above him, over his body? (Only those: a second
    copy of him may be running in the same corner, and he's meant to leave that one alone.)"""
    import ctypes
    x, y = w._feet()
    h = int(w.winId())
    above = desk._user.GetWindow(h, 3)
    title = ctypes.create_unicode_buffer(40)
    while above:
        desk._user.GetWindowTextW(above, title, 40)
        if desk._real(above) and title.value.startswith("mascot test window"):
            b = desk._box(above)
            if b and b[0] < x + 40 and b[2] > x - 40 and b[1] < y and b[3] > y - 90:
                return True
        above = desk._user.GetWindow(above, 3)
    return False


def top_of(win):
    """The top edge Windows reports nearest to where the test put the window."""
    near = [l.y for l in w.ledges if abs(l.y - win["y"]) < 45 and l.left < win["x"] + win["w"] and l.right > win["x"]]
    return min(near, key=lambda y: abs(y - win["y"])) if near else None


def shot(name):
    w._shot(out / f"{name}.png")


def grab_point_error():
    """How far the spot he's held by is from the pretend hand, in pixels."""
    t = math.radians(w.tumble.value)
    gx, gy = w.grab.x(), w.grab.y()
    px = w.x_pos + M + gx * math.cos(t) - gy * math.sin(t)
    py = w.y_pos + G - w.skin.MIDDLE + gx * math.sin(t) + gy * math.cos(t)
    return math.hypot(px - w.hand_test.x(), py - w.hand_test.y())


state = {}
hx, hy = right - 620, bottom - 520          # where the carrying happens


def hand_path(t):
    """The pretend hand: lift, sweep left and right twice, stop dead, then hold still."""
    if t < 0.4:
        return hx, hy + 200 * (1 - t / 0.4)
    if t < 2.0:
        return hx + 260 * math.sin((t - 0.4) * 5.2), hy
    return hx + 260 * math.sin(1.6 * 5.2), hy


def start_carry(local, key):
    """Press the mouse on him at `local` and start moving: the real mouse handlers run."""
    feet = w._feet()
    w.hand_test = QPointF(w.x_pos + local.x(), w.y_pos + local.y())
    for s in state.values():
        if isinstance(s, dict):
            s["live"] = False
    state[key] = dict(t0=time.perf_counter(), err=0.0, swing=0.0, live=True)
    QTest.mousePress(w, Qt.LeftButton, Qt.NoModifier, local.toPoint())
    QTest.mouseMove(w, local.toPoint() + QPoint(9, 0))        # more than 6 px: it's a drag now
    check(f"{key}: picking him up starts a carry", w.mode == "drag", w.mode)

    def follow():
        if w.mode != "drag":
            return
        t = time.perf_counter() - state[key]["t0"]
        x, y = hand_path(t)
        w.hand_test = QPointF(x, y)
        QTimer.singleShot(4, follow)
    follow()


real_drag = w._drag


def watched_drag(dt):
    real_drag(dt)
    for s in state.values():
        if isinstance(s, dict) and "err" in s and s.get("live"):
            s["err"] = max(s["err"], grab_point_error())
            s["swing"] = max(s["swing"], abs((w.tumble.value + 180) % 360 - 180))


w._drag = watched_drag


steps = []


def step(wait, fn):
    steps.append((wait, fn))


# ---- 1. staying on top
def top_1():
    x, y = w._feet()
    w.test_top_off = True
    tell(f"show cover {int(x - 170)} {int(y - 250)} 340 300 top")
step(lambda: not w.entering and not w.text, top_1)
step(900, lambda: (check("an always-on-top app covers him when the fix is off (the bug)", covered()), shot("1a-covered")))
step(50, lambda: setattr(w, "test_top_off", False))
step(900, lambda: (check("with the fix he is back in front within a second", not covered()), shot("1b-on-top")))
step(50, lambda: tell("close cover"))

# ---- 2. hop onto a window, ride it, fall off when it closes
A = dict(x=right - 900, y=bottom - 560, w=520, h=300)
step(400, lambda: tell(f"show A {A['x']} {A['y']} {A['w']} {A['h']} top"))
def hop():
    A["top"] = top_of(A)
    check("he can see the window's top edge", A["top"] is not None, [round(l.y) for l in w.ledges])
    check("hop_up starts a leap", w.hop_up(), w.mode)
step(900, hop)
step(250, lambda: shot("2a-crouch"))
step(lambda: w.mode == "fall", lambda: QTimer.singleShot(220, lambda: shot("2b-leaping")))
def landed():
    x, y = w._feet()
    check("he lands standing on the window", bool(w.perch) and abs(y - A["top"]) < 1.5, f"feet y {y:.1f}, window top {A['top']}")
    check("...inside its width", A["x"] <= x <= A["x"] + A["w"], round(x))
    shot("2c-on-window")
step(lambda: w.mode == "idle" and (w.perch or w._feet()[1] > bottom - 2), landed)
def drag_window():
    state["x0"] = w._feet()[0]
    for i in range(1, 21):
        QTimer.singleShot(i * 25, lambda i=i: tell(f"move A {A['x'] + i * 9} {A['y'] - i * 4}"))
step(900, drag_window)
step(300, lambda: shot("2d-riding"))
def rode():
    x, y = w._feet()
    check("the window is dragged and he rides along", bool(w.perch) and abs(x - state["x0"] - 180) < 6 and abs(y - desk.rect(w.perch)[1]) < 1.5 and y < A["top"] - 40,
          f"moved {x - state['x0']:.0f} of 180 across, feet y {y:.1f}, window top now {desk.rect(w.perch)[1]:.0f} (was {A['top']:.0f})")
step(700, rode)
def stroll():
    w.walk_to(w.x_pos + 2000)             # asks for far too far: the window's edge must stop him
step(100, stroll)
def strolled():
    x, _ = w._feet()
    box = w.perch_box
    check("walking stops at the window's edge", bool(w.perch) and box[0] < x < box[2], f"feet {x:.0f}, window {box[0]:.0f}..{box[2]:.0f}")
    shot("2e-at-edge")
step(lambda: w.mode == "idle", strolled)
step(200, lambda: tell("close A"))
step(300, lambda: shot("2f-falling"))
step(lambda: w.mode == "idle" and not w.perch,
     lambda: check("the window closes and he drops to the ground", abs(w._feet()[1] - bottom) < 1.5, f"feet y {w._feet()[1]:.1f}, ground {bottom}"))

# ---- 3. dropped above a window, he lands on it; then hops down
B = dict(x=right - 1250, y=bottom - 430, w=460, h=260)
step(lambda: not w.text, lambda: tell(f"show B {B['x']} {B['y']} {B['w']} {B['h']} top"))
def drop():
    B["top"] = top_of(B)
    w.x_pos, w.y_pos = B["x"] + 200 - M, B["y"] - 260 - G
    w.throw(0, 0)
step(700, drop)
step(lambda: w.mode == "idle", lambda: (check("dropped above a window, he lands on it", bool(w.perch) and B["top"] is not None and abs(w._feet()[1] - B["top"]) < 1.5,
                                              f"feet y {w._feet()[1]:.1f}, top {B['top']}"), shot("3a-dropped-on")))
step(lambda: not w.text, lambda: w.hop_down())
step(lambda: w.mode == "idle" and not w.perch,
     lambda: (check("hop down puts him on the ground", abs(w._feet()[1] - bottom) < 1.5), tell("close B")))

# ---- 4. carried by the head: he hangs from that spot and swings
step(lambda: not w.text, lambda: start_carry(QPointF(M, G - w.rig.height + 8), "head"))
for i, ms in enumerate((520, 250, 250, 250, 250)):
    step(ms, lambda i=i: shot(f"4{'abcde'[i]}-carried-by-head"))
def head_done():
    s = state["head"]
    check("the spot he's held by stays under the hand", s["err"] < 2.0, f"worst {s['err']:.2f} px")
    check("he swings when the hand moves", s["swing"] > 20, f"up to {s['swing']:.0f} degrees")
step(1200, head_done)
step(900, lambda: (check("hand still: the swinging dies down and he hangs upright", abs(w.tumble.value) < 8 and abs(w.swing_v) < 0.8,
                         f"{w.tumble.value:.1f} deg, {w.swing_v:.2f} rad/s"), shot("4f-hanging-still")))
def let_go():
    QTest.mouseRelease(w, Qt.LeftButton)
    check("letting go drops him", w.mode == "fall", w.mode)
step(100, let_go)

# ---- 5. carried by a foot: he turns upside down
def by_foot():
    start_carry(QPointF(M + 14, G - 5), "foot")
step(lambda: w.mode == "idle" and not w.text, by_foot)
step(1500, lambda: shot("5a-carried-by-foot"))
def foot_done():
    turned = abs((w.tumble.value + 180) % 360 - 180)
    check("held by a foot he hangs upside down", turned > 155, f"turned {turned:.0f} degrees")
    check("...still pinned to the hand", state["foot"]["err"] < 2.0, f"worst {state['foot']['err']:.2f} px")
    shot("5b-upside-down")
step(2000, foot_done)
def throw_it():
    w.hand_v = QPointF(-1500.0, -900.0)   # as if the hand were flicking left and up
    QTest.mouseRelease(w, Qt.LeftButton)
    check("a flick throws him", w.mode == "fall" and w.vx < -1000, f"vx {w.vx:.0f}")
step(100, throw_it)
step(260, lambda: w._shot(out / "5c-thrown.png", big=True))
step(lambda: w.mode == "idle" and abs(w.tumble.value) < 2, lambda: (check("he ends up the right way up on the ground", abs(w._feet()[1] - bottom) < 1.5), shot("5d-landed")))

i = [0]
armed = [False]


def poll():
    if armed[0]:
        return
    if i[0] >= len(steps):
        tell("quit")
        print(f"{sum(results)} of {len(results)} checks passed", flush=True)
        app.quit()
        return
    wait, fn = steps[i[0]]

    def fire():
        fn()
        i[0] += 1
        armed[0] = False
    if callable(wait):
        if wait():
            armed[0] = True
            QTimer.singleShot(60, fire)
    else:
        armed[0] = True
        QTimer.singleShot(wait, fire)


timer = QTimer()
timer.timeout.connect(poll)
timer.start(20)
QTimer.singleShot(70000, lambda: (print("TIMEOUT at step", i[0], w.mode, flush=True), tell("quit"), app.quit()))
app.exec()
try:
    helper.wait(timeout=5)
except Exception:
    helper.kill()
