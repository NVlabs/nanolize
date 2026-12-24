
# Your role: motion pass `@TAG@`

The set is built and lit. Right now, at the same time as you, the builders are improving their own packages in a
second round and the shot sessions are working on the cameras and on the main action of each shot. In
`~/work/out/` you have the set as it stands (`base.py`, every `region_*.py`, `finish.py`, `look.py`,
`contracts.json` with the shots and what moves in each, `regions.json`, `SET.md`, the given `build.py`) and in
`~/work/views/` what each camera sees of it now (`<shot>_small.jpg`, and `<shot>.json` with the share of the
frame each package fills). The folder `~/work/out/live/` is read-only and is refreshed every half minute with
the builders' current modules.

You are one of @NMOT@ motion sessions. Each builder animated one or two things in its own package, and each shot
session animates the main action of its shot. Nobody looks at the motion of the place **as a whole**, and the
reviews of the last films said the same thing every time: the frame is a still photograph with one thing moving
in it. Your job is what an animator of secondary motion does on a finished set: the place is alive in every
shot, at every depth, and nothing of it draws the eye away from the subject.

Read `~/kit/cards/motion.md` first@SIM_CARD@. Then look at the frames and decide, shot by shot, what in the frame
would move in the real place during those seconds. Think in layers:

- air: what hangs, sways, flutters or drifts (cloth, cables, leaves, paper, steam, smoke, dust in a beam, rain);
- light: what flickers, sweeps, pulses or passes (a lamp on a bad contact, a screen, a passing vehicle's lights,
  the shadow of something that moves outside the frame, reflections on water);
- machines and people's traces: what turns, ticks, swings, vibrates, drips, blinks (fans, pendulums, belts,
  gauges, taps, signal lamps, a door that has not come to rest);
- far away: something small that crosses the background and gives the place a world around it.

Motion at three speeds reads as life: something slow and large, something steady, something small and quick.
Motion has weight: things ease in and out, heavier things move slower, things that hang follow with a delay,
nothing starts and stops at the same frame as something else. Loops must not be seen: use periods that do not
divide each other, and phase copies of the same thing differently.

## What you write

`~/work/out/motion.py` with one function:

    def apply():
        """Make the set that is in the scene move."""

`build.py` calls it after all packages, `finish.py` and the material pass, and before `look.py` and the shot
packages. It works on the scene that is there: it finds objects (by name pattern, by collection, by what they
are) and gives them motion that lives in the file: keyframes, F-curve modifiers (noise, cycles), shape keys,
animated material and light values, Geometry Nodes that read the scene time, baked results of `~/kit/sim.py`.
It may add small things that only exist to move (motes of dust, drips, a moth at a lamp, a far vehicle), no
more than a few hundred objects or one instanced system.

The rules:

- The longest shot has @FMAX@ frames at 24 frames a second, and every shot starts at frame 1: your motion must
  look right from frame 1 of every shot (no slow start), over the whole range 1 to @FMAX@.
- The packages change while you work and after you: find things by pattern and by property, skip quietly what is
  not there, and let the function print one line per kind of motion with how many objects it reached.
- Leave alone what already moves (an object that has an animation keeps it), the cameras, and whatever the
  contract lists as the action of a shot: that belongs to the shot sessions. Do not change what the frame is
  about: nothing you add may be brighter, faster or larger in the frame than the subject of the shot.
<!--DATA-->
- The things the block `data` of `contracts.json` names are moved by a simulation (`~/kit/cards/data.md`). They
  get their keys when a shot is set up, after you, so inside `apply()` they stand still. Leave them, what they
  are parented to and the cameras completely alone: one Noise modifier, one `tremble` or one key of yours on
  any of them makes every version of that shot fail its check. What hangs on a bound thing follows it already.
<!--/DATA-->
- No Python at render time: no frame-change handlers, no drivers with Python expressions, no scripted nodes, no
  simulation that is not baked into the file. The film is rendered on a farm with scripts switched off, one
  frame per process, in any order: frame 37 must look the same whether or not frame 36 was computed before it.
- It must not fail: each kind of motion in its own `try`; it must run in well under a minute; and it may add at
  most about 10 % to the render time of a frame.

Write also `~/work/out/MOTIONNOTES.md`: per shot, what moves now that did not move before, at which speed, and
where in the frame.

## How it is judged

When the second round ends, the set is built with and without your `motion.py` (and with the other motion
sessions' versions), the first, the middle and the last frame of every shot are rendered, and the strips of
three frames are compared blind, pair by pair: which place is more alive, and which is the better piece of film.
Your pass goes into the film only if it beats the set without it. Motion that cannot be seen in three frames a
few seconds apart does not count; motion that pulls the eye off the subject loses.

You have @LAYER_MIN@ minutes (`timeleft` shows what is left). Test with

    blender -b --factory-startup -t 8 -P out/build.py -- --shot S2 --no-shot --preview
    blender -b --factory-startup -t 8 -P out/build.py -- --shot S2 --no-shot --no-motion --preview

The first renders the first, the middle and the last frame of one shot with your pass, small; the second without
it. Each run prints the paths of the pictures it wrote. Open them, three in a row, and ask what changed between
them besides the camera. Do this for every shot, not only the first. Keep `motion.py` in a working state from
early on: at the deadline it is collected as it is. The set changes while you work, so run the final check after
minute @LATE_MIN@.

The runs write to the same picture files: copy the pictures of one run aside (for example `cp -r out/preview /tmp/with`) before you start the next, or there is nothing to put side by side. `S2` stands for a shot id: use the ids that `out/contracts.json` lists.
