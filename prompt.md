"The pear tree on the roof": a boy waters a blossoming pear tree on a Mediterranean roof terrace, and in one seemingly unbroken move through spring and summer the neighbours plant, build a table from three old doors and share the tree's one ripe pear at golden hour, the first piece coming back to the boy.

## What this is

A photoreal remake of a 30 second reference film: 720 frames at 24 fps, 16:9. The reference was made by a
video model. Its story, its fourteen beats, what is in frame at each moment, how the camera moves and when
things happen are what to reproduce. Its mistakes are not: the reference changes its space, its people's skin
and clothes, the number and shape of the pear pieces and its sun from beat to beat. This film is one roof,
eight people who stay the same people, one pear cut into exactly three pieces, and it must pass for live
action filmed on a real roof with real people. Anyone who knows the reference must recognise every beat.

The pack `ref/` holds everything measured from the reference. `video/BREAKDOWN.md` has the fourteen
beats and ten transitions with camera and framing, a map of the roof in metres with everyone's place beat by
beat, the four story states (what the tree, the beds, the doors and the light are at each time of year), the
inventory with sizes and colours, a sheet for each of the eight people with looks, clothes and motion beat by
beat, every contact and hand-over with its frames, the physics of water, petals, twig, door, cloth, pear and
board, and the list of the reference's errors (its section 9). `video/stills/` and `video/frames/` are frames of
the reference: they show WHAT is in the picture and where, never how real it should look. The photographs in
`img/` and the research files show how the real things look. This text wins where it and the breakdown
differ. Where the breakdown says "est.", the lead decides once, writes the value into `base.py`, and nobody
changes it afterwards.

## The film looks like one take; it is made of eight shots (fixed: ids, order, frame counts)

The viewer must never see a cut. The joins sit where the picture hides them: twice the camera passes so close
behind the dark, out-of-focus tree trunk that bark fills the whole frame for two to four frames, and the
other joins sit in the middle of a fast camera move.

| shot | frames | length | state | beats of the breakdown | what happens |
|---|---|---|---|---|---|
| S1 | 1-84 | 84 | A, spring morning | B01, B02, first half of T01 | The empty roof, the tree in white blossom, petals in the air. The camera cranes down to the boy, who tips his blue watering can; water fans into the planter soil; he looks up into the crown and smiles. The camera trucks right until the trunk fills the frame |
| S2 | 85-136 | 52 | B, late spring, overcast | second half of T01, B03, first half of T02 | The trunk slides away: two women plant a seedling in a new raised bed, press the soil round it, one looks up toward the tree. Whip pan left and up begins |
| S3 | 137-236 | 100 | time-lapse into C, summer afternoon | second half of T02, B04, T03, B05, first half of T04 | The whip lands on two small green pears that swell and ripen as the sky clears; tilt down and focus pull to two men lowering an old blue door onto trestles beside a yellow one, a red door leaning nearby; the camera arcs round the trunk until it fills the frame |
| S4 | 237-278 | 42 | D, late summer, golden hour | second half of T04, B06, first half of T05 | The trunk slides away: eight neighbours at a long table of three doors. The woman in the teal dress raises a hand, a glass and a jug touch, the boy waves at the far end, the ripe pear hangs over the table. Push in under the woman begins |
| S5 | 279-336 | 58 | D | second half of T05, B07, first half of T06 | From below: she reaches up, closes her hand round the pear, twists, the twig bends and springs back, she blinks, smiles and brings the pear down; tilt down with it |
| S6 | 337-470 | 134 | D | second half of T06, B08, B09, first half of T07 | Close on the footed board: the pear is set upright, two straight cuts, each cheek falls away and rocks; the knife is laid down, two hands lift the board; tilt up with it |
| S7 | 471-604 | 134 | D | second half of T07, B10, T08, B11, T09, B12, first half of T10 | The board goes from hand to hand down the table: woman in teal to the man in the gingham shirt; he turns laughing and lets it tip, the woman in green catches and levels it; she carries it on to the old man with the moustache |
| S8 | 605-720 | 116 | D | second half of T10, B13, B14 | The old man lowers the board to the boy, who takes it in soil-covered hands, sets it on the red door, picks up a piece, tastes it with his eyes closed and looks up with a wide smile |

Camera, framing by thirds, beat times and every hand contact are in the breakdown (sections 2, 3.5, 5 and 5.9):
keep each beat within a few frames and each framing within a few percent of the frame, except where the
fixed decisions below move something.

At every join the last frame of one shot and the first frame of the next are consecutive frames of one
motion: the camera follows one path through the whole film, defined once, and every person and prop in view
at a join follows one shared track across it. At the two trunk joins (84 to 85 and 236 to 237) bark covers the
whole frame on both sides of the join.

## Fixed decisions (the breakdown's open points, settled)

- One roof, as mapped in section 3 of the breakdown: the tree 5.0 m from the sea-side parapet, the west
  parapet at x = -9, a 1.0 m walkway behind bed S1 in every state, three different neighbour roofs with their
  own tanks, one timber for all beds. Behind the planting women: the south parapet, the sea and haze.
- Four states of the same set. The tree keeps one branch structure through blossom, young leaf, full leaf and
  fruit; the hooked twig is recognisable in every state and carries the ripe pear only in state D. Beds,
  doors, table, dishes and people exist only in the states the breakdown lists (the red door stands upright
  only in state C). Each state has one sun: A azimuth 150 at 50 degrees, B overcast, C azimuth 200 at 65
  degrees, D azimuth 255 at 11 degrees, and it does not drift within a state.
- The two pears of S3 grow as time-lapse: leaves shimmer and the light flickers while the sky clears.
- Eight people, each one person in every beat: the same face, body, skin, hair and marks. Clothes change only
  where the breakdown says another day has come. The man in the gingham shirt has one medium-brown skin tone.
  The boy has the patch pocket and the bead bracelet on his right wrist in every shot; at dinner he stands by
  bed S2 and his watering can with soil on his hands, and he is at the south side of the red door before
  the board reaches him.
- The pear has its red-orange blush already on the twig, on its sun side. It is cut into exactly three
  pieces whose shapes never change: cheek A, cheek B (plain flesh on the cut faces) and the centre slab C with
  core, pips and stem. After the second cut the slab leans against cheek A.
- The board has its turned foot in every shot. It is always carried believably: thumb over the rim and
  fingers under it, or a palm under the foot. The woman in teal lays the knife on the table before she lifts
  the board with both hands. One knife, one bread roll.
- The near-spill tips the board 20 to 25 degrees: the slab topples, the cheeks slide to the rim and stop, all
  three pieces stay on the board.
- The glass and the jug touch lightly at 11.25 s.
- At the end the boy picks up cheek B, bites it, closes his eyes for four frames and looks up with the piece
  in his raised hand; two pieces stay on the board.
- The fluttering thing in S1 is a real butterfly with visible wing beats.
- No text, no titles, no fades. Sound is made new for this film from what happens in it.

## What must be right (acceptance)

People. They are the subject, and the film is judged on them. Each person is one model with correct human
anatomy and proportions for their age (a child of eight, adults of 30 to 45, a man near 70, a woman of 75):
skull, neck, shoulders, ribcage, pelvis, limbs, hands with five fingers of right lengths and joints, feet.
Skin that reads as skin in close-up (subsurface light, freckles, pores, veins and tendons where the breakdown
names them, age in the old faces, soil on the boy's hands), eyes with life, real teeth when a mouth opens,
hair with strands and stray wisps, clothes of real cloth with seams and wear. Faces act: the blink and smile
after the pick, the alarm at the near-spill, the boy's last smile are close enough to be read muscle by
muscle.

Motion. Every movement is a whole body moving at human tempo: weight shifts before a step or a reach, the
spine and shoulders follow the arm, the head and eyes lead a turn, hands shape themselves before they arrive.
Two people holding one thing both carry it; the one who takes the weight shows it. Feet do not slide, bodies
keep their balance over their feet, nothing passes through anything: not fingers through the pear, the knife
handle or the rim, not arms through clothes, not people through the table. Fingers close on real contact
points and stay there (section 5.9 of the breakdown gives every contact and its frames). People who are not
the centre of a beat stay alive: they breathe, shift, look, fan themselves, drink. Read sections 5 and 6 of
the breakdown and how real people do these things in the research files before animating.

Physics of everything else. Water leaves the rose as separate jets that break into beads, splash, and darken
the soil. Petals tumble and drift. The twig bends under the pull and rings when the pear lets go; leaves
shake. The 25 kg door is controlled all the way down by two men who show its load, and lands with a shudder.
Each pear cheek stays against the blade until the edge reaches the wood, rolls onto its skin, rocks and
settles; cut faces are moist. Pieces jiggle with each step, slide on a tilt, and rest. Water in a glass stays
level. Cloth and hair swing with the body and the breeze.

Photographic truth. Old, used materials everywhere: unglazed tile with stains and cracks, streaked stucco,
chalky terracotta, weathered timber, flaking paint worn to the wood on the three doors, glazed stoneware,
patinated steel. Light, haze, lenses, depth of field and colour by state as in sections 3.4 and 7 of the
breakdown. The town is always soft in haze; only the dome needs a clear silhouette.

Better than the reference, wherever possible: people who stay themselves, hands that really hold, a pear that
is one pear, light that keeps its direction, and transitions nobody can find.

## Suggestions for the team (not rules)

- Read `assets/README.md` first: the library has a human kit (`assets/human/`, with its own README and
  example sheets) made for this film, with bodies of any age, skin, eyes, teeth, hair, clothes, a full rig and
  face controls. Building people on it and spending the time on likeness, cloth, hands and acting is much
  safer than modelling humans from nothing. Its README says honestly what is weak in close-up: the three
  close faces and the hands of S5, S6 and S8 need work beyond what the kit gives (skin detail, eyes, teeth,
  the hairline, knuckles, nails), and garments that must swing or hang free are better modelled for the film.
- The film-long facts are easier kept in one place that every shot reads: the camera path for all 720
  frames, where each person stands at every moment, the board's journey with the frames of each joint hold,
  the short shared tracks across each join, the state of every prop.
- One appearance sheet per person, locked early and checked on a turntable before any shot uses the person.
- Animate hands to the prop: constrain fingers to the pear, the knife, the rim, and blend the board from
  giver to receiver over the joint-hold frames.
- The pear modelled as three parts from the start, the seams hidden until the blade passes.
- The four states as switchable sets of objects and one light rig per state on the same roof, chosen per shot.
- Simulate cloth only where it shows (the dress, the untucked shirt, the boy's T-shirt).
- Judge three moments first, because they decide the film: frames 285 to 328 (her face from below), frames
  513 to 532 (the alarm), frames 697 to 720 (the boy's smile).

---

> **Publication note.** The first production run used this prompt together with a visual reference pack. The pack is omitted here. Only local paths have been normalized.
