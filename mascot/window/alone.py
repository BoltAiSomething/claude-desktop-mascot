"""What he does when nobody asks him anything: look around, blink, stroll, doze off and wake up."""
from __future__ import annotations

import math
import random

from PySide6.QtGui import QCursor

from .. import config
from ..motion import Particle
from ..sounds import mixer
from .sizes import GROUND, MID_X


class OnHisOwn:
    def _set_wander(self, on: bool) -> None:
        self.wander = on
        self.next_idea = random.uniform(5, 10)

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
