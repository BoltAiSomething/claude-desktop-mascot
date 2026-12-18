# Voices

Every voice runs on your own PC and costs nothing. There are three kinds, and if one isn't set up or fails he falls back to the next, so he's never mute.

| Kind | Needs | Sound |
|---|---|---|
| **Studio** (Qwen3-TTS) | An NVIDIA card with about 6 GB free, 15 GB of disk | The most natural. 12 characters, from a calm British grandfather to a pirate |
| **Kokoro** | Nothing special (`python -m mascot.get_voices`, 333 MB) | About 50 voices, clear and a little flatter. The default |
| **Windows** | Nothing | Whatever voices Windows has installed |

His mouth follows the loudness of the sound, whichever kind it is.

## Choosing one

- **Right-click him > Voice.** He says a line in the new voice and remembers it (in `voice.json`), separately for each character. **How small he sounds** is in the same menu.
- **Compare them all:** `.venv\Scripts\python.exe -m mascot --audition` makes a web page with a play button for every voice and opens it. After that, `auditions\index.html` opens it again.
- The Kokoro voices under **More accents** were trained on other languages and speak English with an accent.

## Studio voices

Set them up once (see [INSTALL.md](../INSTALL.md#optional-studio-voices)):

```powershell
.venv\Scripts\python.exe -m mascot.get_studio
```

They take about 20 seconds to load after he starts (until then he only shows his words) and hold about 5.5 GB of graphics memory. All running mascots share one voice engine.

After a minute in a full-screen game, or 20 minutes without you, the engine gives the memory back and loads it again later. Meanwhile his own remarks are bubbles only. Talk to him and the voice comes back for the answer, so that first answer is slower. Switch this off with `VOICE_RESTS = False` in `mascot/config.py`.

## Invent a voice

Studio voices are invented from a written description. Each has a reference recording in `voices/` that the engine copies the sound of.

1. Add an entry to `CAST` in `mascot/cast.py`: the group, the name, what the voice is like, and a line he'd say. If it must be very deep or very high, add a range to `PITCH` too. Describe a person ("a gigantic man with a very low bass voice"). The word "cartoon" tends to push a voice higher.
2. Get the voice designer model once (about 4.5 GB):
   ```powershell
   .venv\Scripts\python.exe -m mascot.get_studio --design
   ```
3. Make the recording:
   ```powershell
   .voice-env\venv\Scripts\python.exe mascot\studio.py design yourvoice
   ```
   Add `--again` for another take. It lands in `voices\yourvoice.flac`.
4. Make the audition page again (`python -m mascot --audition`) to hear it, then pick it in the menu.
