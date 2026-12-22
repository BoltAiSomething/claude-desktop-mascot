"""Where he can stand on the screen, and getting around by himself: walk, jump, leap, fly, stand still."""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QGuiApplication

from ..motion import Particle
from ..sounds import mixer
from .sizes import GRAVITY, GROUND, JUMP_SPEED, MID_X, WALK_SPEED, WIN_W, _clamp

SEAT_W = 150                 # how far apart they sit when there are more of them out
EDGE_SLACK = 40           # how far the window may hang past the screen edge
WALK_PUSH = 420.0         # how quickly he gets up to walking speed, and slows down again


class Walking:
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
