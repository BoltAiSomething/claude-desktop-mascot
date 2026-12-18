# Installing Claude Desktop Mascot

This guide is written so that a person, or Claude acting for one, can follow it from top to bottom. Every command is for **PowerShell** on Windows, run from the project folder unless it says otherwise.

> **Installing with Claude?** Paste this into Claude Code or the Code tab of the Claude desktop app:
>
> *Read https://github.com/BoltAiSomething/claude-desktop-mascot/blob/main/INSTALL.md and install Claude Desktop Mascot on this PC by following it step by step. Check the requirements first, tell me before anything needs my input, and finish by starting the mascot and confirming it runs.*

## Notes for Claude

If you are an AI assistant following this guide for a user:

- Do the steps in order and check each one's "Worked if" before moving on. If a check fails, use [Troubleshooting](#troubleshooting) before trying anything else.
- **Ask the user first** before installing Python or Claude Code with `winget`, and before the optional studio voices (a 15 GB download). Everything else in steps 3 to 6 only writes inside the project folder and is safe to run.
- Signing in to Claude Code needs the user: ask them to run `claude` in their own terminal and finish the sign-in, then continue.
- Install software only from the sources named here (winget, python.org, PyPI, the project's GitHub).
- The default install folder is `%USERPROFILE%\claude-desktop-mascot`. Use another if the user names one.
- When you finish, tell the user how to start the mascot again (step 7) and how to talk to him (click him, or Ctrl+Shift+Space).

## 1. Check the requirements

| Requirement | Check with | Worked if |
|---|---|---|
| Windows 10 or 11 | `[Environment]::OSVersion.Version` | Major version is 10 (Windows 11 also reports 10) |
| Python 3.11 or newer, 64-bit | `py -3 --version` | It prints `Python 3.11` or higher |
| Git (optional, for updates) | `git --version` | It prints a version |
| Claude Code, signed in | `claude --version` | It prints a version |
| A microphone | Windows Settings > System > Sound > Input | A device is listed |

**Missing Python?** `winget install Python.Python.3.13`, then open a new PowerShell window.
**Missing Git?** `winget install Git.Git`, or skip it and download the ZIP in step 2.
**Missing Claude Code?** `winget install Anthropic.ClaudeCode`, open a new PowerShell window, run `claude` once and follow the sign-in. Type `/exit` when it's done.

## 2. Get the code

```powershell
cd $env:USERPROFILE
git clone https://github.com/BoltAiSomething/claude-desktop-mascot.git
cd claude-desktop-mascot
```

Without Git: on the GitHub page click **Code > Download ZIP**, unzip it to `%USERPROFILE%\claude-desktop-mascot`, and `cd` there.

**Worked if** `Test-Path mascot\__main__.py` prints `True`.

## 3. Make a private Python environment

A virtual environment (`.venv`) keeps the mascot's packages separate from everything else on the PC.

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
```

**Worked if** `.venv\Scripts\python.exe --version` prints the Python version.

## 4. Install the packages

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip install --no-deps faster-whisper piper-tts
```

The second line uses `--no-deps` on purpose. Both packages ask for `onnxruntime`, which the mascot doesn't use and which isn't published for every new Python version yet. Everything they really need is already in `requirements.txt`.

This downloads several hundred MB (about 1 GB once unpacked) and takes a few minutes.

**Worked if** this prints `ok`:

```powershell
.venv\Scripts\python.exe -c "import PySide6, sherpa_onnx, faster_whisper, sounddevice; print('ok')"
```

## 5. Download the voices

```powershell
.venv\Scripts\python.exe -m mascot.get_voices
```

This fetches the Kokoro voices (333 MB) from the sherpa-onnx project's GitHub releases, checks the file's SHA-256 fingerprint, and unpacks it into `models\kokoro`.

**Worked if** the last line says `Done:`.

## 6. Optional: tell him your name

Open `mascot\config.py` in a text editor, find `YOUR_NAME = ""`, put your first name between the quotes, and save. He uses it in greetings. Leave it empty and he calls you "friend". The other settings are explained in [docs/configuration.md](docs/configuration.md).

## 7. Start him

```powershell
.venv\Scripts\pythonw.exe -m mascot
```

Or double-click `start-mascot.bat` in the project folder.

**Worked if** a small round orange character drops in at the bottom of the screen and says hello within a few seconds. `pythonw` runs him without a console window; messages and errors go to `mascot.log` in the project folder.

The first time you talk to him, Whisper downloads its speech model (about 140 MB) from Hugging Face, so the first answer takes longer.

### A desktop shortcut (optional)

```powershell
$here = (Get-Location).Path
$link = (New-Object -ComObject WScript.Shell).CreateShortcut("$([Environment]::GetFolderPath('Desktop'))\Claude Desktop Mascot.lnk")
$link.TargetPath = "$here\.venv\Scripts\pythonw.exe"
$link.Arguments = "-m mascot"
$link.WorkingDirectory = $here
$link.IconLocation = "$here\mascot\icon.ico"
$link.Save()
```

Right-click the new shortcut and choose **Pin to taskbar** if you like.

## 8. Quick test

1. Click him once. You hear a short beep and the bottom of the screen glows.
2. Say "What's the capital of Australia?" and stop talking.
3. He shows a thought cloud, then answers in a bubble and out loud.

If something goes wrong, he usually says what in his bubble. Then see below.

## Optional: studio voices

Twelve more natural voices, made on your graphics card. They need an **NVIDIA** card with about 6 GB of free graphics memory, and 15 GB of disk.

```powershell
.venv\Scripts\python.exe -m mascot.get_studio
```

This builds a separate Python 3.12 environment in `.voice-env` (your own Python isn't touched), installs PyTorch and the voice engine, and downloads Qwen3-TTS from Qwen's own page on Hugging Face. It is safe to run again. Afterwards, restart the mascot and pick a voice under **right-click > Voice**. See [docs/voices.md](docs/voices.md).

## Updating

```powershell
git pull
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Then quit the mascot (right-click > Quit) and start him again. Your settings in `mascot\config.py` are kept unless the update changed the same lines; `git pull` tells you if so.

## Uninstalling

1. Right-click him and click **Quit** (each one, if several are out).
2. Delete the project folder. Everything he installed is inside it: the packages, the voices, his diary and settings.
3. Delete the desktop shortcut if you made one.
4. His chats are normal Claude Code chats. They stay in the Claude app until you delete them there.

## Troubleshooting

| Problem | What it means and what to do |
|---|---|
| `py` is not recognised | Python isn't installed, or was installed without the launcher. Install it with `winget install Python.Python.3.13` and open a new PowerShell window. |
| pip fails on `PySide6` or `sherpa-onnx` with "no matching distribution" | Your Python is 32-bit or too new for those packages. Install the 64-bit Python 3.13 and make the `.venv` again with `py -3.13 -m venv .venv`. |
| He says "I can't find Claude Code" | Claude Code isn't installed or isn't on the PATH. `winget install Anthropic.ClaudeCode`, then start the mascot again from a new window. |
| He says "I can't reach Claude yet. Please sign me in" | Claude Code isn't signed in. Run `claude auth login` (or just `claude`) in a terminal and finish the sign-in. |
| He says "I've hit the usage limit" | Your Claude plan's limit was reached. It resets later. |
| He doesn't hear you | Check Windows Settings > Privacy & security > Microphone: "Let desktop apps access your microphone" must be on. To use a particular mic, put part of its name in `MIC_NAME` in `mascot\config.py`. |
| He shows words but says nothing | The voices aren't downloaded (run step 5) or the sound output is muted. He falls back to a Windows voice, then to bubbles only. |
| "piper-tts isn't installed" in `mascot.log` | Run the second line of step 4 again. |
| Nothing appears at all | Start him with `.venv\Scripts\python.exe -m mascot` (no `w`) to see the error in the terminal, or read `mascot.log`. |
| A full-screen game covers him | Exclusive full-screen games draw over every window. Use borderless windowed mode in the game's settings, or just enjoy the quiet. |
| The shortcut keys don't work | Another app already uses Ctrl+Shift+Space or Ctrl+Shift+L. Change `HOTKEY` and `LIVE_HOTKEY` in `mascot\config.py`. Only one mascot holds the shortcuts when several are out. |

Still stuck? Open an issue on GitHub with the last lines of `mascot.log`.
