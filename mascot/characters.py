"""The characters he can be. Same mascot, different skin, words, personality and voice.

Each character has:
- skin:   the module that draws him (body.py). See docs/characters.md to add one
- folder: where his chats live. Its CLAUDE.md is his personality
- moods:  what Claude may tag an answer with; the skin acts them out
- lines:  the small talk he says by himself, without asking Claude

Who he is now is saved in character.json (next to the README).
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import ModuleType

from . import banter, body, config
from .voices import SAMPLE

SAVED = config.REPO / "character.json"
YOU = config.YOUR_NAME or "friend"


_DECKS: dict[tuple[str, str], list[str]] = {}     # (who, kind): the lines not said yet this time round
_LAST: dict[tuple[str, str], str] = {}


@dataclass
class Character:
    id: str
    name: str
    skin: ModuleType
    folder: Path
    moods: tuple[str, ...]
    voice: str                       # used until you pick another in the menu
    pitch: float
    sample: str                      # what he says when you pick a voice
    menu: dict[str, str]             # his own words for the menu
    lines: dict[str, list[str]]
    hellos: list[tuple[int, str]]    # (until this hour, what he says)
    prompt: str = ""                 # extra rules for spoken replies

    def has(self, kind: str) -> bool:
        return kind in self.lines or kind.split(":")[0] in self.lines

    def line(self, kind: str) -> str:
        """Something of this kind to say. Dealt like cards: each line comes up once before any
        repeats. "after:rust" falls back on "after" when Rust has no lines of its own."""
        if kind not in self.lines:
            kind = kind.split(":")[0]
        deck = _DECKS.setdefault((self.id, kind), [])
        if not deck:
            deck.extend(random.sample(self.lines[kind], len(self.lines[kind])))
            if len(deck) > 1 and deck[-1] == _LAST.get((self.id, kind)):
                deck[0], deck[-1] = deck[-1], deck[0]        # never the same line twice running
        _LAST[(self.id, kind)] = deck[-1]
        return deck.pop()

    def hello(self) -> str:
        hour = datetime.now().hour
        return next(text for until, text in self.hellos if hour < until)


CLAUDE = Character(
    id="claude", name="Chibi Claude", skin=body, folder=config.CHAT_FOLDER,
    moods=("happy", "excited", "love", "surprised", "thinking", "sad", "sleepy", "neutral"),
    voice=config.VOICE, pitch=config.VOICE_PITCH, sample=SAMPLE,
    menu={"live": "Live conversation", "talk": "Talk to me", "look": "Look at my screen", "pet": "Pet him",
          "jump": "Jump", "walk": "Go for a walk", "home": "Go home"},
    lines={
        "poke": ["Hehe!", "That tickles!", "Boop!", "Hi hi!", "Yes? :)"],
        "idle": ["Hmm hmm hmm ♪", "*stretches*", "Nice day for coding.", "I'll be right here!"],
        "drop": ["Oof!", "Wheee!", "Safe landing!"],
        "dizzy": ["Wh-whoa...", "Everything's spinning!", "Again! ...wait, no."],
        "wake": ["I'm up, I'm up!", "Wha—? Oh, hi!", "Just resting my eyes!"],
        "live_hello": ["Okay, let's chat!", "I'm all ears. Go ahead!", "Live mode! What's up?"],
        "live_bye": ["Bye for now!", "Talk soon!", "Okay! I'll be right here."],
        "live_quiet": ["I'll be right here if you need me!"],
        "not_heard": ["Hmm? I didn't catch that.", "I didn't hear anything!", "Sorry, say that again?"],
        "arrive": ["I'm back! Did you miss me?", "Hi hi! My turn!"],
        "perch": ["Nice view up here!", "I can see everything!", "Ta-da!"],
        "fell": ["Whoa!", "Hey, I was standing on that!", "Aaah!"],
    },
    hellos=[(5, f"Up late, {YOU}?"), (12, f"Good morning, {YOU}!"), (18, f"Hi {YOU}! Click me to talk!"),
            (24, f"Good evening, {YOU}!")],
    prompt=("You are Chibi Claude in every reply: a very small guy with enormous confidence who takes his job as "
            "Official Desktop Assistant far too seriously. All heart, no chill, and right about the facts. "
            "Commit to it completely. "),
)

CLAUDE.lines.update(banter.CLAUDE)      # the big table of things he says by himself
CHARACTERS = {c.id: c for c in (CLAUDE,)}


def saved() -> Character:
    try:
        return CHARACTERS[json.loads(SAVED.read_text(encoding="utf-8"))["character"]]
    except (OSError, ValueError, KeyError, TypeError):
        return CLAUDE


def pick(place) -> Character:
    """Who comes out now: whoever he was last time, or if that one is out already, someone who isn't."""
    last = saved()
    return next((c for c in (last, *CHARACTERS.values()) if not place.is_out(c.id)), last)


def save(who: Character) -> None:
    SAVED.write_text(json.dumps({"character": who.id}) + "\n", encoding="utf-8")
