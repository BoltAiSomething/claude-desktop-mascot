# Who he is, what he says, how he sounds

The most common note on a first try is "bland and boring, feels like an AI". These are the things that fix it.

## The personality file
`<Name>/CLAUDE.md` is read for every chat he runs. Use `Chibi Claude/CLAUDE.md` for the headings: who you are, your world, how you talk, chatbot habits to avoid, you are still right, what you know about the user, the shape of a good reply, how these chats work, limits.

The starter file copies Chibi Claude's from "Things that would make you sound like a chatbot" on. Read every line of it: anything only Chibi Claude would say has to go or become his. Its sample replies are replaced by a TODO, because samples are the part a character copies most.

- **A contradiction is funnier than a trait.** A tiny guy with huge confidence. A grumpy robot vacuum who thinks he runs the house.
- **Give him a world on the desktop**: what the mouse pointer, the Recycle Bin, Task Manager, the big Claude app and the other mascots are to him.
- **"Be funny" does nothing. Naming the habits to avoid works.** Keep the whole list: no "Want me to...?", no repeating the question, no wellness advice, no hedging, no asterisk actions.
- **He copies examples closely.** A sample reply about pizza puts pizza in every answer. Write samples about things he'll never be asked, and say they only show the shape.
- **Keep the safety lines:** facts stay correct, never invent rules or numbers, drop the act when something is really wrong, tease but never about what hurts. Keep the limits section as it is.
- **Don't invent facts about the user.** "What you know about the user" stays as it is; the user can add their own facts under it.
- He knows the others exist. Decide what he thinks of them.

## Lines (`mascot/banter.py`)
Lines he says without asking Claude, dealt like cards so none repeats until all are used. Chibi Claude has about 100.

- **Needed:** `poke`, `idle`, `drop`, `dizzy`, `wake`, `live_hello`, `live_bye`, `live_quiet`, `not_heard`, `arrive`, `perch`, `fell`.
- **Optional, and what makes him feel alive:** `back`, `neglect`, `late`, `midnight`, `marathon`, `grudge` (with `{n}`), `after`, `after:match`, and `app:youtube`, `app:music` and so on (the list of apps is in `life.py`).
- At least 20 for `idle` and 4 of everything else; `skin_check.py` names the ones that are short. One breath each: they're read aloud.
- A trick can have its own kind: add `"alarm": [...]` and call `w.say(w.who.line("alarm"))` from it.
- Start a line with `[mood]` to act it out. Only moods he has.
- Specific beats generic, and the punchline goes last. Write for his voice: if Chibi Claude could say it, it's the wrong line.

The `prompt` in `characters.py` says who he is in two sentences and what each mood looks like on his body, so Claude picks moods that fit.

## Voice
Free, and made on the user's PC. Three kinds, all picked from his right-click menu under **Voice**:
- **Kokoro** (the default, about 50 voices, works on any PC): set `voice=` to one of its names in `characters.py`.
- **Studio voices** (`mascot/cast.py`): invented voices with a description of each. They need an NVIDIA graphics card and `python -m mascot.get_studio` (about 15 GB). The taken ones are the `voice=` entries in `characters.py`. Use one nobody has yet, or invent one: `docs/voices.md` has the steps. Describe a person ("a tired old woman with a low, dry voice"); the word "cartoon" pushes it high. The designer model is a large download, so ask before fetching it.
- **Windows voices**, as a fallback.

Claude can't hear. Make the audition page (`python -m mascot --audition`) and let the user choose.

## Try it
`.venv\Scripts\python.exe -m mascot --ask "I just lost again" --character <id>` asks the real Claude one question (a little of the user's plan usage). Try five: a fact, a complaint, a hobby question, small talk, something sad. If any answer could have come from a normal chatbot, the file isn't done.
