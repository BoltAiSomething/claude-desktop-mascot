"""How the mascot looks.

He is drawn from shapes in code (no image files). That is what lets him
squash, stretch, blink and talk smoothly.

draw_mascot() paints him from a Pose. Before calling it, move the painter's
origin to the spot on the floor between his feet. Negative y is up.
"""
# bite-size: 700 lines ok, because it's one drawing
from __future__ import annotations

import math
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen

# Colours: a warm terracotta close to Claude's, with a dark brown outline.
BODY_TOP = QColor("#F2A483")
BODY_MID = QColor("#E07E5B")
BODY_BOTTOM = QColor("#C8603F")
FOOT = QColor("#B4563A")
OUTLINE = QColor("#6B3121")
EYE = QColor("#2B1813")
CHEEK = QColor(240, 128, 128, 140)
MOUTH = QColor("#5E201A")
TONGUE = QColor("#F07F7F")
STAR = QColor("#FFE8C2")
HEART = QColor("#FF7B93")
PAPER = QColor("#FFFBF5")
INK = QColor("#3B241D")
USER_PAPER = QColor("#FFF0E4")   # the bubble with YOUR words (live transcript)
USER_INK = QColor("#7A4E3C")
RING = QColor(255, 150, 110)     # the mic badge's pulsing rings

BODY_W = 100.0   # body width at rest, in pixels
BODY_H = 86.0    # body height at rest
FEET_GAP = 8.0   # how far the bottom of the body sits above the floor
MIDDLE = FEET_GAP + BODY_H / 2     # his middle, above the floor: what he turns around in the air
LINE = 3.2       # outline thickness

HEAD_ROOM = 34.0          # the sprout, above the top of his head
SHADOW_W = 40.0
LANDS_ON_FEET = False     # thrown hard, he gets dizzy
FONT = ("Segoe UI", 10)
MENU_STYLE = """
QMenu { background: #FFFBF5; border: 2px solid #6B3121; border-radius: 10px;
        padding: 6px; color: #3B241D; font: 600 10pt "Segoe UI"; }
QMenu::item { padding: 6px 30px 6px 22px; border-radius: 6px; }
QMenu::item:selected { background: #F2A483; }
QMenu::separator { height: 1px; background: #E8CFC2; margin: 4px 8px; }
"""
GLOW = {       # the light along the bottom of the screen: see glow.py
    "band": [(0.0, (255, 138, 96), 150), (0.4, (255, 168, 128), 60), (1.0, (255, 190, 160), 0)],
    "blobs": [((255, 120, 160), 90), ((255, 176, 90), 90)],
    "bloom": ((255, 200, 150), 120),
    "ribbons": [(255, 236, 214), (255, 150, 176), (255, 190, 120)],
    "line": (255, 214, 186),
}

TEXT_FLAGS = Qt.TextFlag.TextWordWrap.value | Qt.AlignmentFlag.AlignHCenter.value


@dataclass
class Pose:
    """Everything that changes from frame to frame. The window fills one in 60 times a second."""

    squash: float = 0.0    # >0 wider and shorter, <0 taller and thinner
    lift: float = 0.0      # pixels his whole body is off the floor (jumping, bobbing)
    tilt: float = 0.0      # degrees he leans, turning around the floor point
    facing: float = 0.0    # -1 face turned left .. 1 turned right
    blink: float = 0.0     # 0 eyes open .. 1 shut
    eyes: str = "normal"   # normal | happy (^ ^) | squeeze (> <) | star | heart | dizzy (@ @) | sad
    look_x: float = 0.0    # -1..1 where his pupils point
    look_y: float = 0.0
    mouth: float = 0.0     # 0 closed smile .. 1 wide open
    mouth_wide: float = 0.0   # the shape while talking: -1 a round "oo" .. 1 a wide "ee"
    arm_l: float = 28.0    # degrees from hanging straight down, outward is positive
    arm_r: float = 28.0
    foot_l: float = 0.0    # pixels a foot is lifted
    foot_r: float = 0.0
    dangle: float = 0.0    # 0..1 feet hang down (being carried)
    antenna: float = 0.0   # degrees the sprout on his head sways
    twinkle: float = 0.0   # 0..1 sparkle pulse
    paw: float = 0.0       # 0..1 a paw raised to his chin (thinking)
    mouth_style: str = "normal"   # when closed: normal smile | hmm (wonky line) | o (surprised) | frown
    spin: float = 0.0      # turns the dizzy spirals in his eyes
    tumble: float = 0.0    # degrees he is rolled over, turning around his MIDDLE (thrown)
    eye_size: float = 1.0  # bigger eyes when he's listening closely


class Rig:
    """The window drives every skin through this. Chibi Claude's poses come straight from the
    window, so his does almost nothing. A puppet skin (see skills/desktop-mascot-skins) does a lot."""

    height = BODY_H

    def step(self, dt: float, window) -> None:
        pass

    def leave(self) -> None:
        """He's about to be swapped for another character: stop anything still going (a looping sound)."""

    def draw(self, p: QPainter, pose: Pose) -> None:
        draw_mascot(p, pose)

    def draw_floor(self, p: QPainter) -> None:
        """Painted behind him, in the same place."""

    def draw_props(self, p: QPainter) -> None:
        """Painted in front of him."""

    def busy(self) -> bool:
        """In the middle of a trick: the window won't start anything else."""
        return False

    def petted(self, window) -> bool:
        """True if he handled being petted in his own way."""
        return False

    def hears(self, window, text: str) -> bool:
        """True if he dealt with your words himself, so Claude isn't asked."""
        return False

    def idea(self, window) -> bool:
        """Something to do when left alone. False: the window picks."""
        return False

    def menu(self, window) -> list:
        """His own menu entries: (title, function)."""
        return []


def draw_particle(p: QPainter, q) -> None:
    """Hearts, sparkles and dust (motion.Particle)."""
    if q.kind == "dust":
        draw_dust(p, q.x, q.y, q.size * (2 - q.fade), q.fade)
    elif q.kind == "heart":
        draw_heart(p, q.x, q.y, q.size, q.fade)
    elif q.kind == "spark":
        draw_sparkle(p, q.x, q.y, q.size, q.fade, q.angle)
    elif q.kind == "z":
        draw_glyph(p, "z", q.x + 5 * math.sin(q.y * 0.08), q.y, q.size * (1.6 - 0.6 * q.fade), q.fade, USER_INK)
    elif q.kind == "bang":
        draw_glyph(p, "!", q.x, q.y, q.size, min(1.0, q.fade * 2), HEART)
    elif q.kind == "smoke":                 # puffs when he changes into someone else
        draw_dust(p, q.x, q.y, q.size * (1.9 - q.fade), q.fade)


def draw_mascot(p: QPainter, pose: Pose) -> None:
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(0, -pose.lift)
    p.rotate(pose.tilt)
    if pose.tumble:                       # roll around the middle of his body, not his feet,
        mid = -MIDDLE                     # so he stays inside his window all the way round
        p.translate(0, mid)
        p.rotate(pose.tumble)
        p.translate(0, -mid)
    a = BODY_W * (1 + pose.squash) / 2   # half width
    b = BODY_H * (1 - pose.squash) / 2   # half height
    cy = -FEET_GAP - b                    # centre of the body
    # Back to front: things drawn first end up behind the body.
    _feet(p, pose, a)
    _arms(p, pose, a, b, cy)
    _antenna(p, pose, b, cy)
    _body(p, a, b, cy)
    _face(p, pose, a, b, cy)
    p.restore()


def _pen(width: float, color: QColor = OUTLINE) -> QPen:
    pen = QPen(color, width)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _mochi(cx: float, cy: float, a: float, b: float, steps: int = 96) -> QPainterPath:
    """A soft blob: round on top, flatter on the bottom, like a mochi sitting down."""
    path = QPainterPath()
    for i in range(steps):
        t = 2 * math.pi * i / steps
        c, s = math.cos(t), math.sin(t)
        n = 2.15 if s < 0 else 2.7  # bigger n = boxier; the bottom (s > 0) is flatter
        x = cx + a * math.copysign(abs(c) ** (2 / n), c)
        y = cy + b * math.copysign(abs(s) ** (2 / n), s)
        if i == 0:
            path.moveTo(x, y)
        else:
            path.lineTo(x, y)
    path.closeSubpath()
    return path


def _feet(p: QPainter, pose: Pose, a: float) -> None:
    p.setPen(_pen(LINE - 0.4))
    p.setBrush(FOOT)
    for side, lift in ((-1, pose.foot_l), (1, pose.foot_r)):
        x = side * a * 0.42
        y = -FEET_GAP + 2 - lift + pose.dangle * 4
        p.drawEllipse(QPointF(x, y), 11.0, 6.5)


def _arms(p: QPainter, pose: Pose, a: float, b: float, cy: float) -> None:
    p.setPen(_pen(LINE - 0.4))
    p.setBrush(BODY_MID)
    for side, angle in ((-1, pose.arm_l), (1, pose.arm_r)):
        p.save()
        p.translate(side * a * 0.9, cy + b * 0.2)    # shoulder, hidden behind the body
        p.rotate(-side * angle)
        p.drawEllipse(QRectF(-6.0, -3.0, 12.0, 24.0))
        p.restore()


def _antenna(p: QPainter, pose: Pose, b: float, cy: float) -> None:
    p.save()
    p.translate(0, cy - b + 5)
    p.rotate(pose.antenna)
    stem = QPainterPath(QPointF(0, 0))
    stem.quadTo(QPointF(6, -12), QPointF(2, -21))
    p.setPen(_pen(3.0))
    p.setBrush(Qt.NoBrush)
    p.drawPath(stem)
    p.setPen(_pen(2.0))
    p.setBrush(STAR)
    p.drawPath(sparkle_path(2, -28, 9.5 * (1 + 0.15 * pose.twinkle)))
    p.restore()


def _body(p: QPainter, a: float, b: float, cy: float) -> None:
    shade = QLinearGradient(0, cy - b, 0, cy + b)
    shade.setColorAt(0.0, BODY_TOP)
    shade.setColorAt(0.55, BODY_MID)
    shade.setColorAt(1.0, BODY_BOTTOM)
    p.setPen(_pen(LINE))
    p.setBrush(QBrush(shade))
    p.drawPath(_mochi(0, cy, a, b))
    # Shine on the top-left, so he looks soft and a bit glossy.
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 115))
    p.save()
    p.translate(-a * 0.5, cy - b * 0.5)
    p.rotate(-35)
    p.drawEllipse(QPointF(0, 0), 10.0, 5.5)
    p.restore()
    p.drawEllipse(QPointF(-a * 0.24, cy - b * 0.74), 2.6, 2.6)


def _face(p: QPainter, pose: Pose, a: float, b: float, cy: float) -> None:
    fx = pose.facing * a * 0.14   # the whole face slides toward where he's facing
    ey = cy + b * 0.05
    p.setPen(Qt.NoPen)
    p.setBrush(CHEEK)
    for side in (-1, 1):
        p.drawEllipse(QPointF(fx + side * a * 0.6, ey + b * 0.27), 9.0, 5.2)
    for side in (-1, 1):
        _eye(p, pose, fx + side * a * 0.35, ey, side)
    my = ey + b * 0.3
    if pose.mouth_style == "hmm" and pose.mouth < 0.06:
        _hmm_mouth(p, fx, my)
    elif pose.mouth_style == "o" and pose.mouth < 0.06:
        p.setPen(_pen(2.2, EYE))
        p.setBrush(MOUTH)
        p.drawEllipse(QPointF(fx, my + 2), 4.2, 5.4)
    elif pose.mouth_style == "frown" and pose.mouth < 0.06:
        p.setPen(_pen(2.6, EYE))
        p.setBrush(Qt.NoBrush)
        frown = QPainterPath(QPointF(fx - 5, my + 3))
        frown.quadTo(QPointF(fx, my - 2.5), QPointF(fx + 5, my + 3))
        p.drawPath(frown)
    else:
        _mouth(p, pose.mouth, pose.mouth_wide, fx, ey + b * 0.3)
    if pose.paw > 0.01:
        _paw(p, pose.paw, a, b, cy, fx + a * 0.3, ey + b * 0.6)


def _paw(p: QPainter, amount: float, a: float, b: float, cy: float, x: float, y: float) -> None:
    """His right arm bent up so the paw rests under his chin. Drawn in front of the body."""
    p.save()
    p.setOpacity(min(1.0, amount * 1.5))
    y += (1.0 - amount) * 18                  # it rises into place
    arm = QPainterPath(QPointF(a * 0.9, cy + b * 0.5))
    arm.quadTo(QPointF(x + 16, y + 14), QPointF(x + 3, y + 2))
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(13.0, OUTLINE))             # a thick dark line with a thinner orange one on
    p.drawPath(arm)                           # top makes an outlined "tube" for the arm
    p.setPen(_pen(7.8, BODY_MID))
    p.drawPath(arm)
    p.setPen(_pen(LINE - 0.6))
    p.setBrush(BODY_MID)
    p.drawEllipse(QPointF(x, y), 9.0, 7.6)
    p.setPen(_pen(1.6))                       # two tiny finger lines
    for dx in (-2.8, 2.2):
        p.drawLine(QPointF(x + dx, y - 6.6), QPointF(x + dx, y - 3.4))
    p.restore()


def _hmm_mouth(p: QPainter, x: float, y: float) -> None:
    """A small wonky line: the 'hmm, let me think' mouth."""
    p.setPen(_pen(2.6, EYE))
    p.setBrush(Qt.NoBrush)
    line = QPainterPath(QPointF(x - 5, y + 1.5))
    line.cubicTo(QPointF(x - 2, y - 1.5), QPointF(x + 1.5, y + 2.5), QPointF(x + 5, y - 0.5))
    p.drawPath(line)


def _eye(p: QPainter, pose: Pose, x: float, y: float, side: int) -> None:
    if pose.eyes == "happy":            # ^ ^
        p.setPen(_pen(3.4, EYE))
        p.setBrush(Qt.NoBrush)
        arc = QPainterPath(QPointF(x - 7, y + 2))
        arc.quadTo(QPointF(x, y - 9), QPointF(x + 7, y + 2))
        p.drawPath(arc)
        return
    if pose.eyes == "star":             # excited: stars in his eyes
        p.setPen(_pen(2.0, EYE))
        p.setBrush(QColor("#FFD86B"))
        p.drawPath(sparkle_path(x, y, 10.5 * (1 + 0.12 * pose.twinkle), 0.3))
        return
    if pose.eyes == "heart":
        draw_heart(p, x, y + 1.5, 8.5 * (1 + 0.1 * pose.twinkle), 1.0)
        return
    if pose.eyes == "dizzy":            # @ @ spirals that turn
        p.setPen(_pen(2.3, EYE))
        p.setBrush(Qt.NoBrush)
        swirl = QPainterPath()
        for i in range(34):
            ang = pose.spin * side + i * 0.45
            r = 0.8 + i * 0.24
            pt = QPointF(x + r * math.cos(ang), y + r * math.sin(ang))
            swirl.lineTo(pt) if i else swirl.moveTo(pt)
        p.drawPath(swirl)
        return
    if pose.eyes == "sad":              # worried brows: the inner ends tip up
        p.setPen(_pen(2.6, EYE))
        p.drawLine(QPointF(x - side * 6.5, y - 17), QPointF(x + side * 7, y - 12.5))
    if pose.eyes == "squeeze":          # > <
        p.setPen(_pen(3.2, EYE))
        p.setBrush(Qt.NoBrush)
        mark = QPainterPath(QPointF(x + 5 * side, y - 5))
        mark.lineTo(x - 4 * side, y)
        mark.lineTo(x + 5 * side, y + 5)
        p.drawPath(mark)
        return
    openness = 1.0 - pose.blink
    if openness < 0.25:                 # shut: a little curved line
        p.setPen(_pen(3.0, EYE))
        p.setBrush(Qt.NoBrush)
        lid = QPainterPath(QPointF(x - 6, y))
        lid.quadTo(QPointF(x, y + 4), QPointF(x + 6, y))
        p.drawPath(lid)
        return
    x += pose.look_x * 2.6
    y += pose.look_y * 2.0
    k = pose.eye_size
    p.setPen(Qt.NoPen)
    p.setBrush(EYE)
    p.drawEllipse(QPointF(x, y), 7.4 * k, 9.6 * k * openness)
    if openness > 0.5:                  # the two white glints make the eyes look shiny
        p.setBrush(QColor(255, 255, 255, 240))
        p.drawEllipse(QPointF(x - 2.5 * k, y - 3.9 * k * openness), 3.2 * k, 3.2 * k)
        p.drawEllipse(QPointF(x + 2.8 * k, y + 3.8 * k * openness), 1.5 * k, 1.5 * k)


def _mouth(p: QPainter, m: float, wide: float, x: float, y: float) -> None:
    """One mouth for every amount of open. Shut, it's a smile line. As it opens the top lip
    flattens and the bottom lip drops away from it, so there is no jump between "shut" and
    "open". `wide` pulls it into an "ee" or rounds it into an "oo"."""
    k = min(1.0, m * 3.0)               # 0 shut .. 1 properly open
    w = (5.0 + 3.8 * m) * (1 + 0.2 * wide)      # half width
    h = (0.4 + 9.5 * m) * (1 - 0.15 * wide)     # how far the bottom lip drops
    top = y - 1 - 0.5 * k
    dip = 5.5 * (1 - k) - 1.5 * k       # the top lip: curved like a smile when shut, almost flat when open
    lip = QPainterPath(QPointF(x - w, top))
    lip.quadTo(QPointF(x, top + dip), QPointF(x + w, top))
    if m < 0.04:
        p.setPen(_pen(2.6, EYE))
        p.setBrush(Qt.NoBrush)
        p.drawPath(lip)
        return
    shape = QPainterPath(lip)
    low = top + dip * 0.5 + h * 1.33
    shape.cubicTo(QPointF(x + w, low), QPointF(x - w, low), QPointF(x - w, top))
    shape.closeSubpath()
    p.setPen(Qt.NoPen)
    p.setBrush(MOUTH)
    p.drawPath(shape)
    if m > 0.2:                         # his tongue comes into view as it opens
        p.save()
        p.setClipPath(shape)
        p.setOpacity(min(1.0, (m - 0.2) * 5))
        p.setBrush(TONGUE)
        p.drawEllipse(QPointF(x, top + dip * 0.4 + h), w * 0.7, h * 0.42)
        p.restore()
    p.setPen(_pen(2.6 - 0.4 * k, EYE))
    p.setBrush(Qt.NoBrush)
    p.drawPath(shape)


def sparkle_path(cx: float, cy: float, r: float, pinch: float = 0.22) -> QPainterPath:
    """A four-pointed twinkle star with curved sides."""
    path = QPainterPath()
    for i in range(4):
        ang = -math.pi / 2 + i * math.pi / 2
        if i == 0:
            path.moveTo(cx + r * math.cos(ang), cy + r * math.sin(ang))
        mid = ang + math.pi / 4
        nxt = ang + math.pi / 2
        path.quadTo(
            QPointF(cx + r * pinch * math.cos(mid), cy + r * pinch * math.sin(mid)),
            QPointF(cx + r * math.cos(nxt), cy + r * math.sin(nxt)),
        )
    path.closeSubpath()
    return path


def draw_heart(p: QPainter, x: float, y: float, size: float, alpha: float) -> None:
    s = size
    heart = QPainterPath(QPointF(x, y + s * 0.35))
    heart.cubicTo(QPointF(x - s * 1.1, y - s * 0.35), QPointF(x - s * 0.45, y - s * 1.05), QPointF(x, y - s * 0.45))
    heart.cubicTo(QPointF(x + s * 0.45, y - s * 1.05), QPointF(x + s * 1.1, y - s * 0.35), QPointF(x, y + s * 0.35))
    p.save()
    p.setOpacity(alpha)
    p.setPen(_pen(1.8))
    p.setBrush(HEART)
    p.drawPath(heart)
    p.restore()


def draw_sparkle(p: QPainter, x: float, y: float, size: float, alpha: float, angle: float) -> None:
    p.save()
    p.setOpacity(alpha)
    p.translate(x, y)
    p.rotate(math.degrees(angle))
    p.setPen(_pen(1.6))
    p.setBrush(STAR)
    p.drawPath(sparkle_path(0, 0, size))
    p.restore()


def draw_dust(p: QPainter, x: float, y: float, size: float, alpha: float) -> None:
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(214, 196, 180, int(170 * alpha)))
    p.drawEllipse(QPointF(x, y), size, size * 0.8)


def draw_bubble(p: QPainter, rect: QRectF, tail_x: float, text: str, alpha: float, font: QFont,
                paper: QColor = PAPER, ink: QColor = INK) -> None:
    """A speech bubble with a little tail pointing down at his head."""
    box = QPainterPath()
    box.addRoundedRect(rect, 14, 14)
    tail = QPainterPath(QPointF(tail_x - 9, rect.bottom() - 2))
    tail.lineTo(tail_x - 1, rect.bottom() + 11)
    tail.lineTo(tail_x + 8, rect.bottom() - 2)
    tail.closeSubpath()
    p.save()
    p.setOpacity(alpha)
    p.setPen(_pen(2.4))
    p.setBrush(paper)
    p.drawPath(box.united(tail))
    p.setPen(ink)
    p.setFont(font)
    p.drawText(rect.adjusted(13, 8, -13, -8), TEXT_FLAGS, text)
    p.restore()


def draw_mic_badge(p: QPainter, x: float, y: float, r: float, level: float, t: float) -> None:
    """A round microphone badge. Rings ripple out from it, bigger when you're loud."""
    p.save()
    p.setBrush(Qt.NoBrush)
    for i in range(2):                          # two rings, half a beat apart
        k = (t * 0.9 + i * 0.5) % 1.0
        rr = r * (1.0 + 0.7 * k) + level * 10 * (1.0 - k)
        ring = QColor(RING)
        ring.setAlpha(int(170 * (1.0 - k) * (0.45 + 0.55 * level)))
        p.setPen(QPen(ring, 2.6))
        p.drawEllipse(QPointF(x, y), rr, rr)
    p.setPen(_pen(2.4))
    p.setBrush(PAPER)
    p.drawEllipse(QPointF(x, y), r, r)
    # The mic head: a capsule that fills up with light as you speak.
    cap = QRectF(x - r * 0.24, y - r * 0.6, r * 0.48, r * 0.8)
    head = QPainterPath()
    head.addRoundedRect(cap, r * 0.24, r * 0.24)
    p.setPen(Qt.NoPen)
    p.setBrush(BODY_MID)
    p.drawPath(head)
    p.save()
    p.setClipPath(head)
    p.setBrush(STAR)
    fill = cap.height() * min(1.0, level * 1.2)
    p.drawRect(QRectF(cap.left(), cap.bottom() - fill, cap.width(), fill))
    p.restore()
    p.setPen(_pen(2.0))
    p.setBrush(Qt.NoBrush)
    p.drawPath(head)
    holder = QPainterPath(QPointF(x - r * 0.42, y - r * 0.12))   # the U-shaped holder
    holder.cubicTo(QPointF(x - r * 0.42, y + r * 0.42), QPointF(x + r * 0.42, y + r * 0.42),
                   QPointF(x + r * 0.42, y - r * 0.12))
    p.drawPath(holder)
    p.drawLine(QPointF(x, y + r * 0.3), QPointF(x, y + r * 0.56))
    p.drawLine(QPointF(x - r * 0.24, y + r * 0.58), QPointF(x + r * 0.24, y + r * 0.58))
    p.restore()


def _cloud(rect: QRectF) -> QPainterPath:
    """A fluffy cloud: a rounded box with round bumps along its top and bottom."""
    path = QPainterPath()
    path.addRoundedRect(rect, rect.height() / 2, rect.height() / 2)
    r = rect.height() * 0.36
    n = max(2, int(rect.width() / (r * 1.45)))
    for i in range(n):
        cx = rect.left() + r * 0.9 + (rect.width() - r * 1.8) * i / (n - 1)
        bump = QPainterPath()
        bump.addEllipse(QPointF(cx, rect.top() + r * 0.45), r, r * 0.9)
        path = path.united(bump)
        if i < n - 1:
            low = QPainterPath()
            low.addEllipse(QPointF(cx + (rect.width() - r * 1.8) / (n - 1) / 2, rect.bottom() - r * 0.4),
                           r * 0.85, r * 0.75)
            path = path.united(low)
    return path


def draw_thought(p: QPainter, rect: QRectF, trail: list[tuple[float, float, float]], t: float,
                 alpha: float, icon: str = "dots") -> None:
    """A thought cloud. Inside: bouncing dots (thinking), a magnifying glass (searching the
    web) or an eye (looking at the screen)."""
    p.save()
    p.setOpacity(alpha)
    p.setPen(_pen(2.4))
    p.setBrush(PAPER)
    for tx, ty, tr in trail:                    # the little bubbles leading up from his head
        p.drawEllipse(QPointF(tx, ty), tr, tr)
    p.drawPath(_cloud(rect))
    cx, cy = rect.center().x(), rect.center().y() + 2
    if icon == "search":                        # a magnifying glass sweeping around
        ox, oy = cx - 2 + 10 * math.cos(t * 2.4), cy - 2 + 4 * math.sin(t * 2.4)
        p.setPen(_pen(3.4, INK))
        p.drawLine(QPointF(ox + 5.5, oy + 5.5), QPointF(ox + 11.5, oy + 11.5))
        p.setPen(_pen(2.6, INK))
        p.setBrush(QColor(190, 228, 255, 200))
        p.drawEllipse(QPointF(ox, oy), 7.5, 7.5)
    elif icon == "look":                        # an eye looking left and right
        eye = QPainterPath(QPointF(cx - 15, cy))
        eye.quadTo(QPointF(cx, cy - 13), QPointF(cx + 15, cy))
        eye.quadTo(QPointF(cx, cy + 13), QPointF(cx - 15, cy))
        p.setPen(_pen(2.4, INK))
        p.setBrush(QColor("#FFFFFF"))
        p.drawPath(eye)
        p.setPen(Qt.NoPen)
        p.setBrush(INK)
        p.drawEllipse(QPointF(cx + 5 * math.sin(t * 2.6), cy), 4.6, 4.6)
    else:                                       # three dots that bounce one after another
        p.setPen(Qt.NoPen)
        for i in range(3):
            hop = max(0.0, math.sin(t * 6.0 - i * 0.9))
            dot = QColor(INK)
            dot.setAlpha(int(110 + 145 * hop))
            p.setBrush(dot)
            p.drawEllipse(QPointF(cx + (i - 1) * 13, cy - hop * 5), 4.2, 4.2)
    p.restore()


def draw_glyph(p: QPainter, ch: str, x: float, y: float, size: float, alpha: float,
               color: QColor = INK) -> None:
    """One bold letter with a pale outline, like the Z of a snore or a startled "!"."""
    font = QFont("Segoe UI")
    font.setPixelSize(max(4, int(size)))
    font.setWeight(QFont.Weight.Black)
    path = QPainterPath()
    path.addText(0, 0, font, ch)
    box = path.boundingRect()
    p.save()
    p.setOpacity(alpha)
    p.translate(x - box.center().x(), y - box.center().y())
    p.setPen(_pen(3.0, PAPER))
    p.setBrush(color)
    p.drawPath(path)
    p.setPen(Qt.NoPen)
    p.drawPath(path)
    p.restore()


def draw_caption(p: QPainter, cx: float, y: float, text: str, alpha: float, max_w: float = 220) -> None:
    """A small pill of text, for what he's searching for."""
    font = QFont("Segoe UI", 8)
    font.setWeight(QFont.Weight.DemiBold)
    fm = QFontMetrics(font)
    text = fm.elidedText(text, Qt.ElideRight, int(max_w - 18))
    w, h = fm.horizontalAdvance(text) + 18, fm.height() + 6
    rect = QRectF(cx - w / 2, y, w, h)
    p.save()
    p.setOpacity(alpha)
    p.setPen(_pen(1.8))
    p.setBrush(PAPER)
    p.drawRoundedRect(rect, h / 2, h / 2)
    p.setPen(INK)
    p.setFont(font)
    p.drawText(rect, Qt.AlignCenter, text)
    p.restore()
