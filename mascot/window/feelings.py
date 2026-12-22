"""Showing how he feels: petted, hearts, sparkles, dust, a startled "!", and the moods Claude picks."""
from __future__ import annotations

import random

from ..motion import Particle
from ..sounds import mixer
from .sizes import GROUND, MID_X


class Feelings:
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

    def _dust(self, count: int = 6) -> None:
        for i in range(count):
            side = -1 if i % 2 else 1
            self.particles.append(Particle(
                "dust", MID_X + side * random.uniform(18, 34), GROUND - 3,
                side * random.uniform(40, 90), -random.uniform(10, 35),
                life=random.uniform(0.35, 0.55), size=random.uniform(4, 7)))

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
