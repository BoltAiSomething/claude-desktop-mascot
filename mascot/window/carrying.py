"""Carried, thrown, falling and landing."""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QPointF
from PySide6.QtGui import QCursor

from .. import desk
from ..sounds import mixer
from .sizes import GRAVITY, GROUND, MID_X, _clamp

BOUNCE_ABOVE = 520.0      # landing faster than this (px/s) makes him bounce
HARD_THROW = 1000.0       # leaving your hand faster than this (px/s) is a real throw
DIZZY_ABOVE = 1700.0      # thrown faster than this, he lands dizzy
# Carried, he hangs from the spot you grabbed and swings like a pendulum.
SWING_GRAVITY = 2600.0    # how hard he is pulled straight down below your hand
SWING_SPREAD = 38.0       # pixels: how spread out his weight is. Bigger = a slower, heavier swing
SWING_DAMPING = 3.4       # how quickly the swinging dies down
SWING_FOLLOW = 0.5        # how much a jerk of your hand swings him. 1 = like a real weight, which whirls right round


class Carrying:
    def _landed_line(self, kind: str) -> None:
        """What he says after hitting the floor. Thrown often enough, he starts keeping count."""
        n, self.thrown_n = self.thrown_n, 0
        if self.chat:
            return
        if n >= 3 and self.who.has("grudge") and random.random() < 0.75:
            self.remark(self.who.line("grudge").replace("{n}", str(n)), aloud=True)
        else:
            self.say(self.who.line(kind))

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
