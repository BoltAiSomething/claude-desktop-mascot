r"""What he notices, with a pretend clock, pretend apps and a pretend mouse. No window, no sound,
a few seconds.

    .venv\Scripts\python.exe tests\noticing.py

Checks when he decides to remark (an app that stays in front, a match ending, coming back,
being ignored), that an app or a tab's title that isn't on his list never reaches Claude, that
his diary is saved, and that every character has lines for every kind of moment.
"""
import json
import re
import sys
import tempfile
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))    # so "import mascot" works from anywhere
from mascot import life, desk, characters
life.FILE = Path(tempfile.gettempdir()) / "mascot_life_test.json"
life.FILE.unlink(missing_ok=True)
clock = [1000.0]
time_monotonic = time.monotonic
life.time.monotonic = lambda: clock[0]
class Afternoon(life.datetime):           # always 14:xx, so it doesn't matter when you run this
    @classmethod
    def now(cls, tz=None):
        return super().now(tz).replace(hour=14)
life.datetime = Afternoon
front = ["", "", False]; idle = [0.0]
desk.front_app = lambda: tuple(front)
desk.idle_seconds = lambda: idle[0]
ok = []
def check(name, good, detail=""):
    ok.append(bool(good)); print(("PASS " if good else "FAIL ") + name + ("  " + str(detail) if detail else ""))
def run(seconds, free=True):
    out = []
    for _ in range(int(seconds * 4)):
        clock[0] += 0.25
        r = L.step(0.25, free)
        if r: out.append(r)
    return out
L = life.Life("claude")
check("quiet when nothing is going on", run(60) == [])
front[:] = ["leagueclientux.exe", "League of Legends", False]
got = run(3); check("an app just passing through gets no remark", got == [], got)
got = run(10); check("League stays in front: a remark, out loud", got == [("app:league", True)], got)
front[:] = ["discord.exe", "#general", False]
got = run(60); check("another app straight after: he holds his tongue", got == [], got)
front[:] = ["chrome.exe", "lofi beats - YouTube - Google Chrome", False]; run(200)
front[:] = ["chrome.exe", "Netflix - Google Chrome", False]
got = run(20); check("a site is told from the tab's title", got == [("app:netflix", True)], got)
front[:] = ["leagueclientux.exe", "League of Legends", False]
got = run(300); check("the same app again soon: nothing", got == [], got)
front[:] = ["league of legends.exe", "League of Legends (TM) Client", True]
got = run(900); check("in a match that fills the screen: at most one remark, and silent", got in ([], [("app:match", False)]), got)
front[:] = ["leagueclientux.exe", "League of Legends", False]
got = run(100); check("a minute after the match: he asks how it went", got == [("after:match", True)], got)
ctxs = [L.context() for _ in range(40)]; ctx = max(ctxs, key=len); check("Claude is sometimes told the game just ended, never more than one thing", any("stopped playing a League of Legends match" in c for c in ctxs) and all(re.sub(r"it's \d\d:\d\d on \w+; ", "", c).count(";") == 0 for c in ctxs) and "" in ctxs, ctx.strip())
idle[0] = 700; run(700); idle[0] = 1; front[:] = ["explorer.exe", "", False]
got = run(200); check("back after ten minutes away", ("back", True) in got, got)
front[:] = ["unknownthing.exe", "Private Stuff - Secret", False]; run(20)
ctx = L.context(); check("an app that isn't on the list is never named", "unknown" not in ctx.lower() and "secret" not in ctx.lower(), ctx.strip())
front[:] = ["chrome.exe", "My Bank - Google Chrome", False]; run(400)
ctx = L.context(); check("a tab's title never leaves", "bank" not in ctx.lower(), ctx.strip())
got = run(30 * 60); check("ignored for 25 minutes while you're here: he says so", ("neglect", True) in got, got)
for _ in range(4): n = L.note("throw")
L.note("pet"); L.note("chat", "what's a good name for a tavern"); clock[0] += 900; L.note("chat", "second question")
ctx = L.context()
ctxs = [L.context("what time is it") for _ in range(40)]; check("throws and pets are counted, and the time goes along when you ask", n == 4 and any("thrown you 4 times today" in c for c in ctxs) and any("petted you 1 time today" in c for c in ctxs) and all("it's " in c for c in ctxs), max(ctxs, key=len).strip())
saved = json.loads(life.FILE.read_text())["claude"]
check("the diary is saved", saved["throws"] == 4 and saved["chats"] == 2 and len(saved["said"]) == 2)
L2 = life.Life("claude"); check("...and read back next time", L2.memory["throws"] == 4)
off = life.Life("claude", on=False); check("switched off for the self-test: nothing", off.context() == "" and off.step(1, True) is None)
for who in characters.CHARACTERS.values():
    kinds = [k for k in who.lines]
    seen = [who.line("idle") for _ in range(len(who.lines["idle"]))]
    check(f"{who.name}: every idle line comes up once before any repeats ({len(seen)} lines)", len(set(seen)) == len(seen))
    missing = [k for k in ("back", "neglect", "late", "midnight", "marathon", "after", "grudge", "app:league") if not who.has(k)]
    check(f"{who.name}: has lines for every kind of moment", not missing, missing)
    bad = [l for ls in who.lines.values() for l in ls if "*" in l]
    check(f"{who.name}: no asterisk actions left ({sum(len(v) for v in who.lines.values())} lines in all)", not bad, bad)
life.FILE.unlink(missing_ok=True)
print(f"{sum(ok)} of {len(ok)} checks passed")
