# closeup: a hand or a body seen close

This kit is for the element your contract tags as `hand`, `body` or `contact` (see `targets` and `risk` in the
scene text): a hand that is large in the frame, fingers on a thing, a person whose effort the shot is about. It
is an offer: where it does not fit, work as you would have and say why in your report. For every other shot,
people stay what the scene already has. The note in your task lists the parts of the kit this run offers; use
those. The hand itself is offered only in runs that allow the asset library and have switched the hand on
(`closeup_hand`); where your note does not list it, build the hand as your scene would and use the kit for
its contacts and its motion.

Reviewers of earlier films named the same faults in every hand a scene team modelled from nothing: "the thumb
is stuck on through a slit, with no base and no web", "the fingers are equally long and thin", "stiff spread
fingers", "the grip does not close on the knob". These are faults of anatomy, and more skin detail does not
hide them. `~/kit/closeup/` gives one hand with a real skeleton, checked numbers and fitted grips.

**One hand for the whole film.** If the film's shared module (`shared.py` in your folder) already has a function
for this hand, call that one: the film has decided. Otherwise build it once for the scene, in the module of the
package that owns it, and let every shot use that object; side, size, skin tone and sleeve come from the
contract or the film's guide, so that another scene that builds it from the same numbers gets the same hand.
Do not model a second hand next to it.

    import sys; sys.path.insert(0, "/home/c2v/kit")
    from closeup import build, hand, perform, contact

## The hand

    rig = build.make("Hand", side="R", length=0.185, tone="medium", seed=2,
                     sleeve=dict(color=(0.07, 0.09, 0.15), cuff=0.035))          # all of this from the contract
    knob = build.cylinder_of(knob_object, "Z")                                    # or hand.Cylinder(c, axis, r, length)
    fit = rig.grip("pinch", knob, toward=(0.2, -1, -0.2), frame=1,                # toward: from the thing to the elbow
                   avoid=[hand.Plane(panel_point, panel_normal)])                 # what else is near and must not be entered
    rig.follow(fit, build.moves_of(knob_object, 1, 96), first_frame=1)            # the thing moves: the contacts ride on it
    rig.press(knob_object)                                                        # last: the pads lie flat where they press

| the shot | grip | the thing is given as |
|---|---|---|
| a knob, a key, a bead, a pinch of cloth | `pinch` | `hand.Cylinder` or `hand.Sphere` |
| a pen, a brush, a small tool | `tripod` | `hand.Cylinder` (the shaft), `at=` where it is held |
| a handle, bar, rail, rope | `power` | `hand.Cylinder` |
| pressing, wiping, leaning on a surface | `flat` | `hand.Plane` (a point, the normal that faces the hand) |
| a fingertip on a button, a map, a pane | `point` | `hand.Plane`, `Box`, `Sphere` or `Cylinder`, `at=` the spot |
| a hand lying somewhere, half closed | `rest` | `hand.Plane`, or nothing |

What it needs from the contract: which hand (left or right), its size (`length`, wrist joint to the tip of the
middle finger; 0.16 to 0.20 m for adults), the skin tone (a name of `build.TONES` or three sRGB numbers), the
sleeve (colour, where the cuff ends, how loose) or none, and for each shot the thing, where the arm comes from
and the frames. Nothing else about the person is assumed.

What you get, with the numbers it was checked against:

- Skeleton: 21 bones (forearm stub, hand, three per thumb, four per finger with the metacarpal). Poses are
  joint angles in degrees with 0 = straight; every angle is clamped to `hand.LIMITS` (for example knuckle -30
  to 90, middle joint 0 to 110, end joint -5 to 80, wrist -70 to 80) and the clamp is printed. The thumb turns
  at the wrist, as a thumb does: its base bone is a quarter of the hand's length and carries the ball of the
  thumb and the web to the index finger with it, and it stands at most 50 degrees off the index finger's
  metacarpal (`hand.LIMITS["thumb_open"]`; a fit keeps to that and prints the opening).
- Proportions (`hand.PROPORTIONS`, checked by `python ~/kit/closeup/hand.py`): middle finger 0.46 of the hand
  length; index, ring and little finger 0.87, 0.94 and 0.66 of the middle finger; the thumb's two free segments
  0.83 of the index; the skin is one closed surface and the thumb joins the index through a web (path over
  the skin 1.27 times the straight line; a slit or a separate thumb fails this).
- What a viewer sees (`seen.py`, part of the same self-test; each range says where it comes from). At rest:
  the thumb's base bone 0.24 of the hand's length (0.21 to 0.29); 0.72 of the skin over the ball of the thumb
  goes with the thumb (0.6 and more); the thumb's free part 0.80 of the index finger's (0.60 to 0.95), 1.11
  times as wide at the joint (1.02 to 1.30) and 2.6 times as long as wide (2.2 to 2.9; a finger is 3.6 and
  more); a finger's last joint 0.89 and its nail 0.84 of the breadth of its middle joint (0.85 to 1.0 and 0.80
  to 0.95; a cone is less), and the middle joint 1.05 times the shaft (1.02 to 1.15). For every fitted grip:
  the thumb's opening (10 to 50 degrees) and the patch of skin under each pressing pad (at least 30 mm2 on a
  plane, less on a thin thing). In the baked skin: the nail plate of every digit over the square of its
  fingertip's breadth (0.33 to 0.46 now; 0.30 to 0.60). `seen.FIRST_ROUND` holds what the hand measured that
  judges refused; that hand (`hand.Hand(anatomy=False)`) is outside seven of the nine ranges of its shape, and
  the test keeps it there. These numbers refuse a hand; they do not accept one (see the judged checks below).
- Skin (`skin.py`): tendons and veins on the back, folds across the knuckles, the creases of the fingers
  and the palm, nails with plate, groove, half-moon and free edge on the back of the last segments only, redder
  knuckles and fingertips, a paler palm. `seed` changes veins and mottling; `texture=2048` for a hand that
  fills the frame.
- Every `grip` prints `CLOSEUP grip ...: contact error X mm, skin inside the object beyond the press Y mm,
  ... smallest pad patch P mm2 (N x the least to see), thumb opened D degrees`. Accept only X below 0.3, Y
  within what the line says soft flesh may give and N of 1 or more (below that a pad touches with an edge);
  otherwise change `toward`, `at`, `palm` or the size of the thing and fit again. `follow` prints the largest
  contact error of all frames.
- The touching pads sink 1.5 mm into the thing (`hand.PRESS`: what the pulp of a fingertip gives under a light
  hold), and `rig.press` lays that skin flat on it: on the subdivided skin, and only on the skin the fit and
  the frames that follow it left at the thing. Without `rig.press` the pads pass into the thing by that much;
  call it for every thing a pad presses on, after `follow`.

Limits. It is one adult hand shape, scaled: no child's or very old hand, no rings, hair or dirt (add those in
your scene). The forearm stub ends 11 cm above the wrist: put a sleeve on it or keep its end out of the frame,
and place it where the arm of your figure ends. The grips are fitted to simple solids; for another shape give
the solid nearest to where the hand touches. Finger against finger is not solved. `rig.press` needs a mesh.
The texture maps travel inside the .blend file. The hand is cut from a CC0 base mesh that lies in the asset
library (`~/assets/closeup/`, see its LICENCE.md); where the film may not use the library, or the file is
missing, the kit says so: report it, and do not improvise a hand in its place under the kit's name.

## Performance layers (any rig, also your own figure)

`perform.apply` adds, on top of the keys you wrote and without changing them: `weight_shift` (the body goes
with a reach, and first), `anticipation` (a small move the other way before a move), `follow_through` (parts
further out arrive later and swing past), `breathing`, `corrections` (the small adjustments of a working hand)
and `cloth` (soft things lag and settle). Each has an amplitude from the contract (1 = default, 0 = off).
The breath tips and lifts the chest control; it does not scale it unless you pass `chest_scale=True` in the
spec, because a scaled bone scales everything that hangs on it.

    spec = dict(root=(arm, "pelvis"), chest=(arm, "chest"), effector=(arm, "hand.R"),
                chain=[(arm, "upper_arm.R"), (arm, "forearm.R"), (arm, "hand.R")], cloth=[(arm, "cuff.R")])
    perform.apply(spec, frames=(1, 96), layers=dict(corrections=0.5), seed=3,
                  pins=[dict(ctrl=(arm, "hand.L"), frames=(1, 96))])     # a planted hand stays planted

Your figure's mesh, bones and authored action are not touched: the result is a copy of the action
(`<name>.perf`), and `perform.remove([arm])` puts yours back. A layer whose control you did not give is
skipped and named in the `CLOSEUP layers` line. The layers follow the speed of what you wrote: a part that
arrives a frame late in a quick swing is centimetres from where you put it at that frame, so look at the move.

## Contact locking (any rig)

    contact.pin((arm, "hand.R"), target=knob_object, frames=(20, 68), point=(0, 0.09, 0),
                chain=[(arm, "upper_arm.R"), (arm, "forearm.R")])
    # CLOSEUP pin hand.R -> knob: frames 20..68, largest error 0.21 mm

The target is an object (moving or not), a fixed point, or nothing (the point stays where it was at the first
frame). The largest error is measured in the finished scene. Above 1 mm a close-up shows it. A large error
mostly means the target cannot be reached (a stretched arm cannot follow a point that moves away; one bone alone
cannot keep its far end still): give the chain another bone, or move the body.

## How it is accepted

Numbers do not accept a hand; they only refuse one. An element tagged with a `risk` is cut out at the size the
audience sees it and checked line by line against the harness's list of facts for its kind, by judges of both
model families; the list is the harness's own and the same for every film, and what it finds comes back in the
review of the shot. For a performance, both must have been looked at before it passes: the moving sequence, and
one still at the film's own resolution (`perform.review_frames` names the frames). Put the printed `CLOSEUP`
lines in your report. `~/kit/closeup/look.py` renders the hand alone in a grip, with the close cut of the hand
that such a look is given (`--close`), to try tone, size and sleeve before it goes into your scene.

## The judged checks of the hand (2026-12-20)

The hand was put to the harness's list of facts for a hand (`judge/close/hand.json`) twice, on cards made with
`look.py`: the close cut of one frame over four whole frames, five Fable judges a card, six cards a round. The
numbers are the judges of five who failed the line; `?` counts those who answered that the picture does not show
it, which is not a fail. `low` looks from the height of the table on the thumb's side, `back` from above behind
the hand, `three` from above on the thumb's side.

| card | round | digits | thumb | lengths | surfaces | joints | grip | placement | accept |
|---|---|---|---|---|---|---|---|---|---|
| knob (pinch), low | 1 | 1 | 5 | 5 | 0 | 1 | 3 | 0 | 5 |
| knob (pinch), low | 2 | 3 | 5 | 4 | 4 (1?) | 3 | 4 | 0 | 5 |
| knob, back | 1 | 5 | 5 | 5 | 1 | 2 | 3 | 5 | 5 |
| knob, three | 2 | 1 | 4 | 4 | 4 (1?) | 2 | 3 | 0 | 5 |
| pen (tripod), low | 1 | 0 | 4 | 4 | 1 | 1 | 2 | 0 | 4 |
| pen (tripod), low | 2 | 4 | 5 | 2 | 3 | 0 | 5 | 0 | 5 |
| pen, back | 1 | 5 | 5 | 5 | 4 | 4 | 5 | 1 | 5 |
| pen, three | 2 | 5 | 5 | 5 | 0 (1?) | 1 (1?) | 4 | 0 | 5 |
| flat hand, low | 1 | 1 | 4 | 0 | 4 | 0 | 0 | 0 | 4 |
| flat hand, low | 2 | 5 | 5 | 5 | 5 | 0 (2?) | 0 | 0 | 5 |
| flat hand, back | 1 | 0 | 5 | 5 | 5 | 5 | 0 | 0 | 5 |
| flat hand, three | 2 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 1 |
| all 30 | 1 | 12 | 28 | 24 | 15 | 13 | 13 | 6 | 28 |
| all 30 | 2 | 18 | 24 | 20 | 17 (3?) | 6 (3?) | 16 | 0 | 26 |

Round 1 was the asset as it was cut out, with its own rig. Round 2 was the hand as it is described above (the
thumb turning at the wrist with its ball and web, the fingers' profile, the pads pressed flat), with one fault
that was found in the judges' words only afterwards: that round's change of the nails had left the thumb with
6 mm2 of plate (0.02 of its breadth squared) and the index finger with 41 mm2. It is repaired and measured now
(`seen.painted`); the repaired nails have not been judged.

What the second round says. The open hand seen from above is taken for a hand: "a short, thick thumb grows from
a fleshy base and joins through a V-shaped web". The same hand in the same pose seen from the height of the
table was refused by all five, and so were the two closed grips in both views. There the judges could not name
the digits: the thumb is "a broad, jointless, nail-less wedge", in the pen grip "no distinct thumb can be
named", the fingers "fuse into one mass", the ring and little finger are out of sight, the back of the hand
reads as "oversized" against two short fingers, the pen "looks laid across the hand, not held", and the
fingertips run into the blur of the knob, which turns during the exposure. Every quantity `seen.py` had for that
round (the shape, the thumb's opening, the pads' patches) was inside its range on that hand; the nails were
added after it. So the hand stays behind `closeup_hand`, which is off: the rule was at most one refusal of five
on every card, and one card of six met it. What is still missing is what lets a viewer name a digit in a closed
grip (the nail and the creases of the joints on the side that shows, a gap between neighbours, the thumb's tip
in view), and a grip pose that shows it; neither has a number here yet.
