r"""Frames of an animation side by side in one picture, big enough to see what is wrong. Nothing on screen.

    .venv\Scripts\python.exe tests\frames.py claude 8 OUT.png             (number 8, about 24 frames spread over it)
    .venv\Scripts\python.exe tests\frames.py claude 8 OUT.png 10 30       (every frame from 10 to 30)
    .venv\Scripts\python.exe tests\frames.py claude 8 OUT.png 10 60 5     (every fifth one)
    .venv\Scripts\python.exe tests\frames.py claude all OUT.png           (one telling frame of each animation)
    .venv\Scripts\python.exe tests\frames.py claude look OUT.png          (the look picture: seven stills, 3x and real size)

Frames are counted the way the sheet counts them: 20 a second, from 0. ZOOM=4 in the environment
makes it bigger (normally 2).
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ARGS, sys.argv = sys.argv[1:], sys.argv[:1]
import animation_sheet as sheet
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen

LEFT, TOP, WIDE, HIGH = 0, 0, sheet.TILE_W, sheet.TILE_H      # a tile is as wide as his window: cut off here is cut off there
# When "all" looks, in seconds. Anything not here: the middle.
MOMENT = {3: 1.2, 4: 0.45, 5: 0.5, 7: 0.9, 8: 0.7, 15: 0.6, 21: 0.7, 22: 0.5, 30: 0.4}
# The look picture: (title, number on the sheet, seconds in; -1 = the last frame)
LOOK = [("sitting", 1, 2.0), ("talking", 20, 2.0), ("happy", 21, 0.7), ("annoyed", 25, 2.0), ("asleep", 6, -1),
        ("held", 9, 2.0), ("side view", 3, 1.2)]


def frame_at(frames, seconds):
    return frames[min(int(seconds * sheet.FPS), len(frames) - 1)] if seconds >= 0 else frames[-1]


def look(who, items, out) -> None:
    """What to show before animating anything: him at 3x and at real size, on light and on dark."""
    sheet.BACKDROP, sheet.ZOOM = False, 3.0
    by_number = {a[0]: a for a in items}
    shots = [(title, frame_at(sheet.record(who, by_number[n][3], by_number[n][4]), at))
             for title, n, at in LOOK if n in by_number]            # he may not do "annoyed"
    w, h, cols = sheet.TILE_W, sheet.TILE_H, 4
    big, rows = 2, -(-len(shots) // cols)                           # 3x pictures are shown at 2x on the page
    img = QImage(cols * w * big, rows * h * big + 2 * h, QImage.Format_RGB32)
    img.fill(QColor("#F6F6F2"))
    p = QPainter(img)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    for k, (title, frame) in enumerate(shots):
        col, row = k % cols, k // cols
        dark = (col + row) % 2 == 1
        tile = QRectF(col * w * big, row * h * big, w * big, h * big)
        p.fillRect(tile, QColor("#17181C" if dark else "#F6F6F2"))
        p.drawImage(tile, frame)
        p.setPen(QColor("#888888"))
        p.drawText(tile.adjusted(12, 10, 0, 0), title)
        small = frame.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        for j, wall in enumerate(("#F6F6F2", "#17181C")):
            y = rows * h * big + j * h
            p.fillRect(QRectF(k * w, y, w, h), QColor(wall))
            p.drawImage(k * w, y, small)
    p.end()
    if not img.save(out):
        raise SystemExit(f"couldn't save {out}")
    print(f"saved {out}: " + ", ".join(title for title, _ in shots))


def contact(pictures, out, cols) -> None:
    """pictures: [(label, frame)]"""
    z = sheet.ZOOM
    w, h = int(WIDE * z), int(HIGH * z)
    img = QImage(cols * w, -(-len(pictures) // cols) * h, QImage.Format_RGB32)
    img.fill(QColor("#93A7B8"))
    p = QPainter(img)
    for k, (label, frame) in enumerate(pictures):
        x, y = k % cols * w, k // cols * h
        p.drawImage(x, y, frame.copy(int(LEFT * z), int(TOP * z), w, h))
        p.setPen(QPen(QColor("#5E7284"), 1))
        p.drawRect(x, y, w, h)
        p.setPen(QColor("#7A0019"))
        p.drawText(x + 6, y + 16, label)
    p.end()
    if not img.save(out):
        raise SystemExit(f"couldn't save {out}")
    print(f"saved {out}: {len(pictures)} frames")


def main() -> None:
    who, which, out = sheet.characters.CHARACTERS[ARGS[0]], ARGS[1], ARGS[2]
    sheet.ZOOM = float(os.environ.get("ZOOM", "1" if which == "all" else "2"))
    items = [a for _, group in sheet.animations(who) for a in group]
    if which == "look":
        look(who, items, out)
        return
    if which == "all":
        contact([(f"{num} {name}", frame_at(sheet.record(who, seconds, start), MOMENT.get(num, seconds / 2)))
                 for num, name, _, seconds, start in items], out, 7)
        return
    found = next((a for a in items if a[0] == int(which)), None)
    if found is None:
        raise SystemExit(f"{who.name} has no number {which}. He has: " + ", ".join(str(a[0]) for a in items))
    frames = sheet.record(who, found[3], found[4])
    first = int(ARGS[3]) if len(ARGS) > 3 else 0
    last = min(int(ARGS[4]) if len(ARGS) > 4 else len(frames) - 1, len(frames) - 1)
    every = int(ARGS[5]) if len(ARGS) > 5 else 1 if len(ARGS) > 3 else max(1, len(frames) // 24)
    contact([(str(i), frames[i]) for i in range(first, last + 1, every)], out, 5)


main()
