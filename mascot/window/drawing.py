"""What you see: his pose this frame, his shadow, the speech bubble, the mic badge and the thought cloud.

The character himself is drawn by his skin; this decides where, and what he looks like he is doing."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter

from ..body import Pose
from .sizes import GROUND, MID_X, WIN_W, _clamp

BUBBLE_TEXT_W = 196       # widest a line of bubble text gets


class Drawing:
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
