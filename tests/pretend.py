r"""Stand-ins for the tests: a pretend clock, mouse, screen, voice and other windows. Nothing on screen, no sound.

Not a test itself. tests\behaviour.py uses all of it, the others only everywhere().
"""
import sys
import time
from types import SimpleNamespace

import numpy as np
from PySide6.QtCore import QObject, QPoint, QRect, Signal
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import QMenu


def everywhere(name, stand_in, *parts) -> None:
    """Swap a name in every file of the window. The window is several files, and each has its own
    copy of what it imported: swapping it in one of them would leave the others with the real thing.
    `parts`: other parts of the program to do it in as well, like a skin that looks at the mouse."""
    homes = [f"mascot.{part}" for part in ("window", *parts)]
    found = [m for n, m in list(sys.modules.items())
             if any(n == home or n.startswith(home + ".") for home in homes) and hasattr(m, name)]
    if not found:
        raise LookupError(f"nothing in {', '.join(homes)} uses {name} any more: fix the test")
    for module in found:
        setattr(module, name, stand_in)


log: list = []                      # what he did to the outside world: (seconds, what, details)


def did(what, *details) -> None:
    log.append((round(Clock.now / 1000, 3), what, *details))


class Clock:
    """Time only moves when a test says so. Stands in for QElapsedTimer."""
    now = 0
    due: list = []                  # timers that are running: [when, order, timer]
    order = 0

    def start(self):
        pass

    def elapsed(self):
        return Clock.now

    @staticmethod
    def add(when, timer):
        Clock.order += 1
        Clock.due.append([when, Clock.order, timer])

    @staticmethod
    def run(ms, each=None):
        end = Clock.now + ms
        while True:
            soon = min((d for d in Clock.due if d[0] <= end), default=None)
            if soon is None:
                break
            Clock.due.remove(soon)
            Clock.now = max(Clock.now, soon[0])
            soon[2].fire()
            if each:
                each()
        Clock.now = end


class Timer(QObject):
    """Stands in for QTimer, on the pretend clock."""
    timeout = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ms, self.once = 0, False

    def setSingleShot(self, on):
        self.once = on

    def setInterval(self, ms):
        self.ms = ms

    def interval(self):
        return self.ms

    def setTimerType(self, _kind):
        pass

    def start(self, ms=None):
        self.stop()
        self.ms = self.ms if ms is None else ms
        Clock.add(Clock.now + self.ms, self)

    def stop(self):
        Clock.due[:] = [d for d in Clock.due if d[2] is not self]

    def fire(self):
        self.timeout.emit()
        if not self.once and not any(d[2] is self for d in Clock.due):
            Clock.add(Clock.now + max(1, self.ms), self)

    @staticmethod
    def singleShot(ms, run):
        Clock.add(Clock.now + ms, SimpleNamespace(fire=run))


class Cursor:
    at = QPoint(100, 100)

    @staticmethod
    def pos():
        return QPoint(Cursor.at)


class Screen:
    """One monitor of 3440 x 1440 with a taskbar, whatever this PC really has."""

    def availableGeometry(self):
        return QRect(0, 0, 3440, 1392)

    def refreshRate(self):
        return 100.0

    def grabWindow(self, *_):
        pix = QPixmap(3440, 1440)
        pix.fill(QColor("#336699"))
        return pix


class Gui:
    """Stands in for QGuiApplication."""
    screenAt = staticmethod(lambda _at: Screen())
    primaryScreen = staticmethod(lambda: Screen())


class Glow:
    def __init__(self, colours):
        self.colours, self.alpha = colours, 0.0

    def fade_in(self, _screen, x, strength=1.0):
        did("glow on", round(x, 2), strength)

    def fade_out(self):
        did("glow off")

    def snap_off(self):
        did("glow gone")

    def step(self, dt, level):
        pass


class Hotkey(QObject):
    pressed = Signal()

    def start(self, combo):
        did("shortcut", combo)


class Voice(QObject):
    """Every sentence takes 0.3 s to make and is 60 ms a letter long."""
    ready = Signal(int, object)
    awake = True
    clip = None                     # the real voice.Clip, filled in by the test

    def prepare(self, job, text, wait=True):
        did("voice", job, text, wait)
        n = int(24000 * 0.06 * len(text))
        wave = np.sin(np.arange(n) / 20) * (0.55 + 0.45 * np.sin(np.arange(n) / 1500))
        Timer.singleShot(300, lambda: self.ready.emit(job, Voice.clip(wave.astype(np.float32), 24000)))

    def __getattr__(self, name):    # warm_up, rest, forget, play, stop...
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *a: did("voice " + name, *(x for x in a if isinstance(x, (int, float, str))))


class Menu(QMenu):
    """A menu that never opens: the test reads it and picks from it."""
    last = None

    def exec(self, *_):
        Menu.last = self

    @staticmethod
    def read(menu=None, inside="") -> dict:
        """{"Submenu > Title": action}, all the way down."""
        found = {}
        if menu is None and Menu.last is None:
            return found                  # no menu came up
        for action in (menu or Menu.last).actions():
            if action.menu():
                found.update(Menu.read(action.menu(), f"{inside}{action.text()} > "))
            elif action.text():
                found[inside + action.text()] = action
        return found


class Desk:
    """The other windows on the screen. ledges: what he can stand on. idle: seconds you've been away."""
    ledges: list = []
    boxes: dict = {}
    idle = 0.0


class Place:
    """A seat among several mascots."""
    number, first, others, moves_up = 1, False, False, False

    def talk(self, on):
        pass

    def be(self, who):
        did("seat", who)

    def others_talk(self):
        return self.others

    def move_up(self):
        up, self.moves_up = self.moves_up, False
        return up


def set_up(desk, brain, characters, voice, sounds, voices, app) -> None:
    """Puts all of it in place. Give it the program's own modules."""
    for name, stand_in in dict(QTimer=Timer, QElapsedTimer=Clock, QCursor=Cursor, QGuiApplication=Gui, QMenu=Menu, Glow=Glow,
                               Hotkey=Hotkey, Voice=Voice).items():
        everywhere(name, stand_in)
    everywhere("QApplication", SimpleNamespace(quit=lambda: did("quit"), activePopupWidget=lambda: None, instance=lambda: app))
    everywhere("subprocess", SimpleNamespace(Popen=lambda args, **_: did("start", *args[1:]), CREATE_NO_WINDOW=0))
    Voice.clip = voice.Clip
    time.monotonic = lambda: 1000 + Clock.now / 1000
    desk.keep_on_top = lambda *a, **k: ""
    desk.ledges = lambda *a, **k: list(Desk.ledges)
    desk.rect = lambda window, *a, **k: Desk.boxes.get(window)
    desk.idle_seconds = lambda: Desk.idle
    brain.open_in_app = lambda chat: did("open in app", chat)
    characters.save = lambda who: did("remember character", who.id)
    voices.choice.save = lambda: did("remember voice", voices.choice.voice, voices.choice.pitch)
    sounds.mixer.sfx = lambda name: did("sound", name)
