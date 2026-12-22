r"""Does a character fit the program? Nothing on screen, no sound. A minute or two.

    .venv\Scripts\python.exe tests\skin_check.py claude
    .venv\Scripts\python.exe tests\skin_check.py claude 3 11      (film only those numbers)

1. Parts: reads the window (mascot\window) to see which names, puppet (Rig) functions, lines and menu words it
   asks for, and checks he has them. Nothing to keep up to date here when the window changes.
2. Pictures: films every animation and measures his own drawing (no bubbles or particles):
   - CUT OFF: he touches the edge of his window, so the rest of him is missing
   - IN PIECES: a part floats free of the rest. Fine for a thrown hat, not for a head
   - JUMPS: the frame where his outline changes most. Not a fault by itself: it says where to look
3. Work: how long one drawing of him takes, next to Chibi Claude's on the same PC.

It can't tell whether he looks good. Look at him with tests\frames.py.
"""
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ARGS, sys.argv = sys.argv[1:], sys.argv[:1]
import animation_sheet as sheet
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter

W, characters = sheet.W, sheet.characters
SOLID, CRUMB = 200, 60          # how solid a pixel must be to count as him; pieces smaller than this don't count
bad: list[str] = []


def check(name: str, problem: str) -> None:
    print(("FAIL " if problem else "PASS ") + name + (f": {problem}" if problem else ""), flush=True)
    if problem:
        bad.append(name)


def parts(who) -> None:
    home = Path(W.__file__)                          # one file, or a folder of them
    code = "".join(f.read_text(encoding="utf-8") for f in (sorted(home.parent.glob("*.py")) if home.name == "__init__.py" else [home]))
    ask = lambda pattern: set(re.findall(pattern, code))
    names = ask(r"self\.skin\.([A-Za-z_]+)") | {"Rig", "BODY_H"}
    if getattr(who.skin, "LANDS_ON_FEET", False):
        names.discard("draw_sparkle")                # only for the stars round a dizzy head, and he's never dizzy
    check("names at the top of the skin", ", ".join(sorted(n for n in names if not hasattr(who.skin, n))))
    extra = ask(r'(?:has|get)attr\(self\.rig, "(\w+)"')
    rig = who.skin.Rig()
    check("the puppet's functions", ", ".join(sorted(n for n in ask(r"self\.rig\.(\w+)") - extra if not hasattr(rig, n))))
    print("     extras the window uses if he has them: " + ", ".join(f"{n} ({'yes' if hasattr(rig, n) else 'no'})" for n in sorted(extra)))
    kinds = (ask(r'who\.line\("(\w+)"\)') | ask(r'_landed_line\("(\w+)"\)')) - ask(r'who\.has\("(\w+)"\)')
    check("lines he needs", ", ".join(sorted(k for k in kinds if not who.lines.get(k))))
    check("words for his menu", ", ".join(sorted(ask(r'who\.menu\["(\w+)"\]') - set(who.menu))))
    tags = {m for lines in who.lines.values() for line in lines for m in re.findall(r"^\[(\w+)\]", line)}
    check("moods in his lines are moods he has", ", ".join(sorted(tags - set(who.moods))))
    check("a greeting for every hour", "" if who.hellos and who.hellos[-1][0] >= 24 else "the last one must run until 24")
    check("a personality file", "" if (who.folder / "CLAUDE.md").exists() else f"no CLAUDE.md in {who.folder}")
    words = [line for lines in who.lines.values() for line in lines] + [text for _, text in who.hellos] + [who.prompt, who.sample]
    left = sum("TODO" in text for text in words)
    page = who.folder / "CLAUDE.md"
    if page.exists():
        left += page.read_text(encoding="utf-8").count("TODO")
    check("nothing left to write", f"{left} places still say TODO" if left else "")
    few = [k for k in ("idle", "poke", "wake", "perch") if len(who.lines.get(k, [])) < (20 if k == "idle" else 4)]
    if few:
        print("     few lines, so he'll repeat himself: " + ", ".join(few))


def pieces(solid: np.ndarray) -> list[int]:
    """The sizes of the separate blobs, biggest first. Works along the rows: runs that touch are one blob."""
    parent: list[int] = []
    size: list[int] = []

    def top(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    above: list[tuple[int, int, int]] = []
    for row in solid:
        edges = np.flatnonzero(np.diff(np.concatenate(([0], row.view(np.int8), [0]))))
        here = []
        for a, b in zip(edges[::2].tolist(), edges[1::2].tolist()):
            me = len(parent)
            parent.append(me)
            size.append(b - a)
            for c, d, other in above:
                if c < b and a < d:
                    one, two = top(me), top(other)
                    if one != two:
                        parent[one] = two
                        size[two] += size[one]
            here.append((a, b, me))
        above = here
    return sorted((size[i] for i in range(len(parent)) if parent[i] == i), reverse=True)


spent = [0.0, 0]


def measure(w):
    """Stands in for the sheet's camera: draws only him, at his real size, and measures that."""
    img = QImage(W.WIN_W, W.WIN_H, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(W.MID_X, W.GROUND)
    pose = w.pose or w._pose()
    began = time.perf_counter()
    w.rig.draw(p, pose)
    spent[0] += time.perf_counter() - began
    spent[1] += 1
    p.end()
    alpha = np.frombuffer(img.constBits(), np.uint8).reshape(W.WIN_H, W.WIN_W, 4)[:, :, 3]
    solid = alpha > SOLID
    cut = [side for side, line in (("left", solid[:, 0]), ("right", solid[:, -1]), ("top", solid[0]), ("bottom", solid[-1])) if line.any()]
    sizes = pieces(solid)
    return solid.copy(), cut, [s for s in sizes[1:] if s >= CRUMB], sizes[0] if sizes else 0


def film(who, only) -> float:
    """Films him. Gives the milliseconds one drawing takes."""
    spent[:] = [0.0, 0]
    sheet.picture = measure
    quiet = who.id == "claude" and only == {1, 3, 20}
    cut_off = []
    for _, items in sheet.animations(who):
        for num, name, _, seconds, start in items:
            if only and num not in only:
                continue
            frames = sheet.record(who, seconds, start)
            if quiet:
                continue
            notes = []
            cut = [i for i, f in enumerate(frames) if f[1]]
            if len(cut) > 3:                         # a speed line leaving the window for a moment is fine
                cut_off.append(num)
            if cut:
                notes.append(f"CUT OFF at the {'/'.join(sorted({s for i in cut for s in frames[i][1]}))} in {len(cut)} frames, first {cut[0]}")
            loose = [i for i, f in enumerate(frames) if f[2]]
            if loose:
                worst = max(loose, key=lambda i: frames[i][2][0])
                notes.append(f"IN PIECES in {len(loose)} frames, worst {worst} ({frames[worst][2][0]} pixels loose)")
            empty = [i for i, f in enumerate(frames) if not f[3]]
            if empty:
                notes.append(f"NOT THERE in {len(empty)} frames, first {empty[0]}")
                cut_off.append(num)
            moved = [(a[0] ^ b[0]).sum() / max(1, b[3]) for a, b in zip(frames, frames[1:])]
            notes.append(f"jumps most at {int(np.argmax(moved)) + 1} ({100 * max(moved):.0f}%)")
            if max(moved) == 0:
                notes.append("NEVER MOVES")
            print(f"  {num:3} {name:28} " + "; ".join(notes), flush=True)
    if not quiet:
        check("he fits in his window in every frame", "look at " + ", ".join(map(str, cut_off)) if cut_off else "")
    return 1000 * spent[0] / max(1, spent[1])


def main() -> None:
    if not ARGS or ARGS[0] not in characters.CHARACTERS:
        raise SystemExit("who? One of: " + ", ".join(characters.CHARACTERS))
    who = characters.CHARACTERS[ARGS[0]]
    parts(who)
    his = film(who, {int(a) for a in ARGS[1:]})
    base = film(characters.CHARACTERS["claude"], {1, 3, 20})
    print(f"     one drawing of him takes {his:.2f} ms (Chibi Claude sitting, walking and talking: {base:.2f} ms)")
    # Chibi Claude is drawn simply. A puppet skin may cost more, but not wildly more.
    check("he isn't too heavy to draw", f"{his / base:.1f} times as slow as Chibi Claude" if his > 4.0 * base else "")
    print("FAIL: " + "; ".join(bad) if bad else "PASS: he fits the program. Now look at him: tests\\frames.py")
    sys.exit(1 if bad else 0)


main()
