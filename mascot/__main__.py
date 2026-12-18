"""Start the mascot: python -m mascot"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .characters import CHARACTERS, saved

LOG = Path(__file__).resolve().parent.parent / "mascot.log"


def main() -> int:
    parser = argparse.ArgumentParser(prog="mascot", description="A little Claude mascot for the desktop.")
    parser.add_argument("--sheet", metavar="PNG", help="draw every pose into one picture, then exit")
    parser.add_argument("--scale", type=float, default=1.0, help="zoom for --sheet (default 1)")
    parser.add_argument("--selftest", metavar="FOLDER", help="play a short demo, save screenshots there, then quit")
    parser.add_argument("--real-brain", action="store_true", help="with --selftest: ask the real Claude")
    parser.add_argument("--ask", metavar="TEXT", help="ask his brain one question in this terminal, then exit")
    parser.add_argument("--audition", action="store_true", help="make a page to compare all his voices, and open it")
    parser.add_argument("--character", choices=list(CHARACTERS), help="who he is (normally: whoever he was last time)")
    args = parser.parse_args()
    who = CHARACTERS.get(args.character) or saved()

    if sys.stdout is None or sys.stderr is None:
        # Started with pythonw (no console window): send messages and errors to mascot.log.
        log = open(LOG, "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log

    if args.ask:
        from .brain import stream
        from .life import Life
        failed = False
        for event in stream(args.ask + Life(who.id).context(args.ask), who=who):
            print(*event, sep=": ")
            failed = failed or event[0] == "error"
        return 1 if failed else 0

    if args.audition:
        from .audition import build
        build()
        return 0

    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    if args.sheet:
        from .sheet import render_sheet
        render_sheet(args.sheet, args.scale, who.id)
        return 0

    from .window import MascotWindow
    place = None
    if not args.selftest:                 # several may be out at once: which seat does he get?
        from .characters import pick
        from .processes import Place
        place = Place()
        who = CHARACTERS.get(args.character) or pick(place)
        place.be(who.id)
    win = MascotWindow(who, test_mode=bool(args.selftest), real_brain=args.real_brain, place=place)
    win.show()
    if args.selftest:
        win.run_selftest(args.selftest)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
