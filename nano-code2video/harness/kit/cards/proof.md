# proof.md: show that the motion is a simulation, not a filter over noise

**For the session that writes a scene's simulation program** (`out/simulate.py`, the program behind `out/data/`).
A film whose motion comes from data will be asked to show it. Three things, all on this screen: give the tests one
function, run them yourself, hand in what they wrote.

**1. One function more.** What the program is, its clock and how it is run are in `data.md`, and only there. The
proof asks one thing beside it: a function at module level that gives a fresh simulation at any step rate, made of
the same `step` and `record` your own run uses, so that what is tested is what made the data:

    def make(rate=480.0, **changes):                    # one fresh simulation at this step rate
        ...
        return state, step, record                      # the state, step(state, dt, t) and record(state, t) of data.md

`changes` are what a test may alter, by names you choose: a number replaces a parameter (`mass=2.0`), `None` takes
a thing away (`bump=None`), a function of the seconds replaces an input (`push=lambda t: ...`). A program that
cannot step in Python gives `run(rate=480.0, seconds=10.0, **changes) -> {"channel": values}` instead. A test starts
its own run at `t = 0`; one that names no rate runs at the program's own (its `RATE`, else the default of its
`rate`, else 480).

**2. Say what should come out** (a dictionary `PROOF`, optional; name a step rate finer than the one the data is
made at), and run the tests:

    PROOF = dict(seconds=8, rates=(240, 480, 960),
                 cause=[dict(change=dict(push=None), at=2.0, moves=['x'], still=['lamp'], what='the push taken away')],
                 ranges=[dict(channel='x', measure='absmax', between=(0, 0.3), unit='m')])

    ~/blender/4.5/python/bin/python3.11 ~/kit/proofs.py run out/simulate.py     # exit 1: not as expected, or did not run

They run the program twice (the same numbers?) and at each step rate (do the curves come together?), take away
what `cause` names (does the difference begin then, there, and nowhere else?), hold the data against your `ranges`
and list where the program draws random numbers. Entries `ringdown`, `sweep` and `step` test a part's own
frequency and damping, its answer to a sine and to a jump: the head of `~/kit/proofs.py` has their fields.

**3. Hand in** `out/PROOF.md`, `out/proof.json` and `out/proof/`. "Not as expected" and "did not run" are yours to
repair or to explain; a test you leave out is missing from the report.

Noise is not forbidden. A rough ground or a gust is an **input**: seed it, and let the outputs follow from it
through `step`. What must not be: a channel that is noise with a filter over it, a tremble added to an output,
anything that changes between two runs. The list of random sources reads the program's text; a call made
indirectly can escape it, so it is not a proof that there is none.

**How your camera will move the picture, before a frame is rendered** (numpy alone, seconds: run it on every try):

    ~/blender/4.5/python/bin/python3.11 ~/kit/proofs.py character out/data --camera cam --fov 100 \
        --points 960,540,far 1060,935,1.0 [--carrier body] [--frames 1:240] [--reference ~/work/ref] [--out out/character]

`--camera` is the camera's pose channel, `--fov` the degrees the picture covers across, a point is `x,y,depth`: the
pixel where it is seen at rest and its metres along the view (`far`: only turning moves it), `--carrier` the pose
channel of the thing the points are fixed to (without it: the world). The table says, across and up-down, what an
eye judges a moving picture by: the swing faster than once a second (RMS, 99th percentile), where its power lies
(octaves up to half the pictures a second; `--cutoff` and `--bands` give others), how long a swing lasts (its
likeness to itself after 0.1 and 0.2 s: negative
then positive is a ring), kurtosis (3: an even tremble; more: single hits), the line it lies along, the range of
the slow part, the largest step between two frames, and each half of the take. Where the scene has a measured
reference film, the same table of that film stands beside yours, with words on what differs. The table describes
motion; the proof does not judge by it. `proofs.character(track, fps)` gives the same for
any track of a point in pixels, `proofs.compare_character(a, b)` sets two beside each other.

**After the film**, where the scene's config asks for the proof, the same tests run on the finished run. The camera
of every saved shot is compared with the camera the data alone gives, exactly and without a picture: a tremble
keyed on top of a bound thing shows there, however small (of its place, of a far point in the picture, and of
its turning: 0.00002 rad). The rendered frames are held against the data as well: a
region goes with it only at the data's own size and at the data's own time.
