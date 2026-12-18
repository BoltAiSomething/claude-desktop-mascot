<p align="center"><img src="docs/images/chibi-claude.png" width="160" alt="Chibi Claude, a small round terracotta mascot"></p>

<h1 align="center">Claude Desktop Mascot</h1>

<p align="center">A little character who lives on the bottom edge of your Windows desktop, listens when you talk, and answers out loud using Claude Code.</p>

<p align="center">Made by <a href="https://github.com/BoltAiSomething">BoltAiSomething</a> · Free forever, never for sale (<a href="LICENSE">CC BY-NC-SA 4.0</a>)</p>

<p align="center"><em>An unofficial fan project. Not made by, affiliated with, or endorsed by Anthropic.</em></p>

---

Click him (or press **Ctrl+Shift+Space** in any app) and just talk. He listens, thinks, and answers in a speech bubble and out loud, sentence by sentence, about a second and a half after you stop. Then he listens again, so you can keep the conversation going. He can search the web, look at your screen when you ask, act out his moods, be picked up and thrown, stand on your windows, and fall asleep when you ignore him.

Everything he draws is made from shapes in code, and his sound effects are made from maths. Speech-to-text and his voice run on your own PC; only your words (as text) go to Claude.

## Features

- **Talk, don't type.** Local speech recognition (Whisper), streaming answers, and follow-up questions that continue the same chat.
- **Hands-free live mode.** Talk back and forth with no clicking, and interrupt him by talking over him.
- **A real character.** Chibi Claude has his own personality, about 100 lines of small talk, moods he acts out with his whole body, and a diary of how often you pet him (or throw him).
- **Physics.** Drag him and he swings from the spot you grabbed. Throw him and he tumbles, bounces off the screen edges, and lands dizzy. Drop him on a window and he rides along when you move it.
- **He notices things.** The app you bring to the front, a game ending, you coming back after a break, the small hours. Remarks are rate-limited and stay quiet during full-screen games.
- **Free voices on your PC.** About 50 Kokoro voices on any computer, 12 more natural "studio" voices on an NVIDIA graphics card, or Windows' own voices.
- **Several at once.** Bring out as many mascots as you like. They share one voice engine and take turns talking.
- **Chats you can keep.** Every conversation is a normal Claude Code chat that opens in the Claude app when it ends, so you can read it or carry on typing.
- **Make your own characters.** A Claude skill in [`skills/desktop-mascot-skins`](skills/desktop-mascot-skins) walks Claude through drawing, animating and voicing a new one.

## Requirements

| | Needed | Notes |
|---|---|---|
| Operating system | **Windows 10 or 11** | The window tricks (always on top, standing on windows, global shortcuts) use the Windows API. |
| Python | **3.11 or newer**, 64-bit | Tested on 3.15. Get it from [python.org](https://www.python.org/downloads/windows/) or `winget install Python.Python.3.13`. |
| Claude Code | **Installed and signed in** | His brain. `winget install Anthropic.ClaudeCode`, then run `claude` once to sign in. Each question uses your Claude plan like any other chat. |
| Microphone | Any | A headset works best for live mode. |
| Disk | About 2 GB | The Python packages, the Kokoro voices (333 MB) and the Whisper model (about 140 MB, fetched the first time he listens). |
| Studio voices | Optional | An NVIDIA card with about 6 GB of free graphics memory, and 15 GB more disk. |

## Quick start

The full guide, including troubleshooting, is in **[INSTALL.md](INSTALL.md)**. In short, in PowerShell:

```powershell
git clone https://github.com/BoltAiSomething/claude-desktop-mascot.git
cd claude-desktop-mascot
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip install --no-deps faster-whisper piper-tts
.venv\Scripts\python.exe -m mascot.get_voices
.venv\Scripts\pythonw.exe -m mascot
```

### Let Claude install it for you

Paste this into Claude Code (or the Code tab of the Claude desktop app):

> Read https://github.com/BoltAiSomething/claude-desktop-mascot/blob/main/INSTALL.md and install Claude Desktop Mascot on this PC by following it step by step. Check the requirements first, tell me before anything needs my input, and finish by starting the mascot and confirming it runs.

## Using him

| Do this | He does |
|---|---|
| Click him, or **Ctrl+Shift+Space** | Starts listening. Click again when you're done, or just stop talking. |
| **Ctrl+Shift+L** | Starts or ends a hands-free live conversation |
| Say "look at my screen" | Takes one screenshot of the monitor your mouse is on and asks Claude about it |
| Double-click | Jumps |
| Drag, and let go while moving | Swings from your hand, then gets thrown |
| Right-click | Menu: talk, look at my screen, pet him, character, voice, bring out another, settings, quit |

More in **[docs/usage.md](docs/usage.md)**.

## Documentation

| | |
|---|---|
| [INSTALL.md](INSTALL.md) | Installing, updating, uninstalling, and fixing common problems |
| [docs/usage.md](docs/usage.md) | Talking to him, live mode, controls, several mascots at once |
| [docs/configuration.md](docs/configuration.md) | Every setting in `mascot/config.py` |
| [docs/voices.md](docs/voices.md) | Choosing a voice, studio voices, inventing your own |
| [docs/characters.md](docs/characters.md) | How a character is put together, and how to make a new one |
| [docs/architecture.md](docs/architecture.md) | How it works inside, file by file, and what data goes where |
| [docs/testing.md](docs/testing.md) | The test and preview tools |
| [CHANGELOG.md](CHANGELOG.md) | What changed in each version |

## Privacy

- **Your voice never leaves your PC.** Whisper turns it into text locally.
- **Your words go to Claude** through Claude Code, the same as typing them into a chat. A short note of what he has noticed (for example "the user has YouTube open in front") rides along so he can react to it. Only app names from a fixed list are ever included, never window titles.
- **Screenshots are taken only when you ask** ("look at my screen" or the menu item), one per question, and can be switched off entirely with `LOOK_AT_SCREEN = False`.
- **His tools are limited**: web search, reading web pages, and reading his own screenshot folder. He cannot run commands, edit files, or use your connected tools.
- His diary (`life.json`), your chosen voice and character, and his log stay in the project folder and are ignored by git.

## Credits

- Speech recognition: [faster-whisper](https://github.com/SYSTRAN/faster-whisper) running OpenAI's Whisper models.
- Voices: [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) through [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), and [Qwen3-TTS](https://huggingface.co/Qwen) for the studio voices, whose reference recordings in `voices/` were generated from written descriptions. Pronunciation by espeak-ng, from [piper-tts](https://github.com/rhasspy/piper).
- Window and drawing: [Qt for Python (PySide6)](https://doc.qt.io/qtforpython-6/).
- "Claude" is a trademark of Anthropic. This project only talks to Claude through the official Claude Code command-line tool.

## License

**Free to use, share and change. Never for sale.** This project is licensed under [Creative Commons Attribution-NonCommercial-ShareAlike 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) (CC BY-NC-SA 4.0). See [LICENSE](LICENSE). That means:

- **Do** use it, share it, change it, and build your own characters and versions.
- **Give credit**: name BoltAiSomething, link to this repository, and say what you changed.
- **Don't sell it**, or charge for access to it, or bundle it with something you sell.
- **Keep it free**: if you share a changed version, it must use this same license.

To credit it, something like this is enough:

> Based on [Claude Desktop Mascot](https://github.com/BoltAiSomething/claude-desktop-mascot) by [BoltAiSomething](https://github.com/BoltAiSomething), licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).

The license covers this project's own code, docs, skill, art and the voice recordings in `voices/`. The libraries and models it downloads keep their own licenses.
