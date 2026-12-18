"""What makes him seem alive between conversations: he notices things.

Once a second he looks at which app you're using, how long since you touched the mouse or
keyboard, and the clock. From that he decides when a remark fits: you opened League, you came
back after a break, it's 3 in the morning, you haven't spoken to him in ages. The remarks
themselves are in banter.py. A fresh one waits until he's free to say it, or goes stale.

He also keeps a small diary (life.json, next to the README, never uploaded): how often he's
been thrown and petted, when you last talked, and the last few things you said to him.
context() turns the moment into one line that rides along with your question, so Claude can
answer as someone who's been sitting there all day.

What leaves this PC: only that one line, and only when you ask him something. It names an
app from the short list below ("League of Legends", "YouTube"), never a window's title and
never an app that isn't on the list. Switch it off with NOTICE_APPS in config.py.
"""
from __future__ import annotations

import json
import os
import random
import re
import time
from datetime import datetime

from . import config, desk

FILE = config.REPO / "life.json"

# program file: (what kind of remark, what to call it)
APPS = {
    "leagueclientux.exe": ("league", "the League of Legends client"),
    "leagueclient.exe": ("league", "the League of Legends client"),
    "league of legends.exe": ("match", "a League of Legends match"),
    "deadlock.exe": ("deadlock", "Deadlock"),
    "project8.exe": ("deadlock", "Deadlock"),
    "rustclient.exe": ("rust", "Rust"),
    "palworld-win64-shipping.exe": ("palworld", "Palworld"),
    "arkascended.exe": ("ark", "ARK"),
    "cyberpunk2077.exe": ("cyberpunk", "Cyberpunk 2077"),
    "robloxplayerbeta.exe": ("roblox", "Roblox"),
    "minecraft.windows.exe": ("minecraft", "Minecraft"),
    "fortniteclient-win64-shipping.exe": ("fortnite", "Fortnite"),
    "valorant-win64-shipping.exe": ("valorant", "Valorant"),
    "cs2.exe": ("cs2", "Counter-Strike 2"),
    "overwatch.exe": ("overwatch", "Overwatch"),
    "r5apex.exe": ("apex", "Apex Legends"),
    "r5apex_dx12.exe": ("apex", "Apex Legends"),
    "bg3.exe": ("bg3", "Baldur's Gate 3"),
    "bg3_dx11.exe": ("bg3", "Baldur's Gate 3"),
    "eldenring.exe": ("eldenring", "Elden Ring"),
    "dota2.exe": ("dota", "Dota 2"),
    "gta5.exe": ("gta", "Grand Theft Auto V"),
    "robloxstudiobeta.exe": ("roblox", "Roblox Studio"),
    "steam.exe": ("steam", "Steam"),
    "steamwebhelper.exe": ("steam", "Steam"),
    "discord.exe": ("discord", "Discord"),
    "claude.exe": ("claude", "the Claude app"),
    "obsidian.exe": ("notes", "Obsidian"),
    "foundry virtual tabletop.exe": ("foundry", "Foundry, the battle map"),
    "code.exe": ("code", "a code editor"),
    "windowsterminal.exe": ("terminal", "a terminal"),
    "powershell.exe": ("terminal", "a terminal"),
    "cmd.exe": ("terminal", "a terminal"),
    "explorer.exe": ("files", "File Explorer"),
    "taskmgr.exe": ("taskmgr", "Task Manager"),
    "spotify.exe": ("music", "Spotify"),
    "calculatorapp.exe": ("calc", "the calculator"),
    "notepad.exe": ("notepad", "Notepad"),
    "systemsettings.exe": ("settings", "Windows Settings"),
}
BROWSERS = {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe"}
# In a browser, a word in the tab's title picks the remark. The title itself goes nowhere.
SITES = [
    ("world anvil", "lore", "World Anvil, a worldbuilding site"),
    ("youtube", "youtube", "YouTube"),
    ("netflix", "netflix", "Netflix"),
    ("twitch", "twitch", "Twitch"),
    ("reddit", "reddit", "Reddit"),
    ("instagram", "instagram", "Instagram"),
    ("github", "github", "GitHub"),
    ("d&d beyond", "lore", "D&D Beyond"),
]
GAMES = {"match", "deadlock", "rust", "palworld", "ark", "cyberpunk", "roblox", "minecraft", "fortnite", "valorant",
         "cs2", "overwatch", "apex", "bg3", "eldenring", "dota", "gta"}

_ASKS_TIME = re.compile(r"\b(what time|the time|what day|the date|what'?s today|o'?clock|how late)\b", re.I)
REMARK_GAP = 150.0      # seconds between remarks he makes by himself
SAME_APP_GAP = 45 * 60  # ...and before the same app gets another one
AWAY_AFTER = 600.0      # untouched this long = you left


def spot(exe: str, title: str) -> tuple[str, str]:
    """(kind of remark, what to call the app) for the app in front. ("", "") if it's not on the lists."""
    if exe in APPS and not (exe == "explorer.exe" and not title):      # no title: that's the desktop itself
        return APPS[exe]
    if exe in BROWSERS:
        low = title.lower()
        for word, kind, name in SITES:
            if word in low:
                return kind, name
        return "browser", "a web browser"
    return "", ""


def _ago(seconds: float) -> str:
    if seconds < 90:
        return "a minute ago"
    if seconds < 5400:
        return f"{round(seconds / 60)} minutes ago"
    if seconds < 36 * 3600:
        return f"{round(seconds / 3600)} hours ago"
    return f"{round(seconds / 86400)} days ago"


class Life:
    """One character's sense of what's going on. Give it step() every frame."""

    def __init__(self, who_id: str, on: bool = True) -> None:
        self.id = who_id
        self.on = on                       # off for the self-test: nothing noticed, nothing saved
        self.memory = self._load()
        self.kind, self.name, self.full = "", "", False     # the app in front
        self.front_for = 0.0               # seconds it has been in front
        self.noticed = True                # has he had the chance to remark on it?
        self.said_about: dict[str, float] = {}
        self.game, self.game_t, self.game_gone = "", 0.0, 0.0
        self.game_name, self.game_ended = "", 0.0
        self.marathons = 0
        self.away = False
        self.last_touch = time.monotonic()         # when you last did anything to him
        self.last_remark = time.monotonic() - REMARK_GAP + 40      # so he doesn't remark in his first 40 seconds
        self.last_line = 0.0               # when he last said anything by himself, small talk included
        self.last = {"neglect": 0.0, "late": 0.0}
        self.hour = datetime.now().hour
        self.pending: tuple[str, float] | None = None       # (kind of remark, when it goes stale)
        self._poll = 0.0

    # ---------- the diary ----------

    def _load(self) -> dict:
        today = datetime.now().date().isoformat()
        memory = {"met": today, "day": today, "throws": 0, "pets": 0, "chats": 0,
                  "throws_today": 0, "pets_today": 0, "last_chat": "", "said": []}
        if self.on:
            try:
                memory.update(json.loads(FILE.read_text(encoding="utf-8")).get(self.id, {}))
            except (OSError, ValueError, AttributeError):
                pass
        return memory

    def _save(self) -> None:
        if not self.on:
            return
        try:
            try:
                everyone = json.loads(FILE.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                everyone = {}
            everyone[self.id] = self.memory
            fresh = FILE.with_suffix(f".{os.getpid()}.tmp")      # swapped in whole: another mascot may be reading it
            fresh.write_text(json.dumps(everyone, indent=1) + "\n", encoding="utf-8")
            os.replace(fresh, FILE)
        except OSError as e:
            print(f"life: couldn't save his diary ({e})", flush=True)

    def _new_day(self) -> None:
        today = datetime.now().date().isoformat()
        if self.memory["day"] != today:
            self.memory.update(day=today, throws_today=0, pets_today=0)

    def note(self, what: str, text: str = "") -> int:
        """Something happened to him: "throw", "pet", "touch" or "chat" (with what you said).
        Returns how many times that has happened today."""
        self.last_touch = time.monotonic()
        if self.on:
            self.memory = self._load()       # there may be two of him, with one diary
        self._new_day()
        if what == "touch":
            return 0
        if what == "chat":
            self.memory["chats"] += 1
            self.memory["last_chat"] = datetime.now().isoformat(timespec="seconds")
            self.memory["said"] = (self.memory["said"] + [[self.memory["last_chat"], text[:140]]])[-8:]
            self._save()
            return self.memory["chats"]
        self.memory[what + "s"] += 1
        self.memory[what + "s_today"] += 1
        self._save()
        return self.memory[what + "s_today"]

    # ---------- noticing ----------

    def _want(self, kind: str, fresh_for: float = 25.0) -> None:
        if self.pending is None:
            self.pending = (kind, time.monotonic() + fresh_for)

    def step(self, dt: float, free: bool) -> tuple[str, bool] | None:
        """Call every frame. `free`: he's standing about with nothing to say. Returns
        (kind of remark, may he say it out loud) when it's the moment for one."""
        if not self.on:
            return None
        self._poll -= dt
        if self._poll <= 0:
            self._poll = 1.0
            self._look_around(1.0)
        if self.pending is None:
            return None
        kind, stale = self.pending
        now = time.monotonic()
        if now > stale:
            self.pending = None
        elif free and now - self.last_remark > REMARK_GAP and now - self.last_line > 15:
            self.pending = None
            self.last_remark = self.last_line = now
            return kind, not self.full           # something fills the screen: a bubble, but no voice
        return None

    def spoke(self) -> None:
        """He said something by himself (small talk too), so the next remark waits a moment."""
        self.last_line = time.monotonic()

    def _look_around(self, step: float) -> None:
        now = time.monotonic()
        idle = desk.idle_seconds()
        if idle > AWAY_AFTER:
            self.away = True
        elif self.away and idle < 5:
            self.away = False
            self.last_touch = now
            self._want("back", 40)
        exe, title, full = desk.front_app() if config.NOTICE_APPS else ("", "", False)
        if exe:                                  # "" = he's in front himself, or nothing is: no change
            kind, name = spot(exe, title)
            if kind != self.kind:
                self.kind, self.name, self.front_for, self.noticed = kind, name, 0.0, False
            self.full = full
        self.front_for += step
        if not self.noticed and self.front_for >= 5:         # it stayed in front: not just passing through
            self.noticed = True
            if self.kind and not self.away and now - self.said_about.get(self.kind, -1e9) > SAME_APP_GAP:
                self.said_about[self.kind] = now
                self._want("app:" + self.kind)
        # A game counts as "being played" until it's been out of sight for a minute.
        if self.kind in GAMES:
            if self.kind != self.game:
                self.game, self.game_t, self.marathons, self.game_name = self.kind, 0.0, 0, self.name
            self.game_t += step
            self.game_gone = 0.0
            if self.game_t > 7200 * (self.marathons + 1):
                self.marathons += 1
                self._want("marathon", 600)
        elif self.game:
            self.game_gone += step
            if self.game_gone > 60:
                if self.game_t > 600:
                    self.game_ended = now
                    self._want("after:" + self.game, 90)
                else:
                    self.game_name = ""
                self.game, self.game_t = "", 0.0
        if self.away or self.full or self.kind in GAMES:
            return                               # you're not here, or you're busy: no nagging
        hour = datetime.now().hour
        if hour != self.hour:
            self.hour = hour
            if hour == 0:
                self._want("midnight", 300)
        if 1 <= hour <= 4 and now - self.last["late"] > 50 * 60 and now - self.last_remark > 600:
            self.last["late"] = now
            self._want("late", 120)
        elif now - self.last_touch > 25 * 60 and now - self.last["neglect"] > 45 * 60 and idle < 120:
            self.last["neglect"] = now
            self._want("neglect", 120)

    # ---------- for Claude ----------

    def context(self, question: str = "") -> str:
        """One line about this moment, to go with a question. "" when there's nothing worth
        saying, or it's switched off."""
        if not self.on:
            return ""
        self._new_day()
        now, clock = datetime.now(), time.monotonic()
        m = self.memory
        bits = []
        if self.name and self.kind not in ("claude", "browser", "files"):
            bits.append(f"the user has {self.name} open in front")
        if self.game_name and not self.game and clock - self.game_ended < 1800 and self.game_ended:
            bits.append(f"they stopped playing {self.game_name} {_ago(clock - self.game_ended)}")
        if m["throws_today"]:
            bits.append(f"they have thrown you {m['throws_today']} time{'s' * (m['throws_today'] != 1)} today")
        if m["pets_today"]:
            bits.append(f"they have petted you {m['pets_today']} time{'s' * (m['pets_today'] != 1)} today")
        days = (now.date() - datetime.fromisoformat(m["met"]).date()).days
        if days >= 1:
            bits.append(f"you've lived on their screen for {days} day{'s' * (days != 1)}")
        earlier = []
        for when, text in m["said"][:-1][-3:]:      # the newest one is this very question
            gap = (now - datetime.fromisoformat(when)).total_seconds()
            if gap > 600 and text:
                earlier.append(f'"{text}" ({_ago(gap)})')
        if earlier:
            bits.append("earlier they said to you: " + "; ".join(earlier))
        # One thing at most. Given everything, he recites the lot in every reply ("it's 2 am,
        # you've thrown me five times, you just lost..."), and given the time he can't leave it
        # alone. So the clock goes along only when you ask about it, or sometimes in the small hours.
        pick = random.sample(bits, 1) if bits and random.random() < 0.8 else []
        if _ASKS_TIME.search(question) or (now.hour < 5 and random.random() < 0.35):
            pick.insert(0, f"it's {now:%H:%M} on {now:%A}")
        return "\n\n[What you've noticed, as background: " + "; ".join(pick) + ".]" if pick else ""
