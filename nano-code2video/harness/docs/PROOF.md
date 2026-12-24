# Proof: evidence that the motion comes from the data, and that the data is physics

A scene may be led by data: a program (`out/simulate.py`) integrates something with a fixed step and writes
`out/data/`, and the things in the picture are keyed from those numbers. Three questions are then fair, and this
package answers each with something that can be shown:

| question | answer | where |
|---|---|---|
| Is the program a simulation, or a filter over noise? | test routines that run the program again with something changed | `kit/proofs.py`, card `kit/cards/proof.md` |
| Does the picture move as the data says? | the shift of the rendered frames, measured, against the shift the data predicts through the camera | `kit/proofs.py frames`, `kit/prooftrack.py` |
| Can a viewer see it? | a film of the curves, with the present moment marked, beside the picture | `kit/telemetry.py film` |

Nothing here knows what the scene is about. It works the same for a crane that lowers a load, a pinball run, a
pendulum clock, a boat at a quay.

## The proof run of a run

    tools/job.sh tools/proofrun_job.sh RUN                 # a finished run, or one whose shots are locked
    python3 drivers/proofrun.py RUN [--shot S1] [--no-program] [--no-picture] [--no-telemetry] [--burst N] [--out DIR] [--other-release]

One CPU job, no GPU, no model session; a few minutes. Do not run it on a login node. It writes `RUN/proof/`:

| file | what |
|---|---|
| `PROOF.md` | the report: one line per test, then each test with its sentence, its table and its plot |
| `proof.json` | every table as numbers and hashes of the data files and program |
| `proof/*.png` | the plots |
| `telemetry_<SHOT>/telemetry.mp4` | the telemetry film of the shot |
| `telemetry_<SHOT>/beside.mp4` | the run's film of that shot with the telemetry under it (or right of it) and the film's sound |
| `track_<SHOT>.json` | where the data, and where the saved file, put the regions of the frame at each frame |
| `state.json`, `done.json`, `proof.log` | the summary, and what the task printed |

What it does, in this order; a part that cannot run says why and the others go on:

1. **Which bytes.** The SHA-256 of `data/channels.npz`, `data/events.jsonl`, `data/META.json` and the program, as
   read from `RUN/set/`, and of every other file the pin names (what another package keeps beside the data), against
   the map the run pinned: the key `pin` of `RUN/data/choice.json`, or of `data` in the record of stage 2 (never a
   candidate's map). All four names must be pinned and be those bytes: a pin of a part, other bytes or a missing
   file are "not as expected", and everything after speaks of the bytes that were read.
2. **What the locks said**: `data_match_ok`, `data_noise_ok`, `data_sampling_ok` of the `check/check.json` of every
   led shot, each of which must be the literal `true`, and the lock's own pin (`data.pin`), which must be the run's.
3. **The program, twice**, the way the scene runs it: through the data lane's own function where the kit has it
   (`kit/channels.py run_program`: twice, each time from the folder above `out/`, the kit on its path, one thread;
   the same bytes both times), in a copy of the program's folder without its data (its neighbours of any kind, a
   module in a sub-folder, the scene's contract; no scene files or pictures); in a kit without the lane, the
   same by this package's own two runs. Then the data the film was made from against it: the same clock (rate,
   start), the same channels, the same events. Data marked `provisional` is reported and not judged.
4. **The tests of the program**: the places in its text that are named like a source of chance, with their lines (a
   report that says what it read: one file, by names; what it imports is not read, and a generator reached
   another way, a hash or a table does not show), two runs through `make()`, the step rates (the rate the data was made at is always among
   them and needs a finer one to stand against), and whatever the program declares in `PROOF`. The step rates are
   judged by how the difference from the finest run behaves, not by its share of the channel's range alone: a curve
   `converges` when the difference is within 2 % (rms) of the range and its fast part (what is faster than about a
   second) either shrinks with the step as the error of an integration does, or is under 5 % of the channel's own
   fast part. `converging` (it shrinks, but is more than 2 %) and `differs at moments` (a switch or a contact that
   falls a step earlier or later) are reports. A difference that neither shrinks nor is small (`statistics only`,
   `depends on the step`) is held against the program: numbers drawn at every step and added to a channel after
   the dynamics read so, however far the channel travels. What it cannot see: a draw under 5 % of the channel's
   own fast motion, and anything a program does the same way at every rate.
5. **The ranges the contract states** (`proof.ranges`).
6. **The camera against the data** and **the picture against the data**, for each shot the data leads: the camera
   of the saved file against the camera the data alone gives (exact, no picture), then the rendered frames.
7. **The telemetry film** of each such shot.

A test is "as expected" (a stated expectation was met), "not as expected", "did not run" (the evidence is missing:
a program that raises or cannot be driven, a led shot without a saved file or without frames, data that cannot be
read; it counts against the run like a failed expectation), "not checked" (the picture of a shot whose lens bends
lines), "NO VERDICT" (a check that owes a verdict could not
give one: the picture of a shot the data moves, with too little confirmed; what it was to show is then not shown,
and `state.json` and `proof.json` name it under `open`) or "a report" (nothing was stated: a reader judges).
What was left out on request (`--no-program` ...) is named at the head of the report. The exit code is 0 when the
report was written, whatever it says: read `ok`, `failed` and `open` of `state.json`, not the exit code.

The program of a run was written by a session, so the job runs it in the sandbox every task runs in (`node/box.sh`),
with the run read-only. `--no-box` runs it as it is. The work is done in a scratch folder of its own inside the
output folder; nothing else there is touched, except what an earlier proof published there (its report, plots,
tracks and telemetry films), which the new report replaces. A run that pinned its release is proven with that
install: another one is refused (exit 2) unless `--other-release` is given, and then the report says so.

## The picture against the data

    python3 kit/proofs.py frames RUN_OR_FOLDER --shot S1 [--channel cam] [--box x0,y0,x1,y1] [--out DIR] [--burst N]

For regions of the frame (the shot's `targets` of the contract and a 4 x 3 grid, or the boxes given) two paths on
the screen are computed in Blender, without rendering: `file`, the saved shot as it is, and `data`, the same shot
with every action and NLA track taken off and only the bound channels set, from the data folder, at each frame's
moment on the scene's clock. The rendered frames give a third: the shift of each region from one frame to the
next, by phase correlation (numpy). Both are compared on both axes, with the mean step taken out, at the frames'
own moments and at the data's own size: `agreement` is 2 a.b / (a.a + b.b), which is 1 only for the same motion, of
the same size, at the same time. The best lag and the size at it are given beside it; they excuse nothing. Per
region, the first that applies:

| verdict | means |
|---|---|
| nothing to compare | neither path moves here |
| moved, and not by the data | the `data` path does not move here and the picture agrees with the `file` path: a camera or a thing that no channel leads moves it. A report: the data claims nothing there, and this proof says nothing for that motion |
| moved by something else (not as expected) | the `file` path is not the `data` path (they differ by a tenth of the data's own motion or more: the column "the file adds"), or the picture agrees with the file and not with the data: something that is not a bound channel moves this region. A tremble keyed on top of the data shows this way however small it is against the data; so does a curve with a noise modifier or anything animated by hand in the region |
| the data's motion at another time (not as expected) | the picture agrees with the data once it is moved by half a frame or more, and clearly better than where it is |
| the data's motion at another size (not as expected) | the same motion (correlation 0.9 or more) but 0.9 times the data's size or less, or 1.1 times or more |
| goes with the data | agreement of 0.9 or more at the data's size. No more is said by a picture: alike in time and size, to within what the measurement holds |
| follows in part | less than that, and a correlation of 0.5 or more once the best lag and size are allowed: things cross the region, it turns, or the picture carries a motion that neither path gives. Not confirmed |
| does not follow | none of these: no evidence either way |

A shot is "not as expected" when one region is; "as expected" when at least half of the regions that the data
moves go with it; otherwise it has NO VERDICT: the sentence says that too little could be confirmed, and the
report's first table and the summary line name the shot. A motion that neither path gives (something outside the
file's objects, a shift in the compositor for one) is seen only as lost agreement: from about half of the data's
own motion a region no longer follows; below that it cannot be told from the tracker's own error. Every
frame of the shot is read (a finished run: all the farm's frames, each held to its receipt and to the digest of
the saved file the plan names); where fewer are read (a burst, a reel that was cut short) the sentence names the
frames and says SAMPLED. On honest renders of the test scene the regions that follow had an agreement of 0.94 to
0.995, a size of 0.96 to 1.05 and a lag within 0.03 frames; the limits above are set from those and from made-up
frames, not from a production's footage.

**The camera by itself.** Between the saved file and the data nothing has to be measured: `kit/prooftrack.py`
follows 25 points that stand still far away, and the camera's place, once as the file has them and once as the
bound channels alone give them (`camera` in the track). `proofs.camera_alone(track)` compares their steps from
frame to frame. What the file has beyond the data and that is faster than a move (a steady move beside the data
is taken out: the nearer of a running median and a local parabola over about a second) may be 2 % of the data's
own fast motion, or 0.00002 of the frame's width, 0.1 mm of place and 0.00002 rad of turning (the row of the
camera's turn; `CAM_FLOOR`). More, and the report's row "The camera
against the data: S1" reads "not as expected" (THE CAMERA IS MOVED BY SOMETHING THAT IS NOT THE DATA, with how
many times what may be) and the picture's row with it, whatever the regions say; where the contract's
`data.no_noise` is `"bound"` or false the camera is free and the same finding is a report. A camera that the file
moves steadily beside the data (a pan, a travel) and without a tremble is a report as well: not the data alone,
and for a reader to judge. This is the part that
excludes a tremble keyed by hand, a swing made larger and a camera a frame early or late in the file; it compares
the file with the data. Between the file and the rendered picture only the regions stand: "goes with the data".

A pane the camera carries (`c2v_before_lens`) and clear glass (a window) are looked through, not at, and the
track's notes name them. A lens that bends lines (a panoramic camera, the small camera of `camera_kind`) is not
projected here: the track says `lens: bent`, the picture's row reads "not checked", and the camera's row stands
alone (both of its paths go through the same plain projection, so the ratio to what may be stays right).

Only frames that follow each other are compared. A finished run has the farm's frames. A locked run has none. A
lock's reel is read when it holds every frame and its record names the SHA-256 of each (`check/reel.json` with
`every` 1 and `sha256`; a frame that is missing or is not those bytes is left out, and that is said); pictures a lock
made before a later finish of the shot are not used for the finished file; a reel of every 4th frame cannot
show a movement that turns several times a second, so it is never used: a burst of `--burst` frames (default 48)
is rendered for the check, 640 wide, 16 samples, on the CPU, where the bound channels move most. With motion blur
whose shutter opens on the frame, the middle of the exposure is compared.

Limits: a region is followed as a rigid thing (a mesh bent by bones is followed by its object's placement); a
panoramic camera is projected as a plain one; a region where things move against each other reads "in part". The
mean shift of a region is taken out before the comparison, so a steady camera move beside the data changes
nothing; a move that speeds up and slows down, keyed by hand, is motion the data does not give: in a region the data
also moves it reads "moved by something else", whether it is a camera or one thing in the region. The check cannot
tell a tremble added on purpose from a thing that is rightly animated by hand: it names the region and what is in it.

## The character of the picture's motion

    python3 kit/proofs.py character DATA --camera cam --fov 100 --points 960,540,far 1060,935,1.0 [--carrier body]
            [--frames A:B --frames-before N | --seconds A:B] [--fps 24] [--rate 30] [--size 1920x1080]
            [--reference PACK] [--cutoff 1 --bands 1:2,2:4,4:8,8:] [--out DIR]

How a point of the picture moves, as an eye judges it (the table of `proofs.character(track, fps)`): the swing
faster than once a second as RMS, 99th percentile and largest; the share of its power in bands; its likeness to
itself after 0.1 and 0.2 s; kurtosis; the line it lies along; the
range of the slow part; the step from frame to frame; and the same for each half of the take. The track is either
predicted from the data with numpy alone (a camera's pose channel, a field of view, points with depths: seconds,
before anything is built or rendered) or measured on frames by the picture check. `proofs.compare_character(a, b)`
sets two beside each other with words on what differs, as shares of the picture height; it never passes or fails
anything.

**The table describes motion, and the proof does not judge by it.** No row of it is "as expected" or not, and
nothing in the proof passes or fails on likeness to footage. A comparison with measured footage is a report a
film may ask for (its pack holds a measured film, or `--reference`).
The split and the bands are taken from no film: the split is once a second (`cutoff`, the same second the
camera's comparison and the step rates use for "fast"), the bands are octaves from the split up to half the
pictures a second, the fastest swing a row of pictures can show (1-2, 2-4, 4-8 and above 8 at 24 or 30). A film
that wants others states them (`bands=[(lo, hi), ...]`, `--cutoff`, `--bands`).

The method is plain (the fitted line taken out, a plain transform, the part under the split slow and the rest
fast, a Hann window for the bands), so the same numbers can be computed for any footage. A pack with
`clip/measure/shift_<region>.npy` (the steps from frame to frame as its tracker gave them: place(i) -
place(i + 1), down counted positive) and a `measure.json` beside them that states `fps` and `height` of that film
(without the statement nothing is set beside, and the log says so: no rate is assumed for footage) is found by
the proof run in `RUN/ref` (or config `ref`). The report then
has, for the region of each led shot that goes with the data best: what the data predicts, what the frames show,
the two beside each other, and the measured track, brought to the reference's rate, beside each region of the
reference film.

Limits: a track under 2 s says nothing. The proof run measures on stretches of at most 120 frames in a row
(5 s at 24), where the bands are coarse; the command on the data gives the whole take. Moments are sampled, not the
mean over an open shutter. Ranges, the largest step and the kurtosis are made by one or two events and grow with
the length of a take.

## The telemetry film

    python3 kit/telemetry.py film DATA_FOLDER --frames 1:240 --out DIR [--frames-before N] [--beside FILM.mp4]
            [--channels a,b[2]] [--gauges lever] [--events contact] [--window 8] [--size 1920x1080] [--place under|right]

A strip chart that scrolls under a fixed mark for the present moment, one row per channel with its value now, a
bar for each gauge, and a lane of event ticks with their kinds. Alone it is 1920 x 1080; with `--beside` it is a
band under the film (1920 x 480) or a panel right of it, joined with the film's own sound. Frame f of a shot with
N frames of earlier shots before it is the moment (N + f - 1) / fps of the scene (`--frames-before N`); where the
data does not reach, the curves end and the value shows `-`. No plotting library: `kit/telemetry.py` draws into
numpy pictures and writes PNG itself; ffmpeg only encodes. 960 frames of 1920 x 1080 took 13 s on 8 cores.

## In a scene

    "proof": true            config.json; default false
    "proof_min": 60          minutes the task may take; it waits for the film for at most half of them

The card `proof.md` is listed where sessions get the list of cards, in a scene with `proof` and in every scene
led by data (config `data`) whether or not `proof` is set; the same switch holds for `must_cards`. Without either
switch no prompt of a team or a solo scene changes by a byte, also when `must_cards` names the card (a card of that
name in a kit of an experiment, which is not this package's, stays listed). With `proof` a scene whose contract has
the block `data` gets one CPU task (`proof_scene`, run with the run's own kit) when the farm's frames are admitted.
It does its work, waits for the film, and puts the telemetry beside it. Nothing waits for it and nothing fails
because of it. `RUN/proof/state.json` says what became of it:

| state | means |
|---|---|
| `done` | the report of the task as it was asked is in `RUN/proof/`; `ok` and `failed` say what it found |
| `late` | the task had not ended when the scene looked: `python3 drivers/proofrun.py RUN --collect` reads it later |
| `not started` | the scene ended with the task still in the queue, and no worker will take it: run `python3 drivers/proofrun.py RUN` (the operator's command) on the finished run |
| `invalid` | there is an answer but not to this question: the contract, the data or the program changed since it was asked, the answer is of another attempt, or its summary and its report disagree. The old report is set aside (`RUN/proof-before-*`) and nothing says `done` |

A redo from the farm or from the shots (`redo.py`) takes `RUN/proof` away with the farm it spoke of.

The contract may say what the proof shows (optional field, kept as written where it is written):

    "proof": {"ranges": [{"channel": "body", "index": 2, "of": "acceleration", "measure": "rms", "between": [1, 6], "unit": "m/s2"}],
              "telemetry": {"channels": ["body[2]", "speed"], "gauges": ["lever"], "events": ["contact"], "window": 8,
                            "title": "...", "place": "under"}}

Without `telemetry` the panel shows the first six channels and, as gauges, the `value` channels of `data`.

## What a program gives the tests

One function, `make(rate=480.0, **changes) -> (state, step, read)`, and optionally a dictionary `PROOF` that
states what should come out. See `kit/cards/proof.md` for the protocol. `python3 kit/proofs.py run
out/simulate.py` writes `out/PROOF.md`; run alone like this, a test that names no rate runs at the program's own
(its `RATE`, else the default of its `rate`, else 480).


### Example declarations

    PROOF = dict(seconds=8.0, rates=(240, 480, 960),
        ringdown=[dict(change=dict(push=None, x0=0.05), channel='x', expect=dict(hz=(1.9, 2.1), zeta=(0.04, 0.06)))],
        sweep=[dict(input='push', output='x', f0=0.5, f1=8.0, amp=1.0, expect=dict(peaks=1))],
        step=[dict(input='push', output='x', step=1.0, at=1.0)],
        cause=[dict(change=dict(bump=None), at=2.0, moves=['x', 'tilt'], still=['lamp'], what='the bump taken away'),
               dict(change=dict(push=None, bump=None), rest=['x', 'tilt'], what='every input held')],
        ranges=[dict(channel='x', measure='absmax', between=(0.0, 0.3), unit='m', what='how far it travels')])

**Single routines** (each returns its table and keeps it; `proofs.report('out')` writes all that was kept):

    import sys; sys.path.insert(0, "/home/c2v/kit"); import proofs
    r = proofs.runner('out/simulate.py')(rate=480, seconds=6, push=None, x0=0.05)     # one run: r['x'], r.rate, r.t
    proofs.ringdown(r['x'], 480)         # hz, zeta by a fit and by the decrement; says so when it is not one mode
    f, p = proofs.spectrum(r['x'], 480)  # Welch; proofs.bands(x, rate, [(0, 2), (2, 8)]): where the motion is
    proofs.converge('out/simulate.py'); proofs.cause('out/simulate.py', dict(bump=None), dict(at=2.0, moves=['x']))
    proofs.no_hidden_noise(open('out/simulate.py').read()); proofs.ranges('out/data', [dict(channel='x', measure='rms', between=(1, 6))])
