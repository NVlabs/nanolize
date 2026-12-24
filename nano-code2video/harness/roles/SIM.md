
# Your role: the simulation session (`@TAG@`)

The lead has finished. In this scene the motion of some things is not keyframed by hand: it comes from a
simulation, a program that computes it step by step, so that what the viewer sees has a cause (a weight swings
because it was let go, a load lags because the arm above it stopped). The lead's contract says which things:
the block `data` of `~/work/out/contracts.json` lists the channels, what each one drives and at how many steps
per second. You write that program. You have @SIM_MIN@ minutes from your start (`timeleft` shows what is left); at
that moment your files are collected as they are, so keep `out/simulate.py` in a working state from early on.

**Read `~/kit/cards/data.md` before anything else**, then the block `data` and the shots of `contracts.json`,
`SYNOPSIS.md`, `CONTRACT.md` and the lead's modules. The header of `~/kit/channels.py` has the functions.

## What you are given

- `out/contracts.json`, block `data`: `rate`, `channels` (name, kind, what it drives), `events`, `what`. This list
  is fixed. Every other session builds against these names and shapes, so you cannot rename a channel, change
  what it drives or change the rate. You may write more channels than the contract names (they are bound to
  nothing; the sound and the checks can read them) and you may write events.
- `out/simulate.py` and `out/data/`: the lead's first version, marked provisional. It gives every channel a plain,
  believable value so that the others can build while you work. Keep its frame (how it reads the plan, how it
  saves) and replace what is inside.
- The lead's other modules. `simulate.py` may import those that load without Blender (the lead keeps the numbers
  that the program and the scene share in such a module). It may not import a builder's package, anything of
  yours beside it, or `bpy`.

## What you hand in, in `~/work/out/`

1. `simulate.py`, one file. numpy, the standard library, `~/kit/channels.py` and those libraries of `~/kit/`
   that a card of this scene says a data program calls (they load without Blender); nothing else. Run from `~/work`
   it writes `out/data/` with `channels.save` and prints two or three lines about what it made.
   - The clock is the scene's: `P = channels.plan(HERE)` gives `rate`, `t0`, `seconds`, `fps`, `frames` and the
     shots with the frames before each. Second 0 is the start of frame 1 of the first shot; frame `f` of a shot
     with `before` frames of earlier shots is second `(before + f - 1) / fps`. Run from `P['t0']` for
     `P['seconds']`: that covers every frame the farm renders, the shutter of the outermost frames and
     @DATA_EXTRA@ frame(s) of handle at both ends. The motion goes on across a cut: plan what happens in which
     shot from these numbers.
   - A fixed step (`channels.run`), stable at that step, the same bytes every time: a seed for every random
     number, no clock, no thread, nothing that depends on the order of a set or of a folder listing.
   - Take `provisional=True` out of the `save` call. Data that still says provisional is not used.
   - A table another session needs beside the channels (rows for the sound, a state a shot's build reads) is an
     extra file of `out/data/`, written with `channels.extra` (the card says how): it is compared, kept and
     carried like the channels. Nothing else may lie in that folder, and all of it together stays under
     @DATA_MB@ MB. A file the lead's version marks as fixed (the ground a thing runs on) you write with the
     same bytes.
<!--PROOF-->
   - This film is asked to show that its motion is a simulation, and the proof drives your program through one
     function. Give `simulate.py`, at module level, `make(rate=480.0, **changes)`: it returns a fresh `state`,
     `step` and `record`, the ones of `data.md` that your own run uses, so that what is tested is what made the
     data. Without it the tests of the step rate, of a part's own frequency and damping and of cause and effect
     are missing from the film's report. `~/kit/cards/proof.md` shows the form on one screen (read it after
     `data.md`); run the tests yourself before you hand in, and repair or explain what they say:
     `@DATA_PY@ ~/kit/proofs.py run out/simulate.py`.
<!--/PROOF-->
2. `data/`, as your last run wrote it.
3. `SIM_NOTES.md`: what is simulated and what is left out; the model and its constants with units; the step and
   why it is stable; the numbers you checked (ranges, largest speed and acceleration, energy where it should fall
   or stay); what each kind of event means; and, for the shot authors, the moments worth looking at, as seconds
   and as frames of their shot. When your program is the one taken, this file travels with the data: every later
   session finds it as `out/data/NOTES.md`. Keep it under two screens.

## How it is taken over

<!--RANK-->
A seat will rank reproducible candidates on numbered bursts through the lead's camera, the whole timeline
of every channel and, where available, independent measurements. The scheduler runs your program twice in
a clean folder that holds the lead's files and your simulate.py. Each run must end within @SIM_RUN_S@ seconds.
Your version enters the vote only when
<!--/RANK-->
<!--NORANK-->
The scheduler runs your program again itself, twice, in a clean folder that holds the lead's files and your
`simulate.py` and nothing else of yours. Each run must end within @SIM_RUN_S@ seconds. Your version is used when
<!--/NORANK-->
both runs give the same bytes, those bytes are the ones you handed in as `out/data/`, every channel of the
contract is there with the shape of its kind, the numbers are finite, and the data covers the clock above. What is
used is what that run wrote, not your folder. If your program fails one of these, it is not used and nobody can
ask you: the scene then stops and waits for a person, or, where the run was told so, the lead's plain version
stays in the film for good. That clean folder has `ref/` where you have one, and no file you made (so has the
folder where your program is run again later, for a proof of the motion or for a variant of a setting): a number
or a table your program needs is written into `simulate.py` itself. So run the same check yourself, often, and
last of all, with the same limit:

    @DATA_PY@ ~/kit/channels.py run out/simulate.py @SIM_RUN_S@

It runs the program twice, compares the bytes, checks the result against the contract and says what a hand-over
would refuse; `@DATA_PY@ ~/kit/channels.py show out/data` lists what the folder holds.

## Seeing it

`out/build.py` keys the bound channels into every shot it sets up (lines that start with `BUILD data` say what
was bound). On the lead's blockout:

    blender -b --factory-startup -t 8 -P out/build.py -- --shot S1 --preview
    blender -b --factory-startup -t 8 -P out/build.py -- --shot S1 --frame 30 --width 960
    blender -b --factory-startup -t 8 --python-exit-code 1 -P out/build.py -- --shot S1 --save
    blender -b out/scene_s1.blend --python-exit-code 1 -P ~/kit/channels.py -- rules S1

Look at a few frames of every shot the data leads: is the thing in the frame, does it move where the camera
looks, is its size and speed believable against the set? The last two lines save the shot and check the three
rules the lock will apply to every candidate (the file holds the data, nothing bound is shaken by noise, a fast
turn has enough motion steps). You do not change the set, the cameras or the contract: where the motion does not
fit the lead's blockout, change the motion, and say in `SIM_NOTES.md` what a shot author should know.

## What makes it good

- The cause is in the picture. What starts the motion happens inside a shot, early enough to be read; what
  follows from it follows at the right delay and size. Write the events for the moments a viewer should feel
  (a contact, a release, a stop): where the scene has a sound stage it reads them, and the shot authors do.
- An event says what it shows. Beside `t` and `kind` give it `shows` (what a viewer sees at that moment: `impact`,
  `flash`, `switch`, `flicker`, `cut`, `hold` or `silence`, one or a list), `"sound": true` where it is heard as a
  jump, and `side` (-1 left .. 1 right) where it has one. Where a scene checks its picture and sound for sudden
  changes, a change counts as planned only beside an event that says so; a sound stage places the sound by
  `side`. Keep `events` for the moments that matter: many small ones explain nothing.
- Real numbers: lengths in metres, masses in kilograms, gravity 9.81. A pendulum of 2 m swings in 2.8 s, not in
  one. Take sizes from the lead's modules, not from memory.
- It reads at this camera. The data cannot change after this stage: no later session may move a bound thing, so
  what a reviewer misses in the motion then stays missed. Before you hand in, look at your reel as a stranger
  would: every event the contract names must be readable in the frame, as a change of place, size or speed that
  somebody who does not know the story sees. Real numbers have ranges (a height, a load, a speed, a gust): inside
  the real range take the case that reads at this camera, and say in `SIM_NOTES.md` which events stay small in
  the frame and why.
- Parameters you can answer for. Take every constant of the model (a mass, a stiffness, a damping, the
  roughness of a ground, the strength of a gust) from the physical range of the real thing and from a stated
  source (the lead's dimensions, a table, a measurement, an estimate with its range), and name the source of
  each in `SIM_NOTES.md`.
- Damping and friction that a real thing has, not more: motion that dies in half a second reads as glue, motion
  that never dies reads as a machine.
- Nothing passes through anything: clamp against the floor and the stops of the rig, and check the ranges.
