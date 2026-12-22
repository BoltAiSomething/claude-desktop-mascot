"""The scripted demo of `python -m mascot --selftest FOLDER`, with pretend ears and a pretend brain."""
from __future__ import annotations

import random
from pathlib import Path

from PySide6.QtCore import QObject, QRect, QTimer, Signal
from PySide6.QtWidgets import QApplication

from .. import brain, config


class SelfTest:
    def run_selftest(self, out_dir: str) -> None:
        """Play a scripted demo, save screenshots of the real screen, then quit. The mic is
        pretend (scripted words) and everything is silent. Each step waits for him to reach
        a state, so it works however long the answers take."""
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        self.wander = False
        ears = self.ears
        area = self._area()
        print(f"screen area {area.x()},{area.y()} {area.width()}x{area.height()} "
              f"dpr={self.screen().devicePixelRatio()}", flush=True)
        question = "What's a good name for a baby dragon that likes to nap in the sun?"

        def talk_levels() -> None:
            if self.chat == "listen" and not self.follow_up:
                ears.level.emit(random.uniform(0.2, 0.9))
                QTimer.singleShot(100, talk_levels)

        def throw_him() -> None:
            self.y_pos -= 30
            self.throw(-1900, -1300)

        def sleep_now() -> None:
            self.idle_for = config.SLEEP_AFTER + 1

        # (wait until this is true, then wait this many ms, then do this)
        steps = [
            (lambda: not self.entering, 350, lambda: self._shot(out / "0-hello.png")),
            (lambda: not self.text, 200, lambda: (self.start_listening(), talk_levels())),
            (lambda: True, 700, lambda: ears.partial.emit("What's a good name")),
            (lambda: True, 700, lambda: ears.partial.emit("What's a good name for a baby dragon")),
            (lambda: True, 300, lambda: self._shot(out / "1-listening.png", wide=True)),
            (lambda: True, 500, lambda: ears.final.emit(question)),
            (lambda: (self.chat == "think" and bool(self.caption)) or self.chat == "speak", 500, lambda: self._shot(out / "2-searching.png")),
            (lambda: self.chat == "speak", 450, lambda: self._shot(out / "3-answer-excited.png")),
            (lambda: self.chat == "speak" and len(self.queue) == 0 and not self.brain_busy, 900,
             lambda: self._shot(out / "4-last-sentence.png")),
            (lambda: self.chat == "listen" and self.follow_up, 600, lambda: self._shot(out / "5-follow-up.png", wide=True)),
            (lambda: True, 300, lambda: ears.final.emit("")),
            (lambda: not self.chat and not self.text, 300, throw_him),
            (lambda: True, 330, lambda: self._shot(out / "6-thrown.png", big=True)),
            (lambda: self.mode == "idle", 500, lambda: self._shot(out / "7-dizzy.png")),
            (lambda: self.dizzy_t <= 0 and not self.text, 200, sleep_now),
            (lambda: self.asleep and self.yawn_t < 0.8, 0, lambda: self._shot(out / "8-yawn.png")),
            (lambda: self.asleep and self.yawn_t <= 0, 3400, lambda: self._shot(out / "9-asleep.png")),
            (lambda: True, 100, lambda: self._wake()),
            (lambda: True, 250, lambda: self._shot(out / "10-woken.png")),
            (lambda: not self.text, 300, self.start_live),
            (lambda: self.live and self.chat == "listen", 500, lambda: self._shot(out / "11-live-listening.png", wide=True)),
            (lambda: True, 200, lambda: ears.final.emit("Tell me about dragons.")),
            (lambda: self.chat == "speak", 700, lambda: self._shot(out / "12-live-speaking.png", wide=True)),
            (lambda: True, 100, lambda: ears.interrupted.emit()),
            (lambda: self.chat == "listen", 400, lambda: self._shot(out / "13-live-interrupted.png")),
            (lambda: True, 200, lambda: ears.final.emit("Okay, goodbye!")),
            (lambda: not self.live, 400, lambda: self._shot(out / "14-live-bye.png")),
            (lambda: True, 1500, lambda: (self.go_home(walk=False), print("self-test finished", flush=True),
                                          QApplication.quit())),
        ]
        state = {"i": 0, "armed": False}

        def poll() -> None:
            if state["i"] >= len(steps) or state["armed"]:
                return
            ready, wait_ms, action = steps[state["i"]]
            if ready():
                state["armed"] = True

                def fire() -> None:
                    action()
                    state["i"] += 1
                    state["armed"] = False

                QTimer.singleShot(wait_ms, fire)

        self._poll = QTimer(self)
        self._poll.timeout.connect(poll)
        self._poll.start(50)
        QTimer.singleShot(150000, QApplication.quit)   # safety net

    def _shot(self, path: Path, wide: bool = False, big: bool = False) -> None:
        screen = self.screen()
        geo = screen.geometry()
        r = self.frameGeometry().adjusted(-30, -10, 30, 10)
        if wide:   # the bottom of the screen around him, to see the glow
            r = QRect(r.x() - 760, geo.y() + geo.height() - 320, r.width() + 760, 320)
        if big:    # a large area, to catch him mid-flight
            r = QRect(geo.x() + geo.width() - 1500, geo.y() + geo.height() - 800, 1500, 800)
        pix = screen.grabWindow(0, r.x() - geo.x(), r.y() - geo.y(), r.width(), r.height())
        pix.save(str(path))
        print(f"saved {path.name}: mode={self.mode} chat={self.chat or '-'} x={self.x_pos:.0f} "
              f"y={self.y_pos:.0f} glow={self.glow.alpha:.2f} text={self.text[:40]!r}", flush=True)


class _ScriptedEars(QObject):
    """Pretend ears for the self-test: the test script sends the words itself."""

    level = Signal(float)
    partial = Signal(str)
    final = Signal(str)
    failed = Signal(str)
    interrupted = Signal()
    listening = False
    watch_peak = 0.0

    def warm_up(self) -> None:
        pass

    def start(self, give_up: float | None = None, watch_level: float | None = None) -> None:
        self.listening = True

    def stop(self) -> None:
        pass

    def cancel(self) -> None:
        self.listening = False


class _ScriptedBrain(brain.Brain):
    """A pretend brain for the self-test, so it doesn't use any of your Claude usage. It
    feeds a made-up answer through the real sentence cutter, in small pieces, like Claude does."""

    def ask(self, text: str, session_id: str = "", image: Path | None = None) -> None:
        self._job += 1
        job = self._job
        reply = brain.Reply()
        pieces = ["[exc", "ited] Ooh, I love"] if self.who.id == "claude" else ["[ev", "il] Mwah hah, I love"]
        pieces += [ " this one! How about Sunny", " Ember? Or **Napkin**, because",
                  " she naps so much!\n\nSources:\n- [Dragon names](https://example.com)"]
        plan = [(500, ("tool", "WebSearch", "")), (900, ("tool", "WebSearch", "cute baby dragon names"))]
        plan += [(2600 + 150 * i, piece) for i, piece in enumerate(pieces)]

        def run(item) -> None:
            if job != self._job:
                return
            for event in ([item] if isinstance(item, tuple) else reply.feed(item)):
                self._emit(event)

        for ms, item in plan:
            QTimer.singleShot(ms, lambda item=item: run(item))

        def finish() -> None:
            if job == self._job:
                for event in reply.feed("", final=True):
                    self._emit(event)
                self._emit(("done", "test-session", " ".join(reply.said)))

        QTimer.singleShot(3500, finish)

    def cancel(self) -> None:
        self._job += 1
