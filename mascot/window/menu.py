"""His right-click menu, with the characters and voices to pick from."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMenu

from .. import characters, config
from ..sounds import mixer
from ..voices import PITCHES, choice, groups, label


class RightClickMenu:
    def _pick_voice(self, voice: str = "", pitch: float = 0.0) -> None:
        """Change his voice or pitch from the menu: save it, and let him say something in it."""
        choice.voice = voice or choice.voice
        choice.pitch = pitch or choice.pitch
        print(f"voice: {choice.voice}, pitch {choice.pitch}", flush=True)
        try:
            choice.save()
        except OSError as e:
            print(f"voice: couldn't save that ({e})", flush=True)
        self._load_voice()
        if self.chat and self.session_id or self.live or self.chat == "listen" or self.brain_busy:
            return                                    # mid-conversation: his next sentence uses it
        self._stop_answer()                           # still saying the last sample: cut it short
        self._wake(quiet=True)
        self.chat = "think"
        self.chat_t = self.gap_t = 0.0
        self.mood_used = True
        self.text = ""
        self._on_sentence(self.who.sample, wait=True)

    def _voice_menu(self, menu: QMenu) -> None:
        def sub(parent: QMenu, title: str) -> QMenu:
            m = parent.addMenu(title)
            m.setWindowFlags(m.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
            m.setAttribute(Qt.WA_TranslucentBackground)
            return m

        def add(m: QMenu, title: str, on: bool, pick) -> None:
            action = m.addAction(title)
            action.setCheckable(True)
            action.setChecked(on)
            action.triggered.connect(lambda _checked=False: pick())

        people = sub(menu, f"Character: {self.who.name}")
        for who in characters.CHARACTERS.values():
            add(people, who.name, who is self.who, lambda w=who: self.become(w))
        more = sub(menu, "Bring out another")
        for who in characters.CHARACTERS.values():
            more.addAction(who.name, lambda w=who: self._bring(w))
        top = sub(menu, f"Voice: {label(choice.voice)}")
        for title, names in groups():
            m = sub(top, title)
            for name in names:
                add(m, label(name), name == choice.voice, lambda n=name: self._pick_voice(voice=n))
        top.addSeparator()
        m = sub(top, "How small he sounds")
        for title, pitch in PITCHES:
            add(m, title, abs(pitch - choice.pitch) < 0.01, lambda v=pitch: self._pick_voice(pitch=v))

    def contextMenuEvent(self, e) -> None:
        menu = QMenu(self)
        menu.setWindowFlags(menu.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WA_TranslucentBackground)
        menu.setStyleSheet(self.skin.MENU_STYLE)
        # Lambdas, because Qt passes an extra "checked" argument to menu actions.
        if self.live:
            menu.addAction("End live conversation", lambda: self.end_live())
        if self.chat == "listen":
            menu.addAction("Done talking", lambda: self.stop_listening())
            menu.addAction("Cancel", lambda: self.cancel_chat())
        elif self.chat:
            menu.addAction("Stop", lambda: self.cancel_chat())
        else:
            menu.addAction(self.who.menu["live"] + (f"    {config.LIVE_HOTKEY.title()}" if config.LIVE_HOTKEY else ""),
                           lambda: self.start_live())
            menu.addAction(self.who.menu["talk"] + (f"    {config.HOTKEY.title()}" if config.HOTKEY else ""),
                           lambda: self.start_listening())
            if config.LOOK_AT_SCREEN:
                menu.addAction(self.who.menu["look"], lambda: self.start_listening(look=True))
        menu.addAction(self.who.menu["pet"], lambda: self.poke())
        menu.addSeparator()
        menu.addAction(self.who.menu["jump"], lambda: self.jump())
        menu.addAction(self.who.menu["walk"], lambda: self.wander_walk())
        menu.addAction(self.who.menu["home"], lambda: self.go_home())
        if self.perch and not self.chat:
            menu.addAction("Hop down", lambda: self.hop_down())
        elif self._spots() and not self.chat:
            menu.addAction("Hop onto a window", lambda: self.hop_up())
        extras = [] if self.chat else self.rig.menu(self)
        if extras:
            menu.addSeparator()
        for title, run in extras:
            menu.addAction(title, lambda run=run: run())
        menu.addSeparator()
        self._voice_menu(menu)
        for title, value, setter in (
            ("Wander on his own", self.wander, self._set_wander),
            ("Sit on windows", self.sit_on_windows, self._set_sit_on_windows),
            ("Keep listening after he answers", self.keep_listening, lambda on: setattr(self, "keep_listening", on)),
            ("Open chats in the Claude app", self.open_in_app, lambda on: setattr(self, "open_in_app", on)),
            ("Say his own remarks out loud", self.talk_aloud, lambda on: setattr(self, "talk_aloud", on)),
            ("Sound", mixer.volume > 0, lambda on: setattr(mixer, "volume", 1.0 if on else 0.0)),
        ):
            action = menu.addAction(title)
            action.setCheckable(True)
            action.setChecked(value)
            action.toggled.connect(setter)
        menu.addSeparator()
        menu.addAction("Quit", QApplication.quit)
        menu.exec(e.globalPos())
