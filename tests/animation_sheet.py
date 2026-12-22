r"""Every animation as a moving, numbered sheet: one web page, nothing on your screen, no sound.

    .venv\Scripts\python.exe tests\animation_sheet.py claude OUT.html
    .venv\Scripts\python.exe tests\animation_sheet.py claude OUT.html 3 14      (only those numbers)
    .venv\Scripts\python.exe tests\animation_sheet.py claude OUT.json           (for tests\compare_sheet.py)

It drives the real mascot window (never shown) with a pretend clock, a pretend mouse and a
pretend hand, so what you see is what he does on screen: his springs, squash, shadow, particles
and all. The camera follows him; the ticks on the floor line stay put, so sliding feet show.
Numbers stay the same from run to run, so "14 looks stiff" means the same thing to everyone.

It works for every character: the moves everybody has (1 to 20), their moods (21 to 30 for the usual
ones, others from 41) and their own tricks (from 61), which a skin lists at the top of its file:

    SHEET = [("Rattles his chain", "by himself", 3.0, lambda w: w.rig.start_trick("rattle"))]
"""
import base64
import html
import io
import json
import math
import os
import random
import sys
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# MASCOT_CODE: film another copy of the mascot folder (an older version, say) with this same script.
sys.path.insert(0, os.environ.get("MASCOT_CODE") or str(ROOT))    # so "import mascot" works from anywhere
import numpy as np
from PySide6.QtCore import QBuffer, QIODevice, QObject, QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QRegion
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication(sys.argv[:1])
from mascot import characters, desk, sounds, voice
import mascot.window as W
from pretend import everywhere

FPS, STEP = 20, 10                  # frames kept a second; pretend milliseconds between his own ticks
TILE_W, TILE_H, ZOOM, COLS = 280, 340, 1.25, 10
FLOOR = 285                         # where the floor is in a tile
BACKDROP = True                     # False: only him, see-through, with no wall, floor or hand (frames.py look)


class FakeCursor:
    at = QPoint(0, 0)

    @staticmethod
    def pos():
        return QPoint(FakeCursor.at)


class NoVoice(QObject):
    """Stands in for the voice, so the sheet doesn't load 5 GB of it."""
    ready = Signal(int, object)

    def __getattr__(self, name):
        return lambda *a, **k: None


class Clock:
    now = 0

    def elapsed(self):
        return self.now


everywhere("QCursor", FakeCursor)
everywhere("Voice", NoVoice)
desk.keep_on_top = lambda *a, **k: ""
desk.ledges = lambda *a, **k: []


def fresh(who):
    """A mascot who has already arrived and is sitting quietly in the middle of the screen."""
    w = W.MascotWindow(who, test_mode=True)
    w.timer.stop()
    w.clock, w.last_ms = Clock(), 0
    w.wander = w.entering = False
    w.mode = "idle"
    area = w._area()
    w.x_pos = w.walk_target = float(area.x() + area.width() // 2)
    w.y_pos = w._floor_y()
    w.glance_t = w.next_blink = 99.0
    if hasattr(w.rig, "slow_blink"):
        w.rig.slow_blink = 99.0
    mouse(w, -500, -260)
    for _ in range(150):
        tick(w)
    return w


def tick(w):
    w.clock.now += STEP
    w._tick()


def mouse(w, dx, dy):
    FakeCursor.at = QPoint(int(w.x_pos + W.MID_X + dx), int(w._floor_y() + W.GROUND + dy))


# ---------- the animations ----------
# Each is a function: it starts things off, and may return a function called every tick with the
# seconds so far. "hold" keeps a chat going without Claude.

def hold(w, chat, mood="", text=""):
    w._chat_step = lambda dt: None
    w.chat, w.chat_t, w.mood = chat, 0.0, mood
    if text:
        w.say(text, keep=True)


def sitting(w):
    w.next_blink = 1.0
    w.rig.slow_blink = 2.2


def looking(w):
    def go(t):
        mouse(w, 420 * math.sin(t * 1.6), -60 - 260 * abs(math.cos(t * 1.6)))
    return go


def walking(w):
    w.walk_to(w.x_pos + 210)

    def go(t):
        if t > 3.3 and w.mode == "idle" and not getattr(w, "turned", False):
            w.turned = True
            w.walk_to(w.x_pos - 150)
    return go






def dozing(w):
    w.asleep, w.yawn_t, w.next_z = True, 1.5, 2.2


def woken(w):
    w.asleep = True
    for _ in range(320):
        tick(w)
    w.say = lambda *a, **k: None
    w.particles.clear()
    start = [False]

    def go(t):
        if t > 0.5 and not start[0]:
            start[0] = True
            w._wake()
    return go


def petting(w):
    w.say = lambda *a, **k: None
    w.poke()




def carry(spot, path):
    """Held at `spot` (from his feet: right, up), the hand moving along path(seconds)."""
    def start(w):
        local = QPointF(W.MID_X + spot[0], W.GROUND - spot[1])
        home = QPointF(w.x_pos + local.x(), w.y_pos + local.y())
        w.hand_test = QPointF(home)
        w._grab(local)
        w.hand_home = home

        def go(t):
            dx, dy = path(t)
            lift = min(1.0, t / 0.45)
            lift = 120 * lift * lift * (3 - 2 * lift)
            w.hand_test = home + QPointF(dx, dy - lift)
        return go
    return start


def still(t):
    return 0, 0


def swung(t):
    return (150 * math.sin((t - 0.5) * 3.2) if t > 0.5 else 0), 0


def shaken(t):
    return (60 * math.sin((t - 0.4) * 19) if t > 0.4 else 0), (25 * math.sin(t * 23) if t > 0.4 else 0)


def thrown(vx, vy, up=0):
    def start(w):
        w.say = lambda *a, **k: None
        w.y_pos -= up
        w.throw(vx, vy)
    return start


def arriving(w):
    w.entering, w.mode, w.fall_v = True, "fall", 0.0
    w.y_pos = w._floor_y() - 760
    w.say = lambda *a, **k: None


def listening(w):
    hold(w, "listen")
    w.follow_up = True
    w.mic_pop.target = 1.0

    def go(t):
        w.mic_target = 0.15 if t < 0.8 else abs(math.sin(t * 5)) * 0.9
    return go


def thinking(icon):
    def start(w):
        hold(w, "think")
        w.icon, w.caption = icon, "snack facts" if icon == "search" else ""
        w.cloud.target = w.paw.target = 1.0
    return start


def peeking(w):
    thinking("look")(w)
    w.flash_t = 0.45


def speaking(mood="", text="You fool. You absolute walnut. I adore it."):
    """Says a line with a real recording of his voice if there is one, else mouths the letters."""
    def start(w):
        hold(w, "speak", mood)
        clip = recording()
        w.say(text, duration=clip.duration if clip else None, keep=True)
        w.clip, w.clip_t = clip, 0.0
        if mood:
            w._act_out(mood)
    return start


_clip = [None, False]


def recording():
    if not _clip[1]:
        _clip[1] = True
        for f in sorted(auditions().rglob("*.wav"), key=lambda f: ("arthur" not in f.name.lower(), f.name)):
            with wave.open(str(f)) as r:
                if r.getsampwidth() != 2:
                    continue
                x = np.frombuffer(r.readframes(r.getnframes()), np.int16).astype(np.float32) / 32768
                x = x.reshape(-1, r.getnchannels()).mean(axis=1)[: int(r.getframerate() * 3.4)]
                _clip[0] = voice.Clip(x, r.getframerate())
            break
    return _clip[0]


def auditions() -> Path:
    """The folder of voice recordings. It isn't in git, so a worktree borrows the main checkout's."""
    if os.environ.get("MASCOT_AUDITIONS"):
        return Path(os.environ["MASCOT_AUDITIONS"])
    if not (ROOT / "auditions").exists() and ROOT.parent.name == "worktrees":
        return ROOT.parents[2] / "auditions"
    return ROOT / "auditions"




def trick(name):
    def start(w):
        w.say = lambda *a, **k: None
        w.rig.start_trick(name)
    return start


# (number, name, when you see it, seconds, how it starts)
ANIMATIONS = [
    ("On his own", [
        (1, "Sitting", "nothing going on; blinks, then a slow blink", 4.5, sitting),
        (2, "Eyes follow the mouse", "you move the pointer around him", 4, looking),
        (3, "Walking", "a stroll, then back the other way", 5.8, walking),
        (4, "Jump", "double-click, or by himself", 1.4, lambda w: w.jump()),
        (5, "Big leap", "jumps to a spot, e.g. onto a window", 1.6, lambda w: w.leap_to(w.x_pos + 260)),
        (6, "Nods off, sleeps", "left alone for a few minutes", 6.5, dozing),
        (7, "Startled awake", "the mouse comes near while he sleeps", 2.4, woken),
    ]),
    ("When you touch him", [
        (8, "Petted", "one click", 3.6, petting),
        (9, "Picked up and held", "carried, hand still", 3, carry((0, 104), still)),
        (10, "Swinging", "carried side to side", 4.5, carry((0, 104), swung)),
        (11, "Held low", "grabbed low: he hangs upside down", 3.5, carry((14, 8), still)),
        (12, "Shaken", "carried and jerked about", 2.6, carry((0, 104), shaken)),
        (13, "Dropped", "let go a little above the floor", 1.6, thrown(0, 0, 130)),
        (14, "Thrown hard", "flicked up and sideways", 3.4, thrown(900, -1500, 60)),
        (15, "Arrives", "when he starts up", 2.8, arriving),
    ]),
    ("In a conversation", [
        (16, "Listening", "you're talking to him", 3.6, listening),
        (17, "Thinking", "waiting for the answer", 4, thinking("dots")),
        (18, "Searching the web", "looking something up", 4, thinking("search")),
        (19, "Looks at your screen", "camera flash, then thinks", 2.4, peeking),
        (20, "Talking", "an answer with no special mood", 4, speaking()),
    ]),
    ("Moods while he talks", [
        (21, "Happy", "[happy]", 4, speaking("happy")),
        (22, "Excited", "[excited]", 4, speaking("excited")),
        (23, "Smug", "[smug]", 4, speaking("smug")),
        (24, "Evil", "[evil]", 4, speaking("evil")),
        (25, "Annoyed", "[annoyed]", 4, speaking("annoyed")),
        (26, "Love", "[love]", 4, speaking("love")),
        (27, "Sad", "[sad]", 4, speaking("sad")),
        (28, "Sleepy", "[sleepy]", 4, speaking("sleepy")),
        (29, "Proud", "[proud]", 4, speaking("proud")),
        (30, "Surprised", "[surprised]", 4, speaking("surprised")),
    ]),
]


def animations(who) -> list:
    """The list for this character: [(group, [(number, name, when, seconds, how it starts)])]."""
    known = {when.strip("[]"): (num, name, when, seconds, start) for num, name, when, seconds, start in ANIMATIONS[-1][1]}
    own = [m for m in who.moods if m not in known and m != "neutral"]
    moods = [known[m] for m in known if m in who.moods]
    moods += [(41 + i, m.capitalize(), f"[{m}]", 4, speaking(m)) for i, m in enumerate(own[:19])]
    tricks = [(61 + i, *trick) for i, trick in enumerate(getattr(who.skin, "SHEET", []))]
    return ANIMATIONS[:-1] + [(ANIMATIONS[-1][0], moods)] + ([("His own tricks", tricks)] if tricks else [])


# ---------- recording ----------

def picture(w) -> QImage:
    """One tile: him, with the floor under him and ticks on it that stay where they are."""
    img = QImage(int(TILE_W * ZOOM), int(TILE_H * ZOOM), QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor("#93A7B8") if BACKDROP else Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(ZOOM, ZOOM)
    cam = QPointF(w.x_pos, w.y_pos)
    if w.mode == "drag":                      # follow the hand, so his swing shows
        cam = QPointF(w.hand.x() - W.MID_X, w.hand.y() - (W.GROUND - 170))
    if BACKDROP:
        floor = FLOOR + (w._floor_y() - cam.y())
        p.fillRect(QRectF(0, floor, TILE_W, TILE_H), QColor("#8296A8"))
        p.setPen(QPen(QColor("#5E7284"), 1.5))
        p.drawLine(QPointF(0, floor), QPointF(TILE_W, floor))
        first = -(cam.x() % 40)
        for k in range(9):
            p.drawLine(QPointF(first + 40 * k, floor), QPointF(first + 40 * k, floor + 7))
    shot = QImage(int(W.WIN_W * ZOOM), int(W.WIN_H * ZOOM), QImage.Format_ARGB32_Premultiplied)
    shot.setDevicePixelRatio(ZOOM)
    shot.fill(Qt.transparent)
    w.render(shot, QPoint(0, 0), QRegion(), QWidget.RenderFlag(0))
    p.drawImage(QPointF(w.x_pos - cam.x(), w.y_pos - cam.y() + FLOOR - W.GROUND), shot)
    if w.mode == "drag" and BACKDROP:         # the hand
        p.setPen(QPen(QColor("#FFFFFF"), 1.5))
        p.setBrush(QColor("#E0533D"))
        p.drawEllipse(QPointF(W.MID_X, FLOOR - 170), 4.5, 4.5)
    p.end()
    return img


HEARD: list = []                    # (seconds in, name) of each sound effect in the animation being filmed


def record(who, seconds, start):
    random.seed(7)
    w = fresh(who)
    HEARD.clear()
    sounds.mixer.sfx = lambda name: HEARD.append((w.clock.now / 1000 - began, name))
    began = w.clock.now / 1000
    go = start(w)
    frames, every = [], 1000 // FPS // STEP
    for n in range(int(seconds * 1000 / STEP)):
        if go:
            go(n * STEP / 1000)
        tick(w)
        if n % every == 0:
            frames.append(picture(w))
    w.deleteLater()
    return frames


def strip(frames) -> str:
    tw, th = frames[0].width(), frames[0].height()
    rows = -(-len(frames) // COLS)
    sheet = QImage(tw * COLS, th * rows, QImage.Format_RGB32)
    sheet.fill(QColor("#93A7B8"))
    p = QPainter(sheet)
    for i, f in enumerate(frames):
        p.drawImage(i % COLS * tw, i // COLS * th, f)
    p.end()
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    if not sheet.save(buf, "WEBP", 82):
        raise SystemExit("couldn't write the pictures (no WebP support in this Qt)")
    return base64.b64encode(bytes(buf.data())).decode()


_made: dict = {}


def soundtrack() -> str:
    """The sound effects of the animation just filmed, as one WAV file in base64. "": it had none."""
    if not HEARD:
        return ""
    if not _made:
        _made.update(sounds._build())
    end = max(t + len(_made[name]) / sounds.RATE for t, name in HEARD)
    mix = np.zeros(int((end + 0.1) * sounds.RATE), np.float32)
    for t, name in HEARD:
        at = int(t * sounds.RATE)
        mix[at: at + len(_made[name])] += _made[name]
    data = io.BytesIO()
    with wave.open(data, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(sounds.RATE)
        out.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
    return base64.b64encode(data.getvalue()).decode()


PAGE = r"""<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>%(name)s: animation sheet</title>
<style>
body{margin:0;background:#20262d;color:#eef2f5;font:15px/1.45 "Segoe UI",sans-serif}
header{position:sticky;top:0;z-index:2;background:#161b20;padding:10px 20px;display:flex;gap:10px 18px;align-items:center;flex-wrap:wrap}
h1{font-size:19px;margin:0}h2{font-size:17px;margin:26px 20px 8px}
button{font:inherit;color:inherit;background:#35414d;border:0;border-radius:6px;padding:5px 12px;cursor:pointer}
button.on{background:#7a53d6}button:focus-visible{outline:2px solid #fff}
main{padding-bottom:40px}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:14px;padding:0 20px}
figure{margin:0;background:#2b333c;border-radius:10px;overflow:hidden;min-width:0}
canvas{display:block;width:100%%;cursor:pointer;background:#93a7b8}
figcaption{padding:8px 12px 10px}b.n{background:#7a53d6;border-radius:5px;padding:1px 8px;margin-right:7px}
small{color:#a9b6c1;display:block}input{width:100%%;margin:6px 0 0;accent-color:#a97bff}
.at{float:right;color:#a9b6c1;font-variant-numeric:tabular-nums}
</style>
<header><h1>%(name)s: animation sheet</h1>
<span>Speed</span><span id="speeds"><button data-s="1" class="on">Normal</button> <button data-s="0.5">Half</button> <button data-s="0.2">Slow</button></span>
<button id="all">Pause all</button><span>Click a picture to pause it, drag its slider to pick a frame.</span></header>
<main>%(body)s</main>
<script>
let speed=1;const FPS=%(fps)d,COLS=%(cols)d,items=[];
document.querySelectorAll('figure').forEach(f=>{const c=f.querySelector('canvas'),r=f.querySelector('input'),at=f.querySelector('.at'),img=new Image(),
 o={f,n:+f.dataset.n,t:0,play:true,seen:true,last:-1};
 o.draw=()=>{const i=Math.min(o.n-1,Math.floor(o.t*FPS));if(i===o.last||!img.naturalWidth)return;o.last=i;
  c.getContext('2d').drawImage(img,i%%COLS*c.width,Math.floor(i/COLS)*c.height,c.width,c.height,0,0,c.width,c.height);r.value=i;at.textContent='frame '+i;};
 img.onload=()=>o.draw();img.src=f.dataset.src;f.removeAttribute('data-src');
 c.onclick=()=>{o.play=!o.play;label()};r.oninput=()=>{o.play=false;o.t=(+r.value+.5)/FPS;o.draw();label()};items.push(o)});
const all=document.getElementById('all'),label=()=>{all.textContent=items.some(o=>o.play)?'Pause all':'Play all'};
all.onclick=()=>{const p=!items.some(o=>o.play);items.forEach(o=>o.play=p);label()};
document.querySelectorAll('[data-s]').forEach(b=>b.onclick=()=>{speed=+b.dataset.s;document.querySelectorAll('[data-s]').forEach(x=>x.classList.toggle('on',x===b))});
const io=new IntersectionObserver(es=>es.forEach(e=>{items.find(o=>o.f===e.target).seen=e.isIntersecting}));items.forEach(o=>io.observe(o.f));
let was=performance.now();setInterval(()=>{const now=performance.now(),dt=Math.min(.1,Math.max(0,(now-was)/1000));was=now;
 items.forEach(o=>{if(o.play&&o.seen){o.t+=dt*speed;if(o.t>=o.n/FPS+.35)o.t=0;o.draw()}});},33);
</script></html>"""


def main() -> None:
    who = characters.CHARACTERS[sys.argv[1]]
    only = {int(a) for a in sys.argv[3:]}
    out = Path(sys.argv[2])
    body, data = "", []
    for title, items in animations(who):
        tiles = ""
        for num, name, when, seconds, start in items:
            if only and num not in only:
                continue
            frames = record(who, seconds, start)
            print(f"{num:2} {name}: {len(frames)} frames", flush=True)
            if out.suffix == ".json":
                data.append(dict(group=title, num=num, name=name, when=when, frames=len(frames), width=frames[0].width(),
                                 height=frames[0].height(), strip=strip(frames), sound=soundtrack(),
                                 heard=[name for _, name in HEARD]))
                continue
            tiles += (f'<figure data-n="{len(frames)}" data-src="data:image/webp;base64,{strip(frames)}">'
                      f'<canvas width="{frames[0].width()}" height="{frames[0].height()}"></canvas><figcaption>'
                      f'<span class="at"></span><b class="n">{num}</b><b>{html.escape(name)}</b><small>{html.escape(when)}</small>'
                      f'<input type="range" min="0" max="{len(frames) - 1}" value="0" aria-label="frame of {html.escape(name)}"></figcaption></figure>')
        if tiles:
            body += f'<h2>{title}</h2><div class="grid">{tiles}</div>'
    if out.suffix == ".json":
        out.write_text(json.dumps(dict(fps=FPS, cols=COLS, animations=data)), encoding="utf-8")
        return
    out.write_text(PAGE % dict(name=who.name, body=body, fps=FPS, cols=COLS), encoding="utf-8", newline="\n")
    print(f"saved {out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
