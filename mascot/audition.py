"""A page for picking voices by ear: python -m mascot --audition

Round 2 (the studio cast) is on top: each one introduces himself, says the same
test line as everybody else, and delivers some bad news. Round 1 (Kokoro) is folded
away underneath. The page is a file on this PC, not on the internet.
"""
from __future__ import annotations

import html
import os
import wave

import numpy as np

from . import cast, config
from .sounds import RATE
from .voice import Speaker
from .voices import PITCHES, SAMPLE, STUDIO, choice, groups, label

FOLDER = config.REPO / "auditions"
WEB_RATE = RATE // 2       # plenty for speech, and half the size
ROLL = "Bad news: the build failed. Good news: it failed so fast you saved a whole minute. I call that progress."
HELP = "Found it. The train leaves at ten past four, platform two, and there's a coffee stand right next to it."


def _save(path, samples: np.ndarray) -> None:
    pairs = samples[: len(samples) // 2 * 2].reshape(-1, 2).mean(axis=1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(WEB_RATE)
        w.writeframes((np.clip(pairs, -1, 1) * 32767).astype(np.int16).tobytes())


def build(open_page: bool = True, again: bool = False) -> None:
    FOLDER.mkdir(exist_ok=True)
    speaker = Speaker()

    def record(name: str, text: str, voice: str, pitch: float) -> None:
        path = FOLDER / f"{name}.wav"
        if again or not path.exists() or (voice in STUDIO and path.stat().st_mtime < cast.recording(voice).stat().st_mtime):
            _save(path, speaker.make(text, voice, pitch).samples)
            print(path.name, flush=True)

    star = '<button class="star" aria-label="Favourite">&#9734;</button>'
    new, old = [], []
    for title, names in groups():
        cards = []
        if names and names[0] in STUDIO:
            for voice in names:
                _, name, about, line = cast.CAST[voice]
                lines = (("Meet them", line), ("Being helpful", HELP), ("Bad news", ROLL), ("Same line as everyone", SAMPLE))
                for i, (_, text) in enumerate(lines):
                    record(f"{voice}-{i}", text, voice, 1.0)
                plays = "".join(f'<button class="play" data-src="{voice}-{i}.wav">{what}</button>' for i, (what, _) in enumerate(lines))
                cards.append(f'<div class="card big"><div class="who"><b class="name">{name}</b>{star}</div>'
                             f'<p>{html.escape(about)}</p><div class="plays">{plays}</div></div>')
            new.append(f"<h2>{title}</h2><div class='grid wide'>{''.join(cards)}</div>")
        elif "Windows" not in title:
            for voice in names:
                for i, (_, pitch) in enumerate(PITCHES):
                    record(f"{voice}-{i}", SAMPLE, voice, pitch)
                cards.append(f'<div class="card"><button class="play name" data-voice="{voice}">{html.escape(label(voice))}</button>{star}</div>')
            old.append(f"<h3>{title}</h3><div class='grid'>{''.join(cards)}</div>")
    speaker.close()
    start = min(range(len(PITCHES)), key=lambda i: abs(PITCHES[i][1] - choice.pitch))
    pitches = "".join(f'<label><input type="radio" name="pitch" value="{i}"{" checked" if i == start else ""}>'
                      f"{name}</label>" for i, (name, _) in enumerate(PITCHES))
    page = _PAGE.replace("{{pitches}}", pitches).replace("{{new}}", "".join(new)).replace("{{old}}", "".join(old))
    (FOLDER / "index.html").write_text(page, encoding="utf-8")
    print(f"Open {FOLDER / 'index.html'}")
    if open_page:
        os.startfile(FOLDER / "index.html")


_PAGE = """<!DOCTYPE html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Voice audition, round 2</title>
<style>
body { font: 16px "Segoe UI", sans-serif; background: #F6F4FA; color: #17131F; max-width: 1080px; margin: 0 auto;
       padding: 24px 20px 60px; }
h1 { margin: 0 0 4px; } h2 { margin: 30px 0 10px; } h3 { margin: 20px 0 8px; font-size: 16px; }
#favs { position: sticky; top: 0; background: #F6F4FA; padding: 10px 0; border-bottom: 2px solid #D5CFE3; z-index: 1; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(215px, 1fr)); gap: 10px; }
.grid.wide { grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 14px; }
.card { display: flex; border: 2px solid #D5CFE3; border-radius: 12px; overflow: hidden; background: #fff; }
.card.big { display: block; padding: 10px 14px 14px; } .card.big p { margin: 2px 0 12px; font-size: 14px; color: #4C4459; }
.who { display: flex; justify-content: space-between; align-items: center; font-size: 20px; }
.plays { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
button { font: inherit; color: inherit; border: 0; background: none; cursor: pointer; padding: 12px; }
button:focus-visible { outline: 3px solid #6B45C6; outline-offset: -3px; }
.big .play { background: #EFEAF9; border-radius: 8px; padding: 9px; font-size: 14px; text-align: center; }
.play { flex: 1; text-align: left; } .play:hover { background: #DDD2F5; }
.play.on { background: #6B45C6; color: #fff; } .star { font-size: 21px; color: #6B45C6; padding: 4px 8px; }
summary { cursor: pointer; font-size: 18px; font-weight: 600; margin-top: 36px; } .bar label { margin-right: 18px; cursor: pointer; }
</style>
<h1>Voice audition, round 2</h1>
<p>Every voice here was invented from the description on its card. Click a button to listen, click again to stop,
and star the ones you like. To use one: right-click the mascot, then <b>Voice</b>.</p>
<div id="favs">Your favourites: none yet</div>
{{new}}
<details><summary>Round 1: the Kokoro voices</summary>
<p class="bar"><b>How small:</b> {{pitches}}</p>
{{old}}</details>
<script>
const player = new Audio(); let now = null;
function stop() { player.pause(); if (now) now.classList.remove("on"); now = null; }
function play(b) {
  stop(); now = b; b.classList.add("on");
  player.src = b.dataset.src || b.dataset.voice + "-" + document.querySelector("[name=pitch]:checked").value + ".wav";
  player.play();
}
player.onended = stop;
document.querySelectorAll(".play").forEach(b => b.onclick = () => b === now ? stop() : play(b));
document.querySelectorAll("[name=pitch]").forEach(r => r.onchange = () => now && now.dataset.voice && play(now));
document.querySelectorAll(".star").forEach(s => s.onclick = () => {
  s.textContent = s.textContent === "\\u2606" ? "\\u2605" : "\\u2606";
  const names = [...document.querySelectorAll(".card")].filter(c => c.querySelector(".star").textContent === "\\u2605")
    .map(c => c.querySelector(".name").textContent);
  document.getElementById("favs").textContent = "Your favourites: " + (names.join(", ") || "none yet");
});
</script></html>
"""
