# Stand-in "other apps" for the mascot's tests: plain windows that a test opens, moves and closes.
# Commands arrive on stdin, one per line:  show NAME X Y W H [top] | move NAME X Y | close NAME | quit
import sys
import threading
from PySide6.QtCore import Qt, Signal, QObject
from PySide6.QtWidgets import QApplication, QLabel

app = QApplication(sys.argv)
wins = {}


class Bridge(QObject):
    line = Signal(str)


bridge = Bridge()


def run(text):
    part = text.split()
    if not part:
        return
    if part[0] == "show":
        name, x, y, w, h = part[1], *map(int, part[2:6])
        lab = QLabel(f"  test window {name}")
        lab.setWindowTitle(f"mascot test window {name}")
        flags = Qt.Window
        if "top" in part[6:]:
            flags |= Qt.WindowStaysOnTopHint
        lab.setWindowFlags(flags)
        lab.setAttribute(Qt.WA_ShowWithoutActivating)
        lab.setStyleSheet("background:#2f4858; color:#e8eef2; font: 14pt 'Segoe UI';")
        lab.setGeometry(x, y, w, h)
        lab.show()
        import ctypes                      # to the front of the ordinary windows, without taking the keyboard
        ctypes.windll.user32.SetWindowPos(int(lab.winId()), 0, 0, 0, 0, 0, 0x1 | 0x2 | 0x10)
        wins[name] = lab
    elif part[0] == "move" and part[1] in wins:
        wins[part[1]].move(int(part[2]), int(part[3]))
    elif part[0] == "close" and part[1] in wins:
        wins.pop(part[1]).close()
    elif part[0] == "quit":
        app.quit()


bridge.line.connect(run)


def read():
    for text in sys.stdin:
        bridge.line.emit(text.strip())
    bridge.line.emit("quit")


threading.Thread(target=read, daemon=True).start()
app.setQuitOnLastWindowClosed(False)
sys.exit(app.exec())
