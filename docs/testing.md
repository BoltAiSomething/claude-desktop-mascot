# Tests and preview tools

Run them from the project folder with the project's Python (`.venv\Scripts\python.exe`). Most take a character id (`claude`, or one you made). "Off screen" means nothing appears on your desktop; "on screen" ones briefly show real windows, so leave the mouse alone while they run.

## Checks

| Command | Time | What it checks |
|---|---|---|
| `tests\checks.py` | 45 s, silent | His mouth against a pretend sentence (opens on every syllable, shuts in the pause, never jumps), a pet not holding up a frame, and processor use standing still and while carried |
| `tests\parts.py` | 2 s, no window | Every file has every name it uses, and no two parts of the window have a function with the same name |
| `tests\behaviour.py` | 15 s, off screen | Clicks, drags, the whole menu, a conversation, live mode, windows, sleep and time on his own, on a pretend clock. Add `--against main` when you only moved code around: he must be exactly as he is on `main`, in every number and picture |
| `tests\skin_check.py claude` | 1-2 min, off screen | A character has every part the program asks for, fits in his window in every frame, doesn't come apart, and isn't too slow to draw |
| `tests\noticing.py` | seconds, no window | When he decides to remark (with a pretend clock and pretend apps), his diary, and that nothing off the app list reaches Claude |
| `tests\remarks.py claude FOLDER` | 55 s, on screen | He notices a pretend app, says a remark with voice and mouth, acts a mood, and counts throws |
| `tests\on_screen.py claude FOLDER` | 40 s, on screen | Stays in front of an always-on-top app, leaps onto a window, rides it, falls when it closes, hangs from the grabbed spot |
| `tests\several.py` | 4 min, off screen | Real mascots with the real studio voice server: they share one server, take over the shortcuts, free graphics memory in a game, and leave nothing running after Quit or End task. Needs the studio voices and 5 GB of free graphics memory. It uses its own shared names, so a mascot you have open isn't affected |
| `python -m mascot --selftest FOLDER` | 30 s, on screen | A silent demo with pretend words and answers (hello, listen, search, answer, follow-up, throw, sleep, wake, live mode), saving screenshots. Add `--real-brain` to ask the real Claude |

Each prints `PASS` or `FAIL` per check and a total at the end.

## Previews

| Command | What it makes |
|---|---|
| `python -m mascot --sheet poses.png --scale 2` | Every pose of Chibi Claude in one picture |
| `tests\frames.py claude look OUT.png` | The look picture: sitting, talking, happy, asleep, held and walking, big and at real size, on light and dark |
| `tests\frames.py claude all OUT.png` | One telling frame of every animation |
| `tests\frames.py claude 8 OUT.png 10 30` | Frames 10 to 30 of animation 8, side by side and big |
| `tests\animation_sheet.py claude sheets\claude.html` | A web page with every animation, numbered and moving, with slow motion and a frame slider. Add numbers to film only those |
| `tests\compare_sheet.py sheets\diff.html main` | Every animation twice, side by side: as on `main` (or another branch or commit) and as in this folder. Prints which numbers changed |
| `python -m mascot --ask "hello"` | Asks his brain one question in the terminal and prints each piece as it arrives (uses a little of your Claude plan) |
| `python -m mascot --audition` | The voice comparison page |

The animation numbers are the same in every tool: 1 to 20 are the moves everyone has, 21 to 30 the usual moods, 41 and up a character's other moods, and 61 and up his own tricks.
