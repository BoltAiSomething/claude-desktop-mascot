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

from PySide6.QtCore import QElapsedTimer, QPointF, Qt, QTimer
from PySide6.QtGui import QCursor, QFont, QGuiApplication
from PySide6.QtWidgets import QWidget

from .. import brain, characters, config, desk, processes
from ..life import Life
from ..body import Pose
from ..characters import Character
from ..glow import Glow
from ..hearing import Ears
from ..hotkey import Hotkey
from ..motion import Particle, Spring
from ..sounds import mixer
from ..voice import Voice
from ..voices import choice
from .carrying import Carrying
from .drawing import Drawing
from .live import LiveMode
from .menu import RightClickMenu
from .mouse import Mouse
from .perching import Perching
from .selftest import _ScriptedBrain, _ScriptedEars, SelfTest
from .sizes import GROUND, JUMP_SPEED, MID_X, TYPE_SPEED, WALK_SPEED, WIN_H, WIN_W, _clamp
from .talking import Talking
from .walking import Walking

REST_AFTER = 60.0            # seconds in a game before his voice gives the graphics memory back
CLICK_WAIT_MS = 260       # a click only counts once no second click follows (double-click = jump)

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


class MascotWindow(SelfTest, Drawing, RightClickMenu, Mouse, Carrying, Perching, Walking, LiveMode, Talking, QWidget):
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

    def _set_face(self, name: str, seconds: float) -> None:
        self.face = name
        self.face_t = seconds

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
