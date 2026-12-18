"""Settings you might want to change. Edit, save, then restart the mascot."""
from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# ---------- Ears (speech-to-text, runs on this PC) ----------
MIC_NAME = ""              # part of a microphone's name, e.g. "Seiren". Empty = Windows' default mic.
WHISPER_MODEL = "base.en"  # tiny.en (fastest) | base.en | small.en (more accurate, slower)
SILENCE_TO_STOP = 1.3      # seconds of quiet after you speak before he stops listening
GIVE_UP_AFTER = 8.0        # seconds of nothing at all before he stops listening
FOLLOW_UP = True           # after he answers, he listens again so you can just keep talking
FOLLOW_UP_WAIT = 6.0       # ...for this many seconds. Say nothing and the conversation ends
HOTKEY = "ctrl+shift+space"   # starts (and stops) listening from any app. "" = no shortcut
MAX_LISTEN = 30.0          # the longest he listens in one go

# ---------- Live conversation (hands-free: talk back and forth without clicking) ----------
LIVE_HOTKEY = "ctrl+shift+l"   # starts and ends live mode from any app. "" = no shortcut
LIVE_QUIET_END = 45.0      # seconds of nobody talking before live mode ends by itself
INTERRUPT_BY_VOICE = True  # in live mode, talking over him makes him stop and listen

# ---------- Brain (Claude Code) ----------
CLAUDE_MODEL = "sonnet"    # haiku (fastest) | sonnet | opus (smartest, slowest)
CHAT_FOLDER = REPO / "Chibi Claude"   # his chats run here; its CLAUDE.md is his personality
OPEN_CHAT_IN_APP = True    # when a conversation ends, open it in the Claude app
LOOK_AT_SCREEN = True      # "look at my screen" sends Claude one screenshot. Off = never

# ---------- Voice ----------
# Pick his voice by ear: right-click him -> Voice, or `python -m mascot --audition`.
# What you pick in the menu is saved in voice.json and wins over these two.
VOICE = "af_heart"         # a Kokoro voice name, or a Windows voice like "Microsoft David Desktop"
VOICE_PITCH = 1.15         # played this much faster, which also makes him sound higher and smaller
VOICE_SPEED = 1.0          # how fast he talks (doesn't change how high he sounds)
VOICE_THREADS = 4          # processor threads for making speech
STUDIO_PYTHON = REPO / ".voice-env" / "venv" / "Scripts" / "python.exe"   # runs the studio voices
KOKORO_FOLDER = REPO / "models" / "kokoro"   # fetched by `python -m mascot.get_voices`
VOICE_RESTS = True         # in a game, or when you're away, a studio voice gives its 5 GB of graphics memory back
VOICE_RESTS_AFTER = 20.0   # minutes without you before it does
SOUND_VOLUME = 0.5         # his little sound effects, 0 (off) .. 1

# ---------- Him ----------
NOTICE_APPS = True         # he remarks on the app you open (a game, YouTube...) and tells Claude its name. See life.py
REMARKS_ALOUD = True       # he says his own remarks out loud, not only in a bubble (also in his menu)
YOUR_NAME = ""             # what he calls you. Empty = "friend", and Claude isn't told a name
SLEEP_AFTER = 180.0        # seconds left alone before he dozes off
