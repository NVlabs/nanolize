# A photographic reading beside the vote

For a photographic team scene, put the absolute path of a JSON file in `photo_floor` (in
`scene_cfg` for scenes of a film). Leave it out for a stylised film. This seat can say that the
winner still looks made. The pair decision stands. The earlier `real_check` line-ups, measurements
and notes are independent. A solo run or a continuation has no shot election and skips this check.

## Bring controls

Use a list with at least three entries of each truth. The following are example rows.

    [
      {"file":"daylight/bench.jpg", "truth":"photo", "source":"camera original, field record 12"},
      {"file":"daylight/stool.png", "truth":"render", "source":"Cycles test of the stool, build 4"}
    ]

Files are local, relative to that list or absolute. Choose independent pictures of comparable subjects,
lighting, framing and processing, with the same display colour space. Keep labels out of the picture.
Supply camera photographs and known renders with **visible** faults. Check their origins yourself.
The program cannot authenticate a source. Do not use a judge's guesses from a reference index. Use
rendered controls near the quality of the work. A classifier of empty backgrounds could distinguish a
collection of isolated models from a collection of photographs of busy places.

In stage 5 each actual family gets one fresh seat per control. Each sees one picture, the same name,
question and schema as for a shot, without the brief, candidate labels, paired picture or answer key.
The common finish is the line-up's JPEG encoding with metadata removed, at the aspect of the scene and
the largest size all inputs support without enlargement, up to the index thumbnail size (768 long side)
and the inline limit. Controls are centre cropped to fit. Inspect the results in `RUN/photofloor`.
This cannot undo earlier compression, grading, focus or grain. Repeated normalized files invalidate the
set. The program cannot detect every near duplicate or a set confounded by subject matter.

A family must classify **every** control correctly before being shown any of our shots. Three of each
is the smallest balanced set where, conditional on three calls each way, a random assignment of the six
labels gets all six right only once in twenty (the .05 level used by the photographic measure). This is
a screen for guesses and one-sided answers. Zero errors on three photographs says little about the next
three, and the rule can exclude a good seat that finds one convincing render. There is no claim of a
population error bound. A family that cannot answer, lacks homes, misses a render or refuses a photograph
is out. Two seat names mapping to one family still count only once.

## Read the record

`RUN/photofloor/report.json` keeps the control sources, hashes, tasks, answers and per-family counts.
`false_refusal_rate` divides photographs called renders by photographs classified. `miss_rate` does
the converse. A zero denominator gives null. The record counts unseen pictures separately, including
a refusal without an element, location, evidence, kind and visible outcome.

`checks` gives the elected lock, the version kept after fixing and any chosen finish, by shot version.
`selected` points to the latest. The calibrated families must all see a photograph or all see a render.
Otherwise the result is `unseen`. A missing control set leaves a reason. Every shot reading names its
frame and proof. Identical normalized views of a shot share one reading. Each batch runs in parallel,
with one `judge_min` task per picture and eligible family, the ordinary wait for lost seats, no retry
and the advisory home reserve. A redo from 4-shots takes this evidence away with the shots.

This is a reading of the middle still. The lock renders it without motion blur. A selected finish has
its own middle render. This check cannot certify motion, an event away from that instant, the grade after
the farm or the cut. A pose in that instant can be evidence. A change of answer is no proof of a cure.

## Show the author what must read

With `outcome_notes: true`, the critic of the set and the checklists of the shot ask what the picture
communicates, what evidence contradicts it, and what a viewer must see for each problem to be gone.
They consider the situation in the contract. Emptiness, wear, symmetry and stillness have no universal
good answer. Keep observed numbers where they matter. The author chooses how to get there.

The critic gives a problem and corresponding outcome to the builder, using the existing `do` list.
The shot checker puts evidence in `issue` and the desired result in `outcome`. A check it cannot make
is `unseen` in the shot record and gives no finding. The ordinary fix rules still apply. These are
directions to the reviewers. The program checks the shape of the answers, not the quality of the prose.

## Read to the edges

With `frame_tiles: true`, a team scene also sends the elected middle proof to readers at the actual
output dimensions. It divides each axis into as few equal parts as will fit the lock's usual crop
size (960 pixels), assigning any odd pixels to neighbouring parts. At 3840 × 2160 that gives twelve
tiles of 960 × 720. Each seat gets one lossless RGB tile and the intent of the shot, with no resizing
in the harness. There is one `judge_min` session per tile in parallel, Claude where enabled to spare
prepared homes, otherwise Codex with the advisory reserve. No retry. The usual five crops and vote
stay as they are.

See `RUN/tiles/report.json` for the proof hash, coordinates, counts, evidence, gaps and suggested
outcomes. Boxes run from the top left to just before the bottom right, starting at zero. The count
includes only tiles with an admitted answer that says the picture was seen. A missing seat, failed
crop or an inline `judge_max_px` that would shrink the picture leaves a gap. The harness cannot tell
what detail a model actually resolves. A tile alone can miss a relationship across a seam. These
observations go into the usual fix review. They cannot call an author, cast a vote or count as a
calibrated refusal. The coverage applies to this frame of the winner before repair and finish.
