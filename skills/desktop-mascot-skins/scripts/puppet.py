"""NAME: how he looks. TODO: still the starter puppet. Redraw him.

A puppet: step() picks the name of a pose from what the window says he's doing, animate() moves every
part toward that pose on its own spring, and draw() paints the parts where they are now.
animate() never looks at the window, so any pose can be drawn and checked without the program.

Rig.draw() paints with the origin on the floor under him. Negative y is up.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

# TODO: these are Chibi Claude's bubble, thought cloud, hearts and so on, in his colours. Copy each one
# over from body.py and make it his when you get there (they use colours from the top of that file).
from .body import (FONT, GLOW, INK, MENU_STYLE, PAPER, TEXT_FLAGS, USER_INK, USER_PAPER, Pose,    # noqa: F401
                   draw_bubble, draw_caption, draw_mic_badge, draw_particle, draw_sparkle, draw_thought)
from .motion import Spring

OUTLINE = QColor("#2E2A3B")
SKIN = QColor("#B9C3CF")
DARK = QColor("#8C98A8")
EYE = QColor("#1E1B27")
MOUTH = QColor("#5A2B3A")

BODY_H = 92.0             # his height at rest
FEET_GAP = 2.0            # the gap between him and the floor
MIDDLE = 46.0             # above the floor: the point he turns around in the air
HEAD_ROOM = 8.0           # ears or a hat above BODY_H: bubbles start above this
SHADOW_W = 34.0
LANDS_ON_FEET = False     # False: thrown hard he's dizzy for 2.6 s. True: he lands feet first with a startled "!"

# What each pose asks of him. Anything not listed keeps its "sit" value.
#   hx, hy, ht: his head slides and tilts    by, bw: the top of his body, and half its width
#   lx, ly, rx, ry: his hands                lid: 0 open .. 1 shut    slope: > 0 angry, < 0 worried    smile: 1 .. -1
_SIT = dict(hx=0.0, hy=-62.0, ht=0.0, by=-40.0, bw=20.0, lx=-24.0, ly=-10.0, rx=24.0, ry=-10.0,
            lid=0.1, slope=0.0, smile=0.5)
POSES: dict[str, dict] = {
    "sit": {},
    "walk": dict(hx=4, ht=4),
    "crouch": dict(hy=-50, by=-30, bw=24, ly=-6, ry=-6),
    "land": dict(hy=-48, by=-28, bw=25, lx=-32, rx=32, lid=0.6),
    "leap": dict(hy=-68, by=-44, bw=18, lx=-30, ly=-66, rx=30, ry=-66),
    "held": dict(hy=-64, by=-42, bw=17, lx=-20, ly=-8, rx=20, ry=-8, lid=0.45, smile=-0.4),
    "drop": dict(lx=-32, ly=-62, rx=32, ry=-62, smile=-0.5),
    "flail": dict(lx=-36, ly=-58, rx=36, ry=-58, lid=0.9, smile=-1),
    "dizzy": dict(ht=8, hy=-58, lid=0.6, smile=-0.6),
    "yawn": dict(ht=-6, hy=-60, rx=10, ry=-50, lid=0.9),
    "sleep": dict(hx=-6, hy=-34, ht=-14, by=-22, bw=28, lx=-30, ly=-5, rx=26, ry=-5, lid=1, smile=0.2),
    "shock": dict(hy=-68, lx=-32, ly=-44, rx=32, ry=-44, lid=0, slope=-0.5, smile=-0.6),
    "listen": dict(hx=5, ht=10, rx=28, ry=-62, lid=0),
    "think": dict(ht=-7, rx=9, ry=-40, lid=0.3, smile=-0.2),
    "petted": dict(hy=-58, ht=-6, lid=1, smile=1),
    "talk": dict(lx=-32, ly=-34),
    "happy": dict(hy=-66, lx=-32, ly=-58, rx=32, ry=-58, lid=0.05, smile=1),
    "sad": dict(hy=-54, ht=8, by=-35, lid=0.35, slope=-0.9, smile=-1),
    "sleepy": dict(hy=-55, ht=10, lid=0.75, smile=0),
}
# How each part moves: (how fast, how little it bounces). Heads and hands swing past and settle; lids don't.
_FEEL = {"lid": (600, 46), "slope": (400, 34), "smile": (400, 36), "ht": (170, 15), "hx": (190, 17), "hy": (210, 18)}


class Rig:
    height = BODY_H

    def __init__(self) -> None:
        self.v = {k: Spring(x, *_FEEL.get(k, (260, 20))) for k, x in _SIT.items()}
        self.t = self.act_t = 0.0      # seconds he's existed, and seconds in this pose
        self.action = "sit"
        self.trick = ""                # the trick he's doing, "" for none
        self.side = 1                  # which way he faces when he walks

    # ---------- what the window asks ----------

    def busy(self) -> bool:
        return bool(self.trick)

    def leave(self) -> None:
        self.trick = ""

    def petted(self, w) -> bool:
        return False

    def hears(self, w, text: str) -> bool:
        return False

    def idea(self, w) -> bool:
        return False                   # TODO: now and then start a trick and return True

    def menu(self, w) -> list:
        return []                      # TODO: [("Do his trick", lambda: self.start_trick("name"))]

    def start_trick(self, name: str) -> None:
        self.trick = name

    # ---------- moving ----------

    def _pick(self, w) -> str:
        """The name of the pose that fits what's happening. The first that fits wins."""
        if w.mode == "drag":
            return "held"
        if w.mode == "fall":
            return "leap" if w.leaping else "flail" if w.threw_hard() else "drop"
        if w.mode == "walk":
            return "walk"
        if w.mode == "jump":
            return {"crouch": "crouch", "air": "leap"}.get(w.jump_step, "land")
        if self.trick:
            return self.trick
        if w.asleep:
            return "yawn" if w.yawn_t > 0 else "sleep"
        if w.face == "surprised" and w.face_t > 0:
            return "shock"
        if w.dizzy_t > 0:
            return "dizzy"
        if w.chat == "listen":
            return "listen"
        if w.chat == "think":
            return "think"
        if w.chat == "speak" or (w.aside_on and w.text):
            return w.mood if w.mood in POSES else "talk"      # every mood shows for as long as he speaks
        return "petted" if w.happy_t > 0 else "sit"

    def step(self, dt: float, w) -> None:
        if w.mode == "walk":
            self.side = 1 if w.facing.target >= 0 else -1
        self.animate(dt, self._pick(w))

    def animate(self, dt: float, action: str) -> None:
        """Every part on its way to the pose called `action`."""
        self.t += dt
        self.act_t += dt
        if action != self.action:
            self.action, self.act_t = action, 0.0
        want = {**_SIT, **POSES[action]}
        want["hy"] += 1.2 * math.sin(self.t * (1.4 if action == "sleep" else 2.4))      # breathing
        if action == "walk":
            want["hx"] *= self.side
            want["ht"] *= self.side
        # TODO: a pose that changes while it lasts (nodding off, a trick) adjusts `want` here, from self.act_t
        for k, spring in self.v.items():
            spring.target = want[k]
            spring.step(dt)

    # ---------- painting ----------

    def draw_floor(self, p: QPainter) -> None:
        """Behind him."""

    def draw_props(self, p: QPainter) -> None:
        """In front of him."""

    def draw(self, p: QPainter, pose: Pose) -> None:
        v = {k: s.value for k, s in self.v.items()}
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        # Jumping, leaning, rolling over and landing all come from the window: keep these four.
        p.translate(0, -pose.lift)
        p.rotate(pose.tilt)
        if pose.tumble:
            p.translate(0, -MIDDLE)
            p.rotate(pose.tumble)
            p.translate(0, MIDDLE)
        p.scale(1 + pose.squash * 0.5, 1 - pose.squash * 0.5)
        p.translate(0, -FEET_GAP)
        shapes = [(self._body(v), SKIN), (self._head(v), SKIN)]
        for path, _ in shapes:                         # every edge first, then every fill: the joins vanish
            p.strokePath(path, QPen(OUTLINE, 6.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        for path, fill in shapes:
            p.fillPath(path, fill)
        for side, x, y in ((-1, v["lx"], v["ly"]), (1, v["rx"], v["ry"])):
            self._arm(p, v, side, x, y)
        self._face(p, v, pose)
        p.restore()

    def _body(self, v: dict) -> QPainterPath:
        path, w, top = QPainterPath(), v["bw"], v["by"] - 8       # 8 px up inside his head, so they never part
        path.moveTo(-w, 0)
        path.cubicTo(-w * 1.15, top * 0.6, -w * 0.8, top, v["hx"] * 0.7, top)
        path.cubicTo(w * 0.8, top, w * 1.15, top * 0.6, w, 0)
        path.closeSubpath()
        return path

    def _head(self, v: dict) -> QPainterPath:
        path = QPainterPath()
        path.addEllipse(QPointF(v["hx"], v["hy"]), 30, 27)
        return path

    def _arm(self, p: QPainter, v: dict, side: int, x: float, y: float) -> None:
        start = QPointF(side * v["bw"] * 0.72, v["by"] + 8)
        path = QPainterPath(start)
        path.quadTo(QPointF((start.x() + x) / 2 + side * 5, (start.y() + y) / 2 + 3), QPointF(x, y))
        p.strokePath(path, QPen(OUTLINE, 13.4, Qt.SolidLine, Qt.RoundCap))
        p.strokePath(path, QPen(DARK, 8, Qt.SolidLine, Qt.RoundCap))

    def _face(self, p: QPainter, v: dict, pose: Pose) -> None:
        p.save()
        p.translate(v["hx"], v["hy"])
        p.rotate(v["ht"])
        lid = max(v["lid"], 0.0 if self.action == "sleep" else pose.blink)     # the window blinks all the while he's asleep
        for side in (-1, 1):
            x, y, tall = side * 11 + pose.look_x * 2.5, -1 + pose.look_y * 2, 7.5 * (1 - min(1.0, lid))
            if tall < 1:
                p.setPen(QPen(EYE, 2.4, Qt.SolidLine, Qt.RoundCap))
                p.drawArc(QRectF(x - 5, y - 3, 10, 6), 180 * 16, 180 * 16)
            else:
                p.setPen(Qt.NoPen)
                p.setBrush(EYE)
                p.drawEllipse(QPointF(x, y), 5, tall)
            if abs(v["slope"]) > 0.1:
                p.setPen(QPen(EYE, 2.6, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x - 6, y - 11 + side * 3 * v["slope"]), QPointF(x + 6, y - 11 - side * 3 * v["slope"]))
        wide, deep = 6 + 2 * pose.mouth_wide, 9 * pose.mouth
        mouth = QPainterPath(QPointF(-wide, 11 - v["smile"]))          # one mouth: a line that opens
        mouth.quadTo(QPointF(0, 11 + 4 * v["smile"] - deep * 0.3), QPointF(wide, 11 - v["smile"]))
        mouth.quadTo(QPointF(0, 11 + 4 * v["smile"] + deep * 1.7), QPointF(-wide, 11 - v["smile"]))
        p.setPen(QPen(EYE, 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(MOUTH)
        p.drawPath(mouth)
        p.restore()


# His tricks, for the animation sheet: (name, when you see it, seconds, how it starts)
SHEET: list = []          # TODO: [("Rattles his chain", "by himself", 3.0, lambda w: w.rig.start_trick("rattle"))]
