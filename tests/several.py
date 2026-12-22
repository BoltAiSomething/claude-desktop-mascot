r"""Several real mascots at once: they share one voice server, take over from each other, and leave
nothing behind, also when they're ended in Task Manager. In a game, the voice gives its memory back. About four minutes.

    .venv\Scripts\python.exe tests\several.py

They're real programs with the real voice server (so it needs 5 GB of free graphics memory), but off
screen, silent, and under another shared name: the mascot you have running notices
nothing, and nothing of his is touched.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
NAME = os.environ.get("MASCOT_TEST_NAME") or f"MascotTest{os.getpid()}"


def child(folder: Path, who: str) -> None:
    """One mascot. Reads orders from a file, and writes what happened to another."""
    from mascot import characters, config, desk, hotkey, life, processes
    processes.NAME = NAME
    log = open(folder / f"{os.getpid()}.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = log
    front = ["", "", False]                           # the app in front, as far as he knows
    desk.front_app = lambda: tuple(front)
    desk.idle_seconds = lambda: 1.0
    life.FILE = folder / "life.json"
    characters.saved = lambda: characters.CHARACTERS["claude"]
    characters.save = lambda who: None
    hotkey.Hotkey.start = lambda self, combo: print("shortcut", combo)
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from mascot import hearing, window
    from pretend import everywhere
    from mascot.sounds import mixer
    from mascot.voices import choice
    mixer.volume = 0.0
    everywhere("REST_AFTER", 10.0)
    hearing.Ears.warm_up = lambda self: None
    use = choice.use
    choice.use = lambda who, voice, pitch: (use(who, voice, pitch), setattr(choice, "voice", "june"))
    app = QApplication(sys.argv)
    place = processes.Place()
    person = characters.CHARACTERS.get(who) or characters.pick(place)
    place.be(person.id)
    w = window.MascotWindow(person, place=place)
    w.open_in_app = False
    w.wander = False
    w.voice.ready.connect(lambda job, clip: job >= 900 and print("spoke", job, f"{clip.duration:.1f}" if clip else "nothing"))
    w.show()
    print("out", json.dumps({"who": person.id, "seat": place.number, "home": w._home_x()}))
    orders, done = folder / f"{os.getpid()}.do", [0]

    def listen() -> None:
        lines = orders.read_text().split("\n")[:-1] if orders.exists() else []
        for line in lines[done[0]:]:
            done[0] += 1
            what, _, rest = line.partition(" ")
            if what == "say":
                w.voice.prepare(int(rest), "Hello. This is only a test.", True)
            elif what == "game":
                front[:] = ["rustclient.exe", "Rust", True]
            elif what == "desktop":
                front[:] = ["discord.exe", "", False]
            elif what == "quit":
                app.quit()
    timer = QTimer()
    timer.timeout.connect(listen)
    timer.start(100)
    app.exec()


class Mascot:
    def __init__(self, folder: Path, who: str = "") -> None:
        env = dict(os.environ, MASCOT_TEST_NAME=NAME, QT_QPA_PLATFORM="offscreen", PYTHONIOENCODING="utf-8")
        before = set(folder.glob("*.log"))
        self.proc = subprocess.Popen([sys.executable, __file__, "--child", str(folder), who], env=env, cwd=ROOT)
        end = time.time() + 30
        while not (new := set(folder.glob("*.log")) - before) and time.time() < end:
            time.sleep(0.05)
        self.log = new.pop()
        self.pid = int(self.log.stem)                 # (self.proc is only the small program that started it)
        self.out = json.loads(self.wait("out ", 30)[4:])

    def text(self) -> str:
        return self.log.read_text(encoding="utf-8")

    def wait(self, start: str, seconds: float) -> str:
        end = time.time() + seconds
        while time.time() < end:
            for line in self.text().splitlines():
                if line.startswith(start):
                    return line
            time.sleep(0.1)
        return ""

    def do(self, order: str) -> None:
        with open(self.log.with_suffix(".do"), "a") as f:
            f.write(order + "\n")

    def end_task(self) -> None:
        subprocess.run(["taskkill", "/F", "/PID", str(self.pid)], capture_output=True)


def servers() -> list[int]:
    """Our voice servers, by the shared name in their command line. (Each is two programs: the real
    one and the small one that starts it. Only the real ones are counted.)"""
    ask = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*studio.py*"
           + NAME + "-voice*' } | ForEach-Object { \"$($_.ProcessId) $($_.ParentProcessId)\" }")
    lines = subprocess.run(["powershell", "-NoProfile", "-Command", ask], capture_output=True, text=True).stdout.split("\n")
    pairs = [tuple(map(int, line.split())) for line in lines if line.strip()]
    parents = {parent for _, parent in pairs}
    return [pid for pid, _ in pairs if pid not in parents]


def graphics_memory() -> int:
    """In use on the whole graphics card, in MB."""
    return int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True).stdout.split()[0])


def gone(seconds: float) -> bool:
    end = time.time() + seconds
    while servers():
        if time.time() > end:
            return False
    return True


def main() -> int:
    good = []

    def check(name: str, ok, detail="") -> None:
        good.append(bool(ok))
        print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail != "" else ""), flush=True)

    mine: list[Mascot] = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        folder = Path(tmp)
        try:
            a, b = Mascot(folder), Mascot(folder)
            mine += [a, b]
            check("two can be out at once", bool(a.out["who"] and b.out["who"]), f"{a.out['who']}, {b.out['who']}")
            check("...and not on the same spot", abs(a.out["home"] - b.out["home"]) > 100, f"{a.out['home']:.0f} and {b.out['home']:.0f}")
            a.do("say 901"), b.do("say 902")
            said = a.wait("spoke 901", 120), b.wait("spoke 902", 60)
            check("both speak with a studio voice", all(s and "nothing" not in s for s in said) and "studio voices ready" in a.text() + b.text(), said)
            check("...from one voice server", len(servers()) == 1, f"{len(servers())} running")
            check("only the first has the shortcuts", "shortcut" in a.text() and "shortcut" not in b.text())
            a.end_task()
            check("End task on the first: the other takes over the shortcuts", b.wait("shortcut", 8))
            b.do("say 903")
            check("...and still has a voice", "nothing" not in (b.wait("spoke 903", 40) or "nothing") and len(servers()) == 1)
            with_voice = graphics_memory()
            b.do("game")
            rested = gone(40)
            time.sleep(1)
            check("a game fills the screen: the voice server stops", rested)
            check("...and the graphics memory is free", with_voice - graphics_memory() > 3000, f"{with_voice} MB, then {graphics_memory()}")
            b.do("say 904")
            check("he's asked something in the middle of it: his voice comes back", "nothing" not in (b.wait("spoke 904", 120) or "nothing"))
            b.do("desktop")
            b.wait("nothing to wait for", 75)         # a game counts as going on until it's been away for a minute
            b.do("say 905")
            check("the game is over: he can speak", "nothing" not in (b.wait("spoke 905", 60) or "nothing") and len(servers()) == 1)
            b.end_task()
            check("End task on the last one: no voice server is left", gone(8))
            c = Mascot(folder)
            mine.append(c)
            time.sleep(4)
            loading = len(servers())
            c.end_task()
            check("End task while the voice is loading: none left", loading == 1 and gone(8), f"{loading} was loading")
            d = Mascot(folder)
            mine.append(d)
            time.sleep(4)
            loading = len(servers())
            d.do("quit")
            check("Quit while the voice is loading: none left", loading == 1 and gone(10), f"{loading} was loading")
            check("...and he's gone himself", d.proc.poll() is not None)
            errors = [line for m in mine for line in m.text().splitlines() if "Error" in line or "Traceback" in line]
            check("no errors in their logs", not errors, errors[:3] or "")
        finally:
            for m in mine:
                if m.proc.poll() is None:
                    m.end_task()
    print(f"{sum(good)} of {len(good)} checks passed")
    return 0 if all(good) else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        child(Path(sys.argv[2]), sys.argv[3])
    else:
        sys.exit(main())
