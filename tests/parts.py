r"""Do the parts of the program fit together? No window, a second or two.

    .venv\Scripts\python.exe tests\parts.py

The window is one class made of parts in several files (mascot\window), and that can go wrong in two
ways nobody notices until much later:
- two parts have a function with the same name: Python quietly uses one and never the other
- a file uses a name it doesn't import: he only trips over it when that line runs, perhaps once a week
"""
import builtins
import dis
import importlib
import pkgutil
import sys
from itertools import combinations
from pathlib import Path
from types import CodeType

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import mascot

SEPARATE = {"mascot.studio", "mascot.get_studio", "mascot.__main__"}     # programs of their own: importing them would start them
bad: list[str] = []


def check(name, problems) -> None:
    print(("FAIL " if problems else "PASS ") + name + (": " + "; ".join(problems) if problems else ""), flush=True)
    bad.extend(problems)


def codes(code):
    """A piece of compiled code and every function inside it."""
    yield code
    for inside in code.co_consts:
        if isinstance(inside, CodeType):
            yield from codes(inside)


modules = [importlib.import_module(m.name) for m in pkgutil.walk_packages(mascot.__path__, "mascot.") if m.name not in SEPARATE]

missing = set()
for module in modules:
    known = set(vars(module)) | set(dir(builtins))
    for code in codes(compile(Path(module.__file__).read_text(encoding="utf-8"), module.__file__, "exec")):
        steps = list(dis.get_instructions(code))
        own = {s.argval for s in steps if s.opname == "STORE_NAME"}           # names set in a class body, a line earlier
        used = {s.argval for s in steps if s.opname in ("LOAD_GLOBAL", "LOAD_NAME")}
        missing |= {f"{module.__name__}, {code.co_name}: {name}" for name in used - known - own if not name.startswith("__")}
check(f"every name is there, in {len(modules)} files", sorted(missing))

hidden, built = [], []
for module in modules:
    for cls in vars(module).values():
        if not isinstance(cls, type) or cls.__module__ != module.__name__:
            continue
        parts = [part for part in cls.__bases__ if part.__module__.startswith("mascot.")]
        if len(parts) < 2:
            continue                          # an ordinary class: replacing its parent's functions is normal
        built.append(cls.__name__)
        for one, other in combinations([cls, *parts], 2):
            both = {name for name in vars(one).keys() & vars(other).keys() if not name.startswith("__")}
            hidden += [f"{name} is in both {one.__name__} and {other.__name__}" for name in sorted(both)]
check(f"no part hides another's function ({', '.join(built) or 'no classes made of parts yet'})", hidden)
sys.exit(1 if bad else 0)
