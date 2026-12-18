"""A keyboard shortcut that works in any app, to talk to him (config.HOTKEY).

Windows lets a program "register a hotkey". From then on Windows itself
watches for that key combination, even while a game has focus, and posts
us a message when it's pressed. A small background thread waits for those
messages and turns each one into a Qt signal.
"""
from __future__ import annotations

import ctypes
import threading
import time
from ctypes import wintypes

from PySide6.QtCore import QObject, Signal

MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x0001, 0x0002, 0x4000
WM_HOTKEY = 0x0312
MODS = {"alt": 0x0001, "ctrl": 0x0002, "shift": 0x0004, "win": 0x0008}


def parse(combo: str) -> tuple[int, int] | None:
    """Turn "ctrl+shift+space" into Windows' numbers for the modifier keys and the key."""
    mods, key = MOD_NOREPEAT, 0
    for part in combo.lower().replace(" ", "").split("+"):
        if part in MODS:
            mods |= MODS[part]
        elif part == "space":
            key = 0x20
        elif len(part) == 1 and part.isalnum():
            key = ord(part.upper())               # letters and digits use their own character code
        elif part.startswith("f") and part[1:].isdigit() and 1 <= int(part[1:]) <= 12:
            key = 0x6F + int(part[1:])            # F1 is 0x70
        else:
            return None
    return (mods, key) if key else None


class Hotkey(QObject):
    pressed = Signal()

    def start(self, combo: str) -> None:
        threading.Thread(target=self._wait, args=(combo,), daemon=True).start()

    def _wait(self, combo: str) -> None:
        user32 = ctypes.windll.user32
        keys = parse(combo)
        # Taken over from a mascot who just left: Windows may need a moment to let go of it.
        if keys is None or not any(user32.RegisterHotKey(None, 1, *keys) or time.sleep(1) for _ in range(5)):
            print(f"hotkey: can't use {combo!r} (misspelled, or another program has it), so it's off", flush=True)
            return
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY:
                self.pressed.emit()
