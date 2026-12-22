"""What your mouse does to him: click, double-click, pick up, let go."""
from __future__ import annotations

from PySide6.QtCore import Qt


class Mouse:
    def mousePressEvent(self, e) -> None:
        if e.button() != Qt.LeftButton:
            return
        self.press_at = e.globalPosition()
        self.press_local = e.position()
        self.dragging = False

    def mouseMoveEvent(self, e) -> None:
        if self.press_at is None:
            return
        delta = e.globalPosition() - self.press_at
        if not self.dragging and delta.manhattanLength() > 6:   # moved enough to count as a drag
            self.dragging = True
            self._grab(self.press_local)      # from here on _drag() follows the pointer, every frame

    def mouseReleaseEvent(self, e) -> None:
        if e.button() != Qt.LeftButton or self.press_at is None:
            return
        self.press_at = None
        if self.dragging:                 # let go: he flies off the way you were moving him
            self.dragging = False
            self.let_go_of_him()
        else:
            self.squash.velocity += 1.5   # a little squish right away, so the click feels instant
            self.click_timer.start()      # wait: it might be the first half of a double-click

    def _single_click(self) -> None:
        if self.chat == "listen":
            if self.chat_t > 0.6:         # ignore a click that came right after he started
                self.stop_listening()
        elif self.chat == "think":
            self.squash.velocity += 2.0   # "still thinking!" wiggle
        else:
            self.start_listening()

    def mouseDoubleClickEvent(self, e) -> None:
        if e.button() != Qt.LeftButton:
            return
        self.click_timer.stop()
        if self.chat == "listen" and self.chat_t < 0.8:   # a slow double-click started listening: undo
            self.cancel_chat()
        if not self.chat:
            self._wake(quiet=True)
            self.jump()
