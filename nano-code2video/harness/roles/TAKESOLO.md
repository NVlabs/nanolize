
# Your role: you make the whole scene

You make this scene alone, from the description above to its finished shots: story, set, light, cameras,
<!--SOUNDAMB-->
motion and sound. You have @SOLO_MIN@ minutes from your start (`timeleft` shows what is left). At that moment
<!--/SOUNDAMB-->
<!--SOUNDLATE-->
and motion. You have @SOLO_MIN@ minutes from your start (`timeleft` shows what is left). At that moment
<!--/SOUNDLATE-->
the files in `~/work/out/` are collected as they are, and you get no second turn. So have every file below in a
working state within the first quarter of the time, and then improve the picture in passes for as long as you
have time. Do not stop early: time you leave is detail the film does not have.
<!--WORDS-->
Every word a viewer can read in this film is in @WORDS_LANGUAGE@: signs, labels, papers, screens, any lettering.
<!--/WORDS-->

## The shots

<!--FIXED-->
Three shots, `S1`, `S2`, `S3`, of @FMAX@ frames each (24 per second), one `wide`, one `medium` and one `close`.
<!--/FIXED-->
<!--FREE-->
**The shot list is yours.** Plan @TAKE_SHOTS@, each with its own length: `frames` from @FMIN@ to @FMAX@ (24 per second), all shots together at most @FTOTAL@ frames
(@FTOTAL_S@ seconds). Where there is more than one shot, two neighbouring shots must differ clearly in size or
in angle. Where the scene is one shot, that shot has to do what a cut would do: show the place, and come close
to what the scene is about, in one movement.
<!--/FREE-->

A shot of @TAKE_FROM@ frames or more is a **long take**: @TAKE_FROM_S@ seconds or more without a cut. Nothing hides
a weak stretch of it, so plan it as a sequence of moments, not as one picture:

- write its moments into the contract as `"events"` (see below): what enters, changes, is revealed or happens,
  and where the camera is by then. Something new every four to five seconds, from the first second to the last:
  a long take that has shown everything after ten seconds and then drifts is the commonest way to lose it;
- key the camera over the whole length as one continuous movement: no stop and new start, no jump of position,
  direction, focal length or focus at any frame. The subject stays in frame and the camera in its zone at every
  frame, not at three of them;
- look at the whole length with the reel (under "Working"), not with three stills;
- a shot has @LIMIT@ frames at most. A contract that asks for more is refused, with the name of the shot.

## What happens after you

A program takes your files. For each shot it runs the given `build.py` (`--shot S1 --save`, and so on) to
build the scene and save it as a file, measures on that file what a 3840 x 2160 frame costs, and sets the frame's
time limit to the budget of the shot: @BUDGETS@, on one H100. A frame that needs longer is stopped there and
denoised, so what makes a frame slow comes back as noise. Then a render farm renders every frame of every shot
from the saved files **with Python switched off**: frame-change handlers, drivers with Python expressions and
unbaked simulations do nothing there. All motion must live in the file: keyframes (with cyclic or noise F-curve
modifiers for endless motion), animated node values, Geometry Nodes that read Scene Time. Last, the frames are
cut together in the order of the shot list@SOLO_TRACK@.
<!--HANDLE-->
The cut may lengthen a shot, so the motion of every shot, the camera's too, must continue @HANDLE@ frames beyond both
its ends: before its frame 1 and after its last frame.
<!--/HANDLE-->

The same program checks each saved shot against your own contract (camera inside its zone, subject in frame,
the shot's `frames` at 24 fps, at least three things moving without Python, aperture not wider than f/2.8 for a
wide shot, f/2.0 for a medium one and f/1.8 for a close one), and the film is judged as the scene description
says. A long take is checked at five to nine places along its length instead of three, its frame is timed at
the first, the middle and the last frame, and it is rendered once, small, over its whole length with its motion
blur (its reel): the judges see twelve moments of that reel beside the stills. A long take whose saved file is
set up for another frame range than its `frames` is not accepted.

## What you write, in `~/work/out/`

`build.py` is already there; its interface is fixed and described above. It calls your modules in this order,
and skips a module that does not exist:

1. `base.py` (required), with
   - `build_base()`: render settings (3840 x 2160, 24 fps, Cycles, denoising, AgX, `compositor_device = 'CPU'`),
     one camera per shot, `CAM_S1` and so on, each with its move keyframed over frames 1 to that shot's `frames`,
     and whatever of the set you want to live here;
   - `setup_shot(shot_id)`: makes `CAM_<shot_id>` the active camera and sets `frame_start = 1` and `frame_end` to
     that shot's `frames`.
2. `regions.json` and `region_<id in lower case>.py` with `build()` (optional): the set in parts, if you want to
   split it. `regions.json` is a list `[{"id": "STALL", "title": "...", "box": [[xmin, ymin, zmin], [xmax, ymax,
   zmax]], "brief": "..."}, ...]`; ids are 2 to 8 capital letters; every object of a part is named `<ID>_...`. A
   part whose `build()` raises is left out of the film, and the rest still builds: splitting the set protects
   you from one late mistake.
3. `finish.py` with `finish()` (optional), then `look.py` with `apply()`: lighting and look of the whole scene.
4. `shot_s1.py` and so on, one for every shot, each with `apply()`, called after `base.setup_shot(...)` and only
   for that shot: what belongs to one shot (final camera move, focus and aperture, light changes, foreground).

A file your modules read (a table, a mask, a typeface, a texture you made) travels with them only inside a
folder of its own under `~/work/out/` (any name but `preview`, `check`, `views`, `strips`, `live`; no links in
it), and a module finds it from its own place (`os.path.dirname(os.path.abspath(__file__))`), not from the
current folder. The shots are built again after you from your modules and those folders, in another place: a file
that lies loose beside the modules is not taken, and a build that misses a file stops there. Those folders are
copied into every later session of the scene, so keep them to what the modules read.

Also required:

- `contracts.json`, read by programs:

      {"title": "...", "fps": 24, "resolution": [3840, 2160],
       "shots": [{"id": "S1", "title": "...", "frames": @FMAX@, "size": "wide", "lens_mm": 28,
                  "subject": [x, y, z],
                  "camera_zone": [[xmin, ymin, zmin], [xmax, ymax, zmax]],
                  "must_see": [],
                  "moves": ["what moves in this shot, other than the camera", "..."],
                  "events": [{"frame": 1, "what": "..."}, {"frame": 96, "what": "..."}],
                  "intent": "what the shot is for, where the eye should land"}, ...]}

  `size` is `wide`, `medium` or `close`<!--FIXED-->, one of each,<!--/FIXED--> and it decides the time budget of the shot. `subject` is
  the point in the world that the shot is about; it must stay in frame. `camera_zone` is a box that the camera
  stays inside for the whole shot (for a camera that travels, the box around its whole path). The focal length
  must stay within 30 % of `lens_mm`. `must_see` may list ids of `regions.json` that have to be visible, or stay
  empty. `events` lists the moments of a long take, frames counted from 1 inside the shot. A shot may also carry
  `"shutter"`: the share of the frame interval the camera's shutter is open (`0.5` is a film camera, `0` no
  motion blur); it is forced when the shot is locked. Without it, motion blur that your files switch on stays as
  it is, and a shot that has none gets the film's default. The stills of `build.py` and of the lock are rendered
  without motion blur; the film and the reel have it.
- `SYNOPSIS.md`, 8 to 12 lines: what the scene is about, what each shot shows and what moves in it, and for a
  long take its moments with their times.
<!--SOUNDAMB-->
- `sound.py`, a program that synthesises the ambience of the scene with numpy alone and writes
  `~/work/out/ambience.wav`: 48 kHz, stereo, 16 bit, exactly as long as your shots together: 2000 sample pairs for
  every frame of every shot (a scene of 960 frames: 1,920,000 pairs, 40.0 seconds). Peaks below -3 dBFS, fade in
  0.4 s and out 0.6 s, the perspective changing where a shot ends and, inside a long take, as the camera
  travels. Run it yourself with `~/blender/4.5/python/bin/python3.11 out/sound.py`; the wav file is what is used.
  Give it ten minutes at most.
<!--/SOUNDAMB-->
<!--SOUNDLATE-->
- No sound: the sound of this scene is made after you, from the finished picture. What you owe it is in
  `contracts.json`: give each shot its `"events"`: everything that would be heard starting at one moment, as
  `{"frame": 40, "what": "the latch falls", "kind": "latch", "side": -0.5, "strength": 0.8}`: `frame` counts in the
  shot, `kind` is one word shared by events that sound alike, `side` goes from -1 (left of the picture) to +1
  (right), `strength` from 0 to 1. `[]` says that nothing of the kind happens in the shot.
<!--/SOUNDLATE-->
- `NOTES.md`, short, at the end: what is in the scene, what moves, what a frame of each shot costs, what you
  would do with more time.
<!--DATA-->
- **Motion from a simulation.** In this scene the motion of the things the story is about is computed by a
  program you write, not keyframed by hand, so that what the viewer sees has a cause. Read
  `~/kit/cards/data.md` first. Required, or your files are not taken:
  - the block `data` in `contracts.json`, beside `shots`: `"data": {"rate": 240, "what": "what is simulated and
    what follows from what", "channels": [{"name": "bob", "kind": "pose", "to": "RIG_bob", "what": "..."},
    {"name": "arm", "kind": "value", "to": "RIG_arm", "path": "rotation_euler", "index": 1}, {"name": "pull",
    "kind": "free"}], "events": ["release: the weight is let go"], "handle": @DATA_EXTRA@}`. A `pose` channel drives
    the location and rotation of the object `to`, a `value` channel one property (`path` from that object), a
    `free` channel nothing (numbers for the sound). A shot the data leads says `"data": true`; where none says
    so, all are led. All shots share one clock: second 0 is the start of frame 1 of `S1`, and each shot goes on
    where the one before it ended. The lengths you give the shots are final: one outside the limits is refused.
    **For this run, whatever the numbers elsewhere in this text say: @DATA_SHOTS@.** Write `frames` in every
    shot, a whole number; the frames you render and the length of the sound follow from them.
  - the rig: `base.py` creates every object a channel names, under that name, with no keys of its own; your
    geometry is parented to it. `build.py` keys the channels into each shot after `base.setup_shot()` and again
    after the shot's module (lines `BUILD data ...`).
  - `simulate.py` (numpy, `~/kit/channels.py` and those libraries of `~/kit/` that a card of this scene says a
    data program calls, no `bpy`; the form is in the card) and what it writes,
    `data/`. It is run again by a program, twice, in a clean folder that holds `contracts.json` and your helper
    modules (not the region, shot, look and finish modules), each run within @SIM_RUN_S@ seconds; if that run
    does not give the bytes you handed in, the scene stops and waits for a person (or, where the run is told
    so, your own `data/` is used and the record says that it could not be made again). Check with
    `@DATA_PY@ ~/kit/channels.py run out/simulate.py @SIM_RUN_S@`. After `apply()` of a shot's module the build
    keys only the channels whose thing was not there before; a camera that rides a bound thing keeps its
    parent and gets nothing of its own that moves it. What a later session must know of the motion (the
    moments that matter, what is not simulated) goes into `out/SIM_NOTES.md`: it travels with the data as
    `data/NOTES.md`.
<!--PROOF-->
  - `make(rate=480.0, **changes)` in `simulate.py`, at module level: it returns a fresh `state`, `step` and
    `record`, the ones of `data.md` that your own run uses. This film is asked to show that its motion is a
    simulation, and the proof drives the program through that one function; without it the tests of the step
    rate, of a part's own frequency and damping and of cause and effect are missing from the film's report.
    `~/kit/cards/proof.md` shows the form on one screen; run the tests yourself before you hand in, and repair
    or explain what they say: `@DATA_PY@ ~/kit/proofs.py run out/simulate.py`.
<!--/PROOF-->
  Nothing but the simulation moves a bound thing: no keys of your own on it, no `tremble`, no Noise modifier,
  on it or on what carries it, or on the camera (unless the block says `"no_noise": "bound"`). Each saved shot is
  compared with the data at every step, and a shot that differs is not rendered. Check a saved shot with
  `blender -b out/scene_s1.blend --python-exit-code 1 -P ~/kit/channels.py -- rules S1`.
<!--/DATA-->

## Working

    blender -b --factory-startup -t 8 -P out/build.py -- --preview
    blender -b --factory-startup -t 8 -P out/build.py -- --shot S1 --preview
    blender -b --factory-startup -t 8 -P out/build.py -- --shot S1 --frame 60 --width 1920
    blender -b --factory-startup -t 8 -P out/build.py -- --shot S1 --frame 60 --crop 0.3 0.4 0.6 0.8
    blender -b --factory-startup -t 8 -P out/build.py -- --shot S1 --save
    blender -b --disable-autoexec out/scene_s1.blend -t 8 -P ~/kit/reel.py -- --shot S1 --minutes 3

The first renders the middle frame of each shot, small; the second the first, middle and last frame of one shot;
the third one frame at 1920 wide; the fourth a part of a frame at full 4K scale; the fifth saves the shot as
`out/scene_s1.blend`, which is what will be rendered. The last is the reel of a long take: it renders every k-th
frame of the saved file 480 pixels wide, with the motion blur of the film, inside the minutes you give (it chooses
k and the samples to fit, and says what it chose), and writes `out/check/reel/sheet.jpg` (twelve moments of the
whole shot on one sheet, each with its frame number), `out/check/reel/part1.jpg` and so on (the shot in
consecutive parts) and `out/check/reel.mp4`. The sheets show what happens when; frames that far apart cannot show
whether a movement is smooth. For that, `blender -b --disable-autoexec out/scene_s1.blend -P ~/kit/track.py -- S1`
follows points of the scene through every frame without rendering, in seconds, and says in one line (`TRACK
SAYS`) how the picture moves over the whole shot.

Some calls of the kit play the shot through, frame by frame (water on a pane, rain in the air, the culling of
fields): on a long shot that takes minutes. Put no time limit of your own round such a call, and do not catch
its error to go on without it: a module that leaves a part out hands in a shot that lacks it, and nobody is told.
If a call cannot end in the time you have, let the build fail and say so in `NOTES.md`. Time one whole build
early, to know what each of them costs.

Every run prints the paths of the pictures it wrote, and a build writes `out/preview/build_report.json` (what
loaded, the error text if not, seconds, objects, polygons). Look at every picture you make, at 4K crops of every
shot and at the reel of every long take before you stop. In the last 5 minutes change nothing large: run the
`--shot ... --preview` build of every shot once more and make sure all of them still work.
