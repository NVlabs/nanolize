## The farm: what its frames cost, when it opens, and extra frames

This page is for whoever runs a pool or changes the scheduler, the node supply or the render worker. It is not a
prompt: no session reads it. Everything here is a mechanism of the farm, not a rule about one film.

| config key | default | what it does |
|---|---|---|
| `handle` | `0` | extra frames to render before the first and after the last frame of every shot (0: none; at most 48). A shot's own `handle` in `contracts.json` wins. Not for a scene that renders chosen frames (`farm_frames`) |
| `farm_order` | `"spread"` | the order a shot's chunks are taken in: `"spread"`, or `"name"` as it was |

Without `handle`, `farm/plan.json` and the chunks in `farm/todo/` are what they always were, key for key and
byte for byte (`tests/more/farm_same.py`). The price is kept beside the plan, in three files.

### What a frame costs (`common/farmprice.py`)

The plan's `expect_s` is the lock check's estimate, which extrapolates from 16 and 48 samples and is capped at the
size budget: for nearly every shot it *is* the budget. Over the 46 archived farms that rendered whole shots
(12,669 frames) it was off by 105 % (340 GPU hours planned, 166 used). The same check, and the finish, also render
the middle frame of the very file the farm renders, at final settings, and store the time (`mid_frame_s`). That
number was off by 11 %. A price is therefore taken from the best source there is:

| source | what it is |
|---|---|
| `calibrated` | the mean render time of the shot's own frames that have come back |
| `scene` | the shot's opening price times real / priced of the scene's frames that have come back |
| `measured` | `mid_frame_s` of a frame rendered as the farm renders it: of the finish when a finish won, else of the file as it is where the finish stage rendered one for its comparison (`look.<shot>.asis`), else of the lock check where its stills were rendered as the file is saved |
| `timed` | `farm_frame.seconds` of the lock check: its middle frame rendered once more with the motion blur the file is saved with, only to be timed, where the stills the judges see were rendered without it (`shutter.proofs: off` in `check.json`) |
| `still` | the time of that sharp still (`mid_frame_s`) where the lock has no timed frame (`farm_frame.by` is `no time` or `failed`, or the lock is one of before): a floor |
| `estimate` | the lock check's `timing.est_frame_s` (the plan's `expect_s`) |
| `budget` | the size budget |

*The lock's own frame.* A lock renders its stills sharp for the judges, so the time of its middle still leaves
out what the motion blur costs on the farm. The lock therefore renders the middle frame once more as the file is
saved, writes nothing and shows it to nobody, and records the time (`farm_frame: {seconds, by: frame}`; `by: still`
where the file has no blur and the still is that frame already). That is one frame's render per lock, at most the
shot's budget; the 236 lock checks of the archive's real runs used 211 s at the median and 491 s at most of their
960 s. A check that has already run two budgets and three minutes leaves the frame out (`by: no time`), and one
where it fails goes on (`by: failed`): it is no rule of the lock and no judge sees it. Such a shot is priced from
the still, as a floor, until the finish stage or the farm's first frames say more. The 11 % above was measured on
the archive, whose locks timed the middle frame with its blur: `timed` is that measurement again. What the blur
costs can be read from any new lock: `farm_frame.seconds` over `mid_frame_s`.

While the farm runs the scheduler reads the receipts every minute and prices again. Three things keep that honest,
each found by replaying the archive (`tests/more/farm_replay.py`, numbers printed by the test):

- *Frames begun together.* Of frames begun at the same time the quick ones come back first, so the mean of what
  has come back runs low (30 % low on a farm of 63 workers). Only the frames begun before the earliest frame still
  being rendered are averaged; a shot needs 4 of them, the scene 8 before its ratio is used for the other shots.
- *Spread chunks.* The first frames of a shot say little about its last ones (7.4 % off against 0.6 % for a tenth
  of the frames spread over the shot). Every second chunk of a shot is taken first, in an order that reaches over
  the whole shot at once; then the others as numbered, so that the last chunks out are neighbours and end
  together. The plan and the chunks are the same; only the order of taking them differs.
- *Frames in flight.* A frame being rendered is counted with what is left of its price, never below a quarter.

With these, the price of the frames nobody has begun is off by 4.7 % when a tenth of the frames are back and by
2 to 3 % from a quarter on (frame-weighted, 27 farms of 200 frames or more), and the GPU time the farm still asks
for by 4 % and 2 to 3 %. The worst single farm stays near 20 to 30 %, and a farm can be priced low by about that
much: whoever orders nodes from these numbers should keep a margin.

Chunk names keep the plan's price in whole seconds (`g05_c0123_e00180.json`; a one-frame tail at 0.3 s a frame is
named `e00000`). A name is not a price: with `farm/price.json` a chunk costs its frames times the price of now,
exactly, and a slow chunk gets a second worker only when it is behind both.

### The three files

`RUN/farm_forecast.json`, before the farm opens. Written at the start (from the budgets), when the shots are
locked and chosen (after `4-shots`, from the winners' lock checks), after `5-fix`, after `5b-look` and with the
plan (`6-farm`); a solo scene writes it at the start and with the plan.

| key | meaning |
|---|---|
| `gpu_hours` | GPU hours of the shots' own frames |
| `at` | epoch seconds at which the farm is expected to open |
| `measured` | false while the hours come from the budgets |
| `frames` | frames priced |
| `stage` | the stage that wrote it: `start`, `4-shots`, `5-fix`, `5b-look`, `6-farm` |
| `source` | `{source: frames}`: what the price is made of; and under `at` how the opening time was made |
| `at_from` | what `at` was made from (from `4-shots` on) |
| `by_shot` | `{sid: {frames, frame_s, source}}` (from `4-shots` on) |
| `handle_gpu_hours` | the extra frames, not part of `gpu_hours` |
| `written` | when this one was written |

*When the farm opens (`at`).* Until the shots are chosen `at` is made from the stages' time limits
(`source.at: limits`). From the end of the shot stage it is made from what the run itself has measured
(`source.at: measured`, the inputs under `at_from`; `farmprice.opens_in`): the fix sessions at the share of their
limit that this run's shot authors used (never less than half), plus the slowest of this run's lock checks (a
stage waits for its last task), plus, when there is a finish stage, one lock check of middle length. At the end
of the fix stage: one lock check of middle length for the finish. After the finish and with the plan: now
(`source.at: now`). A run that has measured nothing goes by the limits as before.
Over the 20 archived runs that reached their farm through real sessions, the limits said at the end of the shot
stage that the farm would open 3.2 minutes later than it did on average (5.7 early to 11.0 late; more than 2
minutes late for 13 runs); measured, 0.9 minutes earlier on average (4.2 early to 5.3 late; more than 2 minutes
late for 4). At the end of the fix stage: 3.9 minutes late on average before, 0.1 early now. An early order
costs idle GPU minutes and a late one the wait in the queue, so nothing is added for safety
(`tests/more/farm_replay.py`, part 3; the fixture is made by `tests/data/farm_collect.py --opening`).

`RUN/farm_need.json`, from the opening on, rewritten every minute, whether frames arrive or not (the supply
takes a figure that is more than five minutes older than the newest frame as an upper limit only).

| key | meaning |
|---|---|
| `frames`, `opened` | as before |
| `gpu_hours` | the whole farm at its opening price (before: at the plan's price, which is now `plan_gpu_hours`) |
| `now_gpu_hours` | the whole farm at the price of now |
| `remaining_gpu_hours`, `remaining_frames` | what has not come back, at the price of now |
| `handle_frames`, `handle_gpu_hours`, `handle_remaining_gpu_hours` | the extra frames, priced apart |
| `source` | `{source: frames}` at the price of now |
| `ratio` | real / priced of the scene's frames, when there are enough |
| `by_shot` | `{sid: {frame_s, source, open_s, open_source, plan_s, frames, published}}` |
| `updated` | when it was written |

`RUN/farm/price.json`, the same per shot, for the workers (`fq.Queue.price`): `order`, `left_gpu_s`,
`handle_left_gpu_s`, `ratio`, and per group `frame_s`, `source`, `open_s`, `plan_s`, `frames`, `published`, `used`,
`flying`, `chunks` (first chunk, number of chunks), `per` (frames per chunk), `handle`. A farm without this file
is served as before: chunks by name, at the seconds of their names. `farmprice.left_s(farm)` gives the GPU
seconds of the frames that are not back at the price of now, for a caller that does not want to wait a minute.

The film's event file (`records.py`) gets a line `forecast` for every forecast written (`stage`, `gpu_hours`,
`at`, `frames`, `source`) and a line `price` when the farm opens (`what: open`) and whenever the price of the whole
farm moves by more than 5 % (`what: again`, with `now_gpu_hours` and `remaining_gpu_hours`), so that the next
replay of the estimate needs no archaeology.

The record of stage `6-farm` gains `price`: the plan's, the opening and the real GPU hours, per shot the plan's,
the opening and the real seconds per frame, the two errors, and `priced_low`, the shots that cost more than their
opening price.

### Extra frames ("handles")

With `handle: H` a group of `farm/plan.json` carries `handle: H`, and the film side reads it (docs/FILM.md): frame
f of the shot is picture `base + f` for f from `1 - H` to `frames + H`. `frames`, the chunk list and the evidence
of the farm are about the shot's own frames only.

- *Numbers.* Shot i owns the pictures `(i+1)*1000 + f`, so the extra frames of two neighbours share the gap
  between them: frames + H + H of the next ≤ 1000. A plan's `handle` is written in one place
  (`farmprice.plan_handles`), which gives a shot what is free and no more: after a shot of 977 frames with 12
  extra frames (pictures up to 1989) the next shot gets 11 (1990 to 2000), a shot of 999 frames gets none. Such
  a group carries `handle_asked` beside the smaller `handle` (or without one), the scheduler's log and the record
  of `6-farm` (`handle_short`) say so, and `fq.handles` lists the shot with `planned`. The worker publishes an
  extra frame only under a number that is its shot's by the same rule (`farmprice.own_handles`), whatever a plan
  or a chunk written by hand lists. The reading side is unchanged: `handle` of the group, picture `base + f`.
- *Spare time only.* With `handle` above 0 the extra frames arrive only if workers that are already on the farm
  have time to spare before the scene closes. No node is sent for them, nothing waits for them, and a scene whose
  farm is busy to the end gets none: the film then cuts on the shots' own frames, as with `handle: 0`. This is
  meant, not a gap: a handle is never worth a GPU that a shot's own frame could have.
- *Never on the critical path.* The extra frames of a shot are one chunk in `farm/late/` (`h05_c0456_e00090.json`),
  where neither a node looking for work nor the node supply sees them. A worker takes one only when no chunk of
  a shot waits in its farm or in another farm of the pool, and only when the shot's own frames 1, 2, N-1 and N are
  there; it gives the chunk back as soon as a frame of a shot waits again. The farm closes and the scene goes on
  when the shots' own frames are in. A worker that holds extra frames then finishes them; a missing or refused
  extra frame fails nothing. The price of the extra frames is kept apart in all three files.
- *What is shown.* Frames go from the shot outwards, the two ends in turn (0, N+1, -1, N+2, ...). Before a frame
  is rendered the worker asks where things stand: when objects or the camera move at that end of the shot and
  nothing moves into the extra frame, the animation ends with the shot and the frame is not rendered (`held`).
  A rendered frame is refused when the picture stops while the shot moved (`held`) or changes six times as much as
  at the end of the shot (`jump`). The first refusal ends the shot's extra frames: only as many count as are there
  on both sides. No refusal blames a GPU.
- *What came.* `farm/handles/gNN.json` says how a shot's extra frames ended; `fq.handles(farm)` gives, per shot,
  `asked`, `have` (on both sides, counted from the shot), `frames` and `ended`; the record of `7-film` carries it
  as `handles` (more may come after the scene has ended), the record of `6-farm` what was asked as `handle`.
- *What authors must know.* A shot whose keys lie on frames 1 and N only gets no extra frames. Of 68 archived shot
  files, 55 go on moving one frame outside the shot at both ends, 6 at one end, 7 at neither; four frames out, a
  third of the moving cameras have stopped. The authors of a shot with a handle are therefore told, in one
  sentence, that its motion must continue H frames beyond both ends (`roles/SHOT.md`, `FIX.md` and `SOLO.md`,
  between the marks of the tag `HANDLE`, which `sched.role` keeps only when the shot's handle is above 0). With
  `handle: 0` no prompt changes by a byte.

`node/agent.py` sends GPUs only to a farm with chunks in `todo/`, and that stays so (see *Spare time only*).
`pool/supply.py` reads the plan's `expect_s` for an open farm;
`remaining_gpu_hours` of `farm_need.json` is the number to read instead.
