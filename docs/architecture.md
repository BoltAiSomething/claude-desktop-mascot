# How it works

## The pieces

```
 microphone ──> hearing.py (Whisper, local) ──> text
                                                  │
                                                  v
 window/   <── brain.py <── claude -p (Claude Code, streaming JSON) <── text + one line of context
    │              │
    │              └──> sentences + mood tags
    v                         │
 skin (body.py)               v
 draws him            voice.py (studio / Kokoro / Windows, local) ──> speakers + mouth movement
```

1. **Hearing.** `hearing.py` records the microphone and runs Whisper (`faster-whisper`, model `base.en`) on your PC. It shows words while you talk and gives the final text when you stop. No audio leaves the PC.
2. **Thinking.** `brain.py` runs Claude Code headless: `claude -p --output-format stream-json`, in the character's folder, whose `CLAUDE.md` is his personality. A system prompt asks for short spoken replies that start with a mood tag like `[happy]`. The answer streams back and is cut into sentences as it arrives, so he starts talking before it's finished.
3. **Follow-ups** use `--resume <chat id>`, so a conversation is one normal Claude Code chat. When it ends, a `claude://resume?session=...` link opens it in the Claude app.
4. **Speaking.** `voice.py` turns each sentence into sound on your PC and plays it. The loudness of the sound drives his mouth. Studio voices run in a separate process on the graphics card (`studio.py`), shared by every mascot over a named pipe.
5. **Drawing.** `window/` is a see-through, always-on-top Qt window. It runs his physics and states and asks the character's skin to paint him: at the screen's full rate while he's carried, 60 frames a second while he's busy, and 20 to 30 when nothing is happening, to save processor time.

## What Claude is allowed to do

His chats run with only these tools: `WebSearch`, `WebFetch`, and `Read` limited to his own `shots` folder (only when you asked him to look at your screen). No shell commands, no file edits, no MCP connectors. Hooks and output styles are switched off for his chats so your own Claude Code setup doesn't change how he answers.

## Data and privacy

| What | Where it goes |
|---|---|
| Your voice | Stays on your PC. Only the text goes on |
| What you said, as text | To Claude, through Claude Code, like any chat |
| One line of context ("the user has YouTube open", "they have petted you 3 times today") | To Claude with your question. App names come only from a fixed list in `life.py`, never from window titles |
| A screenshot | Only when you ask him to look at your screen: one picture of one monitor, saved in `<character>/shots/` and read by Claude |
| His diary, settings, chosen voice | `life.json`, `voice.json`, `character.json` in the project folder, ignored by git |
| Logs | `mascot.log` and `studio.log` in the project folder |

## Several at once

`processes.py` uses Windows named mutexes as **seats**: each running mascot takes the lowest free one, which decides where he stands. Whoever holds seat 0 owns the global keyboard shortcuts; when he exits, another moves up within a couple of seconds. Mascots also flag through shared names when one is talking, so they take turns.

The shared studio voice server is placed in a Windows **job object** set to close everything in it when the last handle goes. Every mascot holds a handle, so when the last one exits, even by a crash or End task, Windows closes the server too.

## Code map

| File | Job |
|---|---|
| `mascot/__main__.py` | Command line: start, `--sheet`, `--selftest`, `--ask`, `--audition`, `--character` |
| `mascot/window/` | The window: one class, `MascotWindow`, made of parts that each do one job |
| &nbsp;&nbsp;`__init__.py` | His values, the frame loop, turning into another character |
| &nbsp;&nbsp;`walking.py`, `carrying.py`, `perching.py` | Movement: on his own feet; carried, thrown and falling; standing on windows |
| &nbsp;&nbsp;`talking.py`, `live.py`, `speaking.py` | The conversation steps; hands-free mode; bubble, voice and lip sync |
| &nbsp;&nbsp;`feelings.py`, `alone.py` | Moods, hearts and dust; what he does by himself, and sleep |
| &nbsp;&nbsp;`mouse.py`, `menu.py`, `drawing.py` | Clicks and drags; the right-click menu; the pose and everything painted around him |
| &nbsp;&nbsp;`sharing.py`, `selftest.py`, `sizes.py` | Several mascots and graphics memory; the `--selftest` demo; sizes used by several parts |
| `mascot/characters.py` | Who he can be: skin, lines, moods, voice and chat folder of each character |
| `mascot/body.py` | Chibi Claude's skin, plus the shared `Pose`, speech bubbles, thought cloud and particles |
| `mascot/banter.py` | Everything he says by himself, for each kind of moment |
| `mascot/life.py` | What he notices, when a remark fits, his diary, and the context line for Claude |
| `mascot/motion.py` | `Spring` (the wobble in everything) and `Particle` (hearts, sparkles, dust, z's) |
| `mascot/desk.py` | Asks Windows about other windows: which top edges he can stand on, what covers him, what's in front |
| `mascot/processes.py` | Seats, shared flags and the helper job object for several mascots |
| `mascot/glow.py` | The click-through glow and voice ribbons along the bottom of the screen |
| `mascot/hearing.py` | Microphone and Whisper |
| `mascot/brain.py` | Runs Claude Code, reads the stream, finds sentences, mood tags and web searches |
| `mascot/voice.py` | Text to speech (studio, Kokoro or Windows) and the loudness that moves his mouth |
| `mascot/voices.py` | The list of voices and which one is picked |
| `mascot/pronounce.py` | Spelling to sounds with espeak-ng, so he can say numbers, prices and odd names |
| `mascot/cast.py` | The studio voices: descriptions and reference lines |
| `mascot/studio.py` | The studio voice engine. Runs in its own Python on the graphics card |
| `mascot/get_voices.py`, `get_studio.py` | One-time downloads for the Kokoro and studio voices |
| `mascot/audition.py` | Builds the voice comparison page |
| `mascot/sounds.py` | Sound effects made from maths, looping sounds, and the mixer that plays everything |
| `mascot/hotkey.py` | The global keyboard shortcuts |
| `mascot/sheet.py` | Draws every pose into one picture (`--sheet`) |
| `mascot/config.py` | Settings |
| `mascot/CLAUDE.md` | A short map of the code, for a Claude that works on it |
| `Chibi Claude/CLAUDE.md` | Chibi Claude's personality |
| `skills/desktop-mascot-skins/` | The Claude skill for making characters |
| `tests/` | Test and preview tools, see [testing.md](testing.md) |
