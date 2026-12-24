# Reviewing motion

## Before choosing the simulation

Set `data` and `motion_review` to true. Set `sim_cands` to 2 for a choice. With one, including in solo mode,
the same seat checks the single simulation. The normal contract, fixed-file, size and repeatability checks
run first. A version they refuse gets no vote. With none the old `sim_fallback` rule still applies and the
record says there was no reproducible candidate to review.

One GPU task per candidate and led shot renders the lead's blockout through its own camera at every film
frame, in parallel where devices are free. Each has the set preview clock (`set_min`). This is an early
view of direction and timing. A final lens, set or exposure can change what reads. Each task keeps these
files under `s/draft_NAME_SHOT/work/out/`.

- `draft/` holds the pictures at 240 pixels wide (eight across the normal 1920 pixel judge image) with at
  most four samples, a quarter of the reel's first test. `check/motion.png` shows consecutive bursts at
  planned moments, reported events, changes of direction and across the shot where space permits. Read
  the frame numbers. Below is one horizontal scan line over time, chosen for change. Time runs right.
- `check/timeline.json` gives every contract component at every film frame, rates per second over adjacent
  frames, sign changes, span, event times and which frames the bursts cover. Components start at zero.
  Pose rotations follow the binding's unwrap and quaternion sign convention. A component rate is not
  the speed of a point carried by the rig. These measurements describe the data, including bindings the
  blockout could not show. The seat sees the summaries, the first 20 direction changes per component,
  the first 30 events and up to 16 varying traces per shot to fit the sheet.

The usual ballot checks apply. The seat must rank each letter exactly once, cite a frame of a led shot
and make a choice. A lost draft, empty vote, rejection or unobserved motion stops the run before any
candidate is frozen. Check the draft log and the `rank_motion` seat. A new simulation requires a new run.
The order, observations, draft receipts and independent checks are in `data/choice.json` under `review`
and in the stage record. The winning pin still comes from the scheduler's rerun.

### Optional independent measurements

Supply `motion_holdout` in the scene config. For example, a reading of a swing angle at four consecutive
film frames, in radians, with uncertainty stated by the operator, could be

    [{"source":"second sensor", "shot":"S1", "first":4, "channel":"arm", "unit":"rad",
      "values":[0.47,0.44,0.41,0.38], "tolerance":0.01}]

`first` counts from 1 in the shot. `component` defaults to 0. Use the channel's units and sign convention
(for poses, metres then radians or dimensionless `quaternion component`). Agree on shot and channel
names and units in the brief so the lead can declare them. Keep the validation series itself outside
the brief, handover and reference pack. Only the scheduler reads the config measurements. It
shows the judge absolute errors over tolerance and steps opposite to a measured change larger than
twice that tolerance (both endpoints have uncertainty). No clip-specific score decides the choice.

List every fitting source by stable ID in `fit_sources` in the simulation's `channels.save` metadata, even
if the list is empty. With measurements, missing declarations, shared IDs, missing components and wrong
units stop the comparison. A declaration cannot detect an undisclosed fit or the same source renamed.

## While a shot can still be repaired

Set `time_preview_min` to a positive number of minutes. This is a clock per GPU task. It must fit a node (234 minutes at most, like the lock). Zero (default)
adds no tasks, role text or records. For each valid shot version, including solo locks, render the saved
file on a separate node. Eligible fixes, revisions and finishes get their own strips. Each batch can
use several GPUs at once. Budget for the extra locks' previews and, with a look pass, another batch
before finishing. The clock starts when the task gets a GPU. A task can run out of time. Its absence
is recorded as **not observed** and the usual diagnostics are still available.

The files of version NAME are in `s/time_NAME/work/out/time/`.

- `pair.png` shows the same film frames twice. Above are sharp diagnostics with the saved compositor.
  Below are the frames at the saved shutter. When `film_look` is on the lower row goes through the farm's
  EXR, camera and film code, including the grain seed and farm frame numbers. Before the finish vote
  these show the look as it would stand without a later finish. A revision is seen before any finish
  reapplied to the winner. The shot, check, repair and finish judges see the new view with the old.
  A comparison can skip the judges only if both pairs agree. A control twin repeats one side in both.
- `preview.json` names the source file by hash, rendered frames, pair, samples, shutter in frames,
  exposure, raster and limitations. Five frames give a moment and its two neighbours on either side.
  This leaves 384 pixels per picture on a 1920 pixel judge image. A tight clock can leave three.
  The preview uses up to the reel's first 16 samples. Grain at this size, thin features, noise and
  a camera metered on this history can all differ from the final render. The lower row and the other
  observed frames are in `frames/`. The renderer tries the named moment, bursts around the lock's
  grid, then the remaining frames. Read coverage before judging.
- `audit.json` and `xt.jpg` give the measurements and three scan lines over time. Time runs down,
  red marks a gap, amber a cut. Each finding names its own crop strip. The elected shot's findings
  go in `reviews/SHOT.md`, with files under `proof/time/` for the fix session. A finding alone can
  open that session if fixes are enabled. An intentional pulse or motion can trip a detector. Compare
  with the plan at that place and time. A finding never means the whole shot failed.

## After the farm

The same check runs on CPU beside encoding, after the farm look and any QC replacements, with
`qc_min` minutes (default 30). The scheduler waits for that task. Read `time` in `stage/7-film.json`
or the film entry of the run report. `s/time_farm/work/out/time/SHOT/` holds each shot's full timeline,
slices and crops. It measures the farm PNGs before graphics, cutting or encoding. The audit counts only
shot frames, excluding extra handles, and accepts pixels only against the frame receipts. A sparse
`farm_frames` selection reports the gaps against the entire shot. No change is measured across a shot
boundary, a declared cut, or a missing frame.

Frame numbers count from one within the shot. `ev` is the log base two of mean display luminance
relative to white, using sRGB decoding and the camera kit's luminance weights. Black has no finite
reading. `camera_ev` is the view exposure plus the kit camera's gain, or the exposure of the matching
post pass, where available. The two are distinct. `d_ev` and `d_camera_ev` are steps since the previous
frame. A pump is a brief reversal of the setting or a coherent reversal of the picture level. The camera
threshold is half the finest step of the camera kit to ignore roundoff. Picture thresholds come from
`kit/qc/qc.py`'s defaults. The check measures the QC detail grid at up to the reel width of 480 pixels.
It looks for local changes that alternate coherently in a colour channel, allowing holds up to
QC's `step_side` frames between changes. The strip shows both the change and the return, even after a
hold. It also checks for unusual steps or excursions beyond both neighbours. Adjacent regions with different spans retain separate findings. A moving object can trigger
one, and very fine or slow changes can escape these tests. The crop strips come from the source frames.

## When a process has to read

With the preview enabled the lead or solo author gets `roles/PROCESS.md`. Each shot must
include `processes`, a list, empty for a shot without a process. For example, consider a test light
that should come on against a steady wall. A plan for that shot might give

    [{"what":"The left half lights up","source":"Lighting cue and test chart",
      "box":[0,0,0.5,1],"key":[0.5,0,1,1],"threshold_ev":1,
      "phases":[
        {"phase":"before","frames":[1,4],"extent":[0,0.1],"brightness":[-0.2,0.2],"never":"No flash."},
        {"phase":"lit","frames":[5,9],"extent":[0.9,1],"brightness":[1.25,2.5],"never":"No second onset."}
      ]}]

These are example readings. The plan supplies **all** bands, the contrast threshold and the source.
Times are inclusive. Frames 5 through 9 mean five frames of light. Phases within a process are
ordered without overlap. Boxes are [left, top, right, bottom] from the upper left in unit fractions.
`extent` is the fraction of the box at least `threshold_ev` stops above the key patch's mean. A
negative threshold counts pixels at least that far **below** the key mean. `brightness` is the
mean of the whole box in stops relative to that key. Both use the same display light as the temporal
scan. Black means no finite ratio. A box smaller than a pixel can disappear. Use a patch with
a stable meaning through the phase. These tests cannot track an object or distinguish two causes
with the same contrast.

The program checks every observed frame. In `audit.json`, `process_timeline` gives each process's
[extent, brightness] by frame and `phases` gives duration, readings, frames in range and each
excursion. A judge sees the plan, measurements, a numbered strip per visible phase and the time
slice. Each phase needs its own observation, including what should never have happened. A lost
seat or unseen frame supplies no pass. An unobserved interval cannot certify a duration. Look in
the version's `time` entry in the stage record for the judge beside the program. The shot election,
fix and finish passes can act on agreement. A complete pass in every phase beats a version with a measured
miss that the judge also calls a failure. The usual ballots are still required. Inconclusive tests
leave the usual decision in place. Either reader's concern goes to the elected shot's repair session.
A later closure fix is checked in the same way. A revision can change the requested action or its
timing, so the readings against the old plan are recorded beside the revision vote and do not veto it.
The farm report repeats the readings and judgement on the actual frames.

Decide whether to use this review before the contract is written. On restart the scheduler checks
the simulation drafts and the preview receipts. If a task failed, that reading stays unobserved.
Changing a verified picture, audit or the shot's phase targets invalidates the evidence.
A run continuing a delivered scene takes its plan from that scene. It can review a scene made without
phases. In that case the strips and measurements are available but there is no phase vote.

## Before there is a shot module

With `time_preview_min` enabled the shared build script accepts `--keep-blends`. A set preview can keep
a separate packed file per camera setup, including when it also renders views or strips. Plan for
these files on disk and for one extra GPU task per proposal and shot in the lighting, camera and
layer votes. These tasks render just the paired moments, using the planned shutter, lens, camera
and any film look. They carry a provisional label. Some cameras have no metered exposure keys yet.
The process need not exist in the set and gets its seat only after shot work. With `motion_review`
too, each motion draft also gets a provisional pair for the ranking. A missing early pair is
identified to the judge. As elsewhere the detailed per-shot coverage stays in `audit.json`.

Where the existing quality check is read against the plan (`qc_act`), enabling temporal review
also asks that a fitting event cover the reported flicker or periodic steps from beginning to end,
allowing the existing margin and slack. A finding that lists occurrences outside its reported peak
interval stays for review. The new scan keeps its own individual crop strips regardless of how
the older check groups its findings.
