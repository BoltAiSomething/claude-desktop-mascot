"""Standing on other windows, and staying in front of them."""
from __future__ import annotations

import math
import random

from PySide6.QtWidgets import QApplication

from .. import desk
from .sizes import GRAVITY, GROUND, MID_X, _clamp

HEAD_ROOM_ON_WINDOW = 175 # a window's top edge must be this far below the top of the screen for him to fit
                          # (his speech bubble squeezes into what's left, and may touch his ears)


class Perching:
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

    def _set_sit_on_windows(self, on: bool) -> None:
        self.sit_on_windows = on
        self.ledge_t = 0.0            # look again right away: switched off, he drops to the ground
