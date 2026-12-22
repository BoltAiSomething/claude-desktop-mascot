"""A conversation, step by step: he listens, asks Claude, says the answer, listens again.

self.chat says which step: "" | listen | think | speak."""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication

from .. import brain, config
from ..sounds import mixer
from .sizes import MID_X

# Saying one of these makes him take a look at the screen.
LOOK_WORDS = re.compile(r"\b(my|the|this) (screen|monitor|display)\b|\blook at this\b|\bwhat am i looking at\b"
                        r"|\b(can|do) you see (this|that|it|my)\b|\bwhat('s| is) on screen\b", re.I)

# In live mode, saying just one of these ends the conversation.
BYE_WORDS = re.compile(r"^\W*(ok(ay)?\W+)?(thanks?( you)?\W+)?(good ?bye|bye( bye)?|that'?s all|that is all|"
                       r"stop listening|we'?re done|i'?m done|never ?mind|see you( later)?|end live mode)"
                       r"(\W+(chibi|claude|buddy))?\W*$", re.I)
# Saying one of these to him starts live mode.
LIVE_WORDS = re.compile(r"\b(live (mode|conversation|chat)|conversation mode|let'?s (chat|talk)|"
                        r"keep listening|stay with me)\b", re.I)


class Talking:
    def start_listening(self, follow_up: bool = False, look: bool = False) -> None:
        """Show the mic and the glow, and start hearing what you say."""
        if self.chat == "listen":
            return
        if self.chat:
            self._stop_answer()       # clicking while he talks stops him and listens again
        elif self.clip is not None:
            self.voice.stop()         # he was saying a remark of his own: hush, and listen
            self.clip = None
        self.aside = None
        self.life.note("touch")
        self._wake(quiet=True)
        self._voice_back()            # it loads while you talk
        self.chat = "listen"
        self.chat_t = 0.0
        self.heard = ""
        self.follow_up = follow_up
        self.look_next = look
        if not follow_up:
            self.text = ""
            self.bubble_alpha = 0.0
        self.walk_target = self.x_pos
        if self.mode == "walk":
            self.mode = "idle"
        self.mic_pop.value = 0.0
        self.mic_pop.target = 1.0
        self.squash.velocity += 2.5
        self._sparkles(MID_X + 64, self._head_y(), 2)
        self.glow.fade_in(self.screen().geometry(), self.x_pos + MID_X, 0.6 if follow_up else 1.0)
        self.raise_()                 # keep him in front of the glow
        if not (self.live and follow_up):         # live mode doesn't beep on every turn
            mixer.sfx("listen")
        QTimer.singleShot(230, self._open_ears)   # after the beep, so the mic doesn't hear it

    def _open_ears(self) -> None:
        if self.chat == "listen" and not self.ears.listening:
            wait = config.LIVE_QUIET_END if self.live else config.FOLLOW_UP_WAIT if self.follow_up else None
            self.ears.start(wait)

    def stop_listening(self) -> None:
        """You're done talking (clicked him again)."""
        if self.chat == "listen":
            self.ears.stop()

    def _stop_answer(self) -> None:
        """Stop thinking and speaking right now. The conversation itself stays open."""
        self.ears.cancel()
        self.brain.cancel()
        self.brain_busy = False
        self.voice.forget(self.job_n + 1)
        self.voice.stop()
        self.queue.clear()
        self.glow.fade_out()
        self.mic_pop.target = 0.0
        self.cloud.target = 0.0
        self.paw.target = 0.0
        self.caption = ""
        self.chat = ""
        self.mood = ""
        self.clip = None
        if self.text:
            self.shown = len(self.text)
            self.hold = 0.0

    def cancel_chat(self) -> None:
        self._stop_answer()
        self.live = self.calibrating = False
        self._end_conversation()

    def _end_conversation(self) -> None:
        """Close the chat. Its record opens in the Claude app, where you can keep typing."""
        if self.session_id and self.open_in_app:
            brain.open_in_app(self.session_id)
        if self.session_id:
            print(f"conversation over: {self.session_id}", flush=True)
        self.session_id = ""

    def _on_hotkey(self) -> None:
        if self.chat == "listen":
            self.stop_listening()
        else:
            self.start_listening()

    def _on_level(self, level: float) -> None:
        self.mic_target = level

    def _on_partial(self, text: str) -> None:
        if self.chat == "listen":
            if not self.heard:
                self.text = ""        # you started talking: his last bubble goes
            self.heard = text

    def _on_heard(self, text: str) -> None:
        """You stopped talking. Send it to Claude and start thinking."""
        if self.chat != "listen":
            return
        self.mic_pop.target = 0.0
        self.mic_target = 0.0
        text = text.strip()
        if not text:
            self.glow.fade_out()
            self.chat = ""
            if self.live:
                self.end_live(self.who.line("live_quiet"))   # a long silence
            elif self.follow_up:
                self._end_conversation()      # you had nothing more to say
            else:
                self.say(self.who.line("not_heard"))
            return
        print(f"heard: {text}", flush=True)
        if self.live and BYE_WORDS.match(text):
            self.end_live()
            return
        if not self.live and len(text) < 60 and LIVE_WORDS.search(text):
            self.glow.fade_out()
            self.chat = ""
            self.start_live()
            return
        if not self.live:
            mixer.sfx("heard")
        self.heard = text
        self.text = ""
        self.brain_busy = False
        if self.rig.hears(self, text):        # a skin can answer some things itself, without Claude
            self.glow.fade_out()
            return
        look = config.LOOK_AT_SCREEN and (self.look_next or bool(LOOK_WORDS.search(text)))
        self.life.note("chat", text)
        text += self.life.context(text)       # what he's noticed rides along (never shown or spoken)
        self.chat = "think"
        self.chat_t = 0.0
        self.gap_t = 0.0
        self.cloud.value = 0.0
        self.cloud.target = 1.0
        self.paw.target = 1.0
        self.icon = "look" if look else "dots"
        self.caption = ""
        self.mood = ""
        self.mood_used = False
        self.brain_busy = True
        self.queue.clear()
        if look:
            self.glow.snap_off()              # so the glow isn't in the picture
            QTimer.singleShot(160, lambda: self._look_then_ask(text))
        else:
            self.brain.ask(text, self.session_id)
            if self.live:                     # the glow stays on, low, for the whole conversation
                self.glow.fade_in(self.screen().geometry(), self.x_pos + MID_X, 0.3)
            else:
                self.glow.fade_out()
        if self.live:
            self.mic_pop.target = 0.7         # the mic badge stays too: he's still listening for you
            QTimer.singleShot(350, self._watch_for_interrupt)

    def _look_then_ask(self, text: str) -> None:
        if self.chat != "think":
            return
        shot = self._grab_screen()
        self.flash_t = 0.45
        mixer.sfx("shutter")
        self.brain.ask(text, self.session_id, shot)

    def _grab_screen(self) -> Path:
        """Save a picture of the screen the mouse is on, for Claude to look at."""
        screen = QGuiApplication.screenAt(QCursor.pos()) or self.screen()
        pix = screen.grabWindow(0)
        if pix.width() > 2000:
            pix = pix.scaledToWidth(2000, Qt.SmoothTransformation)
        folder = self.who.folder / "shots"
        folder.mkdir(parents=True, exist_ok=True)
        for old in sorted(folder.glob("screen-*.jpg"))[:-4]:   # keep only the last few
            old.unlink(missing_ok=True)
        path = folder / f"screen-{datetime.now():%Y%m%d-%H%M%S}.jpg"
        pix.save(str(path), "JPG", 88)
        print(f"looked at the screen: {path.name} ({pix.width()}x{pix.height()})", flush=True)
        return path

    def _on_mood(self, mood: str) -> None:
        if self.chat in ("think", "speak") and not self.mood:
            self.mood = mood

    def _on_tool(self, name: str, what: str) -> None:
        """Claude Code started using a tool: show it in the thought cloud."""
        if self.chat not in ("think", "speak"):
            return
        icon = "look" if name == "Read" else "search"
        if icon == "search" and self.icon != "search":
            mixer.sfx("search")
        self.icon = icon
        if what and icon == "search":
            self.caption = what
            print(f"searching: {what}", flush=True)

    def _on_sentence(self, text: str, wait: bool = False) -> None:
        """One more sentence to say. If his voice is still loading (the studio voices need about
        20 seconds after he starts) he just shows the words, unless wait=True."""
        if self.chat not in ("think", "speak"):
            return
        self.job_n += 1
        self.queue.append({"job": self.job_n, "text": text, "clip": None, "ready": False})
        self.voice.prepare(self.job_n, text, wait)

    def announce(self, text: str) -> None:
        """Say something out loud that didn't come from Claude."""
        if self.chat not in ("think", "speak"):
            self.chat = "think"
            self.chat_t = self.gap_t = 0.0
            self.mood_used = True
            self.mood = ""
            self.text = ""
        self._on_sentence(text)

    def _on_voice(self, job: int, clip) -> None:
        if self.aside and self.aside["job"] == job:           # the voice for a remark of his own
            aside, self.aside = self.aside, None
            if self.t - aside["t"] < 9:
                self._remark_now(aside["text"], aside["mood"], clip)
            return
        for item in self.queue:
            if item["job"] == job:
                item["clip"] = clip
                item["ready"] = True

    def _on_done(self, session_id: str, answer: str) -> None:
        if not self.brain_busy:
            return
        self.brain_busy = False
        self.session_id = session_id or self.session_id
        print(f"answer [{self.mood or 'no mood'}]: {answer}", flush=True)

    def _on_trouble(self, message: str) -> None:
        """The mic, Whisper or Claude Code failed: stop, and say what went wrong."""
        print(f"trouble: {message}", flush=True)
        self._stop_answer()
        self.live = self.calibrating = False
        self.session_id = ""
        self._set_face("", 0)
        self.say(message)

    def _chat_step(self, dt: float) -> None:
        """While thinking or speaking: say the next sentence when it's ready, and notice the end."""
        if self.chat not in ("think", "speak"):
            return
        if self.text and (self.shown < len(self.text) or self._voice_playing()):
            self.gap_t = 0.0
            return                                    # mid-sentence
        if self.queue and self.queue[0]["ready"]:
            self._say_next()
            return
        self.gap_t += dt
        if self.brain_busy or self.queue:             # more is coming
            if self.chat == "speak" and self.gap_t > 0.8 and not self.queue:
                self.chat = "think"                   # a long wait (a web search): back to thinking
                self.chat_t = 0.0
                self.cloud.target = 1.0
                self.paw.target = 1.0
                self.hold = 0.0
        elif self.chat == "think" or self.gap_t > 0.5:
            self._end_turn()

    def _say_next(self) -> None:
        item = self.queue.pop(0)
        first = self.chat == "think"
        self.chat = "speak"
        self.chat_t = 0.0
        self.gap_t = 0.0
        self.cloud.target = 0.0
        self.paw.target = 0.0
        self.caption = ""
        self.icon = "dots"
        self.clip = item["clip"]
        self.clip_t = 0.0
        if self.calibrating:
            self.ears.start(watch_level=99.0)     # listen to himself: nothing is that loud
        if self.clip is not None:
            self.voice.play(self.clip)
        self.say(item["text"], duration=self.clip.duration if self.clip else None, keep=True)
        if first:
            mixer.sfx("pop")
            self.raise_()
        if not self.mood_used and self.mood:
            self.mood_used = True
            self._act_out(self.mood)

    def _end_turn(self) -> None:
        """He has finished answering."""
        self.chat = ""
        self.clip = None
        self.mood = ""
        self.cloud.target = 0.0
        self.paw.target = 0.0
        self.hold = 2.4                               # the last sentence lingers, then fades
        if self.live:
            if self.calibrating:              # he just said his opening line with the mic open
                self.calibrating = False
                echo = self.ears.watch_peak
                level = max(0.03, echo * 2.2)     # you must be clearly louder than his echo
                self.barge_level = level if config.INTERRUPT_BY_VOICE and level < 0.2 else None
                print(f"live: his voice reaches the mic at {echo:.3f}; talking over him is "
                      + (f"on (above {level:.3f})" if self.barge_level else "off (too much echo, or turned off)"),
                      flush=True)
            self.ears.cancel()                # close the watching mic; open the real one
            self.start_listening(follow_up=True)
        elif self.keep_listening and self.session_id:
            self.start_listening(follow_up=True)
        else:
            self._end_conversation()
