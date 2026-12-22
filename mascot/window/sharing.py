"""Sharing the PC: with other mascots (seats, shortcuts, taking turns) and with games (graphics memory)."""
from __future__ import annotations

import subprocess
import sys

from .. import config, desk
from ..characters import Character

REST_AFTER = 60.0            # seconds in a game before his voice gives the graphics memory back


class Sharing:
    def _start_hotkeys(self) -> None:
        if config.HOTKEY:
            self.hotkey.start(config.HOTKEY)
        if config.LIVE_HOTKEY:
            self.live_hotkey.start(config.LIVE_HOTKEY)

    def _together(self, dt: float) -> None:
        """Lets the others know when he's talking, and takes over the keyboard shortcuts when the one
        who had them leaves."""
        if self.place is None:
            return
        self.place.talk(bool(self.text or self.chat or self.live or self.aside))
        self.seat_t -= dt
        if self.seat_t <= 0:
            self.seat_t = 2.0
            if self.place.move_up():
                print(f"{self.who.name} has the keyboard shortcuts now", flush=True)
                self._start_hotkeys()

    def _others_talk(self) -> bool:
        return self.place is not None and self.place.others_talk()

    def _bring(self, who: Character) -> None:
        """Another one, next to him: a program of its own, so either can quit without the other."""
        subprocess.Popen([sys.executable, "-m", "mascot", "--character", who.id], cwd=config.REPO,
                         creationflags=subprocess.CREATE_NO_WINDOW)

    def _rest_voice(self, dt: float) -> None:
        """A studio voice holds 5 GB of graphics memory. While you're in a game, or away, he gives
        it back, and loads it again after. Start talking to him in between and it comes back too."""
        self.rest_t -= dt
        if self.rest_t > 0 or self.test_mode or not config.VOICE_RESTS:
            return
        self.rest_t = 5.0
        away = desk.idle_seconds() > config.VOICE_RESTS_AFTER * 60
        free = not self.chat and not self.live and not self.text and self.aside is None
        self.busy_for = self.busy_for + 5 if (away or self.life.game or self.life.full) and free else 0.0
        if self.busy_for >= REST_AFTER and not self.resting:
            self.resting = True
            print("his voice rests, so a game can have the graphics memory", flush=True)
            self.voice.rest()
        elif self.resting and not (away or self.life.game or self.life.full):
            self._voice_back()

    def _voice_back(self) -> None:
        if self.resting:
            self._load_voice()

    def _load_voice(self) -> None:
        self.resting, self.busy_for = False, 0.0
        self.voice.warm_up()
