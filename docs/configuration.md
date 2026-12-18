# Configuration

All settings live in [`mascot/config.py`](../mascot/config.py). Open it in any text editor, change a value, save, and restart the mascot (right-click > Quit, then start him again).

A few choices are also in his right-click menu and are saved for you: the character (`character.json`), the voice and how small he sounds (`voice.json`), and the switches at the bottom of the menu.

## Ears (speech-to-text)

| Setting | Default | What it does |
|---|---|---|
| `MIC_NAME` | `""` | Part of a microphone's name, e.g. `"Yeti"`. Empty uses Windows' default microphone |
| `WHISPER_MODEL` | `"base.en"` | `tiny.en` (fastest), `base.en`, or `small.en` (more accurate, slower) |
| `SILENCE_TO_STOP` | `1.3` | Seconds of quiet after you speak before he stops listening |
| `GIVE_UP_AFTER` | `8.0` | Seconds of silence from the start before he gives up listening |
| `FOLLOW_UP` | `True` | After he answers, he listens again so you can keep talking |
| `FOLLOW_UP_WAIT` | `6.0` | How long he waits for a follow-up |
| `HOTKEY` | `"ctrl+shift+space"` | Starts and stops listening from any app. `""` for none |
| `MAX_LISTEN` | `30.0` | The longest he listens in one go, in seconds |

## Live conversation

| Setting | Default | What it does |
|---|---|---|
| `LIVE_HOTKEY` | `"ctrl+shift+l"` | Starts and ends live mode from any app. `""` for none |
| `LIVE_QUIET_END` | `45.0` | Seconds of nobody talking before live mode ends |
| `INTERRUPT_BY_VOICE` | `True` | Talking over him makes him stop and listen |

## Brain (Claude Code)

| Setting | Default | What it does |
|---|---|---|
| `CLAUDE_MODEL` | `"sonnet"` | `haiku` (fastest), `sonnet`, or `opus` (smartest, slowest) |
| `CHAT_FOLDER` | `Chibi Claude` | Where his chats run. Its `CLAUDE.md` is his personality |
| `OPEN_CHAT_IN_APP` | `True` | When a conversation ends, open it in the Claude app |
| `LOOK_AT_SCREEN` | `True` | Allows "look at my screen". `False` means a screenshot is never taken |

## Voice

| Setting | Default | What it does |
|---|---|---|
| `VOICE` | `"af_heart"` | The starting voice: a Kokoro voice name, or a Windows voice such as `"Microsoft David Desktop"`. A voice picked in the menu wins over this |
| `VOICE_PITCH` | `1.15` | Plays the voice this much faster, which also makes him sound higher and smaller |
| `VOICE_SPEED` | `1.0` | How fast he talks, without changing the pitch |
| `VOICE_THREADS` | `4` | Processor threads for making speech |
| `VOICE_RESTS` | `True` | During a full-screen game, or when you're away, a studio voice gives its graphics memory back |
| `VOICE_RESTS_AFTER` | `20.0` | Minutes without you before it does |
| `SOUND_VOLUME` | `0.5` | His sound effects, from `0` (off) to `1` |

## Him

| Setting | Default | What it does |
|---|---|---|
| `NOTICE_APPS` | `True` | He remarks on the app you open and tells Claude its name (from a fixed list in `life.py`) |
| `REMARKS_ALOUD` | `True` | He says his own remarks out loud, not only in a bubble. Also in his menu |
| `YOUR_NAME` | `""` | Your name, for greetings and for Claude. Empty: he calls you "friend" and Claude isn't told a name |
| `SLEEP_AFTER` | `180.0` | Seconds left alone before he dozes off |

## Teaching him about you

`Chibi Claude/CLAUDE.md` is his personality. It ends with a section called **What you know about the user**. Add a few lines there about yourself (your hobbies, the games you play, what you're learning) and he'll bring them up the way a friend would.

## Pronunciation

If he says a name wrong, add it to `SAY_AS` near the top of `mascot/pronounce.py`, written the way it sounds:

```python
SAY_AS = {
    r"\bGitHub\b": "git hub",
    r"\bNguyen\b": "win",
}
```
