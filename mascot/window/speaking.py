"""Saying something: the bubble, his voice, his moving mouth, and remarks of his own."""
from __future__ import annotations

import re

from ..sounds import mixer
from .sizes import TYPE_SPEED, _clamp

_MOUTHS = {"a": (1.0, 0.1), "e": (0.8, 0.7), "i": (0.6, 0.9), "y": (0.6, 0.9), "o": (0.9, -0.8),
           "u": (0.55, -1.0), "w": (0.5, -1.0), "q": (0.5, -1.0), "m": (0.0, 0.0), "b": (0.0, 0.0),
           "p": (0.0, 0.0), "f": (0.25, 0.3), "v": (0.25, 0.3)}


def _mouth_shape(ch: str) -> tuple[float, float]:
    """The mouth a letter is said with: (how open, 0..1; how wide, from -1 "oo" to 1 "ee").
    Lips meet for m, b and p, go round for o and u, and stretch wide for e and i."""
    c = ch.lower()
    if c in _MOUTHS:
        return _MOUTHS[c]
    return (0.45, 0.25) if c.isalpha() else (0.12, 0.0)


class Speaking:
    def say(self, text: str, duration: float | None = None, keep: bool = False) -> None:
        """Show a speech bubble. The letters type in while his mouth moves. With a duration
        (seconds of recorded voice), the typing is paced to finish with the voice. keep=True
        leaves the bubble up until something else takes it down."""
        if not duration and self.clip is not None and not self.chat:
            self.voice.stop()             # he was saying a remark out loud: this takes its place
            self.clip = None
        self.text = text
        self.shown = 0.0
        if duration:
            self.type_speed = max(8.0, len(text) / max(0.5, duration * 0.92))
        else:
            self.type_speed = TYPE_SPEED
        self.hold = 99.0 if keep else 1.6 + 0.05 * len(text)
        self.bubble_alpha = 1.0
        self.pop.value = 0.4
        self.pop.velocity = 0.0

    def remark(self, text: str, aloud: bool = True) -> None:
        """Something he says off his own bat (not an answer): a bubble, and his voice if he's
        allowed. A mood at the front, like "[excited]", is acted out. Making the voice takes a
        second or two, so the bubble waits for it and they start together."""
        tag = re.match(r"\[(\w+)\]\s*", text)
        mood, text = (tag.group(1), text[tag.end():]) if tag else ("", text)
        self.life.spoke()
        if not (aloud and self.talk_aloud and mixer.volume > 0 and not self.test_mode):
            self._remark_now(text, mood, None)
            return
        self.job_n += 1
        self.aside = {"job": self.job_n, "text": text, "mood": mood, "t": self.t}
        self.voice.prepare(self.job_n, text, False)

    def _remark_now(self, text: str, mood: str, clip) -> None:
        if self.chat or self.mode in ("drag", "fall"):
            return                        # something else came up while his voice was being made
        self.say(text, duration=clip.duration if clip else None)
        if clip is not None:
            self.clip, self.clip_t = clip, 0.0
            self.voice.play(clip)
        if mood:
            self.mood, self.aside_on = mood, True
            self._act_out(mood)

    def _notice(self, dt: float) -> None:
        """Lets him remark on what he's noticed (life.py), when he's free to."""
        free = (self.wander and self.mode == "idle" and not self.text and not self.chat and not self.live
                and not self.entering and self.dizzy_t <= 0 and not self.rig.busy() and self.aside is None)
        if free and self.life.pending and self._others_talk():
            free = False                          # he waits his turn, and may well answer the other one
        said = self.life.step(dt, free)
        if self.aside_on and (not self.text or self.chat):   # the remark is over: so is its mood
            self.aside_on = False
            if not self.chat:
                self.mood = ""
        if not said or not self.who.has(said[0]):
            return
        kind, aloud = said
        if self.asleep:
            if kind != "back":
                return
            self._wake(quiet=True)                # you're back: that's worth waking up for
        self.remark(self.who.line(kind), aloud)

    def _voice_playing(self) -> bool:
        return self.clip is not None and self.clip_t < self.clip.duration

    def _speech(self, dt: float) -> None:
        """Types the bubble's letters in, moves his mouth, and fades the bubble when it's done."""
        target, wide = 0.0, 0.0
        if self.clip is not None:
            self.clip_t += dt
            heard = mixer.since("voice")                    # the speakers' own clock, when they have started
            if heard is not None and heard < self.clip_t + 0.5:
                self.clip_t = heard
            if self._voice_playing():
                # The sound takes a moment to reach the speakers. His mouth runs on the time you
                # hear, and a touch ahead of it: lips move just before the sound comes out.
                heard = self.clip_t - mixer.latency + 0.07
                target = min(1.0, 1.2 * self.clip.mouth_at(heard))   # loudness opens his mouth...
                if self.text:                               # ...and the letter being said shapes it
                    at = int(_clamp(heard / self.clip.duration, 0.0, 0.999) * len(self.text))
                    opens, wide = _mouth_shape(self.text[at])
                    target *= 0.55 + 0.45 * opens
        if self.text:
            if self.shown < len(self.text):
                self.shown = min(len(self.text), self.shown + dt * self.type_speed)
                if self.clip is None:                       # no voice: mouth the letters as they appear
                    opens, wide = _mouth_shape(self.text[min(len(self.text) - 1, int(self.shown))])
                    target = 0.6 * opens
            elif not self._voice_playing():
                self.hold -= dt
                if self.hold <= 0:
                    self.bubble_alpha -= dt * 4
                    if self.bubble_alpha <= 0:
                        self.text = ""
                        self.bubble_alpha = 0.0
        # His jaw is a weight on a spring: it starts moving gently, swings open fast and eases
        # shut slower. (Sliding straight to the new place each frame is what made it look like a
        # flapping hinge.) The spring lags a few hundredths of a second, hence the head start above.
        rate = 40.0 if target > self.mouth else 22.0
        steps = int(dt / 0.004) + 1
        for _ in range(steps):
            self.mouth_v += (rate * rate * (target - self.mouth) - 2 * rate * self.mouth_v) * dt / steps
            self.mouth += self.mouth_v * dt / steps
        if not 0.0 <= self.mouth <= 1.0:
            self.mouth, self.mouth_v = _clamp(self.mouth, 0.0, 1.0), 0.0
        self.mouth_wide += (wide - self.mouth_wide) * min(1.0, dt * 12)
