"Weight against a feather": two battered humanoid robots, a heavy red one and a slim teal one, play a single badminton point in a derelict concrete sports hall lit by sun shafts, photographed like a live-action film.

## What this is

A photoreal, shot-for-shot remake of a 30 second reference film: 720 frames at 24 fps, 2:1. The reference was
made by a video model. Its story, staging, shot sizes, camera moves and timing are what to reproduce. Its
mistakes are not: wherever the reference breaks physics or its own continuity, this film shows the correct
thing at the same moment. The finished film must pass for live action shot in a real hall with two real
machines, and anyone who knows the reference must recognise every shot.

The pack `ref/` holds everything measured from the reference. `video/BREAKDOWN.md` has every shot with
its camera, a map of court and hall in metres, part sheets and joints of both robots, the table of strokes,
the physics of the shuttle and a list of the reference's errors (its section 9). `video/stills/` are frames of
the reference: they show WHAT is in the picture and where, never how real it should look. The photographs in
`img/` and the research files show how the real things look. This text wins where it and the breakdown
differ. Where the breakdown says "est.", the lead decides once, writes the value into `base.py`, and nobody
changes it afterwards.

## The seven shots (fixed: ids, order, frame counts, cuts)

| shot | frames | length | size | what happens |
|---|---|---|---|---|
| S1 | 1-50 | 50 | close | RED's head hangs, snaps up, the two amber eyes brighten |
| S2 | 51-110 | 60 | close | TEAL's lens-eye head turns to camera; its clamp lifts the shuttle into frame, rack focus to the shuttle and back |
| S3 | 111-265 | 155 | wide | the rally in real time, both robots full figure: TEAL serves, RED drives, TEAL drives, RED pushes, TEAL lifts high; the camera trucks right, then pans to TEAL |
| S4 | 266-298 | 33 | medium | RED from the front, low angle, looks up at the shuttle; its chest plates slide apart and the fan inside spins up; a few sparks |
| S5 | 299-432 | 134 | wide | RED's jump smash in slow motion: load, push-off with dust, flight, torso rotation, the hit, steam from its back |
| S6 | 433-652 | 220 | close to wide, one take | macro of the same hit; whip pan with the shuttle over the slack net; TEAL's split-step and flying lunge that pops the shuttle straight up from just above the floor; RED leaps at the net and cannot reach it; the camera drops to the floor behind RED as the shuttle lands in RED's court and comes to rest |
| S7 | 653-720 | 68 | medium to wide | RED looks back; whip pull-back; both walk to the net and touch racket heads above it; hold |

Hard cuts only, at these frames. Camera position, lens, framing and beat times of every shot are in the
breakdown (sections 2, 3 and 5.3): keep each within a few frames and a few percent of the frame, except where
the fixed decisions below move something.

## Fixed decisions (the breakdown's open points, settled)

- The smash connects. In S5 RED's racket meets the shuttle at the top of the swing with the arm straight, at
  film frame 409; the shuttle leaves cork first, steeply down, and is out of frame within ten frames. S6 opens
  as the macro of that same contact, a fraction of a second earlier in story time: moving racket, strings
  denting, feathers splaying, the shuttle turning over and leaving toward the net.
- One clock. Every shot has a mapping from film frame to story time. S1 to S4 and S7 run at real time. S5 runs
  about 5.5 times slow at one constant factor. S6 starts about 20 times slow for the contact, runs about 5
  times slow while the smash crosses the net and TEAL saves it, and eases to between real time and half speed
  after the save, so that the save stays at film frame 557, the shuttle's apex near frame 611 and its landing
  near frame 642. Everything that moves (bodies, shuttle, dust, steam, fan, sparks, cloth, shadows) is
  evaluated from story time, so nothing moves at another speed than its neighbour.
- The shuttle obeys drag everywhere: mass 5 g, terminal speed 6.8 m/s, cork leading within 30 ms of every hit,
  slow spin about its axis. In S3 the contact times of the breakdown stay and the flights between them are
  real arcs. After the save the lift is visibly too high for RED (apex 4.5 m or more), which is why RED
  misses. The shuttle lands cork first, bounces a few centimetres, tips over, rocks and lies still before the
  cut. True size in every shot.
- Every stroke is a real contact at a point both the racket and the shuttle reach in the same frame, with the
  shuttle visibly changing direction on the strings.
- One build of everything. RED is 2.05 m to the crown, TEAL 1.85 m. RED's ears are two open triangular loops.
  RED holds its racket in its right hand and TEAL in its left, always. One net with 0.40 to 0.45 m of sag and
  an 8 cm band. One lens of about 55 mm on a smooth dolly path for S3. The pier number reads "04". The banner
  carries an invented emblem and worn lettering that cannot be read as a real name. The crown stencil "09"
  stays as in the reference (it reads right when the head is bowed).
- At the end of S6 RED's body keeps facing the net and only its head turns back, about 150 degrees on the neck
  turret.
- TEAL's save is a lunge: lead foot planted before contact, a short slide with dust, the body never lies on
  the floor.
- The wall behind the cameras is never seen; build it plainly so that light and reflections are right.
- No text on screen, no titles, no music cue in the picture. Sound is made new for this film from what
  happens in it.

## What must be right (acceptance)

Consistency. Each robot is one rigged machine built once and only posed afterwards: the same parts, sizes,
colours, lettering, dents and wear in every shot, close or wide. The same holds for the hall, the floor with
its lines and worn patches, the net, the rackets and the shuttle. Sun direction, the light pattern on the
floor and the haze are one state for the whole film; a shadow or reflection that contradicts another shot is
a fault.

Bodies and motion. These are machines with mass, and the film is about that. RED moves like 200 kg: slow to
start, late to stop, knees and ankle pistons compressing on every landing, the torso dipping on the waist
pistons and settling with one small overshoot. TEAL moves like 70 kg: quick, light, bouncing between strokes.
In the air a centre of mass follows a parabola. A planted foot does not slide or sink, except TEAL's lead
foot in the save. Every joint stays inside its range, pistons and rods change length with the pose, and no
part passes through another part, the racket, the net or the floor. Weight transfer, anticipation, follow
through and recovery are visible in every stroke, at the tempo of real badminton players. Secondary motion
follows the body: ears, antenna prongs, shackles and grab handles lag and settle. Read sections 5 and 6 of
the breakdown, and study real players in the research files before animating: the jump smash and the lunge
decide whether the film reads as sport.

Physics of everything else. Strings and shaft give at contact. Dust is kicked where feet push off, land and
slide, rises a hand's breadth and hangs. Motes drift and swirl where a body or racket passes, and show only
inside the light. Steam rises, spreads and thins. The net hangs as a catenary and ripples when a robot lands
near it. Reflections in the floor move with what they reflect. Motion blur is a real shutter: racket heads
and the shuttle streak in real time, the slow-motion shots are crisp.

Photographic truth. Old, used surfaces everywhere: chipped paint with bare metal at edges, rust runs, grime in
recesses, scratches that catch the light, stained board-marked concrete, a worn semi-gloss painted wooden
floor, faded cloth. Light, exposure, lenses, depth of field and haze as in the breakdown's section 7. The four
close shots (S1, S2, S4, the start of S6) are inspected at full size: they need real small detail on heads,
chest, hands, racket and shuttle.

Better than the reference, wherever possible: contacts and flights the eye can follow, clear weight in the
bodies, a light pattern on the floor that really comes from the roof light and stays put, and one consistent
set of parts and props.

## Suggestions for the team (not rules)

- The rally is one event seen by seven shots. It helps to keep its facts in one place that every shot reads:
  the stroke table in story time, a shuttle flight solver with drag that returns position and attitude for
  any story time, each robot's root position and facing at the contacts, and the frame-to-story-time mapping
  of each shot.
- A rig with a small stable interface per robot (joint angles, foot and hand targets, the moving parts such as
  chest doors, fan, iris, ears and antenna) lets several authors animate the same machine without changing it.
- Roots driven by physics (ballistic in the air, feet solved on the floor), poses by the phases and times of
  the breakdown, overlap as a second pass.
- Sun through real roof-light geometry and a thin haze volume around the court, the same in every shot.
- Test every stroke from a plain side view before lighting it.

---

> **Publication note.** The first production run used this prompt together with a visual reference pack. The pack is omitted here. Only local paths have been normalized.
