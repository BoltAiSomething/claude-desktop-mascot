# How a skin plugs into the program

`tests\skin_check.py <id>` reads the window (`mascot/window/`) and lists anything missing, so trust it over this page if they disagree.

## Two ways to build one
- **Simple** (like `body.py`): `Rig.draw(p, pose)` paints straight from the `Pose` the window fills in (squash, blink, eyes, arms, mouth...). Quick, and right for a blob.
- **Puppet** (like `scripts/puppet.py` in this skill): `Rig.step(dt, w)` looks at what he's doing, picks a named pose, moves every part toward it on springs, and `draw()` paints the parts. Use this for anything with limbs, views or tricks. `new_skin.py` starts you from that puppet.

In a puppet, keep the two halves apart: `step(dt, w)` reads the window and picks the pose's name, `animate(dt, action)` moves the parts and never touches `w`. Then any pose can be tried without the program.

Import `Pose` and `TEXT_FLAGS` from `.body`; don't keep copies.

## Names at the top of the file
| Name | What |
|---|---|
| `BODY_H`, `FEET_GAP`, `MIDDLE` | Height, gap under him, and the point he turns around, in px above the floor |
| `HEAD_ROOM` | Ears or hat above his head: bubbles start above this |
| `SHADOW_W`, `LANDS_ON_FEET` | Half the shadow's width. After a hard throw: `False` = 2.6 s dizzy with stars round his head, `True` = he turns feet first and gets a startled "!" instead |
| `FONT`, `TEXT_FLAGS` | Bubble font, and how its text is laid out |
| `PAPER`, `INK`, `USER_PAPER`, `USER_INK` | His bubble, and the one with the user's words |
| `MENU_STYLE`, `GLOW` | The right-click menu, and the light along the bottom of the screen while he listens |
| `Rig` | The puppet |
| `draw_bubble`, `draw_mic_badge`, `draw_thought`, `draw_caption`, `draw_sparkle`, `draw_particle` | The furniture, in his own style: a pirate's bubble could be a torn map, a robot's a terminal window |
| `SHEET` | Optional: his tricks for the animation sheet, `[(name, when, seconds, start(w))]` |

`draw_particle` gets `dust`, `heart`, `spark`, `z`, `bang`, `smoke`, and any kinds his own tricks add. `cloud` and `impact` are painted behind him with the dust. Copied from `body.py`, the furniture also needs `OUTLINE`, `STAR`, `HEART`, `RING` and `BODY_MID`, and its dust colour is written inside `draw_dust`.

## Rig
| Function | When |
|---|---|
| `height` | His current height (the bubble and the grab point follow it) |
| `step(dt, w)` | Every frame, before drawing. `w` is the window |
| `draw_floor(p)`, `draw(p, pose)`, `draw_props(p)` | Behind him, him, in front of him |
| `busy()` | True during a trick, so nothing else starts |
| `petted(w)` | True if he handled a click himself |
| `hears(w, text)` | True if he dealt with the words himself, so Claude isn't asked |
| `idea(w)` | Left alone: start a trick and return True, or let the window pick a walk or a remark |
| `menu(w)` | `[(title, function)]` |
| `leave()` | He's being swapped out: stop loops |
| Optional: `take(x, y)` | Which part did he grab? Gets the spot, gives back the outer end of that part in the held pose |
| Optional: `bang_at()` | Where the "!" pops up, as `(x, y)` |
| Optional: `settling` | True while he's still nodding off: holds back the "z"s |
| Optional: `draw_shadow(p, lift, squash)` | His own floor shadow |

All of these count from the floor under him, up is negative.

`draw()` must apply `pose.lift`, `pose.tilt`, `pose.squash` and `pose.tumble` (turning around `MIDDLE`), or jumping, leaning, landing and throwing won't show. Keep everything that changes in `step()`: painting can happen more or less often than stepping.

### What the window puts in `Pose`
- **Every skin needs:** `lift`, `tilt`, `squash`, `tumble`, `blink`, `look_x`, `look_y`, `mouth` (0 to 1), `mouth_wide` (-1 "oo" to 1 "ee").
- **Made for the blob, ignore them in a puppet:** `eyes`, `mouth_style`, `arm_l`, `arm_r`, `foot_l`, `foot_r`, `dangle`, `antenna`, `twinkle`, `paw`, `eye_size`, `spin`.
- **While walking the window bobs `lift` and rocks `tilt` in step with his feet.** Someone who floats or rolls should leave both out while he walks.
- **`blink` is 1 all the time he's asleep after the yawn.** To animate his lids yourself (nodding off), ignore it then.

Bubble, mic badge, hearts and "z"s hang from his top: the floor, up by `FEET_GAP`, `rig.height` and `lift`. A hat isn't in that, so count it in `HEAD_ROOM`.

## What he can be doing
Check in this order; the first that fits wins.

| State | How to tell |
|---|---|
| Held | `w.mode == "drag"`: `w.spin` degrees he's turned, `w.swing_v`, `w.rough_t` when shaken |
| In the air | `w.mode == "fall"`: `w.leaping` (his choice), `w.threw_hard()`, `w.entering` (arriving), else dropped |
| Flying | `w.mode == "fly"`, started with `w.fly_to(x)` |
| Walking | `w.mode == "walk"`, steps from `w.walk_phase`, side from `w.facing` |
| Jumping | `w.mode == "jump"`, `w.jump_step`: `crouch`, `air`, `land` |
| His trick | Your own `self.trick` |
| Asleep | `w.asleep`; yawning first while `w.yawn_t > 0` |
| Startled | `w.face == "surprised"` and `w.face_t > 0` |
| Dizzy | `w.dizzy_t > 0` |
| Listening | `w.chat == "listen"`, loudness `w.mic_level` |
| Thinking | `w.chat == "think"`, `w.icon`: `dots`, `search`, `look` |
| In love | `w.face` is `heart` or `star` with `w.face_t > 0` |
| Speaking | `w.chat == "speak"`, or `w.aside_on and w.text` (a remark of his own), with `w.mood` |
| Petted | `w.happy_t > 0` |
| Nothing | Sitting |

- **Dizzy goes above listening**, or a remark made while he's dizzy stands him up straight. **Speaking goes above petted**, because a happy answer also sets `happy_t` for 1.1 s and would start in the petted pose.
- **A puppet shows every mood itself, from `w.mood`, for as long as he speaks.** The window only does small things for some: `happy` sets `happy_t`, `excited` jumps, `love` gives heart eyes.
- **Waking** is the startled face for about a second, then straight to sitting. Anything slower (grumbling, stretching) is yours to remember and play.

## The window
280 x 460 px. The floor is 90 px above the bottom edge, and that room below is for hanging limbs and a tumbling head. Anything past the edges is cut off, so a wide pose reaches at most about 130 px to each side. The sheet and `frames.py` show the window's full width but not its full height, so trust `skin_check.py` for what's cut off above or below.

Useful calls from a trick: `w.say(w.who.line("kind"))`, `w.particles.append(Particle(...))`, `w.squash.velocity += 2`, `mixer.sfx("name")`, `w.leap_to(x)`, `w._wake(quiet=True)`. The sound names are in `_build()` in `sounds.py`.

## The Character entry
In `characters.py`: `id`, `name`, `skin`, `folder`, `moods`, `voice`, `pitch`, `sample`, `menu`, `lines`, `hellos`, `prompt`. Add him to `CHARACTERS`. The menu, `--character`, the diary and the chosen voice pick him up from there.
