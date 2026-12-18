---
name: desktop-mascot-skins
description: Make a new character (skin) for Claude Desktop Mascot, the PySide6 desktop buddy in the claude-desktop-mascot repo, or fix how an existing one looks or moves. Covers the look picture, the code-drawn puppet, poses, animations, tricks, personality, lines, voice, and the numbered animation sheets used to review them. Use this whenever the user wants a new mascot, skin, character, outfit or costume for their desktop mascot ("make a mascot of my D&D character", "turn this drawing into a mascot", "give Chibi Claude a Santa hat"), and also when they want an animation polished ("his arm looks weird in 8"), even if they never say "skin".
---

# Desktop mascot skins

The mascot is a see-through window on the user's desktop. A character is a **skin** (a Python file that draws him from shapes, no image files), a **personality** (a `CLAUDE.md`), his **lines** and a **voice**. The program itself (walking, being thrown, listening, talking) is shared by every character.

- Code: the `claude-desktop-mascot` repo. Find it by looking for `mascot/characters.py`; ask the user if you can't. `docs/` is the manual, `docs/characters.md` the overview of a character.
- Python: `.venv\Scripts\python.exe` in the repo. A git worktree has no `.venv`, so call the main folder's by its full path.

What people care about, learned over many review rounds: it has to look hand-made and solid, parts must never come apart, movement must feel natural, and the character must feel alive and funny, not like an AI. Users judge by eye, frame by frame, and they're usually right about *where* it's wrong.

## Read what the job needs

| Job | Read |
|---|---|
| A whole new character | This file, then `references/contract.md`, `references/drawing.md` and `references/personality.md` |
| Fix or polish an animation | "Working through notes" below, then `references/drawing.md` |
| A hat, outfit or recolour of someone who exists | `references/drawing.md`. Draw it inside the existing skin, switched by a constant or by a small subclass of his `Rig`. Attach it in the same transform as the part it sits on, so it follows every pose. Don't copy the whole file |

## Making a new character

### 1. Set up where it can't break the running one
The user's running mascot uses the main folder. Work on a branch in a git worktree (a second folder of the same project), so a half-finished drawing never reaches their desktop. In the repo:

```
git pull
git worktree add .claude/worktrees/<id> -b skin-<id>
<python> <this skill>/scripts/new_skin.py .claude/worktrees/<id> <id> "<Name>"
```

If the repo isn't a git clone (a downloaded zip), make a copy of the folder instead and work there.

The last line gives you a character that already runs and can be filmed: `mascot/<id>.py` (a plain grey puppet with poses and springs; add `--simple` to start from a blob like Chibi Claude instead), his folder with a personality, his lines, and his entry in `characters.py`. Everything left to write says TODO. From here on, run everything with the worktree as the current folder. Write the skin with your file-writing tool: it's too long for a shell command on Windows.

### 2. Find out who he is
Look at any art the user gives you, every picture. Work out the rest yourself and say what you assumed. Ask only what you can't decide: usually the name, and what he's like in one line. If art is signed by an artist, say so: fine for the user's own PC, but they should ask the artist before publishing it.

Write down four things before drawing, because every later choice leans on them:
- **Silhouette**: what you'd recognise as a black shape the size of a thumbnail.
- **Three marks** that make him him (for a cat: ears, slit eyes, tail).
- **How he moves**: heavy, floaty, twitchy. A ghost doesn't walk; a robot doesn't squash.
- **Three tricks only he would do.** Tricks are what people remember.

### 3. Look picture first, then stop
Replace the starter's drawing with his, just the main poses, then run `tests/frames.py <id> look OUT.png`. It gives sitting, talking, happy, annoyed (if he has that mood), asleep, held and walking, big and at real size, on light and on dark. **Show it and wait for a yes.** Animation takes many times longer than the look, and a look the user doesn't like wastes all of it.

If he still looks like the grey starter with new colours, you haven't started. The same goes for the bubble, the thought cloud, the hearts and the dust: the starter borrows Chibi Claude's until you draw his own.

### 4. Build him in this order
Each step shows up in the sheet before the next one starts.
1. **The puppet and its poses**: front view, then the side view for walking and leaping. `references/contract.md` has every state the window can put him in.
2. **The states everyone has**: sit, walk, crouch, jump, leap, land, held, dropped, thrown, dizzy, yawn, asleep, woken, listen, think, talk, petted.
3. **Moods**: each one needs its own body, not only its own eyes. Act it the way *he* would: a grump's "happy" is one corner of the mouth, not both arms in the air.
4. **Getting from one to the next.** This is where it looks worst every time. See `references/drawing.md`.
5. **His tricks**, listed in `SHEET` so they get filmed.
6. **Personality, lines, voice**: `references/personality.md`.

### 5. Check, look, then show
The tools are in the repo's `tests` folder. They run without anything on screen, and take any character's id:

| Tool | What for |
|---|---|
| `frames.py <id> look OUT.png` | The look picture |
| `frames.py <id> all OUT.png` | One telling frame of every animation: the quick overview. It can't show a bad in-between |
| `frames.py <id> 11 OUT.png 40 70` | Every frame from 40 to 70 of animation 11, big |
| `skin_check.py <id>` | Missing parts and lines, leftover TODOs, cut off by the window, in pieces, too slow. "Jumps most at 50 (70%)" says which frame changed most: normal in a leap or a slam, worth a look anywhere else |
| `animation_sheet.py <id> sheets\NAME.html` | The numbered, moving page the user reviews |
| `compare_sheet.py sheets\NAME.html <commit> --who <id> 6 8` | Old beside new, only 6 and 8. Also prints which numbers changed |

**Look at the frames yourself, big, before saying anything is fixed.** Every automatic test has passed while a character's arms crossed his face, and while an arm had a second copy of itself. Go through the in-betweens, not only the poses: the frames between two good poses are where it breaks. `skin_check.py` can't see any of these, so look for them:
- a hand below the floor line, or across his eyes or mouth
- a short arm in front of the body that has curled into a knot
- a prop that reacts before it's touched, or a hit that lands beside it
- something behind him that peeks out for a frame or two
- a hat, hair or "z" that covers his eyebrows or sits inside his head

Show the page in a browser (serve `sheets` with `python -m http.server --bind 127.0.0.1`, and stop it when done) and tell the user how to mark it up: press **Slow**, click a picture to pause it, drag its slider, and send the number and the frame.

## Working through notes

- **Take each note literally first.** "A black circle that stays where the hand was", said three times, was real each time: it had been looked for in the hand, and it was the shoulder. If you can't see what they mean, zoom in on those frames until you can. Don't explain it away.
- **Change only what they named.** Moving an elbow to hide a stray line can spoil a movement they liked. Fix the cause, then use `compare_sheet.py` to show that no other number changed.
- **"The previous version was better" means put it back.** Take the old numbers from git, then fix only the remaining fault.
- **A still they like and a transition they don't are two things.** Keep the final pose, redo only the way there.
- **One cause often explains several notes.** Four complaints about arms can be one bug. Look for it before patching each.
- If a note is empty or could mean two things, say how you took it and go on.
- Report as a short table: number, what changed. Say what you looked at and what you couldn't check (you can't hear the sounds).

They get a page after each round, and nothing goes live until they say so.

## Going live
1. On the branch: `skin_check.py <id>`, and `checks.py` if any shared code changed. Compare speed with the version that's **live**, not with the last round: small slowdowns in each round add up before anyone notices.
2. Make sure no full-screen game is running before anything that opens on the user's screen. Then `on_screen.py <id> FOLDER` and `python -m mascot --selftest FOLDER --character <id>`, and look at the screenshots.
3. Merge into the main branch and remove the worktree. Push only if the user wants it pushed.
4. Add him to `docs/characters.md` (the list of characters).
5. Tell the user how to meet him: quit the mascot, start it again, right-click him, **Character**, his name.

When the user teaches you something new about what looks right, add it to `references/drawing.md` in this skill.

---

Part of [Claude Desktop Mascot](https://github.com/BoltAiSomething/claude-desktop-mascot) by BoltAiSomething, licensed CC BY-NC-SA 4.0 (free, never for sale; see the repo's LICENSE).
