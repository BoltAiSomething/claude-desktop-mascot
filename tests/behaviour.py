r"""Does he still do everything he did? Nothing on screen, no sound, about half a minute.

    .venv\Scripts\python.exe tests\behaviour.py                    (the checks, with Chibi Claude)
    .venv\Scripts\python.exe tests\behaviour.py --against main     (and is he exactly as he is on main?)
    .venv\Scripts\python.exe tests\behaviour.py --who NAME         (another character)

It plays scenes with the real window, on a pretend clock (tests\pretend.py): clicks, drags, the whole
menu, a conversation, live mode, standing on windows, sleep, and time on his own.

--against is for tidying up: moving code around must change nothing. It plays the same scenes with the
code of another commit and compares every number he has in him after every tick, what he did (sounds,
voice, glow, menu) and pictures of him. It names the first scene, moment and value that differ.
"""
import dataclasses
import hashlib
import json
import os
import random
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, os.environ.get("MASCOT_CODE") or str(ROOT))     # MASCOT_CODE: play another copy of the program
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QContextMenuEvent, QImage, QMouseEvent, QRegion
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication(sys.argv[:1])
from mascot import brain, characters, desk, sounds, voice, voices
import mascot.window as W
from mascot.motion import Spring
import pretend
from pretend import Clock, Cursor, Desk, Menu, did, log

pretend.set_up(desk, brain, characters, voice, sounds, voices, app)
WHO = "claude"
SCENES: dict = {}
tape: list = []                     # [scene, seconds, hash of everything in him, now and then: the values and a picture]
results: list = []


def scene(run):
    SCENES[run.__name__] = run
    return run


def check(name, good, detail="") -> None:
    results.append(bool(good))
    if not os.environ.get("MASCOT_CODE"):
        print(("PASS " if good else "FAIL ") + name + (f"  {detail}" if detail != "" and not good else ""), flush=True)


def simple(value):
    if isinstance(value, Spring):
        return [round(value.value, 5), round(value.velocity, 5), round(value.target, 5)]
    if isinstance(value, float):
        return round(value, 5)
    if isinstance(value, QPointF):
        return [round(value.x(), 5), round(value.y(), 5)]
    if isinstance(value, (list, tuple)):
        return [simple(v) for v in value]
    if isinstance(value, dict):
        return {str(k): simple(v) for k, v in value.items()}
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return simple(vars(value)) if hasattr(value, "__dict__") else str(value)
    return value if isinstance(value, (int, str, bool, type(None))) else type(value).__name__


class Player:
    """One window and the scene it's in."""

    def __init__(self, name, arrive=True, place=None, who=None):
        random.seed(name)
        Clock.now, Clock.due[:] = 0, []
        Desk.ledges, Desk.boxes, Desk.idle = [], {}, 0.0
        Cursor.at = QPoint(100, 100)
        self.name, self.shot_at = name, 0
        self.w = W.MascotWindow(who or CAST, test_mode=True, place=place)
        self.w.wander = False
        if arrive:
            self.run(9000)

    def run(self, ms):
        Clock.run(ms, self.record)
        return self

    def until(self, ready, most=20000):
        while not ready() and most > 0:
            self.run(20)
            most -= 20
        return ready()

    def record(self):
        w = self.w
        now = simple({k: v for k, v in vars(w).items() if k not in ("who", "skin", "life", "font_")})
        line = [self.name, Clock.now, hashlib.sha1(json.dumps(now, sort_keys=True, default=str).encode()).hexdigest()[:10]]
        if Clock.now >= self.shot_at:
            self.shot_at = Clock.now + 100
            img = QImage(W.WIN_W, W.WIN_H, QImage.Format_ARGB32_Premultiplied)
            img.fill(Qt.transparent)
            w.render(img, QPoint(0, 0), QRegion(), QWidget.RenderFlag(0))
            now["(his picture)"] = hashlib.sha1(bytes(img.constBits())).hexdigest()[:10]
            line.append(now)
        tape.append(line)

    # ---------- your hand ----------

    def mouse(self, kind, dx=0, dy=-50, button=Qt.LeftButton):
        """A real Qt mouse event, dx and dy pixels from his feet, so Qt has to find his answer to it."""
        w, at = self.w, QPointF(W.MID_X + dx, W.GROUND + dy)
        on_screen = QPointF(w.x_pos + at.x(), w.y_pos + at.y())
        Cursor.at = on_screen.toPoint()
        app.sendEvent(w, QMouseEvent(kind, at, on_screen, button, button, Qt.NoModifier))

    def click(self, button=Qt.LeftButton):
        self.mouse(QEvent.MouseButtonPress, button=button)
        self.mouse(QEvent.MouseButtonRelease, button=button)

    def menu(self):
        w = self.w
        Menu.last = None
        app.sendEvent(w, QContextMenuEvent(QContextMenuEvent.Mouse, QPoint(140, 300), QPoint(500, 500)))
        return Menu.read()

    def pick(self, title):
        found = [a for t, a in self.menu().items() if t.startswith(title)]
        if not found:
            raise LookupError(f"no {title!r} in his menu")
        found[0].trigger()


def heard(what) -> list:
    return [entry[2:] for entry in log if entry[1] == what]


# ---------- the scenes ----------

@scene
def arrives():
    p = Player("arrives", arrive=False)
    check("he starts in the air above his corner", p.w.mode == "fall" and p.w.entering)
    p.run(2500)
    check("he lands and says hello", p.w.mode == "idle" and p.w.text and p.w.y_pos == p.w._floor_y(), (p.w.mode, p.w.text))


@scene
def clicked():
    p = Player("clicked")
    p.click(Qt.RightButton)
    p.run(500)
    check("only the left button counts as a click", p.w.chat == "")
    p.click()
    check("one click waits: it may become a double-click", p.w.chat == "")
    p.run(700)
    check("a click makes him listen", p.w.chat == "listen" and p.w.ears.listening and heard("glow on"))
    p.w.ears.stop = lambda: did("ears stop")
    p.run(500)
    p.click()
    p.run(400)
    check("a second click means you're done talking", len(heard("ears stop")) == 1)
    p.w.cancel_chat()
    p.run(3000)
    p.click()
    p.mouse(QEvent.MouseButtonDblClick)
    p.mouse(QEvent.MouseButtonRelease)
    check("a double-click makes him jump", p.w.mode == "jump")
    p.w.click_timer.stop()
    p.run(1500)
    check("...and come down again", p.w.mode == "idle" and p.w.chat == "")


@scene
def carried_and_thrown():
    p = Player("carried")
    w = p.w
    p.mouse(QEvent.MouseButtonPress, dy=-100)
    p.mouse(QEvent.MouseMove, dx=2, dy=-101)
    check("a shaky click isn't a drag", w.mode == "idle")
    p.mouse(QEvent.MouseMove, dx=2, dy=-115)
    check("moving the mouse picks him up", w.mode == "drag")
    for k in range(60):
        Cursor.at += QPoint(-14, -6)
        p.run(16)
    check("he hangs under your hand", abs(w.x_pos + W.MID_X - Cursor.at.x()) < 120 and w.happy_t == 0)
    p.mouse(QEvent.MouseButtonRelease)
    check("let go while moving, he flies", w.mode == "fall" and w.vx < -300 and w.launch_v > 300, (w.mode, w.vx))
    check("he lands again", p.until(lambda: w.mode == "idle"))
    p.run(1500)
    w.throw(-2400, -1500)
    check("a hard throw goes whee", heard("sound")[-1] == ("whee",))
    p.until(lambda: w.mode == "idle")
    p.run(4000)
    check("he hits the side of the screen or the floor hard", ("thud",) in heard("sound"))
    w.walk_to(w.x_pos + 300)
    p.until(lambda: w.mode == "idle")
    w.fly_to(w.x_pos + 500)
    check("he can fly", w.mode == "fly" and p.until(lambda: w.mode == "idle"))
    w.go_home()
    check("he walks home", p.until(lambda: w.mode == "idle" and abs(w.x_pos - w._home_x()) < 2, 60000))


@scene
def whole_menu():
    p = Player("menu", place=pretend.Place())
    w = p.w
    titles = list(p.menu())
    did("menu", titles)
    talk, live = w.who.menu["talk"], w.who.menu["live"]
    check("everything is in his menu", all(any(t.startswith(x) for t in titles) for x in
          (talk, live, w.who.menu["pet"], w.who.menu["jump"], w.who.menu["walk"], w.who.menu["home"], "Character:", "Bring out another",
           "Voice:", "Wander on his own", "Sit on windows", "Sound", "Quit")), titles)
    p.pick(w.who.menu["pet"])
    p.run(3000)
    p.pick(w.who.menu["jump"])
    check("Jump", w.mode == "jump")
    p.run(3000)
    p.pick(w.who.menu["walk"])
    check("Walk", w.mode == "walk")
    p.until(lambda: w.mode == "idle")
    for title, name in (("Wander on his own", "wander"), ("Sit on windows", "sit_on_windows"), ("Keep listening", "keep_listening"),
                        ("Open chats", "open_in_app"), ("Say his own remarks", "talk_aloud")):
        before = getattr(w, name)
        p.pick(title)
        check(f"the switch: {title}", getattr(w, name) is not before)
        p.pick(title)
    before = sounds.mixer.volume
    p.pick("Sound")
    check("the switch: Sound", sounds.mixer.volume != before)
    sounds.mixer.volume = 0.0
    p.pick("Bring out another")
    check("Bring out another starts a second program", heard("start") and "mascot" in heard("start")[0])
    p.pick("Quit")
    check("Quit", heard("quit"))
    was = voices.choice.pitch
    p.pick(next(t for t in p.menu() if "How small he sounds" in t and not p.menu()[t].isChecked()))
    check("another voice is remembered, and he says something in it",
          heard("remember voice") and voices.choice.pitch != was and heard("voice")[-1][1] == w.who.sample)
    voices.choice.pitch = was
    p.run(9000)
    p.pick(talk)
    check("while he listens the menu offers Done talking", w.chat == "listen" and "Done talking" in p.menu())
    p.pick("Cancel")
    check("Cancel", w.chat == "")


@scene
def self_test_script():
    """The demo of python -m mascot --selftest: a whole conversation, a throw, sleep and live mode."""
    p = Player("self-test", arrive=False)
    states = {}
    p.w._shot = lambda path, **_: (states.update({path.stem: (p.w.chat, p.w.live, p.w.mode)}), did("shot", path.name))
    with tempfile.TemporaryDirectory() as tmp:
        p.w.run_selftest(tmp)
        done = p.until(lambda: heard("quit"), 149000)
    check("he plays the whole script", done and len(states) == 15, sorted(states))
    want = {"1-listening": ("listen", False), "2-searching": ("think", False), "3-answer-excited": ("speak", False),
            "5-follow-up": ("listen", False), "11-live-listening": ("listen", True), "12-live-speaking": ("speak", True),
            "13-live-interrupted": ("listen", True), "14-live-bye": ("", False)}
    for name, state in want.items():
        check(f"in the script: {name}", states.get(name, ())[:2] == state, states.get(name))


@scene
def looks_at_your_screen():
    with tempfile.TemporaryDirectory() as tmp:
        p = Player("look", who=dataclasses.replace(CAST, folder=Path(tmp)))
        w, asked = p.w, []
        w.brain.ask = lambda text, chat="", image=None: asked.append((text, image is not None and image.exists()))
        w.start_listening(look=True)
        p.run(500)
        w.ears.final.emit("What am I doing wrong here?")
        p.run(400)
    check("he takes a picture and sends it with your question", len(asked) == 1 and asked[0][1], asked)
    check("the glow is out of the picture", heard("glow gone") and w.flash_t > 0)


@scene
def on_windows():
    p = Player("windows")
    w = p.w
    x, y = w._feet()
    Desk.ledges = [desk.Ledge(window=77, left=x - 300, right=x + 200, y=y - 400)]
    Desk.boxes = {77: (x - 300, y - 400, x + 200, y)}
    p.run(700)
    check("he sees a window to stand on", any(t == "Hop onto a window" for t in p.menu()))
    p.pick("Hop onto a window")
    check("he hops onto it", p.until(lambda: w.perch == 77 and w.mode == "idle", 6000), (w.perch, w.mode))
    before = w.x_pos
    for step in range(20):
        Desk.boxes = {77: (x - 300 - 5 * step, y - 400, x + 200 - 5 * step, y)}
        Desk.ledges = [desk.Ledge(window=77, left=x - 300 - 5 * step, right=x + 200 - 5 * step, y=y - 400)]
        p.run(16)
    check("he rides along when you drag it", abs(before - w.x_pos - 95) < 6, before - w.x_pos)
    p.run(2000)
    p.pick("Hop down")
    check("he hops down", p.until(lambda: not w.perch and w.mode == "idle", 6000))
    p.run(3000)
    w.hop_up()
    p.until(lambda: w.perch == 77 and w.mode == "idle", 6000)
    Desk.boxes, Desk.ledges = {}, []
    p.run(60)
    check("the window closes: he falls", w.mode == "fall" and not w.perch)
    p.until(lambda: w.mode == "idle")


@scene
def left_alone():
    p = Player("alone")
    w = p.w
    w.wander, modes = True, set()
    x, y = w._feet()
    Desk.ledges, Desk.boxes = [desk.Ledge(window=5, left=x - 500, right=x - 100, y=y - 300)], {5: (x - 500, y - 300, x - 100, y)}
    for _ in range(600):
        p.run(100)
        modes.add(w.mode)
    check("he keeps himself busy", len(modes) >= 3, modes)
    w.wander = False
    Desk.ledges, Desk.boxes = [], {}
    p.until(lambda: w.mode == "idle" and not w.text and not w.perch)
    w.idle_for = 1e6
    p.run(6000)
    check("bored long enough, he falls asleep", w.asleep and ("yawn",) in heard("sound"))
    Cursor.at = QPoint(round(w.x_pos + W.MID_X), round(w.y_pos + W.GROUND - 60))
    p.run(100)
    check("the mouse coming near wakes him", not w.asleep and ("wake",) in heard("sound"))
    p.run(3000)


@scene
def remarks_and_voice_rest():
    p = Player("remarks")
    w = p.w
    w.test_mode, sounds.mixer.volume = False, 0.001      # as in real life: he may use his voice
    if hasattr(w, "dictation"):
        w.dictation.step = lambda dt: False
    w.remark("[excited] Look at that, a remark!", aloud=True)
    check("his bubble waits for his voice", not w.text and heard("voice")[-1][1] == "Look at that, a remark!")
    p.run(400)
    check("then he says it, and acts out the mood", w.text and w.mood == "excited" and w.aside_on and w.face == "star")
    p.run(9000)
    check("the mood goes when the remark does", w.mood == "" and not w.text)
    real, w.life.step, w.wander = w.life.step, lambda dt, free: ("idle", False) if free else None, True
    p.run(200)
    check("he says what he noticed", w.text != "")
    w.life.step, w.wander = real, False
    p.run(8000)
    Desk.idle = 1e5
    p.run(90000)
    check("you're away: his voice gives the graphics memory back", heard("voice rest") and w.resting)
    Desk.idle = 0.0
    p.run(6000)
    check("you're back: so is his voice", not w.resting and heard("voice warm_up"))
    w.test_mode, sounds.mixer.volume = True, 0.0


@scene
def company_and_shortcuts():
    seat = pretend.Place()
    p = Player("company", place=seat)
    w = p.w
    alone = Player("company alone", arrive=False).w._home_x()
    check("he sits beside the first one, not on top", alone - w._home_x() == 150)
    p = Player("company", place=seat)
    w = p.w
    check("the second one has no shortcuts", not heard("shortcut"))
    seat.moves_up = True
    p.run(2500)
    check("the first one leaves: he takes them over", len(heard("shortcut")) >= 1)
    w.hotkey.pressed.emit()
    p.run(400)
    check("the talk shortcut", w.chat == "listen")
    w.cancel_chat()
    p.run(1000)
    w.live_hotkey.pressed.emit()
    p.run(800)
    check("the live shortcut", w.live and w.chat in ("think", "speak"))
    w.live_hotkey.pressed.emit()
    p.run(4000)
    check("...and off again", not w.live and w.chat == "")
    w.start_listening()
    p.run(400)
    w.ears.failed.emit("I can't find a microphone.")
    p.run(100)
    check("trouble: he says so, and stops listening", w.text == "I can't find a microphone." and w.chat == "")


@scene
def becomes_someone_else():
    p = Player("become", place=pretend.Place())
    w, old = p.w, p.w.rig
    twin = dataclasses.replace(CAST, id="twin", name="Twin", lines=dict(CAST.lines, arrive=["Hello, I'm new."]))
    w.become(twin)
    p.run(1000)
    check("he turns into the other one", w.who is twin and w.rig is not old and w.text == "Hello, I'm new.", w.text)
    check("in a puff of smoke, with his own voice", ("poof",) in heard("sound") and heard("voice warm_up") and ("twin",) in heard("seat"))


# ---------- playing them ----------

def play(who, only=()) -> dict:
    global CAST
    CAST = characters.CHARACTERS[who]
    random.SystemRandom = lambda: random.Random(3)
    out = {}
    for name, run in SCENES.items():
        if only and name not in only:
            continue
        characters._DECKS.clear(), characters._LAST.clear(), log.clear(), tape.clear()
        try:
            run()
        except Exception as e:              # noqa: BLE001 (a scene that can't go on is a failure, not the end of the test)
            check(f"the scene {name} plays to its end", False, f"{type(e).__name__}: {e}")
        out[name] = dict(tape=[list(line) for line in tape], log=[list(entry) for entry in log])
    return out


def first_difference(old, new) -> str:
    for name in SCENES:
        a, b = json.loads(json.dumps(old[name], default=str)), json.loads(json.dumps(new[name], default=str))
        full = None
        for x, y in zip(a["tape"], b["tape"]):
            if x[:3] != y[:3] and full is None:
                full = x[1]
            if len(x) > 3 and len(y) > 3 and x[3] != y[3]:
                keys = [k for k in sorted(set(x[3]) | set(y[3])) if x[3].get(k) != y[3].get(k)]
                return f"{name}, {x[1] / 1000:.2f} s: {keys[0]} was {x[3].get(keys[0])}, is {y[3].get(keys[0])}" + (f" (and {len(keys) - 1} more)" if keys[1:] else "")
        if full is not None:
            return f"{name}: something differs from {full / 1000:.2f} s on"
        if len(a["tape"]) != len(b["tape"]):
            return f"{name}: {len(a['tape'])} ticks, now {len(b['tape'])}"
        for x, y in zip(a["log"] + [None], b["log"] + [None]):
            if x != y:
                return f"{name}: he did {x}, now {y}"
    return ""


def main() -> int:
    args, who, ref = sys.argv[1:], WHO, ""
    if "--who" in args:
        who = args[args.index("--who") + 1]
    if "--tape" in args:                       # started by --against, to play the older code
        Path(args[args.index("--tape") + 1]).write_text(json.dumps(play(who), default=str), encoding="utf-8")
        return 0
    if "--against" in args:
        ref = args[args.index("--against") + 1]
    with tempfile.TemporaryDirectory() as tmp:
        if ref:
            packed = subprocess.run(["git", "archive", ref, "."], check=True, capture_output=True, cwd=ROOT).stdout
            (Path(tmp) / "old.tar").write_bytes(packed)
            with tarfile.open(Path(tmp) / "old.tar") as tar:
                tar.extractall(Path(tmp) / "old", filter="data")
            env = dict(os.environ, MASCOT_CODE=str(Path(tmp) / "old"), PYTHONIOENCODING="utf-8")
            older = subprocess.Popen([sys.executable, __file__, "--who", who, "--tape", str(Path(tmp) / "old.json")],
                                     env=env, stdout=subprocess.DEVNULL)
        new = play(who)
        if ref:
            if older.wait():
                raise SystemExit(f"couldn't play {ref}")
            old = json.loads((Path(tmp) / "old.json").read_text(encoding="utf-8"))
            different = first_difference(old, new)
            ticks, shots = sum(len(s["tape"]) for s in new.values()), sum(len(t) > 3 for s in new.values() for t in s["tape"])
            check(f"exactly as on {ref}: {ticks} ticks and {shots} pictures", not different, different)
    print(f"{sum(results)} of {len(results)} checks passed", flush=True)
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
