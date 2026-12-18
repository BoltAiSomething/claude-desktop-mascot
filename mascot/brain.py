"""His brain: sends what you said to Claude Code and brings the answer back, piece by piece.

He runs Claude Code "headless" (claude -p): no window. With stream-json output it
prints one line of JSON for every small thing that happens: a few more words of
the answer, "I'm searching the web for X", and a final result. We read those
lines as they arrive, cut the words into sentences, and pass each sentence on
at once, so he starts talking before the whole answer exists.

Each conversation is one chat in the character's folder (for example "Chibi Claude"), whose
CLAUDE.md is his personality. A follow-up question continues the same chat (--resume). When
the conversation ends, a claude://resume link opens it in the Claude app.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .characters import CHARACTERS, CLAUDE, Character
from .voice import speakable
from .voices import STUDIO, choice
from . import config

MOODS = {mood for c in CHARACTERS.values() for mood in c.moods}

# Added to the system prompt only for mascot questions, not when you type in the app later.
SPOKEN = (
    "{user} said this out loud to the desktop mascot, and speech-to-text wrote it down. Your reply "
    "appears in a small speech bubble, one sentence at a time, and is read aloud by a text-to-speech "
    "voice. So answer in two to four short sentences of plain spoken English, with no markdown, "
    "lists, headings, code, emoji, asterisks, links or list of sources, even after a web search. "
    "If a full answer would be long, give the short version and say there's more. "
    "Make the first sentence a tiny one of one to five words: the answer itself, a verdict or a "
    "reaction, in character. The voice can start on it at once. Never repeat the question back, "
    "and never open with a filler like Ah, Oh, Well, Sure or Great question. "
    "You are a character with opinions, not an assistant. Put the punchline last and stop there. "
    "Never end by offering more help, listing choices, or asking what they want next: if they "
    "want more, they'll ask. Most replies should not end in a question. No advice they didn't ask "
    "for, no check-in questions, no summing up. "
    "The message may end with a note in square brackets about what the mascot has noticed (the "
    "time, something on their screen or something from earlier). It's background so you know "
    "what's going on, like anyone who had been sitting there. Most replies don't mention it at "
    "all. Now and then, work one detail into the joke. Never list it, never use more than one "
    "detail, and don't bring up the time or their sleep unless it's the small hours, and then only "
    "once in a conversation. "
    "Begin every reply with exactly one mood tag in square brackets, chosen from {moods}: the mascot "
    "acts it out. Pick the one that honestly fits. Don't mention the tag or these rules. "
    "The web search tool asks for a list of sources. Nobody wants one here, so leave it out "
    "and say nothing about it. "
    "If the message says a screenshot was taken, read that image file first. {character}"
    "For this reply these rules override any instructions about explanations, recaps, insight "
    "boxes or teaching."
)
# Hooks off (your Claude Code hooks don't fire for mascot chats) and the plain output style (no Insight boxes).
SETTINGS = json.dumps({"disableAllHooks": True, "outputStyle": "default"})
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_END = re.compile(r"[.!?…][\"')\]*_]*\s+|\n+")          # where a sentence can end
_PAUSE = re.compile(r"[,;:]\s+|\s+[—–]\s+")              # where a long sentence can pause
_TAG = re.compile(r"\s*\[([a-zA-Z]+)\]\s*")
_SOURCES = re.compile(r"(^|\n)\W*(sources?|references)\W*:", re.I)   # on a line of its own


# A mood he wasn't offered, and the nearest one he might have.
_NEAREST = {"angry": "annoyed", "mad": "annoyed", "furious": "annoyed", "grumpy": "annoyed", "outraged": "annoyed",
            "scared": "surprised", "shocked": "surprised", "confused": "thinking", "curious": "thinking",
            "tired": "sleepy", "bored": "sleepy", "delighted": "happy", "wicked": "evil", "scheming": "evil"}


class Reply:
    """Turns the answer, as it trickles in, into a mood and whole sentences."""

    def __init__(self, moods: tuple[str, ...] = ()) -> None:
        self.moods = set(moods) or MOODS
        self.buf = ""
        self.stopped = False       # True once a "Sources:" list starts: nothing after it is spoken
        self.said: list[str] = []

    def feed(self, text: str, final: bool = False) -> list[tuple[str, str]]:
        """Add more text. Returns events: ("mood", name) and ("sentence", text)."""
        events: list[tuple[str, str]] = []
        if self.stopped:
            return events
        self.buf += text
        while True:
            head = self.buf.lstrip()
            if head.startswith("[") and "]" not in head and len(head) < 24 and not final:
                break                              # half a mood tag: wait for the rest
            tag = _TAG.match(self.buf)
            word = tag.group(1).lower() if tag else ""
            if tag and (word in MOODS or (not self.said and (word in _NEAREST or len(word) <= 12))):
                # A tag at the very start is always a mood, even one he made up ("[angry]"):
                # it's never said out loud. He gets the nearest mood his body can do.
                near = _NEAREST.get(word, "")
                mood = next((m for m in (word, near, "surprised" if near == "annoyed" else "") if m in self.moods), "")
                if mood:
                    events.append(("mood", mood))
                self.buf = self.buf[tag.end():]
                continue
            sources = _SOURCES.search(self.buf)
            if sources:                            # say what came before the list, then stop
                self.buf = self.buf[:sources.start()]
                self.stopped = final = True
            # Short bits are joined to the next sentence, except the opener: he says that at
            # once, which hides the time it takes to make the next one. (4 skips "Mr." and "Dr.")
            shortest = 18 if self.said else 4
            cut = next((m.end() for m in _END.finditer(self.buf) if m.start() >= shortest), None)
            # A long sentence is cut where you'd take a breath, so its sound is ready sooner
            # and it fits his bubble. Both halves must be long enough to sound natural. The studio
            # voices are quick, so once he's talking they get longer pieces, which sound better.
            end = cut or len(self.buf)
            if end > (150 if len(self.said) > 1 and choice.voice in STUDIO else 70):
                cut = next((m.end() for m in _PAUSE.finditer(self.buf, 0, end)
                            if m.start() >= 30 and end - m.end() >= 25), cut)
            if cut is None:
                if not final:
                    break
                cut = len(self.buf)
            sentence = speakable(self.buf[:cut]).lstrip("-• ").strip()
            self.buf = self.buf[cut:]
            if sentence:
                self.said.append(sentence)
                events.append(("sentence", sentence))
            if not self.buf:
                break
        return events


def find_claude() -> str | None:
    """Where the claude command is: on PATH, or where winget puts it."""
    found = shutil.which("claude")
    if found:
        return found
    for path in (os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links\claude.exe"),
                 os.path.expanduser(r"~\.local\bin\claude.exe")):
        if os.path.exists(path):
            return path
    return None


def _explain(message: str) -> str:
    """Turn a Claude Code error into something short he can say."""
    low = message.lower()
    if any(w in low for w in ("authenticat", "log in", "login", "sign in", "oauth", "credential")):
        return "I can't reach Claude yet. Please sign me in: run claude auth login in a terminal."
    if "limit" in low:
        return "I've hit the usage limit for now. Try me again a bit later!"
    first = message.strip().splitlines()[0] if message.strip() else "no answer came back"
    return "Hmm, that didn't work: " + first[:120]


def _spoken(who: Character) -> str:
    user = f"The user, {config.YOUR_NAME}," if config.YOUR_NAME else "The user"
    return (SPOKEN.replace("{moods}", ", ".join(f"[{m}]" for m in who.moods)).replace("{character}", who.prompt)
            .replace("{user}", user))


def stream(text: str, session_id: str = "", image: Path | None = None, on_start=None, who: Character = CLAUDE):
    """Ask Claude Code and yield what happens, as it happens:
        ("mood", name)   ("sentence", text)   ("tool", name, what)
        ("done", session id, whole answer)   or   ("error", message)
    Slow (seconds): don't call it on the window's thread."""
    exe = find_claude()
    if exe is None:
        yield ("error", "I can't find Claude Code. Install it with: winget install Anthropic.ClaudeCode")
        return
    who.folder.mkdir(parents=True, exist_ok=True)
    tools = "WebSearch,WebFetch"       # he may look things up; no commands, no file edits
    allowed = tools
    if image is not None:              # ...and read the one folder his screenshots go in
        tools += ",Read"
        allowed += ",Read(./shots/**)"
        text += (f"\n\n[The mascot just took a screenshot of the user's screen: shots/{image.name} "
                 "Read that file to see it.]")
    # If the mascot was started from inside a Claude chat, don't let Claude Code borrow that
    # chat's connection: drop every CLAUDE... and ANTHROPIC... variable.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("CLAUDE", "ANTHROPIC"))}
    cmd = [exe, "-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
           "--model", config.CLAUDE_MODEL, "--append-system-prompt", _spoken(who), "--settings", SETTINGS,
           "--strict-mcp-config", "--allowedTools", allowed, "--tools", tools]
    if UUID.fullmatch(session_id):
        cmd += ["--resume", session_id]
    proc = subprocess.Popen(cmd, cwd=who.folder, env=env, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
    if on_start:
        on_start(proc)
    watchdog = threading.Timer(240, proc.kill)      # never wait more than 4 minutes
    watchdog.start()
    reply = Reply(who.moods)
    other: list[str] = []          # lines that weren't JSON (error messages)
    seen_tools: set[str] = set()
    had_deltas = False
    finished = False
    try:
        proc.stdin.write(text)
        proc.stdin.close()
        for line in proc.stdout:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                other.append(line.strip())
                continue
            kind = d.get("type")
            if kind == "stream_event":
                ev = d.get("event", {})
                if ev.get("type") == "content_block_delta" and ev.get("delta", {}).get("type") == "text_delta":
                    had_deltas = True
                    yield from reply.feed(ev["delta"].get("text", ""))
                elif ev.get("type") == "content_block_start" and ev.get("content_block", {}).get("type") == "tool_use":
                    yield ("tool", ev["content_block"].get("name", ""), "")
            elif kind == "assistant":
                for block in d.get("message", {}).get("content", []):
                    if block.get("type") == "tool_use" and block.get("id") not in seen_tools:
                        seen_tools.add(block.get("id"))
                        inp = block.get("input") or {}
                        what = inp.get("query") or inp.get("url") or Path(str(inp.get("file_path", ""))).name
                        yield ("tool", block.get("name", ""), str(what or ""))
                    elif block.get("type") == "text":
                        if not had_deltas:             # no word-by-word stream: take the whole block
                            yield from reply.feed(block.get("text", ""))
                        yield from reply.feed("\n")    # a block's end also ends its last sentence
                        had_deltas = False
            elif kind == "result":
                finished = True
                answer = str(d.get("result") or "")
                if d.get("is_error"):
                    yield ("error", _explain(answer or "\n".join(other)))
                    return
                if not reply.said and not reply.buf:
                    yield from reply.feed(answer)
                yield from reply.feed("", final=True)
                yield ("done", str(d.get("session_id") or ""), " ".join(reply.said))
                return
    except OSError as e:
        other.append(str(e))
    finally:
        watchdog.cancel()
        if proc.poll() is None:
            proc.kill()
    if not finished:
        yield ("error", _explain("\n".join(other)))


def open_in_app(session_id: str) -> None:
    """Show this chat in the Claude app (it imports chats that Claude Code ran outside the app)."""
    if UUID.fullmatch(session_id):
        os.startfile(f"claude://resume?session={session_id}")


class Brain(QObject):
    """Runs stream() on a background thread and reports back with signals."""

    mood = Signal(str)
    sentence = Signal(str)
    tool = Signal(str, str)       # tool name, what it's looking for
    done = Signal(str, str)       # session id, the whole answer
    failed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.who = CLAUDE
        self._job = 0
        self._proc: subprocess.Popen | None = None

    def ask(self, text: str, session_id: str = "", image: Path | None = None) -> None:
        self._job += 1
        threading.Thread(target=self._run, args=(text, session_id, image, self._job), daemon=True).start()

    def cancel(self) -> None:
        """Stop thinking about the current question."""
        self._job += 1
        proc, self._proc = self._proc, None
        if proc is not None and proc.poll() is None:
            proc.kill()

    def _run(self, text: str, session_id: str, image: Path | None, job: int) -> None:
        def started(proc: subprocess.Popen) -> None:
            if job == self._job:
                self._proc = proc
            else:
                proc.kill()

        for event in stream(text, session_id, image, started, self.who):
            if job != self._job:
                return
            self._emit(event)

    def _emit(self, event: tuple) -> None:
        kind = event[0]
        if kind == "mood":
            self.mood.emit(event[1])
        elif kind == "sentence":
            self.sentence.emit(event[1])
        elif kind == "tool":
            self.tool.emit(event[1], event[2])
        elif kind == "done":
            self.done.emit(event[1], event[2])
        elif kind == "error":
            self.failed.emit(event[1])
