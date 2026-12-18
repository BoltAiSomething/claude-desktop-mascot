# Drawing and moving him

What went wrong in earlier characters, what fixed it, and what reviewers liked. The code to start from is `scripts/puppet.py` in this skill (a small puppet) and `mascot/body.py` in the repo (the simplest possible skin).

Contents: [Solid shapes](#solid-shapes) · [Arms and legs](#arms-and-legs) · [Faces](#faces) · [Movement](#movement) · [Getting from pose to pose](#getting-from-pose-to-pose) · [Touching him](#touching-him) · [Props and effects](#props-and-effects) · [Speed](#speed) · [Symptom to cause](#symptom-to-cause)

## Solid shapes
- **Coordinates:** the origin is the floor between his feet, up is negative y. A character is about 85 to 115 px tall. Design at that size: a detail under 2 px is noise.
- **He must read on any wallpaper**, black and white included. A white sticker edge with a faint shadow outside it works; so does Chibi Claude's dark outline. Pick one and use it everywhere.
- **One outline around the whole, not one per part.** Collect the body's shapes, paint every edge first, then every fill on top. The joins vanish. An outline per part gives a paper doll with visible seams.
- **Parts overlap deeply.** The body reaches up inside the head. A leap or a swing pulls them apart, and an overlap that looks fine sitting down is 0 px in the air. Aim for at least 8 px tall and 16 px wide in every frame.
- **Keep his size.** Asleep, melted or scared he's the same animal with the same head. Using a separate small drawing for one pose made him "shrink". Use the same head function everywhere, so a later fix to the ears reaches every pose.
- **Round, full shapes.** Thin reads as malnourished, jagged reads as broken.
- **Pale or shaded characters** (a ghost, a robot): the same rule, with a dark edge. Stroke all the edges, fill body and arms with one gradient that runs over the whole of him, and only then draw the elbow-to-hand line on top.

## Arms and legs
This caused more notes than everything else together.

- **A limb in front of a body of the same colour is invisible** until it gets its own thin outline. But outline only the part that's really in front (elbow to paw). If the whole arm is outlined, the shoulder end shows as a half circle that stays still while the paw moves. The upper arm belongs to the body's shape.
- **Don't hide a stray line with a patch.** A patch that stays put rubs out whatever moves through it. Remove the line's cause.
- **Bend an elbow one fixed way**, with only the *amount* depending on how close the paw is. Working out the side on every frame makes it flip.
- **Real anatomy, even in a cartoon.** Look at how the animal's joints go before drawing. An animal's back leg is a Z: thigh forward to the knee, shin back to the heel, foot forward to the toes. Keep limbs the length they are in the sitting pose. Long arms and long legs have been rejected every time.
- **Keep hands out of trouble with limits**, not by hand-tuning each pose: never below the floor unless he's held or in the air, and each on its own side when he swings.
- **An arm squeezed shorter than its real length ties itself in a knot.** Bend it less the shorter it gets, or turn it into a simple bump with a hand. Crossed arms and "hand on chin" on a small round body are where this shows.
- **Hands need an end.** Not a clean nub and not closed off by a line at the wrist: one shape with the arm. For an animal, three toes. Pads only where you'd really see the palm.
- **Ears and other thin parts need depth**: an outside, a darker inside, a shadow. When they fold they get lower and wider but stay that part. Try halfway between "puffy" and "flat" first.

## Faces
- **The eyes carry him.** Give each mood its own lid height and slant. "Sleepy" is half shut, sinking and catching itself, not closed.
- **One mouth that opens smoothly** from a line to wide, shaped by `pose.mouth` (how far) and `pose.mouth_wide` ("oo" to "ee"). Swapping between a shut drawing and an open one looked uncanny.
- **Grins:** start from his own smile and pull it wider. A drawn-on row of teeth was rejected. Whatever is inside the mouth is clipped to the mouth.
- On dark characters, try an open mouth with no line under it first. It reads cleaner.

## Movement
- **Parts on springs** (how fast, how much bounce): heads and hands swing past and settle, eyelids don't. Keep one table of spring settings per part, and one table of limits, as `puppet.py` does.
- **Something always lives:** breathing, blinks, an ear twitch, eyes on the mouse. Follow-through on anything that dangles: each piece a little behind the one before.
- **Hats, scarves, chains:** a row of short pieces, each turning toward "down" as he feels it, which is gravity plus the wind of his own movement. One rule then makes a nightcap stream up when he falls, trail when he walks and hang past his face upside down. Draw it last.
- **Anticipation, then speed, then weight.** Crouch before a jump. A slam takes about 0.14 s, with a squash, a bounce and smoke out both sides. Half a second reads as floating.
- **Motion blur** is many faint stamps of one drawing along its path, only for really fast moves.
- **Angles take a route.** A tail going from up-left to up-right can swing down through the floor. Choose angles so the short way round is the way you want.
- **One thing drives another.** A prop being pushed follows the hand's position, not a second timer, so they can't drift apart. A hit works the same way: the clock goes flat when the fist *arrives*, at the spot where it arrives.
- **Feet stay put on the floor.** The ticks on the sheet's floor line show sliding.

## Getting from pose to pose
- **Never morph one outline into another.** Halfway between "sitting" and "asleep" isn't a cat, it's melting wax. Go through real poses that a living thing would pass through.
- **Don't fake a 3D turn** with a flat drawing. It reads as uncanny. Keep the face at its angle and move the head, lids and body. When the view must change (front to side), cut in one frame and hide it with a quick squash.
- **Lead with one part**: the head sinks, then the body follows, then the tail sweeps round.
- **Give every change a small story**: nods off, jerks awake, nods off again, gives in.
- **And the way out.** Getting up, letting go and waking need the same care as going in.

## Touching him
- He hangs from the exact pixel the user grabs, and the window moves to keep it there. `rig.take()` decides which part that is and gives back its **outer end** (the toes, not the thigh).
- Held, he's unamused. Wide eyes only when thrown hard.
- Upside down, arms go behind the head, or past its sides. Never across the face, never stretched long.
- Limbs and loose parts point at the real floor whichever way up he is, and trail behind a swing.

## Props and effects
- **Draw order is the fix for most clipping.** A page drawn after the book covers it; drawn before, it turns behind.
- Broken or dropped things land on the floor and stay there.
- Claw marks, smoke and sparks appear where the moving part leaves them, at its angle, and a moment after it.
- The floor shadow fits the pose and has a soft edge. A fixed wide one showed up as "a faint circle".
- Sounds are made from maths in `sounds.py`. You can't hear them, so put them on the sheet and ask. For an animal sound use a real recording with a free licence (in `sounds/`, credited in `sounds/CREDITS.md`, played with `Mixer.LOOPS` for a loop): made-up animal sounds sound fake.

## Speed
He is painted up to 60 times a second while busy, and much less while sitting still. `QPainterPath.united()` and `subtracted()` are by far the slowest calls: do them only when the result shows, never to build a shape you could draw directly. Keep pens instead of making them every time. Aim for about 10% of one core standing still and no more than 55% carried (`checks.py` measures Chibi Claude, `skin_check.py` compares anyone with him).

## Symptom to cause

| They say | Look for |
|---|---|
| "his head pops off" | No neck in the side view; overlap near 0 in the air |
| "there's an extra arm", "a circle that stays" | The outline of the shoulder end of a limb drawn in front, a patch, or the shadow |
| "arm bends weird between frames" | The elbow's side is recalculated each frame |
| "arms are separate / closed off" | Each limb has a complete outline of its own. Make the upper part body |
| "too long", "that's not how a leg works" | A joint is missing. Count them on the real animal |
| "it morphs", "uncanny" | Outlines blended, or a faked turn |
| "jagged", "small", "thin" | A separate drawing for that pose, at another scale |
| "it clips" | Draw order |
| "it just floats" | The prop runs on its own timer |
| "can't see his paw" | Same colour on same colour with no line between |
