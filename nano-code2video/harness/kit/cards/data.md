# data.md: motion that comes from a simulation the team writes, and stays exactly that

**When.** The scene's contract has a block `data`. Then the motion of the things it names is computed, not
drawn: a program `out/simulate.py` steps a small model through time and writes `out/data/`; `build.py` keys
those numbers into every shot; the lock holds the saved file to them. Use it where cause and effect must be
seen (a load that swings after the arm stops, a ball that leaves a bumper, a needle that drives a thread),
where several things must agree to the millisecond, or where the motion goes on across a cut.

**One clock.** Second 0 is the start of frame 1 of the first shot. Frame `f` of a shot with `before` frames of
earlier shots is second `(before + f - 1) / fps`. The data starts a little before second 0 (`t0` is negative:
one frame for the shutter, plus the handle) and ends a little after the last frame. Reading outside it is an
error, never a guess.

**The program** (plain Python with numpy; it never imports `bpy`). It records every channel the contract
names, under that name (here `bob`, `arm` and `pull`, as in the example of the block `data`):

    import math, os, sys
    HERE = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, "/home/c2v/kit"); import channels

    L, H, G, C, M = 2.0, 3.0, 9.81, 0.1, 40.0   # the rope, the pivot's height, gravity, damping, the weight
    class State: angle, speed = 0.6, 0.0    # everything that changes, allocated once
    def step(s, dt, t):                     # semi-implicit Euler: the speed first, then the place with the NEW speed
        s.speed += (-G / L * math.sin(s.angle) - C * s.speed) * dt
        s.angle += s.speed * dt
    def record(s, t):                       # what the contract's channels get at this step: every one of them
        return dict(bob=(L * math.sin(s.angle), 0.0, H - L * math.cos(s.angle), 0.0, -s.angle, 0.0), arm=-s.angle,
                    pull=M * (G * math.cos(s.angle) + L * s.speed ** 2))
    def make(rate=480.0, **changes):        # a new state with the same step and record: what a test of the program calls
        s = State(); s.angle = changes.get('angle', s.angle)
        return s, step, record

    if __name__ == '__main__':              # so that importing the file for its constants runs nothing
        P = channels.plan(HERE)             # rate, t0, seconds, fps, frames, shots [{id, frames, before, led}]
        s, step, record = make(P['rate'])
        ch = channels.run(step, s, P['rate'], P['seconds'], record, t0=P['t0'])
        events = []                         # dict(t=seconds, kind='stop', ...): see Events below
        channels.save(HERE + '/data', P['rate'], ch, events, meta=dict(program='simulate.py', seed=7),
                      fps=P['fps'], frames=P['frames'], t0=P['t0'])

**How it is run, what `t` is, how many rows** (said here and nowhere else; the scheduler, `channels.py run` and
the proofs keep to it):

- *Entry.* The file is run as a program, with no arguments, from the folder above `out/`:
  `~/blender/4.5/python/bin/python3.11 out/simulate.py`. It finds its own folder (`HERE`), reads
  `HERE/contracts.json` through `channels.plan(HERE)` and writes `HERE/data/`, nothing else. It is run twice
  in a clean folder that holds what the lead handed over without its data (`out/contracts.json`, the lead's
  modules), your `out/simulate.py` and `ref/` where the scene has one: no other file of yours, so the program
  is one file. The two runs must give the same bytes. Imported (`import simulate`) it runs nothing: all that
  runs is under `if __name__ == '__main__':`, and `State`, `step(state, dt, t)` and `record(state, t)` are
  at module level for whoever imports it.
- *`t`.* Seconds on the scene's clock. `channels.run` records first and then steps: row 0 is
  `record(state, t0)`; `step(state, dt, t)` takes the state from `t` to `t + dt` (`dt = 1 / rate`, `t` is the
  START of the step) and `record(state, t + dt)` is the next row. `t0 = P['t0']` is a whole number of steps
  and lies one frame and the handle before the first led shot, so it is negative when that is the first
  shot: a thing that is let go "at second 0" is held in `step` while `t < 0`.
- *Rows.* `P['steps']` of them, `P['seconds'] * rate + 1`: row `i` of every channel is second `t0 + i / rate`,
  and the last row is at or after one frame and the handle beyond the last led shot. A frame holds
  `rate / fps` rows (20 at 480 steps a second and 24 frames a second); frame `f` of a shot is row
  `((before + f - 1) / fps - t0) * rate`, and `D.frame()` reads between rows.

- **Parameters from physical ranges and stated sources.** Every constant (a mass, a stiffness, a damping, the
  roughness of a ground) is what such a thing has in the world, and `SIM_NOTES.md` names where each came from
  (the lead's dimensions, a table, a measurement, an estimate with its range).
- **Stable.** Explicit Euler gains energy on every swing; update the speed first and move with the new speed.
  The step must be small against the fastest thing in the model: with a spring of stiffness `k` on a mass `m`,
  keep `dt < 0.2 * sqrt(m / k)`; a stiff contact (a bounce, a stop) wants 500 to 2000 steps a second. If the
  contract's rate is lower than the model needs, take several inner steps per recorded step inside `step`.
  Halve the step once: if the motion changes visibly, it was too large.
- **Bounded.** Clamp where the real thing has a stop (a floor, a joint limit, a cable that cannot push) and take
  the speed away with it, or the model stores energy the thing never had. `channels.run` stops at the first
  value that is not a number and says at which step.
- **Cheap.** No array is created inside `step`: keep the state in a few preallocated arrays or plain floats. A
  loop of 20,000 steps of plain arithmetic takes well under a second; the scheduler's run of your program has
  a limit of a few minutes.
- **The same bytes every time.** `random.Random(seed)` or `numpy.random.default_rng(seed)`, never the clock, no
  thread, no dictionary of sets, no file listing. `channels.save` writes the same file for the same numbers.
  Check: `~/blender/4.5/python/bin/python3.11 ~/kit/channels.py run out/simulate.py SECONDS` runs it twice
  and compares (SECONDS: the limit of one run that your task names; 240 without it).
- **A pose** is `(x, y, z, rx, ry, rz)` in metres and radians (Euler XYZ, kept continuous) or
  `(x, y, z, w, qx, qy, qz)`; **a value** is one number, or a few for a vector property.
- **Events** for the sound and the checks: a list of `dict(t=seconds, kind='bounce', ...)` on the same clock,
  passed to `save`. Find the moment between two steps (where the sign changes), not the step after it. An event
  may also carry `shows` (what is seen: `impact`, `flash`, `switch`, `flicker`, `cut`, `hold`, `silence`),
  `"sound": true` (heard as a jump) and `side` (-1 left .. 1 right): the checks and the sound stage of a scene
  that has them read these.
- **What the renderer does with it.** The build keys every step as it is, straight lines between. A thing that
  moves (an object, a bone, a shape key) is smeared over the exposure by motion blur, so its steps inside a
  frame are seen. A value that is not a place (a light's power, a material input, a lens) and anything with
  motion blur off is read once per frame: what changes faster than half the frame rate there turns into a
  false slow flicker. Average such a channel over the frame in the program before you save it, and keep the
  fast part in channels that move things.
- **More than channels.** A table another session reads (rows for the sound, a state a shot's build draws from,
  the ground a thing runs on) is an extra file of the same folder:
  `channels.extra(HERE + '/data', 'owner_what.npz', {'rows': a}, what='one sentence', clock={'rate': r, 't0': t0},
  columns={'rows': ['t', 'x']}, units={'rows': ['s', 'm']})`; `clock={'column': 't'}` when each row has its own
  second, `None` for a table that is no series; `.npy`, `.json` and `.jsonl` work the same way; `fixed=True`
  marks a file of the lead that a simulation session must write with the same bytes. Extra files are compared
  between the two runs, kept and carried like the channels. Read one with `numpy.load` and the `.about.json`
  beside it. Nothing else may lie in `out/data/`, and a shot's build writes nothing there.

**In the scene nobody keys the bound things.** The contract binds a channel `to` an object (or a bone, a shape
key, a node input, a lens); `build.py` keys it right after `base.setup_shot()` and once more after the shot's
module, at every step, between frames too, and prints `BUILD data ...`. The object must exist by then, under the
name the contract gives: the lead's `base.py` makes the rig (empties are enough), builders parent their
geometry to it. What is yours to do with a bound thing: parent to it, constrain to it, read it. What is made
from a bound thing's motion when it is built (a veil of drops that leaves out the inside of a moving
shelter, `wet.md`) is made in the shot's module, where the keys already are: in `setup_shot` and in a
region's build the thing still stands in its rest pose.

    import base; OUT = os.path.dirname(os.path.abspath(base.__file__))       # out/, wherever your module lies
    D, me = channels.load(os.path.join(OUT, 'data')), channels.shot(OUT, 'S2')   # me['before']: the frames of the shots before S2
    x = D.frame('bob', 30.5, frames_before=me['before'])[:3]                 # where the bob is at frame 30.5 of S2
    hits = [f for f in (e['t'] * me['fps'] - me['before'] + 1 for e in D.events('bounce')) if 1 <= f < me['frames'] + 1]   # the bounces inside S2, as its frames
    channels.bake(dust, 'scale', mine, D.rate, t0=D.t0, frames_before=me['before'])   # your own thing from your own numbers, one row per step

`out/data/NOTES.md`, where it is there, is what the author of the simulation wrote for you: what is simulated,
its numbers, the moments worth looking at. A finish works on a locked shot: it finds the same folder at
`src/data/`.

A package of the set does not know which shot is being built: for a thing of yours that must follow a bound
thing in time, parent it or constrain it (Copy Location, Copy Rotation, Damped Track) to the bound object; keys
computed from the data for one shot belong in that shot's module.

**What the lock refuses** (each is a rule in `check.json`, and a candidate that fails one is not chosen):

- `data_match_ok`: a bound curve that is not the data any more. Do not move, scale, smooth, retime or re-key
  a bound thing; do not add a driver, an NLA strip, a delta transform or time remapping; do not change its
  rotation mode, and put no constraint on it. To place the whole experiment elsewhere, move its parent, in
  `base.py`. The same rule holds a thing that rides the data (the contract's `rides`, and every camera the
  rig hangs on a bound thing): it stays parented to what it rides, with no constraint, driver or keys of its
  own that move it. You may choose its lens and, where the contract allows, where it sits; never how it moves.
  (A mount that moves against what carries it is a bound thing of its own: it gets a pose channel, and the
  camera fixed to it rides that channel, not the carrier's.)
- `data_noise_ok`: a noise modifier or a `tremble` bake on a bound thing, on what carries it, or on the camera
  (the contract's `no_noise` says whether the camera is included). The shake of such a scene is in the data.
- `data_sampling_ok`: a bound thing that turns inside one exposure (a strike, a bounce) while the objects that
  hang on it have motion blur off or too few `motion_steps` (a shape key: deformation motion blur off).
  `build.py` raises the steps where it is needed; do not lower them, and do not switch motion blur off on
  those objects. A turn so fast that the renderer's most samples (129 in an exposure) cannot follow it fails
  whatever the steps: that is for the simulation or the shutter to change, not for the shot.

Check a saved shot yourself: `blender -b out/scene_s1.blend --python-exit-code 1 -P ~/kit/channels.py -- rules S1`.
