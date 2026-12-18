# Characters

A character is the same mascot with a different look, personality, small talk and voice. The program itself (walking, physics, listening, talking) is shared by all of them.

## Included

| Id | Name | What he's like |
|---|---|---|
| `claude` | **Chibi Claude** | The round terracotta one. A very small guy with enormous confidence who takes his job as Official Desktop Assistant far too seriously, and reports to a headquarters that never answers. |

Switch with **right-click > Character**, or start one directly with `python -m mascot --character claude`.

## What a character is made of

| Part | Where | What |
|---|---|---|
| **Skin** | `mascot/<id>.py` | Python that draws him from shapes with Qt, every frame. No image files |
| **Personality** | `<Name>/CLAUDE.md` | Read by Claude Code for every chat he runs. His chats live in this folder too |
| **Lines** | `mascot/banter.py` | What he says by himself, grouped by moment: poked, dropped, woken, idle, an app opening, the small hours... |
| **Entry** | `mascot/characters.py` | Ties it together: id, name, skin, folder, moods, default voice, menu words, greetings, and a short prompt describing what each mood looks like on him |
| **Voice** | `mascot/cast.py` or a Kokoro name | See [voices.md](voices.md) |

There are two ways to build a skin:

- **Simple**, like `mascot/body.py` (Chibi Claude): the window fills in a `Pose` (squash, blink, eyes, arms, mouth) and the skin paints it. Right for a blob.
- **Puppet**: the skin picks a named pose from what he's doing and moves each part toward it on springs. Right for anything with limbs, a side view or tricks of its own.

## Making a new character with Claude (recommended)

The repo ships a Claude skill, [`skills/desktop-mascot-skins`](../skills/desktop-mascot-skins), that knows the whole process: setting up a safe branch, a starter puppet, the look picture to approve first, the order to animate in, the pitfalls that come up in every review, the personality and lines, the voice, and the review sheets.

**Install the skill** (for Claude Code or the Claude desktop app's Code tab), from the project folder:

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills" | Out-Null
Copy-Item -Recurse -Force skills\desktop-mascot-skins "$env:USERPROFILE\.claude\skills\"
```

Then start a new Claude Code chat in the project folder and ask for what you want, for example:

> Make a new mascot character: a grumpy little robot vacuum called Dustin who thinks he runs the house. Here's a sketch: C:\path\to\dustin.png

Claude will show you a picture of the main poses and wait for your yes before animating him. After that you review a numbered, moving page of every animation and send notes like "in 14 his arm goes through his face around frame 20".

## Making one by hand

1. Start the files with the skill's script (it works without Claude too):
   ```powershell
   .venv\Scripts\python.exe skills\desktop-mascot-skins\scripts\new_skin.py . robot "Dustin"
   ```
   Add `--simple` to start from a copy of Chibi Claude's skin instead of the starter puppet. Everything left to write is marked `TODO`.
2. Draw him in `mascot/robot.py`. The rules a skin must follow are in [`skills/desktop-mascot-skins/references/contract.md`](../skills/desktop-mascot-skins/references/contract.md).
3. Write `Dustin/CLAUDE.md` and his lines in `mascot/banter.py`.
4. Check him: `.venv\Scripts\python.exe tests\skin_check.py robot`
5. Look at him: `.venv\Scripts\python.exe tests\frames.py robot look look.png` and `tests\animation_sheet.py robot sheets\robot.html` (see [testing.md](testing.md)).

## Personality tips

- A contradiction is funnier than a trait: a tiny guy with huge confidence; a grumpy robot vacuum who thinks he runs the house.
- Give him a world on the desktop: what the mouse pointer, the Recycle Bin and the other mascots are to him.
- Keep the list of chatbot habits to avoid, and the rules about staying correct and dropping the act when something is really wrong. They're in Chibi Claude's file and the starter copies them.
- Sample replies get copied closely, so write them about things he'll never be asked.
