r"""On screen: he notices a pretend app, says a remark about it out loud (far too quietly to
hear), acts out a line's mood, and starts counting when he's thrown. About 55 seconds.

    .venv\Scripts\python.exe tests\remarks.py claude SCREENSHOT_FOLDER
"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))    # so "import mascot" works from anywhere
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from mascot import characters, desk, life
from mascot.sounds import mixer
import mascot.window as W
out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
class Afternoon(life.datetime):
    """The clock always says 14:xx: at night he has other things to say, and the test would depend on when you run it."""
    @classmethod
    def now(cls, tz=None):
        return super().now(tz).replace(hour=14)
life.datetime = Afternoon
life.FILE = out / "life_test.json"; life.FILE.unlink(missing_ok=True)
who = characters.CHARACTERS[sys.argv[1]]
w = W.MascotWindow(who, test_mode=True)
w.wander = True; w.next_idea = 9999
w.show()
front = ["", "", False]
desk.front_app = lambda: tuple(front)
desk.idle_seconds = lambda: 1.0
ok = []
def check(name, good, detail=""):
    ok.append(bool(good)); print(("PASS " if good else "FAIL ") + name + ("  " + str(detail) if detail else ""), flush=True)
steps = []
peak = [0.0]
seen = [""]
def go():
    w.test_mode = False                      # so he may speak; everything else stays as the test set it up
    mixer.volume = 0.0005                    # not "off", but nobody can hear it
    w.life = life.Life(who.id)
    w.life.last_remark = 0
    front[:] = ["leagueclientux.exe", "League of Legends", False]
    peak[0] = 0.0
steps.append((36000, go))
def said():
    lines = [l.split("] ")[-1] for l in who.lines["app:league"]]
    check("he noticed League and has a line about it", w.text in lines or (w.aside and w.aside["text"] in lines), repr(w.text or w.aside))
steps.append((7500, said))
def speaking():
    check("...said out loud, bubble and voice together", w.clip is not None and w.text and mixer.since("voice") is not None,
          f"{w.clip.duration:.1f} s of voice" if w.clip else "no voice")
    w._shot(out / f"{who.id}-remark.png")
steps.append((3500, speaking))
def mouth():
    check("his mouth moved with it", peak[0] > 0.3, f"opened to {peak[0]:.2f}")
    w.life.last_remark = 0; w.life.last_line = 0
    w.text = ""; w.clip = None; mixer.stop("voice")
    w.remark("[excited] One day I'll have hands. One day!", aloud=True)
steps.append((1500, mouth))
def mood():
    acted = getattr(w.rig, "action", "")
    check("a line's mood is acted out", w.aside_on and w.mood == "excited" and (not acted or acted == "excited"), f"mood {w.mood!r}, doing {acted!r}")
    w._shot(out / f"{who.id}-mood.png")
    for _ in range(3): n = w.life.note("throw")
    w.thrown_n = n; w.text = ""; w.clip = None; mixer.stop("voice"); w.aside_on = False
    seen[0] = ""
    w._landed_line("dizzy")
steps.append((4500, mood))
def grudge():
    got = seen[0]                 # whatever he said since landing (the bubble may have closed again)
    check("thrown three times: he's counting, or says a landing line", "3" in got or got in who.lines["dizzy"], repr(got))
    w.poke()
steps.append((3500, grudge))
def petted():
    check("a pet goes in the diary", w.life.memory["pets_today"] == 1)
    told = {w.life.context() for _ in range(60)}      # one thing at most each time, picked by chance
    for line in sorted(told):
        print("   ", line.strip() or "(nothing)", flush=True)
    check("what he'd tell Claude: one thing at a time", any("thrown you 3 times" in c for c in told)
          and any("League of Legends client" in c for c in told) and all(c.count(";") == 0 for c in told))
    print(f"{sum(ok)} of {len(ok)} checks passed", flush=True); app.quit()
steps.append((1500, petted))
t = 0
for wait, fn in steps:
    t += wait; QTimer.singleShot(t, fn)
tick = QTimer(); tick.timeout.connect(lambda: (peak.__setitem__(0, max(peak[0], w.mouth)), w.text and seen.__setitem__(0, w.text))); tick.start(15)
QTimer.singleShot(t + 8000, app.quit)
app.exec()
life.FILE.unlink(missing_ok=True)
