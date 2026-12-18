# Using the mascot

## Talking to him

1. **Click him**, or press **Ctrl+Shift+Space** in any app. A beep, a microphone badge, and the bottom of the screen glows with ribbons that move with your voice. Your words appear in a bubble as you speak.
2. **Stop talking** (or click him again). He thinks: a thought cloud appears. If he searches the web, the cloud shows a magnifying glass and what he's searching for.
3. **He answers** one sentence at a time, in his bubble and out loud, as the answer arrives, and acts out its mood.
4. **He listens again** for 6 seconds (a dimmer glow). Ask a follow-up and it continues the same chat, so "and how long does that take?" just works. Say nothing and the conversation ends. It then opens in the Claude app, where you can read it or keep typing.

Click him while he's speaking to interrupt him and ask something else.

### Live conversation (hands-free)

Press **Ctrl+Shift+L**, pick **Live conversation** from the right-click menu, or say "let's chat" or "live mode". He says a short hello, and then you just talk back and forth with no clicking.

- **Talk over him** and he stops and listens. His hello doubles as a sound check: it measures how loud his own voice is in your microphone. If the echo is too loud to tell apart from you (speakers right next to the mic), interrupting is switched off for that conversation, and `mascot.log` says so. Headphones work best.
- **End it** by saying just "goodbye", "that's all" or "never mind", pressing Ctrl+Shift+L again, clicking him while he's listening, or 45 seconds of nobody talking.
- He hears everything near the microphone in this mode, so a TV or a voice call can set him off. That's why it's something you switch on.

### "What's on my screen?"

Say something with "my screen", "this screen" or "look at this", or pick **Look at my screen** from the menu. He takes one screenshot of the monitor your mouse is on and sends it to Claude with your question. That's the only time a picture is taken. Turn it off with `LOOK_AT_SCREEN = False` in `mascot/config.py`.

## Controls

| Do this | He does |
|---|---|
| Click him / Ctrl+Shift+Space | Starts listening. While listening: "done talking". While speaking: stops and listens again |
| Ctrl+Shift+L | Starts or ends a live conversation |
| Double-click | Jumps |
| Drag him | Hangs from the exact spot you grabbed and swings like a weight on a string. Shake him and he minds |
| Drag and let go while moving | Gets thrown: keeps his spin, tumbles, bounces off the floor and the screen edges, and lands dizzy if it was hard |
| Drop or throw him above a window | Lands on top of it. Move the window and he rides along. Close, shrink or cover it and he falls off |
| Move the mouse | His eyes follow it |
| Leave him alone for 3 minutes | Yawns and falls asleep. Move the mouse near him and he wakes with a start |
| Right-click | The menu (below) |

**The menu:** Talk to me, Live conversation, Look at my screen, Pet him, Jump, Hop onto a window (or Hop down), Go for a walk, Go home, Character, Voice, Bring out another, and switches for Wander on his own, Say his own remarks out loud, Sit on windows, Keep listening after he answers, Open chats in the Claude app and Sound. Then Quit.

Left alone, he strolls, hops or hums every few seconds, and now and then remarks on what he notices. When he starts, he drops in from the top of the screen and says hello.

**Windows he can stand on:** any normal window whose top edge you can see, at least 175 pixels below the top of the screen (he needs head room), and not hidden behind another window. A maximised window has no top edge to stand on.

**Always in front:** several times a second he checks whether another always-on-top window covers him and steps back in front. Menus, tooltips, the taskbar and Alt+Tab are let past. A game in exclusive full screen still covers him.

## What he notices

- **The app in front**, from a fixed list of well-known apps and games (YouTube, Discord, Spotify, Task Manager, popular games and so on, in `mascot/life.py`). Only the app's name from that list is ever used, never a window title.
- **A game ending**, two hours in the same game, you coming back after ten minutes away, being ignored for a long time, midnight and the small hours.
- **His diary** (`life.json`): throws and pets today and in total, when you last talked, and the last few things you said to him. Throw him three times in a day and he starts counting.

He makes one remark every couple of minutes at most, and none while something fills the screen. Switch remarks off with **Wander on his own**, or keep them as silent bubbles with **Say his own remarks out loud**.

## Several at once

Start him again, or right-click and pick **Bring out another**. They sit side by side, share one voice engine (so a second one costs no extra graphics memory), and let each other finish talking.

- The keyboard shortcuts belong to the first one. When he leaves, another takes them over within a few seconds.
- **Quit** closes only the one you clicked.
- When the last one goes, the voice engine goes too, even after a crash or End task in Task Manager.

## Characters

Right-click him and pick **Character** to switch who he is. He remembers it next time. Chibi Claude is the one that ships; [characters.md](characters.md) explains how to make more.
