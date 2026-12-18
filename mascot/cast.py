"""The studio cast: voices invented from a written description by Qwen3-TTS.

Each one is (group, name, description, line). `studio.py design` turns the description into a
short recording of that person saying the line, saved in voices/<id>.flac. After that the
mascot speaks by copying that recording, so the voice stays the same from sentence to sentence.

To invent your own, see "Invent a voice" in docs/voices.md.
Plain data only: both Pythons (the mascot's and the voice engine's) read this file.
"""
from __future__ import annotations

from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "voices"

HUMAN, SILLY = "Natural people", "Cartoonish and silly"

CAST: dict[str, tuple[str, str, str, str]] = {
    # ---- natural people
    "june": (HUMAN, "June", "A woman in her late twenties with a warm, relaxed, slightly husky voice and an American accent. She talks like a close friend on a phone call: casual, unhurried, with natural little pauses and a smile you can hear.",
             "Okay, so, I looked into it, and honestly? It's way simpler than it sounds. Give me a second and I'll walk you through it."),
    "theo": (HUMAN, "Theo", "A man in his early thirties with a relaxed, friendly mid-range voice and an American accent. Conversational and a bit amused, like a podcast host chatting with a buddy. Natural rhythm, not an announcer.",
             "Right, so here's the thing. You could do it the hard way, but, I mean, why would you? Let me show you what I'd do."),
    "maeve": (HUMAN, "Maeve", "A woman in her thirties with a soft, lilting Irish accent. Gentle, warm and quietly funny, like someone telling a story by the fire.",
              "Ah, would you look at that, it worked the first time. I'm as surprised as you are, if I'm being honest with you."),
    "arthur": (HUMAN, "Arthur", "A British man in his sixties with a deep, velvety, slightly gravelly voice. Calm and wise with dry humour, like a favourite storyteller. Slow, natural and intimate.",
               "Well now. That is a rather good question, and I'm delighted you asked it. Sit down a moment, and I'll tell you what I know."),
    "nico": (HUMAN, "Nico", "A young man, about twenty, energetic and upbeat with a bright voice and an American accent. Talks fast and excitedly, like he can't wait to tell his friend something, laughing a little.",
             "Dude, wait, wait, wait, you have to hear this. So I checked, and it's actually real! I'm not even kidding, it's so good."),
    "odessa": (HUMAN, "Odessa", "A woman in her forties with a low, smooth, smoky alto voice and a calm, confident manner. Slow late-night radio host. Intimate and natural.",
               "Hey there. It's late, the house is quiet, and it's just you and me. So tell me, what's on your mind tonight?"),

    # ---- cartoonish and silly
    "pip": (SILLY, "Pip", "A tiny, adorable cartoon creature with a very high, squeaky, bubbly voice. Bursting with excitement and wonder, bouncing on every word.",
            "Oh my gosh, hi! Hi! You're back! I waited the whole entire day and I only ate one of your cables! Are you proud of me?"),
    "gronk": (SILLY, "Gronk", "A gigantic man with an extremely deep, very low-pitched bass voice, rumbling from the chest like an ogre. Slow, heavy and thick-tongued, a bit dim, calm and friendly. Never high, never shouting.",
              "Hello, tiny friend. Gronk find answer. Gronk look under big rock. Answer was there the whole time. Gronk very smart."),
    "fizzwick": (SILLY, "Fizzwick", "An eccentric old gnome inventor with a raspy, nasal, high cartoon voice. Frantic and delighted, cackling, speeding up as he gets excited, words tumbling over each other.",
                 "Aha! Yes, yes, yes! I've done it! It only exploded twice this time, which is a personal best! Quick, hand me the spoon!"),
    "zib": (SILLY, "Zib", "A snobby little alien commander with a nasal, shrill, over-dramatic cartoon voice. Pompous and easily outraged, exaggerating every word.",
            "Greetings, puny earthling! I have studied your internet for nine whole minutes, and I have so many complaints. Sit down at once!"),
    "barnaby": (SILLY, "Barnaby", "A burly old sea captain, male, with a low-pitched, rough, gravelly baritone and a thick West Country English accent. Slow swagger, rolling r's, a low chuckle in his throat. Deep, never high.",
                "Arrr, there ye be. I've sailed the seven search results, and I've found yer treasure, matey. Har har har. Feast yer ears on this."),
    "mopsy": (SILLY, "Mopsy", "A gloomy cartoon ghost with a wobbly, sighing, melodramatic voice. Drawn-out and mournful in a funny way, as if everything is a terrible burden.",
              "Ohhh. It's you again. I suppose you want an answer. Nobody ever asks how the ghost is doing. But fine. Fine. I'll look it up."),
}


# How high each voice should be, in Hz. `design` tries again until it gets there.
PITCH = {"june": (165, 235), "theo": (90, 140), "maeve": (175, 260), "arthur": (70, 115), "nico": (120, 190),
         "odessa": (125, 185), "pip": (350, 600), "gronk": (50, 100), "fizzwick": (230, 400), "zib": (230, 450),
         "barnaby": (80, 165), "mopsy": (220, 380)}


def recording(voice: str) -> Path:
    return FOLDER / f"{voice}.flac"


def recorded() -> list[str]:
    """The cast members who have a recording, in the order above."""
    return [v for v in CAST if recording(v).exists()]
