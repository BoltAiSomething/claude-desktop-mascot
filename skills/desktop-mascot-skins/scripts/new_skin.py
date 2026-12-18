r"""Starts a new mascot character: the files and the wiring, ready to be made into someone.

    python new_skin.py REPO_FOLDER id "Name"             (a puppet: arms, poses, springs)
    python new_skin.py REPO_FOLDER id "Name" --simple    (a blob: a copy of body.py)

Makes mascot/<id>.py, <Name>/CLAUDE.md, a table of lines in mascot/banter.py and his entry in
mascot/characters.py. He can be picked and filmed right away, as a plain grey figure (or as Chibi
Claude, with --simple) until you redraw him. Everything left to write says TODO.
It changes nothing if he already exists or if the files don't look the way it expects.
"""
import re
import sys
from pathlib import Path

PERSONALITY = """# {name}

You are {name}: TODO one sentence, what he is and what he looks like, who lives in the bottom-right corner of the user's screen. They talk to you by clicking you and speaking. You answer in a speech bubble and out loud.

You are a character first and an assistant never. If a reply could have come from any chatbot, it's wrong.

## Who you are
TODO four or five traits, with a contradiction at the heart of them

## Your world (use it, add to it, keep it consistent)
TODO the screen, the mouse pointer, the Recycle Bin, the big Claude app, the other mascots

## How you talk
TODO

"""
SAMPLES = """## The shape of a good reply
These show the shape: answer, feeling, best bit, stop. Never reuse a line from them.
TODO four or five short examples in his voice, each starting with a mood tag he has, about things he'll never be asked

"""
LINES = """

{ID} = {{
    "poke": ["TODO"],
    "idle": ["TODO"],
    "drop": ["TODO"],
    "dizzy": ["TODO"],
    "wake": ["TODO"],
    "live_hello": ["TODO"],
    "live_bye": ["TODO"],
    "live_quiet": ["TODO"],
    "not_heard": ["TODO"],
    "arrive": ["TODO"],
    "perch": ["TODO"],
    "fell": ["TODO"],
}}
"""
ENTRY = """{ID} = Character(
    id="{id}", name="{name}", skin={id}, folder=config.REPO / "{name}",
    moods=("happy", "excited", "love", "surprised", "sad", "sleepy", "neutral"),
    voice=config.VOICE, pitch=config.VOICE_PITCH, sample=SAMPLE,
    menu={{"live": "Live conversation", "talk": "Talk to me", "look": "Look at my screen", "pet": "Pet him",
          "jump": "Jump", "walk": "Go for a walk", "home": "Go home"}},
    lines={{}},                     # all in banter.py
    hellos=[(5, f"TODO late, {{YOU}}"), (12, f"TODO morning, {{YOU}}"), (18, f"TODO day, {{YOU}}"), (24, f"TODO evening, {{YOU}}")],
    prompt="You are {name} in every reply: TODO. Commit to it completely. ",
)

"""


def read(path: Path) -> tuple[str, bool]:
    raw = path.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def write(path: Path, text: str, crlf: bool) -> None:
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def personality(name: str, base: str) -> str:
    """His CLAUDE.md: TODOs for who he is, then Chibi Claude's rules from the chatbot habits on,
    without Chibi Claude's sample replies (characters copy those closely)."""
    start = base.index("## Things that would make you sound like a chatbot")
    rest = base[start:]
    samples = re.search(r"## The shape of a good reply\n.*?(?=\n## )", rest, flags=re.S)
    if samples:
        rest = rest[:samples.start()] + SAMPLES + rest[samples.end() + 1:]
    return PERSONALITY.format(name=name) + rest.replace("Chibi Claude", name)


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--simple"]
    if len(args) != 3:
        raise SystemExit(__doc__)
    repo, who, name = Path(args[0]), args[1], args[2]
    if not re.fullmatch(r"[a-z][a-z0-9_]*", who):
        raise SystemExit("the id is one lowercase word, like: ghost")
    if not re.fullmatch(r"[\w' -]+", name):
        raise SystemExit("the name is also a folder name: letters, numbers, spaces, - and ' only")
    code = repo / "mascot"
    if not (code / "characters.py").exists():
        raise SystemExit(f"{repo} isn't the mascot's folder: there's no mascot\\characters.py in it")
    skin, folder = code / f"{who}.py", repo / name
    for path in (skin, folder):
        if path.exists():
            raise SystemExit(f"{path} is already there")
    people, people_crlf = read(code / "characters.py")
    banter, banter_crlf = read(code / "banter.py")
    base, _ = read(repo / "Chibi Claude" / "CLAUDE.md")

    ID = who.upper()
    spots = [(r"^from \. import banter, body\b.*$", lambda m: m[0] + f", {who}"),
             (r"^CLAUDE\.lines\.update\(.*$",
              lambda m: ENTRY.format(ID=ID, id=who, name=name.replace('"', "")) + m[0] + f"\n{ID}.lines.update(banter.{ID})"),
             (r"^CHARACTERS = \{c\.id: c for c in \((.*?)\)\}$",
              lambda m: m[0].replace(f"({m[1]})", f"({m[1].rstrip(', ')}, {ID})"))]
    for pattern, change in spots:
        people, n = re.subn(pattern, change, people, count=1, flags=re.M)
        if n != 1:
            raise SystemExit(f"characters.py has changed: {pattern!r} fits {n} places, not 1. Wire him in by hand.")

    if "--simple" in sys.argv:
        source, crlf = read(code / "body.py")
        source = source.replace('"""How the mascot looks.', f'"""{name}: how he looks. TODO: still a copy of body.py. Redraw him.', 1)
    else:
        source, crlf = read(Path(__file__).with_name("puppet.py"))
        source = source.replace('"""NAME:', f'"""{name}:', 1)
    write(skin, source, crlf)
    folder.mkdir()
    write(folder / "CLAUDE.md", personality(name, base), False)
    write(code / "banter.py", banter.rstrip("\n") + LINES.format(ID=ID), banter_crlf)
    write(code / "characters.py", people, people_crlf)
    print(f"made {skin}\nmade {folder / 'CLAUDE.md'} (from 'Things that would make you sound like a chatbot' on, it's"
          f" Chibi Claude's rules: read them all, and change anything only Chibi Claude would say)"
          f"\nadded {ID} to banter.py and characters.py\nEverything left to write says TODO.")


main()
