"""The mascot's window: where he lives on screen, how he moves, and what clicks do.

The window is see-through and always on top. It is bigger than he is, so he
has room to jump and to show a speech bubble. He stands on the "floor", which
is the bottom of the usable screen (the top of the taskbar, if there is one).

_tick() moves time forward, updates his state, and asks Qt to repaint him: about 60 times a
second while something is going on, half as often while he just sits there (_frame_ms).

Two things describe what he's doing:

self.mode, how his body is moving:  idle | walk | jump | drag | fall | fly

self.chat, where a conversation is:
    ""        nothing going on
    "listen"  mic badge, screen glow, live words of what you say
    "think"   Claude Code is working (dots), searching the web or looking at the screen
    "speak"   saying the answer, one sentence at a time, as it arrives
After he answers he listens again for a few seconds, so you can just keep
talking. Stay quiet and the conversation ends and opens in the Claude app.

self.who is the character he is right now (characters.py). His skin draws everything,
and self.rig is the skin's puppet, which can have tricks of its own.
"""
from __future__ import annotations

import math
import random
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QObject, QPoint, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QFontMetrics, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from . import brain, characters, config, desk, processes
from .life import Life
from .body import Pose
from .characters import Character
from .glow import Glow
from .hearing import Ears
from .hotkey import Hotkey
from .motion import Particle, Spring
from .sounds import mixer
from .voice import Voice
from .voices import PITCHES, choice, groups, label

WIN_W, WIN_H = 280, 460   # window size: room to jump and talk
GROUND = WIN_H - 90       # height of the floor inside the window. The 90 px below it hang off the
                          # screen: room for his head when he tumbles, or a dangling tail
MID_X = WIN_W / 2
REST_AFTER = 60.0            # seconds in a game before his voice gives the graphics memory back
SEAT_W = 150                 # how far apart they sit when there are more of them out
EDGE_SLACK = 40           # how far the window may hang past the screen edge
WALK_SPEED = 75.0         # pixels per second
GRAVITY = 2000.0          # pixels per second, per second
JUMP_SPEED = 560.0        # take-off speed: about 78 px high
TYPE_SPEED = 26.0         # speech bubble letters per second
BUBBLE_TEXT_W = 196       # widest a line of bubble text gets
CLICK_WAIT_MS = 260       # a click only counts once no second click follows (double-click = jump)
BOUNCE_ABOVE = 520.0      # landing faster than this (px/s) makes him bounce
HARD_THROW = 1000.0       # leaving your hand faster than this (px/s) is a real throw
DIZZY_ABOVE = 1700.0      # thrown faster than this, he lands dizzy
WALK_PUSH = 420.0         # how quickly he gets up to walking speed, and slows down again
# Carried, he hangs from the spot you grabbed and swings like a pendulum.
SWING_GRAVITY = 2600.0    # how hard he is pulled straight down below your hand
SWING_SPREAD = 38.0       # pixels: how spread out his weight is. Bigger = a slower, heavier swing
SWING_DAMPING = 3.4       # how quickly the swinging dies down
SWING_FOLLOW = 0.5        # how much a jerk of your hand swings him. 1 = like a real weight, which whirls right round
HEAD_ROOM_ON_WINDOW = 175 # a window's top edge must be this far below the top of the screen for him to fit
                          # (his speech bubble squeezes into what's left, and may touch his ears)

# Saying one of these makes him take a look at the screen.
LOOK_WORDS = re.compile(r"\b(my|the|this) (screen|monitor|display)\b|\blook at this\b|\bwhat am i looking at\b"
                        r"|\b(can|do) you see (this|that|it|my)\b|\bwhat('s| is) on screen\b", re.I)

# In live mode, saying just one of these ends the conversation.
BYE_WORDS = re.compile(r"^\W*(ok(ay)?\W+)?(thanks?( you)?\W+)?(good ?bye|bye( bye)?|that'?s all|that is all|"
                       r"stop listening|we'?re done|i'?m done|never ?mind|see you( later)?|end live mode)"
                       r"(\W+(chibi|claude|buddy))?\W*$", re.I)
# Saying one of these to him starts live mode.
LIVE_WORDS = re.compile(r"\b(live (mode|conversation|chat)|conversation mode|let'?s (chat|talk)|"
                        r"keep listening|stay with me)\b", re.I)

_MOUTHS = {"a": (1.0, 0.1), "e": (0.8, 0.7), "i": (0.6, 0.9), "y": (0.6, 0.9), "o": (0.9, -0.8),
           "u": (0.55, -1.0), "w": (0.5, -1.0), "q": (0.5, -1.0), "m": (0.0, 0.0), "b": (0.0, 0.0),
           "p": (0.0, 0.0), "f": (0.25, 0.3), "v": (0.25, 0.3)}


def _mouth_shape(ch: str) -> tuple[float, float]:
    """The mouth a letter is said with: (how open, 0..1; how wide, from -1 "oo" to 1 "ee").
    Lips meet for m, b and p, go round for o and u, and stretch wide for e and i."""
    c = ch.lower()
    if c in _MOUTHS:
        return _MOUTHS[c]
    return (0.45, 0.25) if c.isalpha() else (0.12, 0.0)


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


class MascotWindow(QWidget):
    def __init__(self, who: Character, test_mode: bool = False, real_brain: bool = False,
                 place: processes.Place | None = None) -> None:
        super().__init__(
            None,
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
            | Qt.NoDropShadowWindowHint | Qt.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)   # see-through, with smooth edges
        self.setAttribute(Qt.WA_ShowWithoutActivating)   # don't steal focus from games
        self.setFixedSize(WIN_W, WIN_H)
        self.setWindowTitle("Claude mascot")
        self.test_mode = test_mode
        self.place = place            # his seat, if there may be more of them out. None in tests
        self.test_top_off = False     # a test can stop him climbing back on top, to see the difference
        self.who = who
        self.skin = who.skin
        self.rig = who.skin.Rig()
        choice.use(who.id, who.voice, who.pitch)

        # Where the window is on screen (floats, so slow movement stays smooth).
        self.x_pos = 0.0
        self.y_pos = 0.0
        self.mode = "idle"            # idle | walk | jump | drag | fall
        self.t = 0.0

        self.squash = Spring(0.0, stiffness=320, damping=12)
        self.tilt = Spring(0.0, stiffness=160, damping=14)
        self.facing = Spring(0.0, stiffness=90, damping=16)
        self.pop = Spring(1.0, stiffness=260, damping=14)      # speech bubble "pop" in
        self.mic_pop = Spring(0.0, stiffness=260, damping=13)  # mic badge pops in and out
        self.cloud = Spring(0.0, stiffness=220, damping=14)    # thought cloud
        self.paw = Spring(0.0, stiffness=200, damping=16)      # paw to chin while thinking
        self.tumble = Spring(0.0, stiffness=150, damping=12)   # rolls him upright after a throw

        self.lift = 0.0               # height off the floor inside the window
        self.lift_v = 0.0
        self.leap_v = JUMP_SPEED      # take-off speed, and how fast he moves forward in the air
        self.leap_vx = WALK_SPEED
        self.fly_from = 0.0           # flying: where he took off, and how far along he is (0..1)
        self.fly_k = 0.0
        self.jump_step = ""           # crouch | air | land
        self.step_t = 0.0
        self.walk_target = 0.0
        self.walk_phase = 0.0
        self.fall_v = 0.0             # falling speed, down is positive
        self.vx = 0.0                 # sideways speed while thrown
        self.spin = 0.0               # degrees he has tumbled in the air
        self.peak_v = 0.0             # fastest he went during this throw
        self.launch_v = 0.0           # how fast he left your hand. 0: nobody threw him
        self.dizzy_t = 0.0            # seconds of @ @ eyes left
        self.entering = True          # his first drop onto the screen
        self.walk_v = 0.0             # how fast he's walking right now
        self.spin_v = 0.0             # degrees a second he turns in the air
        self.leaping = False          # in the air because he jumped, not because he was thrown
        self.to_ground = False        # this leap goes all the way down: don't land on a window on the way
        self.hop: tuple[float, float] | None = None   # the leap he's crouching for: speed across, speed up
        self.crouch_for = 0.15
        self.then_home = False        # walk home once he's back on the ground
        self.fly_y0 = 0.0

        # Carried: the spot you grabbed (measured from his middle), and how he hangs from it.
        self.grab = QPointF()
        self.grab_to = QPointF()      # where it slides to: the end of the part you took hold of
        self.hang_len = 40.0          # from your hand to his middle
        self.hang_rest = 0.0          # the angle he'd hang at, were he upright
        self.swing = 0.0              # radians his middle is off straight-down-from-your-hand
        self.swing_v = 0.0
        self.hand = QPointF()         # where your hand (the mouse pointer) is, and how fast it moves
        self.hand_v = QPointF()
        self.hand_test: QPointF | None = None   # the self-test moves a pretend hand
        self.rough_t = 0.0            # seconds since he was last shaken about

        # Other windows: he stays in front of them and can stand on their top edges.
        self.sit_on_windows = True
        self.perch = 0                # the window he's standing on (its Windows handle), or 0
        self.perch_box: tuple | None = None    # where that window is: left, top, right, bottom
        self.perch_span: tuple | None = None   # the free stretch of its top edge: left, right
        self.perch_v = 0.0            # how fast it's being moved under him
        self.ledges: list[desk.Ledge] = []
        self.ledge_t = 0.0
        self.top_t = 1.0
        self.top_said = ""         # what he was last found underneath
        self.life = Life(who.id, on=not test_mode)    # what he notices, and his diary
        self.talk_aloud = config.REMARKS_ALOUD
        self.aside: dict | None = None    # a remark of his own, waiting for its voice
        self.aside_on = False             # he's saying one now: his mood shows, as it does in an answer
        self.thrown_n = 0                 # in the air because you threw him: how many times that is today

        self.blink_t = -1.0           # -1 = not blinking
        self.next_blink = 1.5
        self.look_x = 0.0
        self.look_y = 0.0
        self.mouth = 0.0
        self.mouth_v = 0.0            # how fast his jaw is moving
        self.mouth_wide = 0.0         # -1 a round "oo" .. 1 a wide "ee"
        self.glance_t = random.uniform(4, 9)   # until he next looks away from the pointer
        self.glance = (0.0, 0.0, 0.0)          # where to, and for how long
        self.happy_t = 0.0            # seconds of ^ ^ face left
        self.face = ""                # a short special face: star | heart | surprised
        self.face_t = 0.0
        self.particles: list[Particle] = []

        self.text = ""                # what the speech bubble says
        self.shown = 0.0              # how many letters have appeared so far
        self.type_speed = TYPE_SPEED
        self.hold = 0.0
        self.bubble_alpha = 0.0
        self.font_ = self._make_font()

        # Sleep.
        self.idle_for = 0.0           # seconds since anyone touched or talked to him
        self.asleep = False
        self.yawn_t = 0.0
        self.next_z = 0.0
        self.last_cursor = QCursor.pos()

        # Talking to him.
        self.chat = ""                # "" | listen | think | speak
        self.chat_t = 0.0             # seconds in the current chat step
        self.heard = ""               # your words so far
        self.follow_up = False        # is this listen a "keep talking" one?
        self.look_next = False        # take a screenshot with the next question
        self.mic_target = 0.0
        self.mic_level = 0.0
        self.session_id = ""          # the Claude chat this conversation lives in
        self.brain_busy = False
        self.queue: list[dict] = []   # sentences waiting to be said: {job, text, clip, ready}
        self.job_n = 0
        self.gap_t = 0.0              # seconds since he finished a sentence
        self.mood = ""                # the mood Claude picked for this answer
        self.mood_used = True
        self.icon = "dots"            # what's in the thought cloud: dots | search | look
        self.caption = ""             # what he's searching for
        self.flash_t = 0.0            # camera flash when he looks at the screen
        self.clip = None              # the sentence's sound, while he says it
        self.clip_t = 0.0
        self.keep_listening = config.FOLLOW_UP
        self.live = False             # hands-free conversation mode
        self.calibrating = False      # measuring how loud his own voice is in the mic
        self.barge_level: float | None = None   # mic loudness that counts as you talking over him
        self.open_in_app = config.OPEN_CHAT_IN_APP and not test_mode
        self.glow = Glow(self.skin.GLOW)
        if test_mode:
            self.ears = _ScriptedEars()
            self.brain = brain.Brain() if real_brain else _ScriptedBrain()
            mixer.volume = 0.0        # the self-test is silent
        else:
            self.ears = Ears()
            self.brain = brain.Brain()
        self.brain.who = who
        self.voice = Voice()
        self.ears.level.connect(self._on_level)
        self.ears.partial.connect(self._on_partial)
        self.ears.final.connect(self._on_heard)
        self.ears.failed.connect(self._on_trouble)
        self.ears.interrupted.connect(self._on_interrupt)
        self.brain.mood.connect(self._on_mood)
        self.brain.sentence.connect(self._on_sentence)
        self.brain.tool.connect(self._on_tool)
        self.brain.done.connect(self._on_done)
        self.brain.failed.connect(self._on_trouble)
        self.voice.ready.connect(self._on_voice)
        self.ears.warm_up()
        self.hotkey = Hotkey()
        self.hotkey.pressed.connect(self._on_hotkey)
        self.live_hotkey = Hotkey()
        self.live_hotkey.pressed.connect(self._toggle_live)
        if (place is None or place.first) and not test_mode:
            self._start_hotkeys()
        self.seat_t = 2.0             # until he looks whether the first seat is free
        self.rest_t = 5.0             # until he looks whether his voice should rest
        self.resting = False
        self.busy_for = 0.0           # how long you've been in a game or away

        self.wander = True
        self.next_idea = random.uniform(8, 12)

        self.press_at: QPointF | None = None
        self.press_local = QPointF()
        self.dragging = False
        # Arms, sprout and eyes don't snap to a new pose: each is on a spring, so it swings
        # there, overshoots a little and settles.
        self.smooth = {"arm_l": Spring(28.0, 260, 17), "arm_r": Spring(28.0, 260, 17),
                       "antenna": Spring(0.0, 150, 8), "eye_size": Spring(1.0, 300, 24)}
        self.pose: Pose | None = None
        self.click_timer = QTimer(self)
        self.click_timer.setSingleShot(True)
        self.click_timer.setInterval(CLICK_WAIT_MS)
        self.click_timer.timeout.connect(self._single_click)

        self.clock = QElapsedTimer()
        self.clock.start()
        self.last_ms = 0
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)
        hz = QGuiApplication.primaryScreen().refreshRate() or 60.0
        self.fast_ms = max(6, min(16, round(1000 / hz)))   # the frame time while he's moving fast

        # His entrance: he drops in from above his corner.
        self.go_home(walk=False)
        self.y_pos = self._floor_y() - 760
        self.mode = "fall"
        self.move(round(self.x_pos), round(self.y_pos))

    def _make_font(self) -> QFont:
        font = QFont(*self.skin.FONT)
        font.setWeight(QFont.Weight.DemiBold)
        return font

    # ---------- together with the others ----------

    def _start_hotkeys(self) -> None:
        if config.HOTKEY:
            self.hotkey.start(config.HOTKEY)
        if config.LIVE_HOTKEY:
            self.live_hotkey.start(config.LIVE_HOTKEY)

    def _together(self, dt: float) -> None:
        """Lets the others know when he's talking, and takes over the keyboard shortcuts when the one
        who had them leaves."""
        if self.place is None:
            return
        self.place.talk(bool(self.text or self.chat or self.live or self.aside))
        self.seat_t -= dt
        if self.seat_t <= 0:
            self.seat_t = 2.0
            if self.place.move_up():
                print(f"{self.who.name} has the keyboard shortcuts now", flush=True)
                self._start_hotkeys()

    def _others_talk(self) -> bool:
        return self.place is not None and self.place.others_talk()

    def _bring(self, who: Character) -> None:
        """Another one, next to him: a program of its own, so either can quit without the other."""
        subprocess.Popen([sys.executable, "-m", "mascot", "--character", who.id], cwd=config.REPO,
                         creationflags=subprocess.CREATE_NO_WINDOW)

    def _rest_voice(self, dt: float) -> None:
        """A studio voice holds 5 GB of graphics memory. While you're in a game, or away, he gives
        it back, and loads it again after. Start talking to him in between and it comes back too."""
        self.rest_t -= dt
        if self.rest_t > 0 or self.test_mode or not config.VOICE_RESTS:
            return
        self.rest_t = 5.0
        away = desk.idle_seconds() > config.VOICE_RESTS_AFTER * 60
        free = not self.chat and not self.live and not self.text and self.aside is None
        self.busy_for = self.busy_for + 5 if (away or self.life.game or self.life.full) and free else 0.0
        if self.busy_for >= REST_AFTER and not self.resting:
            self.resting = True
            print("his voice rests, so a game can have the graphics memory", flush=True)
            self.voice.rest()
        elif self.resting and not (away or self.life.game or self.life.full):
            self._voice_back()

    def _voice_back(self) -> None:
        if self.resting:
            self._load_voice()

    def _load_voice(self) -> None:
        self.resting, self.busy_for = False, 0.0
        self.voice.warm_up()

    # ---------- who he is ----------

    def become(self, who: Character) -> None:
        """Poof! He turns into another character, who has his own voice and chats."""
        if who is self.who:
            return
        self._stop_answer()
        self.live = self.calibrating = False
        self._end_conversation()
        self._wake(quiet=True)
        self.text = ""
        self.dizzy_t = self.happy_t = self.face_t = 0.0
        mixer.sfx("poof")
        for _ in range(22):
            ang, far = random.uniform(0, 6.28), random.uniform(0, 34)
            self.particles.append(Particle(
                "smoke", MID_X + far * math.cos(ang), GROUND - 55 + 1.3 * far * math.sin(ang),
                70 * math.cos(ang), 60 * math.sin(ang) - 25,
                life=random.uniform(0.5, 0.95), size=random.uniform(13, 22)))
        print(f"character: {who.name}", flush=True)

        def swap() -> None:
            self.rig.leave()
            self.who, self.skin, self.rig = who, who.skin, who.skin.Rig()
            if self.place:
                self.place.be(who.id)
            self.life = Life(who.id, on=not self.test_mode)
            self.brain.who = who
            self.glow.colours = who.skin.GLOW
            self.font_ = self._make_font()
            self.pose = None
            choice.use(who.id, who.voice, who.pitch)
            self._load_voice()
            self.squash.value, self.squash.velocity = -0.25, 3.0
            self.say(who.line("arrive"))

        QTimer.singleShot(170, swap)          # behind the smoke
        if not self.test_mode:
            try:
                characters.save(who)
            except OSError as e:
                print(f"character: couldn't save that ({e})", flush=True)

    # ---------- the screen ----------

    def _area(self) -> QRect:
        """The usable part of the screen he's on: everything except the taskbar."""
        feet = QPoint(int(self.x_pos + MID_X), int(self.y_pos + GROUND) - 1)
        screen = QGuiApplication.screenAt(feet) or self.screen() or QGuiApplication.primaryScreen()
        return screen.availableGeometry()

    def _ground_y(self) -> float:
        """The window y that puts his feet on top of the taskbar."""
        area = self._area()
        return float(area.y() + area.height() - GROUND)

    def _floor_y(self) -> float:
        """The window y that puts his feet on what he stands on: the ground, or a window's top."""
        if self.perch and self.perch_box:
            return self.perch_box[1] - GROUND
        return self._ground_y()

    def _x_limits(self, screen: bool = False) -> tuple[float, float]:
        """How far left and right he can go. On a window, that's the free part of its top edge."""
        area = self._area()
        lo, hi = float(area.x() - EDGE_SLACK), float(area.x() + area.width() - WIN_W + EDGE_SLACK)
        if self.perch and self.perch_span and not screen:
            lo = max(lo, self.perch_span[0] + 24 - MID_X)
            hi = min(hi, self.perch_span[1] - 24 - MID_X)
            if hi < lo:
                lo = hi = (lo + hi) / 2
        return lo, hi

    def _clamp_x(self, x: float) -> float:
        lo, hi = self._x_limits()
        return max(lo, min(hi, x))

    def _home_x(self) -> float:
        area = self._area()
        right = area.x() + area.width() - WIN_W + EDGE_SLACK - 10
        seats = max(1, int((area.width() - WIN_W) // SEAT_W))
        return right - (self.place.number % seats if self.place else 0) * SEAT_W     # each his own spot

    def _head_y(self) -> float:
        """The top of his body, inside the window."""
        return GROUND - self.skin.FEET_GAP - self.rig.height - self.lift

    # ---------- things he can do ----------

    def go_home(self, walk: bool = True) -> None:
        """Back to the bottom-right corner."""
        if walk and self.perch:           # down from the window first
            self.then_home = True
            self.hop_down()
            return
        if walk:
            self.walk_to(self._home_x())
            return
        self._let_go()
        self.x_pos = self._home_x()
        self.y_pos = self._floor_y()
        self.walk_target = self.x_pos
        self.move(round(self.x_pos), round(self.y_pos))

    def walk_to(self, x: float) -> None:
        self.walk_target = self._clamp_x(x)
        if self.mode == "idle" and abs(self.walk_target - self.x_pos) > 3:
            self.mode = "walk"

    def wander_walk(self) -> None:
        """A short stroll. If he's strayed far from his corner, he heads back."""
        if self.x_pos < self._home_x() - 320:
            self.walk_to(self.x_pos + random.uniform(120, 240))
        else:
            self.walk_to(self.x_pos + random.choice((-1, 1)) * random.uniform(80, 220))

    def jump(self) -> None:
        if self.mode not in ("idle", "walk"):
            return
        self.mode = "jump"
        self.jump_step = "crouch"
        self.step_t = 0.0
        self.leap_v, self.leap_vx = JUMP_SPEED, WALK_SPEED

    def leap_to(self, x: float, speed: float = 620.0) -> None:
        """One big jump that lands at x (or as near as the screen allows)."""
        self.walk_target = self._clamp_x(x)
        gap = self.walk_target - self.x_pos
        self.mode, self.jump_step, self.lift = "jump", "air", 1.0
        self.leap_v = self.lift_v = speed
        self.leap_vx = max(60.0, abs(gap) / (2 * speed / GRAVITY))
        self.facing.target = math.copysign(1.0, gap or 1.0)
        mixer.sfx("boing")

    def fly_to(self, x: float) -> None:
        """Across the screen through the air (for a skin that can fly)."""
        if self.mode != "idle":
            return
        self.fly_y0 = self.y_pos
        self._let_go()
        self.walk_target = self._clamp_x(x)
        if abs(self.walk_target - self.x_pos) > 60:
            self.mode, self.fly_from, self.fly_k = "fly", self.x_pos, 0.0
        elif self.y_pos < self._ground_y() - 1:
            self.mode, self.vx, self.fall_v, self.spin_v = "fall", 0.0, 0.0, 0.0

    # ---------- standing on other windows ----------

    def _feet(self) -> tuple[float, float]:
        """Where his feet are on the screen."""
        return self.x_pos + MID_X, self.y_pos + GROUND - self.lift

    def _let_go(self) -> None:
        self.perch, self.perch_box, self.perch_span, self.perch_v = 0, None, None, 0.0

    def _fall_off(self) -> None:
        """What he stood on is gone (moved, closed, covered): down he goes."""
        self._let_go()
        if self.mode not in ("idle", "walk", "jump"):
            return
        self._wake(quiet=True)
        self.y_pos -= self.lift
        self.lift = 0.0
        self.mode, self.vx, self.fall_v, self.spin, self.spin_v, self.peak_v = "fall", 0.0, 0.0, 0.0, 0.0, 0.0
        self.leaping, self.hop, self.to_ground = False, None, False
        self._set_face("surprised", 0.9)
        if not self.chat and not self.text and random.random() < 0.7:
            self.say(self.who.line("fell"))

    def hop_to(self, feet_x: float, feet_y: float) -> None:
        """Crouch, then leap through the air to land with his feet at this spot on the screen."""
        if self.mode not in ("idle", "walk"):
            return
        x0, y0 = self._feet()
        rise = max(70.0, y0 - feet_y + 62.0)          # how high above here the top of the leap is
        up = math.sqrt(2 * GRAVITY * rise)
        fall = rise - (y0 - feet_y)
        air_time = up / GRAVITY + math.sqrt(2 * max(1.0, fall) / GRAVITY)
        self.hop = ((feet_x - x0) / air_time, -up)
        self.crouch_for = 0.16 + min(0.2, rise / 2600)   # a bigger leap takes a longer wind-up
        self.facing.target = math.copysign(1.0, feet_x - x0) if abs(feet_x - x0) > 8 else 0.0
        self.mode, self.jump_step, self.step_t = "jump", "crouch", 0.0

    def hop_down(self) -> None:
        area = self._area()
        x, _ = self._feet()
        toward_home = 1 if self._home_x() + MID_X > x else -1
        x = _clamp(x + toward_home * random.uniform(110, 240), area.x() + 70, area.x() + area.width() - 70)
        self.hop_to(x, float(area.y() + area.height()))
        self.to_ground = self.mode == "jump"

    def _spots(self) -> list:
        """Window tops within reach that he isn't already on."""
        x, _ = self._feet()
        return [l for l in self.ledges if l.window != self.perch and l.right - l.left >= 120
                and abs(_clamp(x, l.left + 50, l.right - 50) - x) < 1300]

    def hop_up(self) -> bool:
        """Onto a window, if there's one to stand on."""
        spots = self._spots()
        if not spots or self.mode not in ("idle", "walk"):
            return False
        x, _ = self._feet()
        spot = random.choice(spots)
        self._wake(quiet=True)
        self.hop_to(_clamp(x + random.uniform(-140, 140), spot.left + 50, spot.right - 50), spot.y)
        return True

    def _desk(self, dt: float) -> None:
        """Keeps him in front of other apps, and keeps track of the window he stands on."""
        scale = self.devicePixelRatioF()
        self.top_t -= dt
        if self.top_t <= 0 and not self.test_top_off and QApplication.activePopupWidget() is None:
            self.top_t = 0.35
            x, y = self._feet()
            under = desk.keep_on_top(int(self.winId()), (x - 62, y - self.rig.height - 44, x + 62, y - 6), scale)
            if under and under != self.top_said:      # say it once per app, not three times a second
                print(f"back in front (he was under: {under})", flush=True)
            self.top_said = under
        if self.perch:
            box = desk.rect(self.perch, scale)
            area = self._area()
            if box is None or box[1] < area.y() + 150 or box[1] > area.y() + area.height() - 60:
                self._fall_off()
            else:
                old = self.perch_box or box
                moved = box[0] - old[0] if abs((box[2] - box[0]) - (old[2] - old[0])) < 1 else 0.0
                if moved:                             # the window is being dragged: he rides along
                    self.x_pos += moved
                    self.walk_target += moved
                    if self.perch_span:
                        self.perch_span = (self.perch_span[0] + moved, self.perch_span[1] + moved)
                self.perch_v += (moved / dt - self.perch_v) * min(1.0, dt * 10)
                self.perch_box = box
                x, _ = self._feet()
                if self.mode in ("idle", "walk") and not box[0] + 4 <= x <= box[2] - 4:
                    self._fall_off()
        self.ledge_t -= dt
        if self.ledge_t <= 0:
            self.ledge_t = 0.08 if self.mode == "fall" else 0.3
            area = self._area()
            self.ledges = desk.ledges((area.x(), area.y(), area.x() + area.width(), area.y() + area.height()),
                                      HEAD_ROOM_ON_WINDOW, scale) if self.sit_on_windows else []
            if self.perch and self.mode in ("idle", "walk"):
                x, _ = self._feet()
                span = next(((l.left, l.right) for l in self.ledges if l.window == self.perch and l.left <= x <= l.right), None)
                if span is None:                      # switched off, or another window now covers his spot
                    self._fall_off()
                else:
                    self.perch_span = span

    def poke(self) -> None:
        """Petted: a happy squish with hearts."""
        self._wake(quiet=True)
        self.life.note("pet")
        if self.rig.petted(self):
            return
        self.happy_t = 0.9
        self.squash.velocity += 3.0
        self._hearts(3)
        self._sparkles(MID_X, self._head_y() + 10, 2)
        mixer.sfx("squeak")
        if not self.text and not self.chat and random.random() < 0.5:
            self.say(self.who.line("poke"))

    def _hearts(self, count: int) -> None:
        for _ in range(count):
            self.particles.append(Particle(
                "heart", MID_X + random.uniform(-25, 25), self._head_y() + 10, random.uniform(-35, 35),
                -random.uniform(70, 120), life=random.uniform(0.9, 1.3), size=random.uniform(6, 9), gravity=40))

    def _sparkles(self, x: float, y: float, count: int) -> None:
        for _ in range(count):
            self.particles.append(Particle(
                "spark", x + random.uniform(-48, 48), y + random.uniform(0, 30), random.uniform(-20, 20),
                -random.uniform(30, 60), life=random.uniform(0.5, 0.8), size=random.uniform(5, 8),
                spin=random.uniform(-4, 4)))

    def _bang(self) -> None:
        """A startled "!" pops up beside his head."""
        x, y = 56.0, self._head_y() + 4
        if hasattr(self.rig, "bang_at"):
            x, y = self.rig.bang_at()
            y += GROUND - self.lift
        self.particles.append(Particle("bang", MID_X + x, y, 0, -40, life=0.8, size=30, gravity=60))

    def say(self, text: str, duration: float | None = None, keep: bool = False) -> None:
        """Show a speech bubble. The letters type in while his mouth moves. With a duration
        (seconds of recorded voice), the typing is paced to finish with the voice. keep=True
        leaves the bubble up until something else takes it down."""
        if not duration and self.clip is not None and not self.chat:
            self.voice.stop()             # he was saying a remark out loud: this takes its place
            self.clip = None
        self.text = text
        self.shown = 0.0
        if duration:
            self.type_speed = max(8.0, len(text) / max(0.5, duration * 0.92))
        else:
            self.type_speed = TYPE_SPEED
        self.hold = 99.0 if keep else 1.6 + 0.05 * len(text)
        self.bubble_alpha = 1.0
        self.pop.value = 0.4
        self.pop.velocity = 0.0

    def remark(self, text: str, aloud: bool = True) -> None:
        """Something he says off his own bat (not an answer): a bubble, and his voice if he's
        allowed. A mood at the front, like "[excited]", is acted out. Making the voice takes a
        second or two, so the bubble waits for it and they start together."""
        tag = re.match(r"\[(\w+)\]\s*", text)
        mood, text = (tag.group(1), text[tag.end():]) if tag else ("", text)
        self.life.spoke()
        if not (aloud and self.talk_aloud and mixer.volume > 0 and not self.test_mode):
            self._remark_now(text, mood, None)
            return
        self.job_n += 1
        self.aside = {"job": self.job_n, "text": text, "mood": mood, "t": self.t}
        self.voice.prepare(self.job_n, text, False)

    def _remark_now(self, text: str, mood: str, clip) -> None:
        if self.chat or self.mode in ("drag", "fall"):
            return                        # something else came up while his voice was being made
        self.say(text, duration=clip.duration if clip else None)
        if clip is not None:
            self.clip, self.clip_t = clip, 0.0
            self.voice.play(clip)
        if mood:
            self.mood, self.aside_on = mood, True
            self._act_out(mood)

    def _notice(self, dt: float) -> None:
        """Lets him remark on what he's noticed (life.py), when he's free to."""
        free = (self.wander and self.mode == "idle" and not self.text and not self.chat and not self.live
                and not self.entering and self.dizzy_t <= 0 and not self.rig.busy() and self.aside is None)
        if free and self.life.pending and self._others_talk():
            free = False                          # he waits his turn, and may well answer the other one
        said = self.life.step(dt, free)
        if self.aside_on and (not self.text or self.chat):   # the remark is over: so is its mood
            self.aside_on = False
            if not self.chat:
                self.mood = ""
        if not said or not self.who.has(said[0]):
            return
        kind, aloud = said
        if self.asleep:
            if kind != "back":
                return
            self._wake(quiet=True)                # you're back: that's worth waking up for
        self.remark(self.who.line(kind), aloud)

    def _landed_line(self, kind: str) -> None:
        """What he says after hitting the floor. Thrown often enough, he starts keeping count."""
        n, self.thrown_n = self.thrown_n, 0
        if self.chat:
            return
        if n >= 3 and self.who.has("grudge") and random.random() < 0.75:
            self.remark(self.who.line("grudge").replace("{n}", str(n)), aloud=True)
        else:
            self.say(self.who.line(kind))

    def _dust(self, count: int = 6) -> None:
        for i in range(count):
            side = -1 if i % 2 else 1
            self.particles.append(Particle(
                "dust", MID_X + side * random.uniform(18, 34), GROUND - 3,
                side * random.uniform(40, 90), -random.uniform(10, 35),
                life=random.uniform(0.35, 0.55), size=random.uniform(4, 7)))

    def _set_wander(self, on: bool) -> None:
        self.wander = on
        self.next_idea = random.uniform(5, 10)

    def _set_sit_on_windows(self, on: bool) -> None:
        self.sit_on_windows = on
        self.ledge_t = 0.0            # look again right away: switched off, he drops to the ground

    def _set_face(self, name: str, seconds: float) -> None:
        self.face = name
        self.face_t = seconds

    # ---------- talking to him ----------

    def start_listening(self, follow_up: bool = False, look: bool = False) -> None:
        """Show the mic and the glow, and start hearing what you say."""
        if self.chat == "listen":
            return
        if self.chat:
            self._stop_answer()       # clicking while he talks stops him and listens again
        elif self.clip is not None:
            self.voice.stop()         # he was saying a remark of his own: hush, and listen
            self.clip = None
        self.aside = None
        self.life.note("touch")
        self._wake(quiet=True)
        self._voice_back()            # it loads while you talk
        self.chat = "listen"
        self.chat_t = 0.0
        self.heard = ""
        self.follow_up = follow_up
        self.look_next = look
        if not follow_up:
            self.text = ""
            self.bubble_alpha = 0.0
        self.walk_target = self.x_pos
        if self.mode == "walk":
            self.mode = "idle"
        self.mic_pop.value = 0.0
        self.mic_pop.target = 1.0
        self.squash.velocity += 2.5
        self._sparkles(MID_X + 64, self._head_y(), 2)
        self.glow.fade_in(self.screen().geometry(), self.x_pos + MID_X, 0.6 if follow_up else 1.0)
        self.raise_()                 # keep him in front of the glow
        if not (self.live and follow_up):         # live mode doesn't beep on every turn
            mixer.sfx("listen")
        QTimer.singleShot(230, self._open_ears)   # after the beep, so the mic doesn't hear it

    def _open_ears(self) -> None:
        if self.chat == "listen" and not self.ears.listening:
            wait = config.LIVE_QUIET_END if self.live else config.FOLLOW_UP_WAIT if self.follow_up else None
            self.ears.start(wait)

    # ---------- live conversation ----------

    def start_live(self) -> None:
        """Hands-free mode: he listens, answers, listens again, until you say goodbye, click
        him, or nobody talks for a while. His opening line doubles as a sound check: the mic
        stays open while he says it, to learn how loud his own voice is in it."""
        if self.live:
            return
        if self.chat:
            self._stop_answer()
        self._wake(quiet=True)
        self.live = True
        self.calibrating = True
        self.barge_level = None
        self.chat = "think"
        self.chat_t = self.gap_t = 0.0
        self.brain_busy = False
        self.mood = ""
        self.mood_used = True
        self.icon = "dots"
        self.text = ""
        self.happy_t = 1.0
        self._on_sentence(self.who.line("live_hello"), wait=True)   # the sound check needs his voice
        print("live conversation: on", flush=True)

    def end_live(self, line: str = "") -> None:
        if not self.live:
            return
        self._stop_answer()
        self.live = False
        self.calibrating = False
        self.barge_level = None
        self.happy_t = 1.0
        self.say(line or self.who.line("live_bye"))
        mixer.sfx("heard")
        self._end_conversation()
        print("live conversation: off", flush=True)

    def _toggle_live(self) -> None:
        self.end_live() if self.live else self.start_live()

    def _watch_for_interrupt(self) -> None:
        """While he thinks and talks in live mode, keep the mic open just to notice you speaking."""
        if self.live and self.barge_level and self.chat in ("think", "speak") and not self.ears.listening:
            self.ears.start(watch_level=self.barge_level)

    def _on_interrupt(self) -> None:
        """You talked over him: he stops at once and listens. The ears are already recording."""
        if not self.live or self.calibrating or self.chat not in ("think", "speak"):
            return
        print("interrupted by your voice", flush=True)
        self._set_face("", 0.0)
        self.happy_t = 0.0
        self.brain.cancel()
        self.brain_busy = False
        self.voice.forget(self.job_n + 1)
        self.voice.stop()
        self.queue.clear()
        self.cloud.target = 0.0
        self.paw.target = 0.0
        self.caption = ""
        self.clip = None
        self.mood = ""
        self.text = ""
        self.chat = "listen"
        self.chat_t = 0.0
        self.heard = ""
        self.follow_up = True
        self.look_next = False
        self.mic_pop.target = 1.0
        self.squash.velocity += 2.0
        self.glow.fade_in(self.screen().geometry(), self.x_pos + MID_X, 1.0)

    def stop_listening(self) -> None:
        """You're done talking (clicked him again)."""
        if self.chat == "listen":
            self.ears.stop()

    def _stop_answer(self) -> None:
        """Stop thinking and speaking right now. The conversation itself stays open."""
        self.ears.cancel()
        self.brain.cancel()
        self.brain_busy = False
        self.voice.forget(self.job_n + 1)
        self.voice.stop()
        self.queue.clear()
        self.glow.fade_out()
        self.mic_pop.target = 0.0
        self.cloud.target = 0.0
        self.paw.target = 0.0
        self.caption = ""
        self.chat = ""
        self.mood = ""
        self.clip = None
        if self.text:
            self.shown = len(self.text)
            self.hold = 0.0

    def cancel_chat(self) -> None:
        self._stop_answer()
        self.live = self.calibrating = False
        self._end_conversation()

    def _end_conversation(self) -> None:
        """Close the chat. Its record opens in the Claude app, where you can keep typing."""
        if self.session_id and self.open_in_app:
            brain.open_in_app(self.session_id)
        if self.session_id:
            print(f"conversation over: {self.session_id}", flush=True)
        self.session_id = ""

    def _on_hotkey(self) -> None:
        if self.chat == "listen":
            self.stop_listening()
        else:
            self.start_listening()

    def _on_level(self, level: float) -> None:
        self.mic_target = level

    def _on_partial(self, text: str) -> None:
        if self.chat == "listen":
            if not self.heard:
                self.text = ""        # you started talking: his last bubble goes
            self.heard = text

    def _on_heard(self, text: str) -> None:
        """You stopped talking. Send it to Claude and start thinking."""
        if self.chat != "listen":
            return
        self.mic_pop.target = 0.0
        self.mic_target = 0.0
        text = text.strip()
        if not text:
            self.glow.fade_out()
            self.chat = ""
            if self.live:
                self.end_live(self.who.line("live_quiet"))   # a long silence
            elif self.follow_up:
                self._end_conversation()      # you had nothing more to say
            else:
                self.say(self.who.line("not_heard"))
            return
        print(f"heard: {text}", flush=True)
        if self.live and BYE_WORDS.match(text):
            self.end_live()
            return
        if not self.live and len(text) < 60 and LIVE_WORDS.search(text):
            self.glow.fade_out()
            self.chat = ""
            self.start_live()
            return
        if not self.live:
            mixer.sfx("heard")
        self.heard = text
        self.text = ""
        self.brain_busy = False
        if self.rig.hears(self, text):        # a skin can answer some things itself, without Claude
            self.glow.fade_out()
            return
        look = config.LOOK_AT_SCREEN and (self.look_next or bool(LOOK_WORDS.search(text)))
        self.life.note("chat", text)
        text += self.life.context(text)       # what he's noticed rides along (never shown or spoken)
        self.chat = "think"
        self.chat_t = 0.0
        self.gap_t = 0.0
        self.cloud.value = 0.0
        self.cloud.target = 1.0
        self.paw.target = 1.0
        self.icon = "look" if look else "dots"
        self.caption = ""
        self.mood = ""
        self.mood_used = False
        self.brain_busy = True
        self.queue.clear()
        if look:
            self.glow.snap_off()              # so the glow isn't in the picture
            QTimer.singleShot(160, lambda: self._look_then_ask(text))
        else:
            self.brain.ask(text, self.session_id)
            if self.live:                     # the glow stays on, low, for the whole conversation
                self.glow.fade_in(self.screen().geometry(), self.x_pos + MID_X, 0.3)
            else:
                self.glow.fade_out()
        if self.live:
            self.mic_pop.target = 0.7         # the mic badge stays too: he's still listening for you
            QTimer.singleShot(350, self._watch_for_interrupt)

    def _look_then_ask(self, text: str) -> None:
        if self.chat != "think":
            return
        shot = self._grab_screen()
        self.flash_t = 0.45
        mixer.sfx("shutter")
        self.brain.ask(text, self.session_id, shot)

    def _grab_screen(self) -> Path:
        """Save a picture of the screen the mouse is on, for Claude to look at."""
        screen = QGuiApplication.screenAt(QCursor.pos()) or self.screen()
        pix = screen.grabWindow(0)
        if pix.width() > 2000:
            pix = pix.scaledToWidth(2000, Qt.SmoothTransformation)
        folder = self.who.folder / "shots"
        folder.mkdir(parents=True, exist_ok=True)
        for old in sorted(folder.glob("screen-*.jpg"))[:-4]:   # keep only the last few
            old.unlink(missing_ok=True)
        path = folder / f"screen-{datetime.now():%Y%m%d-%H%M%S}.jpg"
        pix.save(str(path), "JPG", 88)
        print(f"looked at the screen: {path.name} ({pix.width()}x{pix.height()})", flush=True)
        return path

    def _on_mood(self, mood: str) -> None:
        if self.chat in ("think", "speak") and not self.mood:
            self.mood = mood

    def _on_tool(self, name: str, what: str) -> None:
        """Claude Code started using a tool: show it in the thought cloud."""
        if self.chat not in ("think", "speak"):
            return
        icon = "look" if name == "Read" else "search"
        if icon == "search" and self.icon != "search":
            mixer.sfx("search")
        self.icon = icon
        if what and icon == "search":
            self.caption = what
            print(f"searching: {what}", flush=True)

    def _on_sentence(self, text: str, wait: bool = False) -> None:
        """One more sentence to say. If his voice is still loading (the studio voices need about
        20 seconds after he starts) he just shows the words, unless wait=True."""
        if self.chat not in ("think", "speak"):
            return
        self.job_n += 1
        self.queue.append({"job": self.job_n, "text": text, "clip": None, "ready": False})
        self.voice.prepare(self.job_n, text, wait)

    def announce(self, text: str) -> None:
        """Say something out loud that didn't come from Claude."""
        if self.chat not in ("think", "speak"):
            self.chat = "think"
            self.chat_t = self.gap_t = 0.0
            self.mood_used = True
            self.mood = ""
            self.text = ""
        self._on_sentence(text)

    def _pick_voice(self, voice: str = "", pitch: float = 0.0) -> None:
        """Change his voice or pitch from the menu: save it, and let him say something in it."""
        choice.voice = voice or choice.voice
        choice.pitch = pitch or choice.pitch
        print(f"voice: {choice.voice}, pitch {choice.pitch}", flush=True)
        try:
            choice.save()
        except OSError as e:
            print(f"voice: couldn't save that ({e})", flush=True)
        self._load_voice()
        if self.chat and self.session_id or self.live or self.chat == "listen" or self.brain_busy:
            return                                    # mid-conversation: his next sentence uses it
        self._stop_answer()                           # still saying the last sample: cut it short
        self._wake(quiet=True)
        self.chat = "think"
        self.chat_t = self.gap_t = 0.0
        self.mood_used = True
        self.text = ""
        self._on_sentence(self.who.sample, wait=True)

    def _voice_menu(self, menu: QMenu) -> None:
        def sub(parent: QMenu, title: str) -> QMenu:
            m = parent.addMenu(title)
            m.setWindowFlags(m.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
            m.setAttribute(Qt.WA_TranslucentBackground)
            return m

        def add(m: QMenu, title: str, on: bool, pick) -> None:
            action = m.addAction(title)
            action.setCheckable(True)
            action.setChecked(on)
            action.triggered.connect(lambda _checked=False: pick())

        people = sub(menu, f"Character: {self.who.name}")
        for who in characters.CHARACTERS.values():
            add(people, who.name, who is self.who, lambda w=who: self.become(w))
        more = sub(menu, "Bring out another")
        for who in characters.CHARACTERS.values():
            more.addAction(who.name, lambda w=who: self._bring(w))
        top = sub(menu, f"Voice: {label(choice.voice)}")
        for title, names in groups():
            m = sub(top, title)
            for name in names:
                add(m, label(name), name == choice.voice, lambda n=name: self._pick_voice(voice=n))
        top.addSeparator()
        m = sub(top, "How small he sounds")
        for title, pitch in PITCHES:
            add(m, title, abs(pitch - choice.pitch) < 0.01, lambda v=pitch: self._pick_voice(pitch=v))

    def _on_voice(self, job: int, clip) -> None:
        if self.aside and self.aside["job"] == job:           # the voice for a remark of his own
            aside, self.aside = self.aside, None
            if self.t - aside["t"] < 9:
                self._remark_now(aside["text"], aside["mood"], clip)
            return
        for item in self.queue:
            if item["job"] == job:
                item["clip"] = clip
                item["ready"] = True

    def _on_done(self, session_id: str, answer: str) -> None:
        if not self.brain_busy:
            return
        self.brain_busy = False
        self.session_id = session_id or self.session_id
        print(f"answer [{self.mood or 'no mood'}]: {answer}", flush=True)

    def _on_trouble(self, message: str) -> None:
        """The mic, Whisper or Claude Code failed: stop, and say what went wrong."""
        print(f"trouble: {message}", flush=True)
        self._stop_answer()
        self.live = self.calibrating = False
        self.session_id = ""
        self._set_face("", 0)
        self.say(message)

    def _chat_step(self, dt: float) -> None:
        """While thinking or speaking: say the next sentence when it's ready, and notice the end."""
        if self.chat not in ("think", "speak"):
            return
        if self.text and (self.shown < len(self.text) or self._voice_playing()):
            self.gap_t = 0.0
            return                                    # mid-sentence
        if self.queue and self.queue[0]["ready"]:
            self._say_next()
            return
        self.gap_t += dt
        if self.brain_busy or self.queue:             # more is coming
            if self.chat == "speak" and self.gap_t > 0.8 and not self.queue:
                self.chat = "think"                   # a long wait (a web search): back to thinking
                self.chat_t = 0.0
                self.cloud.target = 1.0
                self.paw.target = 1.0
                self.hold = 0.0
        elif self.chat == "think" or self.gap_t > 0.5:
            self._end_turn()

    def _say_next(self) -> None:
        item = self.queue.pop(0)
        first = self.chat == "think"
        self.chat = "speak"
        self.chat_t = 0.0
        self.gap_t = 0.0
        self.cloud.target = 0.0
        self.paw.target = 0.0
        self.caption = ""
        self.icon = "dots"
        self.clip = item["clip"]
        self.clip_t = 0.0
        if self.calibrating:
            self.ears.start(watch_level=99.0)     # listen to himself: nothing is that loud
        if self.clip is not None:
            self.voice.play(self.clip)
        self.say(item["text"], duration=self.clip.duration if self.clip else None, keep=True)
        if first:
            mixer.sfx("pop")
            self.raise_()
        if not self.mood_used and self.mood:
            self.mood_used = True
            self._act_out(self.mood)

    def _act_out(self, mood: str) -> None:
        """Claude tagged the answer with a mood: show it."""
        if mood == "happy":
            self.happy_t = 1.1
        elif mood == "excited":
            self._set_face("star", 1.8)
            self._sparkles(MID_X, self._head_y() - 10, 5)
            self.jump()
        elif mood == "love":
            self._set_face("heart", 2.0)
            self._hearts(4)
        elif mood == "surprised":
            self._set_face("surprised", 1.3)
            self._bang()
            self.squash.velocity -= 3.5
        elif mood == "evil":
            mixer.sfx("doom")
        # sad and sleepy (and most of a puppet skin's moods) last for the whole answer: see _pose

    def _end_turn(self) -> None:
        """He has finished answering."""
        self.chat = ""
        self.clip = None
        self.mood = ""
        self.cloud.target = 0.0
        self.paw.target = 0.0
        self.hold = 2.4                               # the last sentence lingers, then fades
        if self.live:
            if self.calibrating:              # he just said his opening line with the mic open
                self.calibrating = False
                echo = self.ears.watch_peak
                level = max(0.03, echo * 2.2)     # you must be clearly louder than his echo
                self.barge_level = level if config.INTERRUPT_BY_VOICE and level < 0.2 else None
                print(f"live: his voice reaches the mic at {echo:.3f}; talking over him is "
                      + (f"on (above {level:.3f})" if self.barge_level else "off (too much echo, or turned off)"),
                      flush=True)
            self.ears.cancel()                # close the watching mic; open the real one
            self.start_listening(follow_up=True)
        elif self.keep_listening and self.session_id:
            self.start_listening(follow_up=True)
        else:
            self._end_conversation()

    # ---------- every frame ----------

    def _tick(self) -> None:
        now = self.clock.elapsed()
        dt = min(0.05, (now - self.last_ms) / 1000.0)
        self.last_ms = now
        if dt <= 0:
            return
        self.t += dt
        self.chat_t += dt
        self.mic_level += ((self.mic_target if self.chat == "listen" else 0.0) - self.mic_level) * min(1.0, dt * 14)
        self._blink(dt)
        self._look(dt)
        self._desk(dt)
        {"idle": self._idle, "walk": self._walk, "jump": self._jump,
         "drag": self._drag, "fall": self._fall, "fly": self._fly}[self.mode](dt)
        self._speech(dt)
        self._chat_step(dt)
        self._sleep(dt)
        self._ideas(dt)
        self._notice(dt)
        self._together(dt)
        self._rest_voice(dt)
        for name in ("happy_t", "face_t", "dizzy_t", "flash_t", "yawn_t"):
            setattr(self, name, max(0.0, getattr(self, name) - dt))
        for spring in (self.squash, self.tilt, self.facing, self.pop, self.mic_pop, self.cloud, self.paw,
                       self.tumble):
            spring.step(dt)
        for q in self.particles:
            q.step(dt)
        self.particles = [q for q in self.particles if q.alive]
        self.rig.step(dt, self)
        self.glow.step(dt, self.mic_level)
        pose = self._pose()
        for name, spring in self.smooth.items():      # the springy parts chase where the pose wants them
            spring.target = getattr(pose, name)
            if self.pose is None:
                spring.value, spring.velocity = spring.target, 0.0
            setattr(pose, name, spring.step(dt))
        self.pose = pose
        # Fast movement gets a frame for every screen refresh, so it's as smooth as the mouse
        # pointer. Sitting still needs fewer, and asleep fewer again: less work for the PC.
        want = self._frame_ms()
        if want != self.timer.interval():
            self.timer.setInterval(want)
        self.move(round(self.x_pos), round(self.y_pos))
        self.update()   # ask Qt to call paintEvent

    def _frame_ms(self) -> int:
        """How long until the next picture of him. Every one costs the PC work, so: no more than it takes."""
        if self.mode in ("drag", "fall", "fly", "jump") or abs(self.tumble.value) > 0.5:
            return self.fast_ms
        if (self.mode != "idle" or self.text or self.chat or self.live or self.particles or self.rig.busy()
                or self.yawn_t > 0 or self.dizzy_t > 0 or self.happy_t > 0 or self.flash_t > 0 or self.press_at is not None
                or abs(self.squash.velocity) > 0.25 or abs(self.tilt.velocity) > 12 or abs(self.facing.velocity) > 1.5
                or self.cloud.value > 0.03 or self.mic_pop.value > 0.03):
            return 16
        if self.asleep or self.life.full:             # asleep, or something else fills the screen
            return 50
        return 33

    def _idle(self, dt: float) -> None:
        self.y_pos = self._floor_y()
        self.lift = 0.0
        if self.asleep:               # slow, deep breaths
            self.squash.target = 0.05 + 0.04 * math.sin(self.t * 1.3)
            self.tilt.target = 3.0
            self.facing.target = 0.0
        elif self.dizzy_t > 0:        # wobbling about
            self.squash.target = 0.02 * math.sin(self.t * 5)
            self.tilt.target = 9.0 * math.sin(self.t * 4.2)
            self.facing.target = 0.5 * math.sin(self.t * 2.1)
        elif self.chat == "listen":   # stands up tall, perks up when you speak
            self.squash.target = -0.02 + 0.02 * math.sin(self.t * 2.4) - 0.05 * self.mic_level
            self.tilt.target = 0.0
            self.facing.target = self.look_x * 0.6
        elif self.chat == "think":    # slow sway, face turned a little aside
            self.squash.target = 0.02 * math.sin(self.t * 1.6)
            self.tilt.target = -4.0 + 2.5 * math.sin(self.t * 1.3)
            self.facing.target = -0.35
        else:
            self.squash.target = 0.025 * math.sin(self.t * 2.4)   # breathing
            self.tilt.target = 0.0
            self.facing.target = self.look_x * 0.6                  # turns a little toward the mouse
        self.tilt.target -= _clamp(self.perch_v * 0.02, -13.0, 13.0)   # the window moves: he leans to keep his balance
        if self.then_home and not self.perch and not self.chat:
            self.then_home = False
            self.go_home()

    def _walk(self, dt: float) -> None:
        self.y_pos = self._floor_y()
        self.walk_target = self._clamp_x(self.walk_target)
        gap = self.walk_target - self.x_pos
        if abs(gap) < 1.5:
            self.x_pos = self.walk_target
            self.mode = "idle"
            self.lift = 0.0
            self.walk_v = 0.0
            self.squash.velocity += 0.6
            return
        # He picks up speed, and slows down in time to stop on the spot instead of at a dead halt.
        top = min(WALK_SPEED, math.sqrt(2 * WALK_PUSH * abs(gap)) + 12)
        self.walk_v = min(top, self.walk_v + WALK_PUSH * dt)
        pace = self.walk_v / WALK_SPEED
        self.x_pos += math.copysign(min(abs(gap), self.walk_v * dt), gap)
        self.walk_phase += dt * 9.0 * pace                      # his feet keep time with the ground
        self.lift = abs(math.sin(self.walk_phase)) * 3.5 * pace   # bob up on each step
        self.tilt.target = math.sin(self.walk_phase) * 5.0 * pace - _clamp(self.perch_v * 0.02, -13.0, 13.0)
        self.facing.target = math.copysign(1.0, gap)
        self.squash.target = 0.03 * math.cos(self.walk_phase * 2) * pace

    def _jump(self, dt: float) -> None:
        self.y_pos = self._floor_y()
        self.step_t += dt
        gap = self.walk_target - self.x_pos
        if self.jump_step == "crouch":          # squash down to get ready
            self.lift = 0.0
            self.squash.target = 0.2
            if self.hop and self.step_t > self.crouch_for:      # a leap to somewhere: now he's a thing in the air
                (self.vx, self.fall_v), self.hop = self.hop, None
                self._let_go()
                self.mode, self.leaping, self.spin, self.spin_v, self.peak_v = "fall", True, 0.0, 0.0, 0.0
                self.squash.target = -0.14
                self.squash.velocity -= 3.0
                mixer.sfx("boing")
                return
            if not self.hop and self.step_t > 0.15:
                self.jump_step = "air"
                self.lift_v = self.leap_v
                self.squash.target = -0.12
                self.squash.velocity -= 2.5
                mixer.sfx("boing")
        elif self.jump_step == "air":           # stretch on the way up
            self.lift_v -= GRAVITY * dt
            self.lift += self.lift_v * dt
            if abs(gap) > 2:                    # a jump while walking keeps going forward
                self.x_pos += math.copysign(min(abs(gap), self.leap_vx * dt), gap)
            self.squash.target = -0.1 if self.lift_v > 0 else -0.03
            if self.lift <= 0.0:                # squish on landing
                self.lift = 0.0
                self.jump_step = "land"
                self.step_t = 0.0
                self.squash.target = 0.0
                self.squash.value = 0.22
                self.squash.velocity = 1.5
                self._dust()
        elif self.step_t > 0.22:
            self.mode = "walk" if abs(gap) > 2 else "idle"

    def _fly(self, dt: float) -> None:
        """Up, across in a long arc, and down again. The whole window moves, so there's no ceiling."""
        gap = self.walk_target - self.fly_from
        self.fly_k = min(1.0, self.fly_k + dt * 300 / max(abs(gap), 1.0))
        k = self.fly_k
        arc = max(0.0, math.sin(math.pi * k))
        self.lift = 0.0
        ease = k * k * (3 - 2 * k)                                  # slow, fast, slow
        self.x_pos = self.fly_from + gap * ease
        ground = self._ground_y()
        self.y_pos = self.fly_y0 + (ground - self.fly_y0) * ease - 210 * arc ** 0.7 - 12 * math.sin(self.t * 3) * arc
        self.facing.target = math.copysign(1.0, gap)
        self.tilt.target = -math.copysign(14.0, gap) * math.cos(math.pi * k)     # nose up, then down
        self.squash.target = 0.0
        if random.random() < dt * 14:
            self.particles.append(Particle(
                "spark", MID_X - math.copysign(80, gap), GROUND - 25 + random.uniform(-8, 8),
                -math.copysign(40, gap), 25, life=0.7, size=random.uniform(4, 7), spin=3))
        if k >= 1.0:
            self.mode = "idle"
            self.walk_target = self.x_pos
            self.squash.velocity += 2.5
            self._dust()

    def _hand_now(self) -> QPointF:
        return QPointF(self.hand_test) if self.hand_test is not None else QPointF(QCursor.pos())

    def _grab(self, local: QPointF) -> None:
        """Picked up. `local` is where in the window you took hold of him."""
        turned = math.radians(self.tumble.value)                 # not 0 if you caught him mid-tumble
        dx, dy = local.x() - MID_X, local.y() - (GROUND - self.lift - self.skin.MIDDLE)
        c, s = math.cos(-turned), math.sin(-turned)
        gx, gy = dx * c - dy * s, dx * s + dy * c                 # the same spot, measured on an upright him
        reach = self.rig.height - self.skin.MIDDLE + self.skin.HEAD_ROOM * 0.6
        spot = (gx, gy - self.skin.MIDDLE)
        gx, gy = _clamp(gx, -58.0, 58.0), _clamp(gy, -reach, self.skin.MIDDLE - 2.0)
        self.grab = self.grab_to = QPointF(gx, gy)
        if hasattr(self.rig, "take"):                             # a puppet: by the outer end of a limb, not its root
            ex, ey = self.rig.take(*spot)
            self.grab_to = QPointF(ex, ey + self.skin.MIDDLE)
        self._hang_from()
        self.swing = self.hang_rest - turned
        if abs(math.sin(self.swing)) < 0.05 and math.cos(self.swing) < 0:
            self.swing += 0.08                                    # held by his feet, perfectly balanced: tip him
        self.swing_v = -math.radians(self.spin_v) if self.mode == "fall" else 0.0
        self.hand = self._hand_now()
        self.hand_v = QPointF(0.0, 0.0)
        self._wake(quiet=True)
        self._let_go()
        self.y_pos -= self.lift
        self.mode, self.lift, self.leaping, self.hop, self.to_ground = "drag", 0.0, False, None, False
        self.happy_t = self.dizzy_t = 0.0
        self.entering = False

    def _hang_from(self) -> None:
        """Works out how he hangs from the spot you are holding."""
        gx, gy = self.grab.x(), self.grab.y()
        length = math.hypot(gx, gy)
        if length < 14.0:                                         # held by his middle: he just hangs upright
            self.hang_len, self.hang_rest = 14.0, 0.0
        else:                                                     # his middle wants to be straight below your hand
            self.hang_len, self.hang_rest = length, math.atan2(-gx, -gy)

    def _drag(self, dt: float) -> None:
        """Being carried. He hangs from the spot you grabbed and swings from it like a pendulum:
        move your hand and his weight lags behind, stop and he swings on and settles."""
        cur = self._hand_now()
        speed = (cur - self.hand) / dt
        self.hand = cur
        before = QPointF(self.hand_v)
        self.hand_v += (speed - self.hand_v) * min(1.0, dt * 30)
        ax = _clamp((self.hand_v.x() - before.x()) / dt, -9000.0, 9000.0)     # how hard your hand speeds up
        ay = _clamp((self.hand_v.y() - before.y()) / dt, -9000.0, 9000.0)
        left = self.grab_to - self.grab
        if abs(left.x()) + abs(left.y()) > 0.05:                  # he slips through your fingers, to the end of that part
            was = self.hang_rest
            self.grab += left * min(1.0, dt * 13)
            self._hang_from()
            self.swing += (self.hang_rest - was + math.pi) % math.tau - math.pi       # without turning him with a jerk
        lever = self.hang_len / (self.hang_len ** 2 + SWING_SPREAD ** 2)
        steps = int(dt / 0.003) + 1
        h = dt / steps
        for _ in range(steps):
            # Gravity pulls his middle to straight below your hand. Jerking your hand sideways
            # is, to him, the same as gravity leaning the other way.
            pull = lever * (-ax * SWING_FOLLOW * math.cos(self.swing)
                            - (SWING_GRAVITY - ay * SWING_FOLLOW) * math.sin(self.swing))
            self.swing_v += (pull - SWING_DAMPING * self.swing_v) * h
            self.swing_v = _clamp(self.swing_v, -30.0, 30.0)
            self.swing += self.swing_v * h
        turned = self.hang_rest - self.swing
        self.spin = math.degrees(turned)
        self.tumble.value, self.tumble.velocity = self.spin, 0.0
        c, s = math.cos(turned), math.sin(turned)
        gx, gy = self.grab.x(), self.grab.y()
        # Put the window where the spot you grabbed lands exactly under the pointer.
        self.x_pos = cur.x() - (MID_X + gx * c - gy * s)
        self.y_pos = cur.y() - (GROUND - self.skin.MIDDLE + gx * s + gy * c)
        self.lift = 0.0
        self.tilt.target = 0.0
        yank = math.hypot(ax, ay)
        self.squash.target = -0.05 - min(0.08, yank * 0.00001)   # stretches when you yank him
        if math.hypot(self.hand_v.x(), self.hand_v.y()) > 300 or abs(self.swing_v) > 2.6:
            self.rough_t = 0.45
        self.rough_t = max(0.0, self.rough_t - dt)

    def _fall(self, dt: float) -> None:
        """In the air: dropped, thrown, or arriving. Gravity, wall bounces, floor bounces."""
        floor = self._ground_y()
        was_y = self.y_pos
        self.fall_v += GRAVITY * dt
        self.y_pos += self.fall_v * dt
        self.x_pos += self.vx * dt
        self.spin += self.spin_v * dt                       # keeps turning the way he was let go
        if self.skin.LANDS_ON_FEET and self.fall_v > 0:     # on the way down, he turns feet first
            self.spin += (round(self.spin / 360) * 360 - self.spin) * min(1.0, dt * 9)
            self.spin_v *= max(0.0, 1.0 - dt * 7)
        ledge, box = None, None
        if self.fall_v > 0 and not self.entering and not self.to_ground:   # coming down: a window top in the way?
            x = self.x_pos + MID_X
            for l in self.ledges:
                crossed = was_y + GROUND - 1 <= l.y <= self.y_pos + GROUND and l.left + 6 <= x <= l.right - 6
                if crossed and (ledge is None or l.y < ledge.y):
                    ledge = l
            box = desk.rect(ledge.window, self.devicePixelRatioF()) if ledge else None
            if box:
                floor = ledge.y - GROUND
            else:
                ledge = None
        self.tumble.value = self.spin
        self.tumble.velocity = 0.0
        # A leap he chose: nose up on the way up, nose down on the way down.
        self.tilt.target = (math.copysign(1.0, self.vx or 1.0) * math.degrees(math.atan2(self.fall_v, abs(self.vx) + 320)) * 0.6
                            if self.leaping else 0.0)
        self.peak_v = max(self.peak_v, math.hypot(self.vx, self.fall_v))
        lo, hi = self._x_limits()
        if self.x_pos < lo or self.x_pos > hi:              # hit the side of the screen
            self.x_pos = max(lo, min(hi, self.x_pos))
            if abs(self.vx) > 150:
                mixer.sfx("bonk")
                self.squash.velocity += 2.5
            self.vx = -self.vx * 0.55
            self.spin_v = -self.spin_v * 0.5
        self.squash.target = -0.08
        if self.y_pos < floor:
            return
        self.y_pos = floor
        hit = min(1.0, abs(self.fall_v) / 1400)
        self._dust(int(4 + 6 * hit))
        self.squash.value = 0.08 + 0.2 * hit
        self.squash.velocity = 1.5
        if self.fall_v > BOUNCE_ABOVE and not self.leaping:   # boing: back up, a bit slower
            mixer.sfx("thud")
            self.fall_v = -self.fall_v * 0.42
            self.vx *= 0.7
            self.spin_v *= 0.6
            return
        # Landed for good.
        self.mode = "idle"
        self.to_ground = False
        self.vx = 0.0
        self.fall_v = 0.0
        self.tumble.value = (self.spin + 180) % 360 - 180   # the spring rolls him back upright
        self.spin = self.spin_v = 0.0
        self.walk_target = self.x_pos
        self.walk_v = 0.0
        peak, self.peak_v = self.peak_v, 0.0
        hard, self.launch_v = self.threw_hard(), 0.0
        if ledge:                                           # he's on a window now
            self.perch, self.perch_box, self.perch_span = ledge.window, box, (ledge.left, ledge.right)
        if self.leaping:                                    # he meant to do that: a neat landing
            self.leaping = False
            self.mode, self.jump_step, self.step_t = "jump", "land", 0.0
            mixer.sfx("thud")
            if ledge and not self.chat and not self.text and random.random() < 0.5:
                self.say(self.who.line("perch"))
            return
        if self.entering:
            self.entering = False
            self.happy_t = 1.4
            self.say(self.who.hello())
            mixer.sfx("pop")
        elif peak > DIZZY_ABOVE and (hard or not self.skin.LANDS_ON_FEET):
            if self.skin.LANDS_ON_FEET:
                self._set_face("surprised", 1.3)
                self._bang()
            else:
                self.dizzy_t = 2.6
            self._landed_line("dizzy")
        elif peak > 900 and not self.text and not self.chat and random.random() < 0.6:
            self._landed_line("drop")
        self.thrown_n = 0

    def _blink(self, dt: float) -> None:
        if self.blink_t >= 0:
            self.blink_t += dt
            if self.blink_t > 0.16:
                self.blink_t = -1.0
                # Now and then a quick double blink.
                self.next_blink = 0.15 if random.random() < 0.2 else random.uniform(2.0, 5.5)
        else:
            self.next_blink -= dt
            if self.next_blink <= 0:
                self.blink_t = 0.0

    def _blink_amount(self) -> float:
        if self.blink_t < 0:
            return 0.0
        return math.sin(math.pi * self.blink_t / 0.16)

    def _look(self, dt: float) -> None:
        """His eyes follow the mouse pointer (or look ahead while walking, or up while thinking)."""
        if self.mode == "walk":
            tx, ty = self.facing.target * 0.8, 0.0
        elif self.chat == "think" and self.mode == "idle":
            tx, ty = -0.6 + 0.15 * math.sin(self.t * 0.9), -0.85
        else:
            cur = QCursor.pos()
            dx = cur.x() - (self.x_pos + MID_X)
            dy = cur.y() - (self.y_pos + GROUND - 50 - self.lift)
            dist = math.hypot(dx, dy) or 1.0
            reach = min(1.0, dist / 200.0)
            tx, ty = dx / dist * reach, dy / dist * reach
            # Nobody stares at one thing forever. Now and then his eyes wander off for a moment.
            self.glance_t -= dt
            if self.glance_t <= 0 and self.mode == "idle" and not self.chat:
                self.glance_t = random.uniform(5, 13)
                self.glance = (random.uniform(-0.9, 0.9), random.uniform(-0.5, 0.2), random.uniform(0.5, 1.3))
            if self.glance[2] > 0:
                self.glance = (self.glance[0], self.glance[1], self.glance[2] - dt)
                if self.mode == "idle" and not self.chat:
                    tx, ty = self.glance[0], self.glance[1]
        # Eyes dart: they close most of the gap at once and then settle, they don't glide.
        k = min(1.0, dt * (22 if math.hypot(tx - self.look_x, ty - self.look_y) > 0.25 else 9))
        self.look_x += (tx - self.look_x) * k
        self.look_y += (ty - self.look_y) * k

    def _voice_playing(self) -> bool:
        return self.clip is not None and self.clip_t < self.clip.duration

    def _speech(self, dt: float) -> None:
        """Types the bubble's letters in, moves his mouth, and fades the bubble when it's done."""
        target, wide = 0.0, 0.0
        if self.clip is not None:
            self.clip_t += dt
            heard = mixer.since("voice")                    # the speakers' own clock, when they have started
            if heard is not None and heard < self.clip_t + 0.5:
                self.clip_t = heard
            if self._voice_playing():
                # The sound takes a moment to reach the speakers. His mouth runs on the time you
                # hear, and a touch ahead of it: lips move just before the sound comes out.
                heard = self.clip_t - mixer.latency + 0.07
                target = min(1.0, 1.2 * self.clip.mouth_at(heard))   # loudness opens his mouth...
                if self.text:                               # ...and the letter being said shapes it
                    at = int(_clamp(heard / self.clip.duration, 0.0, 0.999) * len(self.text))
                    opens, wide = _mouth_shape(self.text[at])
                    target *= 0.55 + 0.45 * opens
        if self.text:
            if self.shown < len(self.text):
                self.shown = min(len(self.text), self.shown + dt * self.type_speed)
                if self.clip is None:                       # no voice: mouth the letters as they appear
                    opens, wide = _mouth_shape(self.text[min(len(self.text) - 1, int(self.shown))])
                    target = 0.6 * opens
            elif not self._voice_playing():
                self.hold -= dt
                if self.hold <= 0:
                    self.bubble_alpha -= dt * 4
                    if self.bubble_alpha <= 0:
                        self.text = ""
                        self.bubble_alpha = 0.0
        # His jaw is a weight on a spring: it starts moving gently, swings open fast and eases
        # shut slower. (Sliding straight to the new place each frame is what made it look like a
        # flapping hinge.) The spring lags a few hundredths of a second, hence the head start above.
        rate = 40.0 if target > self.mouth else 22.0
        steps = int(dt / 0.004) + 1
        for _ in range(steps):
            self.mouth_v += (rate * rate * (target - self.mouth) - 2 * rate * self.mouth_v) * dt / steps
            self.mouth += self.mouth_v * dt / steps
        if not 0.0 <= self.mouth <= 1.0:
            self.mouth, self.mouth_v = _clamp(self.mouth, 0.0, 1.0), 0.0
        self.mouth_wide += (wide - self.mouth_wide) * min(1.0, dt * 12)

    def _sleep(self, dt: float) -> None:
        """Left alone for a few minutes, he yawns and dozes off. The mouse coming near wakes him."""
        cur = QCursor.pos()
        moved = cur != self.last_cursor
        self.last_cursor = cur
        near = moved and math.hypot(cur.x() - (self.x_pos + MID_X), cur.y() - (self.y_pos + GROUND - 50)) < 110
        if self.asleep:
            if near and self.yawn_t <= 0:
                self._wake()
                return
            self.next_z -= dt
            if self.next_z <= 0 and self.yawn_t <= 0 and not getattr(self.rig, "settling", False):
                self.next_z = 1.5
                self.particles.append(Particle("z", MID_X + 40, self._head_y() + 8, 14, -26,
                                               life=2.3, size=random.uniform(13, 17)))
            return
        if self.chat or self.mode in ("drag", "fall") or near:
            self.idle_for = 0.0
            return
        self.idle_for += dt
        if self.idle_for > config.SLEEP_AFTER and self.mode == "idle" and not self.text:
            self.asleep = True
            self.yawn_t = 1.5
            self.next_z = 2.2
            mixer.sfx("yawn")

    def _wake(self, quiet: bool = False) -> None:
        self.idle_for = 0.0
        if not self.asleep:
            return
        self.asleep = False
        self.yawn_t = 0.0
        self.particles = [q for q in self.particles if q.kind != "z"]      # awake: no more z's
        if quiet:
            return
        self._set_face("surprised", 1.0)
        self._bang()
        self.squash.velocity -= 4.0
        mixer.sfx("wake")
        if random.random() < 0.6:
            self.say(self.who.line("wake"))

    def _ideas(self, dt: float) -> None:
        """When left alone, now and then he strolls, hops or hums."""
        if (not self.wander or self.mode != "idle" or self.text or self.chat or self.asleep or self.dizzy_t > 0
                or self.rig.busy() or self.then_home):
            return
        self.next_idea -= dt
        if self.next_idea > 0:
            return
        self.next_idea = random.uniform(7, 16)
        if self.perch and random.random() < 0.16:     # had enough of this window
            self.hop_down()
            return
        if random.random() < 0.2 and self.hop_up():   # that window looks comfortable
            return
        if self.rig.idea(self):
            return
        roll = random.random()
        if roll < 0.55:
            self.wander_walk()
        elif roll < 0.8:
            self.jump()
        elif not self._others_talk():                 # small talk: out loud about one time in three
            self.remark(self.who.line("idle"), aloud=random.random() < 0.35)

    # ---------- drawing ----------

    def _pose(self) -> Pose:
        pose = Pose(
            squash=self.squash.value, lift=self.lift, tilt=self.tilt.value, facing=self.facing.value,
            blink=self._blink_amount(), look_x=self.look_x, look_y=self.look_y, mouth=self.mouth,
            mouth_wide=self.mouth_wide,
            twinkle=0.5 + 0.5 * math.sin(self.t * 3.0),
        )
        pose.tumble = self.tumble.value
        breathe = math.sin(self.t * 2.4)
        pose.arm_l = pose.arm_r = 28 + 3 * breathe
        pose.antenna = -self.tilt.value * 1.5 + 5 * math.sin(self.t * 1.7)
        talking = bool(self.text) and (self.shown < len(self.text) or self._voice_playing())
        if self.mode == "walk":
            s = math.sin(self.walk_phase)
            pose.foot_l = max(0.0, s) * 5
            pose.foot_r = max(0.0, -s) * 5
            pose.arm_l = 30 + 14 * s
            pose.arm_r = 30 - 14 * s
        elif self.mode == "jump":
            if self.jump_step == "air":
                pose.arm_l = pose.arm_r = 120
                pose.antenna += max(-15.0, min(15.0, self.lift_v * 0.03))
            elif self.jump_step == "crouch":
                pose.arm_l = pose.arm_r = 15
            else:
                pose.arm_l = pose.arm_r = 55
        elif self.mode == "fall" and self.leaping:    # a leap he chose: arms up, eyes on where he's going
            pose.arm_l = pose.arm_r = 118
            pose.antenna -= _clamp(self.fall_v * 0.02, -18.0, 18.0)
            pose.eye_size = 1.08
        elif self.mode == "drag":
            # Held: his arms and sprout hang straight down whichever way up he is, and trail
            # behind when he swings. Shake him about and he flails and shuts his eyes.
            pose.dangle = 1.0
            down = _clamp(self.spin, -150.0, 150.0) + _clamp(math.degrees(self.swing_v) * 5, -40.0, 40.0)
            wave = 12 * math.sin(self.t * 16)
            wild = min(1.0, self.rough_t / 0.25)
            pose.arm_l = (38 + down) * (1 - wild) + (122 + wave) * wild
            pose.arm_r = (38 - down) * (1 - wild) + (122 - wave) * wild
            pose.antenna = -down * 0.6
            if wild > 0.3:
                pose.eyes = "squeeze"
                pose.mouth = max(pose.mouth, 0.45)
            else:
                pose.eye_size = 1.12
                pose.mouth_style = "o"
        elif self.mode == "fall":
            pose.dangle = 1.0
            wave = 12 * math.sin(self.t * 16)
            pose.arm_l = 122 + wave
            pose.arm_r = 122 - wave
            if self.entering:                     # arriving: wide-eyed "wheee"
                pose.eye_size = 1.2
                pose.mouth = 0.8
            else:
                pose.eyes = "squeeze"
                pose.mouth = max(pose.mouth, 0.45)
        if self.mode == "idle":
            if self.chat == "listen":             # all ears: big eyes, arms up a little, sprout perks
                lvl = self.mic_level
                sway = 6 * math.sin(self.t * 3.0)
                pose.eye_size = 1.1
                pose.arm_l = 46 + sway + 25 * lvl
                pose.arm_r = 46 - sway + 25 * lvl
                pose.antenna += 10 * lvl
                pose.twinkle = 0.6 + 0.4 * lvl
            elif self.chat == "think":            # paw on chin, "hmm" mouth, sparkle flickers
                pose.mouth_style = "hmm"
                pose.arm_r = 8
                pose.arm_l = 24 + 4 * math.sin(self.t * 1.6)
                pose.antenna += 7 * math.sin(self.t * 2.4)
                pose.twinkle = 0.5 + 0.5 * math.sin(self.t * 7)
            if talking:
                pose.arm_r = 30 + 40 * max(0.0, math.sin(self.t * 4.5))   # talks with his hand
            if self.chat == "speak" and self.mood == "sad":
                pose.eyes = "sad"
                pose.mouth_style = "frown"
                pose.antenna += 32
                pose.arm_l = pose.arm_r = 14
                pose.look_y = max(pose.look_y, 0.5)
            elif self.chat == "speak" and self.mood == "sleepy":
                pose.blink = max(pose.blink, 0.5)
                pose.antenna += 20
            if self.dizzy_t > 0:
                pose.eyes = "dizzy"
                pose.spin = self.t * 9
                pose.mouth = max(pose.mouth, 0.3)
                pose.arm_l = 60 + 20 * math.sin(self.t * 6)
                pose.arm_r = 60 - 20 * math.sin(self.t * 6)
            if self.asleep:
                if self.yawn_t > 0:               # a big stretchy yawn first
                    y = math.sin(math.pi * (1 - self.yawn_t / 1.5))
                    pose.eyes = "squeeze"
                    pose.mouth = 0.95 * y
                    pose.arm_l = pose.arm_r = 28 + 90 * y
                else:
                    pose.blink = 1.0
                    pose.mouth_style = "o"
                    pose.arm_l = pose.arm_r = 18
                    pose.antenna = 30 + 4 * math.sin(self.t * 1.3)
        pose.paw = self.paw.value if self.mode == "idle" else 0.0
        if self.face_t > 0 and self.mode not in ("drag", "fall"):
            if self.face == "surprised":
                pose.eye_size = 1.3
                pose.mouth_style = "o"
                pose.arm_l = pose.arm_r = 95
            else:
                pose.eyes = self.face             # star or heart
                pose.twinkle = 0.5 + 0.5 * math.sin(self.t * 12)
        if self.happy_t > 0 and self.mode not in ("drag", "fall"):
            pose.eyes = "happy"
            wave = 15 * math.sin(self.t * 18)
            pose.arm_l = 125 + wave
            pose.arm_r = 125 - wave
        return pose

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.mode not in ("drag", "fall", "fly"):
            self._paint_shadow(p)
        for q in self.particles:
            if q.kind in ("dust", "cloud", "impact"):           # behind him
                self.skin.draw_particle(p, q)
        p.save()
        p.translate(MID_X, GROUND)
        self.rig.draw_floor(p)
        self.rig.draw(p, self.pose or self._pose())
        self.rig.draw_props(p)
        p.restore()
        for q in self.particles:
            if q.kind not in ("dust", "cloud", "impact"):
                self.skin.draw_particle(p, q)
        if self.dizzy_t > 0 and self.mode == "idle":
            for k in range(3):                    # little stars circling his head
                ang = self.t * 5 + k * 2.094
                self.skin.draw_sparkle(p, MID_X + 34 * math.cos(ang), self._head_y() - 6 + 8 * math.sin(ang),
                                  5.5, min(1.0, self.dizzy_t), ang)
        if self.flash_t > 0:                      # camera flash
            k = self.flash_t / 0.45
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, int(230 * k)))
            r = 70 + 90 * (1 - k)
            p.drawEllipse(QPointF(MID_X, GROUND - 55), r, r)
        if self.mic_pop.value > 0.03:
            self._paint_mic(p)
        if self.chat == "listen" and (self.heard or not self.follow_up):
            words = self.heard or "Listening" + "." * (1 + int(self.chat_t * 3) % 3)
            self._paint_bubble(p, words, words, 1.0, self.mic_pop.value, self.skin.USER_PAPER, self.skin.USER_INK)
        if self.cloud.value > 0.03:
            self._paint_cloud(p)
        if self.text:
            self._paint_bubble(p, self.text, self.text[: int(self.shown)], self.bubble_alpha, self.pop.value)
        p.end()

    def _paint_shadow(self, p: QPainter) -> None:
        if hasattr(self.rig, "draw_shadow"):      # a puppet may draw its own, to fit its pose
            p.save()
            p.translate(MID_X, GROUND)
            self.rig.draw_shadow(p, self.lift, self.squash.value)
            p.restore()
            return
        k = 1.0 - min(self.lift, 120.0) / 160.0   # smaller and lighter the higher he is
        wide = self.skin.SHADOW_W * k * (1 + self.squash.value * 0.9)   # and it squashes when he does
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, int(50 * k)))
        p.drawEllipse(QPointF(MID_X, GROUND - 1), wide, 6 * k)

    def _head_top(self) -> float:
        """Just above the tip of his sprout or ears."""
        return self._head_y() - self.skin.HEAD_ROOM

    def _fit_tail(self, text: str, max_h: int) -> str:
        """If the text is too tall for the bubble, keep its end and drop words from the start."""
        fm = QFontMetrics(self.font_)

        def height(s: str) -> int:
            return fm.boundingRect(QRect(0, 0, BUBBLE_TEXT_W, 4000), self.skin.TEXT_FLAGS, s).height()

        if height(text) <= max_h:
            return text
        words = text.split(" ")
        lo, hi = 1, max(1, len(words) - 1)
        while lo < hi:                        # binary search: fewest words to drop
            mid = (lo + hi) // 2
            if height("…" + " ".join(words[mid:])) <= max_h:
                hi = mid
            else:
                lo = mid + 1
        return "…" + " ".join(words[lo:])

    def _paint_bubble(self, p: QPainter, full: str, shown: str, alpha: float, pop: float,
                      paper: QColor | None = None, ink: QColor | None = None) -> None:
        """The bubble is sized for the whole text, then the letters type into it."""
        paper, ink = paper or self.skin.PAPER, ink or self.skin.INK
        fm = QFontMetrics(self.font_)
        top = self._head_top()
        ceiling = max(4.0, self._area().y() + 4 - self.y_pos)    # up on a window, the screen's top edge is closer
        max_h = max(24, int(top - 12 - ceiling - 16))
        box = fm.boundingRect(QRect(0, 0, BUBBLE_TEXT_W, 4000), self.skin.TEXT_FLAGS, self._fit_tail(full, max_h))
        w, h = box.width() + 26, box.height() + 16
        rect = QRectF(MID_X - w / 2, top - 12 - h, w, h)
        if rect.top() < ceiling:
            rect.moveTop(ceiling)
        anchor = QPointF(MID_X, rect.bottom())
        p.save()
        p.translate(anchor)
        p.scale(max(0.0, pop), max(0.0, pop))
        p.translate(-anchor)
        self.skin.draw_bubble(p, rect, MID_X - 6, self._fit_tail(shown, max_h), alpha, self.font_, paper, ink)
        p.restore()

    def _paint_mic(self, p: QPainter) -> None:
        s = max(0.0, self.mic_pop.value)
        p.save()
        p.translate(MID_X + 64, self._head_y() + 6 + 3 * math.sin(self.t * 2.5))
        p.scale(s, s)
        self.skin.draw_mic_badge(p, 0, 0, 17, self.mic_level, self.t)
        p.restore()

    def _paint_cloud(self, p: QPainter) -> None:
        s = max(0.0, self.cloud.value)
        top = self._head_top()
        anchor = QPointF(MID_X + 10, top)
        p.save()
        p.translate(anchor)
        p.scale(s, s)
        p.translate(-anchor)
        self.skin.draw_thought(p, QRectF(MID_X - 26, top - 66, 96, 44),
                          [(MID_X + 9, top - 5, 3.5), (MID_X + 15, top - 16, 5.5)], self.t, min(1.0, s), self.icon)
        if self.caption:
            self.skin.draw_caption(p, MID_X + 10, top - 104, self.caption, min(1.0, s), WIN_W - 30)
        p.restore()

    # ---------- mouse ----------

    def mousePressEvent(self, e) -> None:
        if e.button() != Qt.LeftButton:
            return
        self.press_at = e.globalPosition()
        self.press_local = e.position()
        self.dragging = False

    def mouseMoveEvent(self, e) -> None:
        if self.press_at is None:
            return
        delta = e.globalPosition() - self.press_at
        if not self.dragging and delta.manhattanLength() > 6:   # moved enough to count as a drag
            self.dragging = True
            self._grab(self.press_local)      # from here on _drag() follows the pointer, every frame

    def mouseReleaseEvent(self, e) -> None:
        if e.button() != Qt.LeftButton or self.press_at is None:
            return
        self.press_at = None
        if self.dragging:                 # let go: he flies off the way you were moving him
            self.dragging = False
            self.let_go_of_him()
        else:
            self.squash.velocity += 1.5   # a little squish right away, so the click feels instant
            self.click_timer.start()      # wait: it might be the first half of a double-click

    def let_go_of_him(self) -> None:
        """Dropped or thrown: he leaves your hand as fast as his middle was moving (your hand's
        speed plus his swing), and keeps turning the way he was swinging."""
        vx = self.hand_v.x() + self.hang_len * self.swing_v * math.cos(self.swing)
        vy = self.hand_v.y() - self.hang_len * self.swing_v * math.sin(self.swing)
        self.throw(vx, vy, turning=-math.degrees(self.swing_v))
        # A real throw (not just being put down) goes in his diary. He counts them.
        self.thrown_n = self.life.note("throw") if math.hypot(vx, vy) > 900 else self.life.note("touch")

    def threw_hard(self) -> bool:
        return self.launch_v > HARD_THROW

    def throw(self, vx: float, vy: float, turning: float | None = None) -> None:
        self._let_go()
        self.mode = "fall"
        self.leaping = self.to_ground = False
        self.vx = max(-2600.0, min(2600.0, vx))
        self.fall_v = max(-2600.0, min(2600.0, vy))
        self.spin = self.tumble.value
        self.tumble.velocity = 0.0
        # Thrown by hand he keeps his swing. Either way, flying sideways makes him tumble.
        self.spin_v = _clamp(self.vx * 0.3 if turning is None else turning + self.vx * 0.12, -1100.0, 1100.0)
        self.peak_v = 0.0
        self.launch_v = math.hypot(self.vx, self.fall_v)
        if self.threw_hard():
            mixer.sfx("whee")

    def _single_click(self) -> None:
        if self.chat == "listen":
            if self.chat_t > 0.6:         # ignore a click that came right after he started
                self.stop_listening()
        elif self.chat == "think":
            self.squash.velocity += 2.0   # "still thinking!" wiggle
        else:
            self.start_listening()

    def mouseDoubleClickEvent(self, e) -> None:
        if e.button() != Qt.LeftButton:
            return
        self.click_timer.stop()
        if self.chat == "listen" and self.chat_t < 0.8:   # a slow double-click started listening: undo
            self.cancel_chat()
        if not self.chat:
            self._wake(quiet=True)
            self.jump()

    def contextMenuEvent(self, e) -> None:
        menu = QMenu(self)
        menu.setWindowFlags(menu.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WA_TranslucentBackground)
        menu.setStyleSheet(self.skin.MENU_STYLE)
        # Lambdas, because Qt passes an extra "checked" argument to menu actions.
        if self.live:
            menu.addAction("End live conversation", lambda: self.end_live())
        if self.chat == "listen":
            menu.addAction("Done talking", lambda: self.stop_listening())
            menu.addAction("Cancel", lambda: self.cancel_chat())
        elif self.chat:
            menu.addAction("Stop", lambda: self.cancel_chat())
        else:
            menu.addAction(self.who.menu["live"] + (f"    {config.LIVE_HOTKEY.title()}" if config.LIVE_HOTKEY else ""),
                           lambda: self.start_live())
            menu.addAction(self.who.menu["talk"] + (f"    {config.HOTKEY.title()}" if config.HOTKEY else ""),
                           lambda: self.start_listening())
            if config.LOOK_AT_SCREEN:
                menu.addAction(self.who.menu["look"], lambda: self.start_listening(look=True))
        menu.addAction(self.who.menu["pet"], lambda: self.poke())
        menu.addSeparator()
        menu.addAction(self.who.menu["jump"], lambda: self.jump())
        menu.addAction(self.who.menu["walk"], lambda: self.wander_walk())
        menu.addAction(self.who.menu["home"], lambda: self.go_home())
        if self.perch and not self.chat:
            menu.addAction("Hop down", lambda: self.hop_down())
        elif self._spots() and not self.chat:
            menu.addAction("Hop onto a window", lambda: self.hop_up())
        extras = [] if self.chat else self.rig.menu(self)
        if extras:
            menu.addSeparator()
        for title, run in extras:
            menu.addAction(title, lambda run=run: run())
        menu.addSeparator()
        self._voice_menu(menu)
        for title, value, setter in (
            ("Wander on his own", self.wander, self._set_wander),
            ("Sit on windows", self.sit_on_windows, self._set_sit_on_windows),
            ("Keep listening after he answers", self.keep_listening, lambda on: setattr(self, "keep_listening", on)),
            ("Open chats in the Claude app", self.open_in_app, lambda on: setattr(self, "open_in_app", on)),
            ("Say his own remarks out loud", self.talk_aloud, lambda on: setattr(self, "talk_aloud", on)),
            ("Sound", mixer.volume > 0, lambda on: setattr(mixer, "volume", 1.0 if on else 0.0)),
        ):
            action = menu.addAction(title)
            action.setCheckable(True)
            action.setChecked(value)
            action.toggled.connect(setter)
        menu.addSeparator()
        menu.addAction("Quit", QApplication.quit)
        menu.exec(e.globalPos())

    # ---------- self-test ----------

    def run_selftest(self, out_dir: str) -> None:
        """Play a scripted demo, save screenshots of the real screen, then quit. The mic is
        pretend (scripted words) and everything is silent. Each step waits for him to reach
        a state, so it works however long the answers take."""
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        self.wander = False
        ears = self.ears
        area = self._area()
        print(f"screen area {area.x()},{area.y()} {area.width()}x{area.height()} "
              f"dpr={self.screen().devicePixelRatio()}", flush=True)
        question = "What's a good name for a baby dragon that likes to nap in the sun?"

        def talk_levels() -> None:
            if self.chat == "listen" and not self.follow_up:
                ears.level.emit(random.uniform(0.2, 0.9))
                QTimer.singleShot(100, talk_levels)

        def throw_him() -> None:
            self.y_pos -= 30
            self.throw(-1900, -1300)

        def sleep_now() -> None:
            self.idle_for = config.SLEEP_AFTER + 1

        # (wait until this is true, then wait this many ms, then do this)
        steps = [
            (lambda: not self.entering, 350, lambda: self._shot(out / "0-hello.png")),
            (lambda: not self.text, 200, lambda: (self.start_listening(), talk_levels())),
            (lambda: True, 700, lambda: ears.partial.emit("What's a good name")),
            (lambda: True, 700, lambda: ears.partial.emit("What's a good name for a baby dragon")),
            (lambda: True, 300, lambda: self._shot(out / "1-listening.png", wide=True)),
            (lambda: True, 500, lambda: ears.final.emit(question)),
            (lambda: (self.chat == "think" and bool(self.caption)) or self.chat == "speak", 500, lambda: self._shot(out / "2-searching.png")),
            (lambda: self.chat == "speak", 450, lambda: self._shot(out / "3-answer-excited.png")),
            (lambda: self.chat == "speak" and len(self.queue) == 0 and not self.brain_busy, 900,
             lambda: self._shot(out / "4-last-sentence.png")),
            (lambda: self.chat == "listen" and self.follow_up, 600, lambda: self._shot(out / "5-follow-up.png", wide=True)),
            (lambda: True, 300, lambda: ears.final.emit("")),
            (lambda: not self.chat and not self.text, 300, throw_him),
            (lambda: True, 330, lambda: self._shot(out / "6-thrown.png", big=True)),
            (lambda: self.mode == "idle", 500, lambda: self._shot(out / "7-dizzy.png")),
            (lambda: self.dizzy_t <= 0 and not self.text, 200, sleep_now),
            (lambda: self.asleep and self.yawn_t < 0.8, 0, lambda: self._shot(out / "8-yawn.png")),
            (lambda: self.asleep and self.yawn_t <= 0, 3400, lambda: self._shot(out / "9-asleep.png")),
            (lambda: True, 100, lambda: self._wake()),
            (lambda: True, 250, lambda: self._shot(out / "10-woken.png")),
            (lambda: not self.text, 300, self.start_live),
            (lambda: self.live and self.chat == "listen", 500, lambda: self._shot(out / "11-live-listening.png", wide=True)),
            (lambda: True, 200, lambda: ears.final.emit("Tell me about dragons.")),
            (lambda: self.chat == "speak", 700, lambda: self._shot(out / "12-live-speaking.png", wide=True)),
            (lambda: True, 100, lambda: ears.interrupted.emit()),
            (lambda: self.chat == "listen", 400, lambda: self._shot(out / "13-live-interrupted.png")),
            (lambda: True, 200, lambda: ears.final.emit("Okay, goodbye!")),
            (lambda: not self.live, 400, lambda: self._shot(out / "14-live-bye.png")),
            (lambda: True, 1500, lambda: (self.go_home(walk=False), print("self-test finished", flush=True),
                                          QApplication.quit())),
        ]
        state = {"i": 0, "armed": False}

        def poll() -> None:
            if state["i"] >= len(steps) or state["armed"]:
                return
            ready, wait_ms, action = steps[state["i"]]
            if ready():
                state["armed"] = True

                def fire() -> None:
                    action()
                    state["i"] += 1
                    state["armed"] = False

                QTimer.singleShot(wait_ms, fire)

        self._poll = QTimer(self)
        self._poll.timeout.connect(poll)
        self._poll.start(50)
        QTimer.singleShot(150000, QApplication.quit)   # safety net

    def _shot(self, path: Path, wide: bool = False, big: bool = False) -> None:
        screen = self.screen()
        geo = screen.geometry()
        r = self.frameGeometry().adjusted(-30, -10, 30, 10)
        if wide:   # the bottom of the screen around him, to see the glow
            r = QRect(r.x() - 760, geo.y() + geo.height() - 320, r.width() + 760, 320)
        if big:    # a large area, to catch him mid-flight
            r = QRect(geo.x() + geo.width() - 1500, geo.y() + geo.height() - 800, 1500, 800)
        pix = screen.grabWindow(0, r.x() - geo.x(), r.y() - geo.y(), r.width(), r.height())
        pix.save(str(path))
        print(f"saved {path.name}: mode={self.mode} chat={self.chat or '-'} x={self.x_pos:.0f} "
              f"y={self.y_pos:.0f} glow={self.glow.alpha:.2f} text={self.text[:40]!r}", flush=True)


class _ScriptedEars(QObject):
    """Pretend ears for the self-test: the test script sends the words itself."""

    level = Signal(float)
    partial = Signal(str)
    final = Signal(str)
    failed = Signal(str)
    interrupted = Signal()
    listening = False
    watch_peak = 0.0

    def warm_up(self) -> None:
        pass

    def start(self, give_up: float | None = None, watch_level: float | None = None) -> None:
        self.listening = True

    def stop(self) -> None:
        pass

    def cancel(self) -> None:
        self.listening = False


class _ScriptedBrain(brain.Brain):
    """A pretend brain for the self-test, so it doesn't use any of your Claude usage. It
    feeds a made-up answer through the real sentence cutter, in small pieces, like Claude does."""

    def ask(self, text: str, session_id: str = "", image: Path | None = None) -> None:
        self._job += 1
        job = self._job
        reply = brain.Reply()
        pieces = ["[exc", "ited] Ooh, I love"] if self.who.id == "claude" else ["[ev", "il] Mwah hah, I love"]
        pieces += [ " this one! How about Sunny", " Ember? Or **Napkin**, because",
                  " she naps so much!\n\nSources:\n- [Dragon names](https://example.com)"]
        plan = [(500, ("tool", "WebSearch", "")), (900, ("tool", "WebSearch", "cute baby dragon names"))]
        plan += [(2600 + 150 * i, piece) for i, piece in enumerate(pieces)]

        def run(item) -> None:
            if job != self._job:
                return
            for event in ([item] if isinstance(item, tuple) else reply.feed(item)):
                self._emit(event)

        for ms, item in plan:
            QTimer.singleShot(ms, lambda item=item: run(item))

        def finish() -> None:
            if job == self._job:
                for event in reply.feed("", final=True):
                    self._emit(event)
                self._emit(("done", "test-session", " ".join(reply.said)))

        QTimer.singleShot(3500, finish)

    def cancel(self) -> None:
        self._job += 1
