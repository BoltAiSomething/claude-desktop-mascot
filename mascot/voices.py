"""The list of voices he can use, and which one is picked.

Each character has his own voice. What you pick in the menu is saved in voice.json
(next to the README) and wins over the defaults in characters.py.
"""
from __future__ import annotations

import json

from . import cast, config

SAVED = config.REPO / "voice.json"
SAMPLE = f"Hi {config.YOUR_NAME or 'there'}! This is my voice. So, what are we building today?"

# Invented from a description, played on the graphics card by studio.py. See cast.py.
STUDIO = cast.recorded() if config.STUDIO_PYTHON.exists() else []

# The order matters: a voice's place in this list is its number inside the Kokoro model.
KOKORO = ("af_alloy af_aoede af_bella af_heart af_jessica af_kore af_nicole af_nova af_river af_sarah af_sky "
          "am_adam am_echo am_eric am_fenrir am_liam am_michael am_onyx am_puck am_santa "
          "bf_alice bf_emma bf_isabella bf_lily bm_daniel bm_fable bm_george bm_lewis "
          "ef_dora em_alex ff_siwis hf_alpha hf_beta hm_omega hm_psi if_sara im_nicola "
          "jf_alpha jf_gongitsune jf_nezumi jf_tebukuro jm_kumo pf_dora pm_alex pm_santa "
          "zf_xiaobei zf_xiaoni zf_xiaoxiao zf_xiaoyi zm_yunjian zm_yunxi zm_yunxia zm_yunyang em_santa").split()

# The first letter is the language the voice was trained on, the second is f or m. The
# non-English voices can speak English too: they just bring an accent.
_ACCENTS = {"a": "American", "b": "British", "e": "Spanish", "f": "French", "h": "Hindi",
            "i": "Italian", "j": "Japanese", "p": "Portuguese", "z": "Chinese"}
WINDOWS = ["Microsoft David Desktop", "Microsoft Zira Desktop"]

PITCHES = [("Normal", 1.0), ("A little small", 1.15), ("Small", 1.3), ("Tiny", 1.45)]


def label(voice: str) -> str:
    """af_heart -> "Heart", jf_alpha -> "Alpha (Japanese)"."""
    if voice in cast.CAST:
        return cast.CAST[voice][1]
    if voice in WINDOWS:
        return voice.replace("Microsoft ", "").replace(" Desktop", "") + " (Windows)"
    name = voice[3:].title()
    return name if voice[0] in "ab" else f"{name} ({_ACCENTS[voice[0]]} {'woman' if voice[1] == 'f' else 'man'})"


def groups() -> list[tuple[str, list[str]]]:
    """The voices sorted into menu groups."""
    pick = lambda prefix: [v for v in KOKORO if v.startswith(prefix)]
    studio = [(g, [v for v in STUDIO if cast.CAST[v][0] == g]) for g in (cast.HUMAN, cast.SILLY)]
    return [(g, names) for g, names in studio if names] + [
            ("American women", pick("af")), ("American men", pick("am")),
            ("British women", pick("bf")), ("British men", pick("bm")),
            ("More accents", [v for v in KOKORO if v[0] not in "ab"]),
            ("Old Windows voices", WINDOWS)]


class Choice:
    """The picked voice and pitch, remembered separately for each character."""

    def __init__(self) -> None:
        self.who, self.voice, self.pitch = "claude", config.VOICE, config.VOICE_PITCH
        self._saved: dict = {}
        self._read()
        self.use("claude", config.VOICE, config.VOICE_PITCH)

    def _read(self) -> None:
        try:
            saved = json.loads(SAVED.read_text(encoding="utf-8"))
            # Before there were characters, the file held just Chibi Claude's voice.
            self._saved = {"claude": saved} if "voice" in saved else dict(saved)
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError) as e:
            print(f"voice.json can't be read, so I'm using the defaults ({e})", flush=True)

    def use(self, who: str, voice: str, pitch: float) -> None:
        """Switch to this character's voice: the one picked for him, or else these defaults."""
        saved = self._saved.get(who)
        saved = saved if isinstance(saved, dict) else {}
        known = STUDIO + KOKORO + WINDOWS
        self.who = who
        self.voice = next((v for v in (saved.get("voice"), voice, config.VOICE) if v in known), KOKORO[0])
        try:
            self.pitch = min(2.0, max(0.5, float(saved.get("pitch", pitch))))
        except (TypeError, ValueError):
            self.pitch = pitch

    def save(self) -> None:
        self._read()                 # another mascot may have picked a voice since
        self._saved[self.who] = {"voice": self.voice, "pitch": self.pitch}
        SAVED.write_text(json.dumps(self._saved, indent=2) + "\n", encoding="utf-8")


choice = Choice()
