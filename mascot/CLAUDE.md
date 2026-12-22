# Working on the mascot's code

Read this before opening files here: it saves reading all of them. (It's in this folder and not in the top one on purpose. The mascot's own chats run in `Chibi Claude\` and would read a `CLAUDE.md` in the top folder with every question.)

## Where things are

| Job | File |
|---|---|
| Start-up and command line | `__main__.py` |
| The window: his values, the frame loop | `window/__init__.py`. Its docstring explains `mode` and `chat`: start there |
| Walk, jump, leap, fly, where he may stand | `window/walking.py` |
| Carried, thrown, falling, landing | `window/carrying.py` |
| Standing on other windows, staying in front | `window/perching.py` (asks Windows through `desk.py`) |
| A conversation, step by step | `window/talking.py`; hands-free mode in `window/live.py` |
| Bubble, voice, moving mouth, his own remarks | `window/speaking.py` |
| Hearts, dust, moods acted out | `window/feelings.py` |
| Look around, stroll, sleep, wake | `window/alone.py` |
| Clicks and drags; right-click menu | `window/mouse.py`; `window/menu.py` |
| Pose of the frame, shadow, bubble, cloud | `window/drawing.py` |
| Several mascots, shortcuts, graphics memory | `window/sharing.py` (uses `processes.py`) |
| Sizes and speeds used by several parts | `window/sizes.py` |
| How Chibi Claude is drawn | `body.py` |
| Who he can be; what he says | `characters.py`; `banter.py` |
| What he notices, his diary | `life.py` |
| Microphone, Claude, voice, sounds | `hearing.py`, `brain.py`, `voice.py` + `voices.py`, `sounds.py` |
| Settings | `config.py` |

`studio.py` and `get_studio.py` are programs of their own, run with another Python. `docs/architecture.md` has the whole picture.

## Rules

- `MascotWindow` is one class made of parts. `self` is the same window in all of them, and its values are set up in `window/__init__.py`. No two parts may have a function with the same name.
- **Find the function with a search, then read that part.** Don't read whole files to find one thing.
- **One job per file, under 400 lines.** A new feature that doesn't fit a job above gets its own file: for the window, a new part, added to the list in `class MascotWindow`. Split before a file passes 400 lines, not after.
- Lists of lines (`banter.py`) and drawing code (`body.py`) may be longer. `voice.py` is over the limit: split it before adding to it.

## Tests (from the top folder, with `.venv\Scripts\python.exe`)

- After any change: `tests\parts.py` (2 s) and `tests\behaviour.py` (15 s, off screen).
- Only moved or tidied code? `tests\behaviour.py --against main` and `tests\compare_sheet.py OUT.html main` must both find no difference.
- A test that swaps something for a stand-in uses `everywhere()` from `tests\pretend.py`, so that every part gets it.
- The rest are in `docs/testing.md`.
