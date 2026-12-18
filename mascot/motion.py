"""Small physics helpers that make the movement feel soft and alive."""
from __future__ import annotations

from dataclasses import dataclass, field


class Spring:
    """A number that bounces toward its target, like jelly settling.

    stiffness: how hard it pulls toward the target (higher = faster, snappier).
    damping: how quickly the wobble dies down (lower = more bounces).
    """

    def __init__(self, value: float = 0.0, stiffness: float = 300.0, damping: float = 14.0) -> None:
        self.value = value
        self.target = value
        self.velocity = 0.0
        self.stiffness = stiffness
        self.damping = damping

    def step(self, dt: float) -> float:
        # Small sub-steps keep it stable even if a frame comes late.
        n = int(dt / 0.004) + 1
        h = dt / n
        for _ in range(n):
            pull = -self.stiffness * (self.value - self.target) - self.damping * self.velocity
            self.velocity += pull * h
            self.value += self.velocity * h
        return self.value


@dataclass
class Particle:
    """A heart, sparkle or dust puff that drifts and fades out."""

    kind: str          # heart | spark | dust
    x: float
    y: float
    vx: float
    vy: float
    life: float        # seconds left
    size: float
    gravity: float = 0.0
    spin: float = 0.0  # radians per second
    angle: float = 0.0
    max_life: float = field(init=False)

    def __post_init__(self) -> None:
        self.max_life = self.life

    def step(self, dt: float) -> None:
        self.life -= dt
        self.vy += self.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.angle += self.spin * dt

    @property
    def alive(self) -> bool:
        return self.life > 0

    @property
    def fade(self) -> float:
        """1 when new, 0 when gone."""
        return max(0.0, min(1.0, self.life / self.max_life))
