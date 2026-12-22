"""Live conversation: hands-free, and you can talk over him."""
from __future__ import annotations

from ..sounds import mixer
from .sizes import MID_X


class LiveMode:
    def start_live(self) -> None:
        """Hands-free mode: he listens, answers, listens again, until you say goodbye, click
        him, or nobody talks for a while. His opening line doubles as a sound check: the mic
        stays open while he says it, to learn how loud his own voice is in it."""
        if self.live:
            return
        if self.chat:
            self._stop_answer()
        self._wake(quiet=True)
        self.live = True
        self.calibrating = True
        self.barge_level = None
        self.chat = "think"
        self.chat_t = self.gap_t = 0.0
        self.brain_busy = False
        self.mood = ""
        self.mood_used = True
        self.icon = "dots"
        self.text = ""
        self.happy_t = 1.0
        self._on_sentence(self.who.line("live_hello"), wait=True)   # the sound check needs his voice
        print("live conversation: on", flush=True)

    def end_live(self, line: str = "") -> None:
        if not self.live:
            return
        self._stop_answer()
        self.live = False
        self.calibrating = False
        self.barge_level = None
        self.happy_t = 1.0
        self.say(line or self.who.line("live_bye"))
        mixer.sfx("heard")
        self._end_conversation()
        print("live conversation: off", flush=True)

    def _toggle_live(self) -> None:
        self.end_live() if self.live else self.start_live()

    def _watch_for_interrupt(self) -> None:
        """While he thinks and talks in live mode, keep the mic open just to notice you speaking."""
        if self.live and self.barge_level and self.chat in ("think", "speak") and not self.ears.listening:
            self.ears.start(watch_level=self.barge_level)

    def _on_interrupt(self) -> None:
        """You talked over him: he stops at once and listens. The ears are already recording."""
        if not self.live or self.calibrating or self.chat not in ("think", "speak"):
            return
        print("interrupted by your voice", flush=True)
        self._set_face("", 0.0)
        self.happy_t = 0.0
        self.brain.cancel()
        self.brain_busy = False
        self.voice.forget(self.job_n + 1)
        self.voice.stop()
        self.queue.clear()
        self.cloud.target = 0.0
        self.paw.target = 0.0
        self.caption = ""
        self.clip = None
        self.mood = ""
        self.text = ""
        self.chat = "listen"
        self.chat_t = 0.0
        self.heard = ""
        self.follow_up = True
        self.look_next = False
        self.mic_pop.target = 1.0
        self.squash.velocity += 2.0
        self.glow.fade_in(self.screen().geometry(), self.x_pos + MID_X, 1.0)
