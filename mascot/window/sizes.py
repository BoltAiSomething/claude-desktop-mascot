"""Sizes and speeds that more than one part of the window uses."""
from __future__ import annotations

WIN_W, WIN_H = 280, 460   # window size: room to jump and talk
GROUND = WIN_H - 90       # height of the floor inside the window. The 90 px below it hang off the
                          # screen: room for his head when he tumbles, or a dangling tail
MID_X = WIN_W / 2
WALK_SPEED = 75.0         # pixels per second
GRAVITY = 2000.0          # pixels per second, per second
JUMP_SPEED = 560.0        # take-off speed: about 78 px high
TYPE_SPEED = 26.0         # speech bubble letters per second


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))
