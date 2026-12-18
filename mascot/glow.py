"""The soft glow along the bottom of the screen while he's listening.

It is its own window: as wide as the screen, see-through, always on top, and
"transparent for input", so every click goes straight through it to whatever
is underneath. It only exists while it is fading in, glowing or fading out.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

HEIGHT = 280   # how far up the screen the glow can reach


class Glow(QWidget):
    def __init__(self, colours: dict) -> None:
        self.colours = colours    # the character's GLOW (from his skin)
        super().__init__(
            None,
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.NoDropShadowWindowHint
            | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setWindowTitle("Claude mascot glow")
        self.alpha = 0.0      # how visible it is now, 0..1
        self.target = 0.0     # where alpha is heading
        self.level = 0.0      # smoothed mic loudness
        self.t = 0.0
        self.focus_x = 0.5    # where he stands, as a fraction of the screen width
        self.since_paint = 0.0

    def fade_in(self, screen: QRect, mascot_x: float, strength: float = 1.0) -> None:
        self.setGeometry(screen.x(), screen.y() + screen.height() - HEIGHT, screen.width(), HEIGHT)
        self.focus_x = (mascot_x - screen.x()) / max(1, screen.width())
        self.target = strength
        if not self.isVisible():
            self.show()

    def fade_out(self) -> None:
        self.target = 0.0

    def snap_off(self) -> None:
        """Gone this instant (so it isn't in a screenshot)."""
        self.target = self.alpha = 0.0
        self.hide()

    def step(self, dt: float, level: float) -> None:
        """Called by the mascot every frame."""
        if not self.isVisible():
            return
        self.t += dt
        self.level += (level - self.level) * min(1.0, dt * 10)
        speed = 3.0 if self.target > self.alpha else 2.2
        self.alpha += max(-dt * speed, min(dt * speed, self.target - self.alpha))
        if self.target == 0.0 and self.alpha <= 0.0:
            self.hide()
            return
        # It changes slowly, so 30 repaints a second is plenty (half the work of 60).
        self.since_paint += dt
        if self.since_paint >= 1 / 30:
            self.since_paint = 0.0
            self.update()

    def paintEvent(self, _event) -> None:
        w, h = self.width(), self.height()
        a = self.alpha * (0.85 + 0.15 * math.sin(self.t * 2.3))   # a slow breathing pulse
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        # 1. A band rising from the bottom edge. Louder voice = it reaches higher.
        reach = h * (0.45 + 0.5 * self.level)
        band = QLinearGradient(0, h, 0, h - reach)
        for at, rgb, strength in self.colours["band"]:
            band.setColorAt(at, QColor(*rgb, int(strength * a)))
        p.fillRect(QRect(0, int(h - reach), w, int(reach) + 1), band)
        # 2. Two soft blobs drifting slowly along the bottom.
        for (rgb, strength), (x, size) in zip(self.colours["blobs"], (
            (0.5 + 0.38 * math.sin(self.t * 0.45), 0.55),
            (0.5 + 0.38 * math.sin(self.t * 0.33 + 2.0), 0.45),
        )):
            self._blob(p, QPointF(w * x, h), w * size, h * (0.7 + 0.35 * self.level), QColor(*rgb), strength * a)
        # 3. A brighter bloom where he stands, so the glow feels like it comes from him.
        rgb, strength = self.colours["bloom"]
        self._blob(p, QPointF(w * self.focus_x, h), 420, h * (0.8 + 0.3 * self.level), QColor(*rgb), strength * a)
        # 4. Three ribbons that wave with your voice, tallest near him.
        p.setBrush(Qt.NoBrush)
        for i, (rgb, speed) in enumerate(zip(self.colours["ribbons"], (3.1, 2.3, 1.7))):
            colour = QColor(*rgb)
            amp = (5 + 60 * self.level) * (1 - 0.22 * i)
            ribbon = QPainterPath()
            for x in range(0, w + 16, 16):
                u = x / w
                near = math.exp(-((u - self.focus_x) * 2.4) ** 2)
                y = h - 34 - 9 * i - amp * (0.3 + 0.7 * near) * math.sin(u * (16 + 5 * i) + self.t * speed + i * 1.7)
                ribbon.lineTo(x, y) if x else ribbon.moveTo(x, y)
            colour.setAlpha(int((150 - 30 * i) * a))
            p.setPen(QPen(colour, 3.0 - 0.6 * i))
            p.drawPath(ribbon)
        # 5. A thin bright line right on the bottom edge.
        p.fillRect(QRect(0, h - 3, w, 3), QColor(*self.colours["line"], int(210 * a)))
        p.end()

    @staticmethod
    def _blob(p: QPainter, centre: QPointF, rx: float, ry: float, colour: QColor, alpha: float) -> None:
        """An oval of colour that fades out toward its edges."""
        p.save()
        p.translate(centre)
        p.scale(rx / ry, 1.0)                   # stretch a round gradient into an oval
        g = QRadialGradient(QPointF(0, 0), ry)
        c0, c1 = QColor(colour), QColor(colour)
        c0.setAlpha(max(0, min(255, int(alpha))))
        c1.setAlpha(0)
        g.setColorAt(0.0, c0)
        g.setColorAt(1.0, c1)
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(0, 0), ry, ry)
        p.restore()
