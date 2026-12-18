"""Draws every pose side by side into one picture, to check how he looks."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter

from . import body
from .body import Pose


def _poses() -> list[tuple[str, Pose, str]]:
    return [
        ("idle", Pose(), ""),
        ("blink", Pose(blink=1.0), ""),
        ("looks at mouse", Pose(look_x=-0.9, look_y=0.3, facing=-0.5), ""),
        ("talking", Pose(mouth=0.9, arm_r=70), "bubble"),
        ("talking 2", Pose(mouth=0.4, arm_r=40), ""),
        ("clicked", Pose(eyes="happy", arm_l=135, arm_r=115, squash=0.1), "hearts"),
        ("crouch", Pose(squash=0.2, arm_l=15, arm_r=15), ""),
        ("jump", Pose(squash=-0.12, lift=60, arm_l=120, arm_r=120, antenna=12), ""),
        ("land", Pose(squash=0.22, arm_l=55, arm_r=55), "dust"),
        ("walk A", Pose(facing=1, tilt=5, foot_l=5, lift=3.5, arm_l=44, arm_r=16, look_x=0.8), ""),
        ("walk B", Pose(facing=1, tilt=-5, foot_r=5, arm_l=16, arm_r=44, look_x=0.8), ""),
        ("carried", Pose(eyes="squeeze", dangle=1, arm_l=132, arm_r=112, squash=-0.07, mouth=0.45, tilt=10), ""),
        ("listening", Pose(eye_size=1.1, arm_l=52, arm_r=52, squash=-0.03, antenna=-6, twinkle=1), "mic"),
        ("thinking", Pose(paw=1, mouth_style="hmm", look_x=-0.6, look_y=-0.85, arm_l=24, arm_r=8,
                          tilt=-4, antenna=-10), "cloud"),
        ("searching", Pose(paw=1, mouth_style="hmm", look_x=-0.6, look_y=-0.85, arm_l=24, arm_r=8,
                           tilt=-4, antenna=-10), "search"),
        ("looking at screen", Pose(eye_size=1.15, look_x=-0.9, look_y=-0.5, facing=-0.6, arm_l=40), "look"),
        ("excited", Pose(eyes="star", mouth=0.8, arm_l=125, arm_r=125, lift=14, squash=-0.06, twinkle=1), "sparks"),
        ("love", Pose(eyes="heart", mouth=0.3, arm_l=60, arm_r=60, twinkle=1), "hearts"),
        ("surprised", Pose(eye_size=1.3, mouth_style="o", arm_l=95, arm_r=95, squash=-0.08, antenna=0), "bang"),
        ("sad", Pose(eyes="sad", mouth_style="frown", look_y=0.7, arm_l=14, arm_r=14, antenna=38, squash=0.04), ""),
        ("dizzy", Pose(eyes="dizzy", mouth=0.35, tilt=7, arm_l=70, arm_r=50, spin=1.0), "stars"),
        ("asleep", Pose(blink=1, squash=0.07, arm_l=18, arm_r=18, antenna=30, mouth_style="o"), "zzz"),
    ]


def render_sheet(path: str, scale: float = 1.0, who: str = "claude") -> None:
    if who != "claude":
        raise SystemExit(f"this picture only knows Chibi Claude. Use: python tests\\frames.py {who} all {path}")
    poses = _poses()
    cols, cell_w, cell_h = 4, 200, 250
    rows = (len(poses) + cols - 1) // cols
    img = QImage(int(cols * cell_w * scale), int(rows * cell_h * scale), QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor("#E6EBF0"))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(scale, scale)
    label_font = QFont("Segoe UI", 9)
    bubble_font = QFont("Segoe UI", 10)
    bubble_font.setWeight(QFont.Weight.DemiBold)
    for i, (label, pose, extra) in enumerate(poses):
        cx = (i % cols) * cell_w + cell_w / 2
        gy = (i // cols) * cell_h + cell_h - 34
        k = 1.0 - min(pose.lift, 120.0) / 160.0
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, int(50 * k)))
        p.drawEllipse(QPointF(cx, gy - 1), 40 * k, 6 * k)
        if extra == "dust":
            for dx, s in ((-40, 6), (-28, 4.5), (30, 5), (42, 6.5)):
                body.draw_dust(p, cx + dx, gy - 4, s, 0.8)
        p.save()
        p.translate(cx, gy)
        body.draw_mascot(p, pose)
        p.restore()
        if extra == "hearts":
            body.draw_heart(p, cx - 22, gy - 128, 8, 1.0)
            body.draw_heart(p, cx + 26, gy - 118, 6.5, 0.8)
            body.draw_sparkle(p, cx + 52, gy - 90, 6, 1.0, 0.3)
        if extra == "bubble":
            body.draw_bubble(p, QRectF(cx - 70, gy - 192, 140, 34), cx - 6, "Hi! I'm Claude!", 1.0, bubble_font)
        if extra == "mic":
            body.draw_mic_badge(p, cx + 62, gy - 100, 17, 0.6, 0.3)
            body.draw_bubble(p, QRectF(cx - 80, gy - 196, 150, 52), cx - 6, "what's a good name for a dragon",
                             1.0, bubble_font, body.USER_PAPER, body.USER_INK)
        if extra in ("cloud", "search", "look"):
            body.draw_thought(p, QRectF(cx - 28, gy - 198, 96, 44),
                              [(cx + 9, gy - 133, 3.5), (cx + 15, gy - 145, 5.5)], 0.35, 1.0,
                              {"cloud": "dots"}.get(extra, extra))
        if extra == "search":
            body.draw_caption(p, cx + 20, gy - 228, "newest Zelda game", 1.0)
        if extra == "sparks":
            for dx, dy, sz in ((-58, -120, 7), (60, -112, 6), (44, -150, 5)):
                body.draw_sparkle(p, cx + dx, gy + dy, sz, 1.0, 0.4)
        if extra == "bang":
            body.draw_glyph(p, "!", cx + 58, gy - 122, 30, 1.0, body.HEART)
        if extra == "stars":
            for k in range(3):
                body.draw_sparkle(p, cx + 30 * math.cos(k * 2.1), gy - 122 + 7 * math.sin(k * 2.1), 6, 1.0, k)
        if extra == "zzz":
            for k, sz in enumerate((13, 17, 22)):
                body.draw_glyph(p, "z", cx + 44 + k * 13, gy - 100 - k * 20, sz, 1.0 - k * 0.2, body.USER_INK)
        p.setPen(QColor("#555555"))
        p.setFont(label_font)
        p.drawText(QRectF(cx - cell_w / 2, gy + 8, cell_w, 20), Qt.AlignHCenter, label)
    p.end()
    img.save(path)
