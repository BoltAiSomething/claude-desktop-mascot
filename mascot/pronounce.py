"""Spelling to sounds, in the alphabet Kokoro was trained on.

Kokoro reads phonemes (sounds), not letters: "server" is sˈɜɹvəɹ. sherpa-onnx can look
words up in a list, but it silently skips any word that isn't on it, including numbers
and names ("Your server has 3 players" came out as "your server has players").
So we ask espeak-ng instead, which can sound out anything: numbers, money, made-up names.

espeak-ng comes inside the piper-tts package. Importing that package needs onnxruntime,
which has no Python 3.15 build yet, so we load only its espeak file.
"""
from __future__ import annotations

import importlib.util
import re
import unicodedata
from pathlib import Path

# espeak-ng and Kokoro write some sounds differently. Longer ones first.
_BOTH = [("aɪ", "I"), ("aʊ", "W"), ("eɪ", "A"), ("ɔɪ", "Y"), ("dʒ", "ʤ"), ("tʃ", "ʧ"),
         ("ʔn̩", "tᵊn"), ("n̩", "ᵊn"), ("l̩", "ᵊl"), ("əl", "ᵊl"), ("ʔ", "t"), ("ɐ", "ə"),
         ("r", "ɹ"), ("x", "k"), ("ç", "k"), ("ɬ", "l"), ("ʲ", ""), ("̃", ""), ("̩", "")]
_US = [("oʊ", "O"), ("ɜːɹ", "ɜɹ"), ("ɜː", "ɜɹ"), ("ɚ", "əɹ"), ("ɪə", "iə"), ("ɹɹ", "ɹ"), ("ː", "")]
_GB = [("əʊ", "Q"), ("eə", "ɛː"), ("iə", "ɪə"), ("ɚ", "ə"), ("ɾ", "t"), ("ᵻ", "ɪ"), ("æ", "a")]

# Names espeak-ng gets wrong: write them the way they sound.
SAY_AS = {
    r"\bGitHub\b": "git hub",
}


def _money(m: re.Match) -> str:
    """$4.50 -> 4 dollars and 50 cents (espeak-ng says "dollar four point five zero")."""
    whole, cents, big = m[1], m[2], m[3]
    if big:                                             # $2.5 million -> 2.5 million dollars
        return f"{whole}{'.' + cents if cents else ''} {big} dollars"
    text = f"{whole} dollar{'' if whole == '1' else 's'}"
    if cents and int(cents):
        text += f" and {int(cents)} cent{'' if int(cents) == 1 else 's'}"
    return text


class Pronouncer:
    def __init__(self) -> None:
        spec = importlib.util.find_spec("piper_tts")      # finds the folder without running it
        if spec is None or not spec.submodule_search_locations:
            raise RuntimeError("piper-tts isn't installed (see INSTALL.md)")
        folder = Path(spec.submodule_search_locations[0])
        spec = importlib.util.spec_from_file_location("espeakbridge", folder / "espeakbridge.pyd")
        self._espeak = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self._espeak)
        self._espeak.initialize(str(folder / "espeak-ng-data"))

    def sounds(self, text: str, british: bool = False) -> str:
        for pattern, spoken in SAY_AS.items():
            text = re.sub(pattern, spoken, text, flags=re.I)
        text = re.sub(r"\$(\d[\d,]*)(?:\.(\d+))?(?:\s*(million|billion|trillion|thousand))?", _money, text)
        self._espeak.set_voice("en-gb-x-rp" if british else "en-us")
        out = []
        for phonemes, end, _ in self._espeak.get_phonemes(text):
            phonemes = re.sub(r"\([^)]+\)", "", phonemes)     # "(fr)" marks: a foreign word
            out.append(to_kokoro(phonemes, british) + end)
        return " ".join(out)


def to_kokoro(phonemes: str, british: bool = False) -> str:
    phonemes = unicodedata.normalize("NFD", phonemes)
    for old, new in _BOTH + (_GB if british else _US):
        phonemes = phonemes.replace(old, new)
    if british:
        phonemes = re.sub(r"ɪ(?=\s|$)", "i", phonemes)        # the end of "ready"
    return phonemes
