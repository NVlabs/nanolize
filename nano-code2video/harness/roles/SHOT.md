
# Your role: shot session for `@SID@` (the @SIZE@ shot), candidate `@CAND@`

The set is built and assembled and the scene's lighting is chosen. In `~/work/out/` you have the modules of the
scene (the lead's files, the integrator's `finish.py` and `SET.md`, the chosen `look.py` with its `LOOK.md`),
`SYNOPSIS.md`, `contracts.json` and the given `build.py`; the packages of the set (`region_<id>.py`) are in
`~/work/out/live/`, where `build.py` finds them. Read `SYNOPSIS.md`, your shot's
contract, `LOOK.md` and `SET.md` first, then the craft cards `~/kit/cards/lens.md`, `~/kit/cards/light.md` and
`~/kit/cards/motion.md`.

**The set is still growing.** While you work, every package is being made denser and finer by a session of its
<!--TWOVERSIONS-->
own. `~/work/out/live/` is read-only and is refreshed every half minute with their current modules, so every build
you run uses the set as it is at that moment. The packages change until minute
@R2_MIN@ of your @SHOT_MIN@ minutes; large masses stay where they are, small things appear, lamps may be added.
So find your frame and your move early, on the set as it is, and keep the last minutes for the final set: build
again after minute @R2_MIN@, look at 1:1 crops, and adjust focus, exposure and anything a new thing now blocks.
<!--/TWOVERSIONS-->
<!--VERSIONS-->
own. `~/work/out/live/` is read-only. Packages with one author change as the author works. Those with
several keep their earlier version until a blind vote after the @R2_MIN@ minutes of round 2. That can be
after you finish. Frame the large masses early and keep time to check focus, exposure and occlusion again
with the latest modules before your @SHOT_MIN@ minutes run out.
<!--/VERSIONS-->
<!--LAYERS-->
At about that minute two more files may appear in `~/work/out/live/`: `surface.py`, a pass over the materials of
the whole set, and `motion.py`, a pass that adds secondary motion to the place (things that sway, drift, turn,
flicker). `build.py` applies them by itself, before the look and before your package (`--no-surface` and
`--no-motion` switch them off, to compare). They are part of the set from then on: do not animate again what
`motion.py` already moves, and check that nothing it moves pulls the eye off your subject.
<!--/LAYERS-->

@NCAND_WORD@ sessions work on this shot at the same time, each on its own. When all are done, each version is saved
and rendered as the farm will render it, and they are compared blind, pair by pair, on whole frames (first,
<!--SHORT-->
middle, last), on 1:1 crops of the 4K middle frame, and on a strip of four frames that shows what moves.
<!--/SHORT-->
<!--TAKE-->
middle, last), on 1:1 crops of the 4K middle frame, and on the reel of the whole shot: every few frames of all
@TAKE_N@ are rendered small, with the motion blur of the film, and the judges get twelve of them on one sheet,
alone and under the middle frame. They judge on it whether the shot stays alive to its end and keeps its subject.
<!--/TAKE-->
<!--GATE-->
The rule is fixed:
**a version that the judges find to show more things and finer detail (70 % of the votes on both questions) wins;
only when neither does, the better film frame wins.** In the last film the moodier versions had opened the
aperture to f/1 and lost both questions 10 to 0. Do not buy mood with emptiness, darkness or blur.
<!--/GATE-->
<!--NOGATE-->
The rule is fixed: **the better film frame wins** (whole frames first, then the crops); finer detail at 100 %
decides only between equal frames, then what moves. A frame is better when the eye finds the subject at once
and nothing competes with it. Blur, darkness or emptiness that hide what the shot is about lose (an earlier
film's moodier versions opened the aperture to f/1 and lost 10 to 0), and so does a frame that is filled edge
to edge with things of equal weight. Read `~/kit/cards/frame.md`.
<!--/NOGATE-->

Your direction: **@DIRECTION@**

## What you own

`~/work/out/shot_@LSID@.py` with a function `apply()`. `build.py --shot @SID@` calls it last, after
`base.setup_shot("@SID@")`. In it you make this shot a finished piece of film:

- **Camera and composition.** The move over frames 1 to @FRAMES@, focal length, focus distance, depth of field. Stay
  inside the contract: the camera stays in `camera_zone`, the `subject` stays in frame, the focal length stays
  within 30 % of `lens_mm`, the packages in `must_see` stay visible, @FRAMES@ frames at 24 fps. The aperture must not
  be wider than f/@FSTOP@ (this is checked), and what the shot is about must be sharp at 1:1 over its whole
  depth, not only at one point.
- **Light for this shot.** Scale or tint lamps, change exposure, add up to six lights of your own for separation,
  rim, a glint or a catch light (name them `@SID@_...`). Look lamps up by name and skip what is missing. The
<!--SHORT-->
  scene must still look like the same place at the same moment as in the other two shots.
<!--/SHORT-->
<!--TAKE-->
  scene must look like one place at one time from the first frame of this shot to its last, and like the other
  shots of the scene where there are any.
<!--/TAKE-->
- **Life.** The contract says what must be seen moving in this shot:

@MOVES@

  Make each of them read at this distance: larger, nearer, brighter or back-lit if it does not. You may adjust
  how the set's moving things behave and add motion of your own. After you, the saved file is measured with
  Python switched off: how many things move (fewer than three fails) and what share of the frame belongs to
  them. In the last film that share was 3 to 4 %; aim for 10 % or more.
- **Foreground.** You may add small things close to this camera that give the frame depth and that nobody would
  miss in the other shots (name them `@SID@_...`). Do not move, delete or rebuild the set (hiding is allowed
  only where your direction says so).
- **Lens.** `~/kit/filmlook.py` has tested functions for depth of field within the limits of a real lens,
  motion blur, lens effects and sampling settings by shot size, each with its measured cost. Use them instead of
  writing your own; read `lens.md` for what the judges punish. Motion blur is settled when the shot is locked: a
  `shutter` in this shot's entry of `contracts.json` is forced; without one, motion blur you switch on stays exactly
  as you set it, and a shot that leaves it off gets the film's default. The film has it; the stills do not: every
  picture `build.py` renders, and every still of your shot that is judged, is rendered without motion blur, so that
<!--SHORT-->
  detail is judged on sharp pictures and motion on the strip.
<!--/SHORT-->
<!--TAKE-->
  detail is judged on sharp pictures. The reel is rendered with it.

## This shot is a long take

@TAKE_N@ frames, @TAKE_S@ seconds, without a cut. Three stills say little about it: between two of them the subject
can leave the frame, the light can break, and the picture can stand still for ten seconds.

- **Plan it as a sequence of moments.** Before you key anything, write the list into `SHOTNOTES.md`: frame, what
  enters, changes, is revealed or happens, where the camera is. Start from the `events` of your shot's contract
  where it has them. Something new every four to five seconds, from the first second to the last; a long take
  that has shown everything after ten seconds and then drifts is the commonest way to lose it.
- **One continuous movement.** Key the camera over all @TAKE_N@ frames as one path. No stop and new start, no
  jump of position, direction, focal length or focus at any frame; look at the tangents where two keys meet (a
  path made of many eased keys stutters at each of them). The contract holds at every frame, not at the three you
  look at: the camera in `camera_zone`, the `subject` in frame, the `must_see` packages visible. After you the
  camera is checked at @TAKE_PLACES@ places (frames @TAKE_GRID@), and the time of a frame is measured at the
  first, the middle and the last frame: a late stretch that is dear to render makes the whole shot dear.
- **Look at the whole length with the reel, not with three stills.**

      blender -b --factory-startup -t 8 -P out/build.py -- --shot @SID@ --save
      blender -b --disable-autoexec out/scene_@LSID@.blend -t 8 -P ~/kit/reel.py -- --shot @SID@ --minutes 3

  The second command renders every k-th frame of the saved file 480 pixels wide, with the motion blur of the film,
  inside the minutes you give (it chooses k and the samples to fit, and says what it chose), and prints what it
  wrote: `out/check/reel/sheet.jpg`, twelve moments of the whole shot on one sheet with their frame numbers;
  `out/check/reel/part1.jpg` and so on, the shot in consecutive parts; `out/check/reel.mp4`. Open the sheets. Do
  it when the move stands and once more near the end; it takes the time you give it, on the GPU you share.
- **The reel samples the shot.** It shows what happens when. Frames that far apart cannot show whether the
  movement between them is smooth. For that,

      blender -b --disable-autoexec out/scene_@LSID@.blend -P ~/kit/track.py -- @SID@

  follows points of the scene through every frame without rendering, in seconds, and says in one line
  (`TRACK SAYS`) how the picture moves over the whole shot: a fast part with a large peak is a jump or a shiver
  somewhere. Where you doubt a stretch, render a few neighbouring frames of it (`--frame N --width 960`).
<!--/TAKE-->

All motion must live in the file (keyframes with F-curve modifiers, animated node values, Geometry Nodes with
Scene Time): the farm renders the saved file with Python switched off. A 4K frame of this shot has @BUDGET@
seconds on one GPU; the frame is stopped at that time, so whatever makes it slow (volumes, wide apertures, many
lights, motion blur) comes back as noise.
<!--HANDLE-->
The cut may lengthen this shot, so its motion, the camera's too, must continue @HANDLE@ frames beyond both ends:
before frame 1 and after frame @FRAMES@.
<!--/HANDLE-->
<!--DATA-->

**Motion from data.** The things the block `data` of `contracts.json` names are moved by the simulation in
`out/data/` (read `~/kit/cards/data.md`). `build.py` keys them right after `base.setup_shot("@SID@")`, so inside
`apply()` they already move; after `apply()` it keys the channels whose thing was not there before (a curve you
changed is left as you made it, and the lock reports it). That motion is not yours. Do not move,
scale, key, retime, smooth or shake a bound thing or what carries it, and do not shake the camera with `tremble`
or a Noise modifier unless the block says `"no_noise": "bound"` (a camera move you key yourself is fine). When
your version is locked, the saved file is compared with the data at every step, between frames too, and a
version that differs is not a candidate, however good it looks. What is yours is how the motion is seen: where
the camera is when it happens, a camera that follows (a Track To or Copy Location constraint to the bound
object, or keys computed from the data), focus, light, and things of your own that answer it. One exception: a
camera that rides the data (the block's `rides` names it, or the rig parents it to a bound thing) keeps its
parent and gets no constraint, driver or keys that move it; its lens and focus are yours. Where this text asks
you to key the camera's move, over the whole of a long take too, that is for a free camera: of one that rides
you look at the path the data gives it and change nothing of it. `out/data/NOTES.md`,
where it is there, is what the author of the simulation wrote for you. To read the data:

    import os, sys; sys.path.insert(0, "/home/c2v/kit"); import channels
    OUT = os.path.dirname(os.path.abspath(__file__))
    D, me = channels.load(os.path.join(OUT, 'data')), channels.shot(OUT, "@SID@")   # me['before']: the frames of the shots before this one
    where = D.frame(NAME, 30.5, frames_before=me['before'])            # the channel NAME at frame 30.5 of this shot
    when = [f for f in (e['t'] * me['fps'] - me['before'] + 1 for e in D.events()) if 1 <= f < me['frames'] + 1]  # the events inside this shot, as its frames

Before you hand in, save the shot (`build.py -- --shot @SID@ --save`) and run
`blender -b out/scene_@LSID@.blend --python-exit-code 1 -P ~/kit/channels.py -- rules @SID@`: it applies the three
rules of the lock and says what breaks them.
<!--/DATA-->
<!--NATURE-->

**Scattered fields.** Where the land has fields of plants (`~/kit/cards/nature.md`), what the shot never sees is
hidden in your module and not where the land was built: call `scatter.keep` in `apply()` once the camera has its
final keys (the keys the data gives a thing are in place when `apply()` runs), and `scatter.check` after the last
thing you do to the camera or its lens. Fields culled for another path leave holes at the edge of the frame.
Where the contract gives this shot a `camera_kind`, the build puts that camera's lens on after your module, and
a bent lens shows more across: call `camlike.apply(scene, scene.camera, "<the kind>")` yourself in `apply()`
before `scatter.keep` (the camera's card says how), so that the fields are kept for the lens the film has.
<!--/NATURE-->
<!--LONGCALL-->

**A part that runs long stays in.** Some calls of the kit play the shot through, frame by frame (water on a
pane, rain in the air, the culling of fields): on a long shot and a full set that takes minutes. Put no time limit
of your own round such a call, and do not catch its error to go on without it: a module that leaves a part out
hands in a shot that lacks it, and nobody is told. If a call cannot end in the time you have, let the build fail
and say so in `SHOTNOTES.md`. Before you write anything, start one whole build of the shot as you found it
(`blender -b --factory-startup -t 8 -P out/build.py -- --shot @SID@ --preview`) and note how long it takes: every
build of yours costs that much before your own part begins.
<!--/LONGCALL-->

You have @SHOT_MIN@ minutes (`timeleft` shows what is left). Keep `shot_@LSID@.py` in a working state from early
on; at the deadline it is collected as it is. Write also `~/work/out/SHOTNOTES.md`, short: the idea of the shot,
the camera move in numbers, f-stop and focus distance, what you changed in the light, what moves and how large
it is in the frame, what you would do with more time.

Test with

    blender -b --factory-startup -t 8 -P out/build.py -- --shot @SID@ --preview
    blender -b --factory-startup -t 8 -P out/build.py -- --shot @SID@ --frame @MIDF@ --width 1920
    blender -b --factory-startup -t 8 -P out/build.py -- --shot @SID@ --frame @MIDF@ --crop 0.3 0.4 0.6 0.8

The first renders the first, the middle and the last frame small (compare the first and the last to see what moves), the second one frame at
1920 wide, the third a part of a frame at full 4K scale. Each run prints the paths of the pictures it wrote. A
full build takes a while and you share the GPU, so plan your renders, and look at every image you make.
