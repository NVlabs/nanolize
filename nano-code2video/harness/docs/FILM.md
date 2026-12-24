## Film timeline, music and the master

This page is for whoever runs a film with `drivers/film.py` or changes it. It is not a prompt: no session reads it.
(`SCENE.md` is the text every scene session receives, so this documentation is kept apart from it.)

Everything here is a mechanism of the film driver, not a rule about one film. Each new behaviour has a key in
the film's `config.json`; without the key a film is made as before, except where the old behaviour was a defect
(the colour of the masters, the length of their sound, a film that passed without the music it asked for).

| config key | default | what it does |
|---|---|---|
| `timeline` | `false` | the showrunner is asked for `timeline.json`; scenes are told their moments; the editor's cut is checked against it |
| `conform` | `true` | when the music file at the cut is not what the film was planned on, move the cut onto its beats |
| `conform_shift` | `null` | beats to add to every cut's place when conforming (`null`: the program tries 0, then one beat less) |
| `conform_grow` | `0` | frames a part may grow into what its shot has left when conforming (0: parts only get shorter) |
| `ambience_db` | `-14` | level of the scenes' ambience under the music; `null` is the default too |
| `ambience_xfade_ms` | `60` | length of the join of two different ambiences at a cut; 0 joins them plainly |
| `ambience_cover` | `true` | a part of the cut whose scene has no sound (a drawn sequence, a missing or silent track) is no hole in the ambience: the sound of the part before runs on under it (at the head of the film the sound of the part after starts early), repeated with the same join where the track ends; the cut's record lists these parts under `sound.covered`; `false` leaves them silent |
| `qc` | `true` | call the quality-check kit after the cut when the install has one |

### The timeline (`timeline.py`)

A timeline is a short list of named moments that the showrunner declares for its own film in
`~/work/out/timeline.json`:

    {"moments": [{"name": "the door opens", "scene": "B", "frame": 96, "pin": "hard",
                  "what": "the latch lifts and the door starts to swing, seen from inside",
                  "at": {"bar": 9, "beat": 1}, "slack": 1, "hold": [24, 48], "not_before": ["C"]},
                 {"name": "the lamp goes out", "scene": "C", "frame": 200, "pin": "soft"}],
     "intervals": [{"from": "the door opens", "to": "the lamp goes out", "frames": 344, "pin": "soft"}]}

- A moment is one frame of one scene: `scene` (letter or number in film order) and `frame`, counted from the
  scene's first frame over all its shots. That names a rendered picture whatever the editor does: the check
  follows the picture, not a position in a list.
- `at` pins where it plays: a bar and beat of the music, or `{"frame": n}` / `{"seconds": s}` of the film.
  `slack` is the frames it may be off (1). Without `at` only the order of the moments is pinned.
- `hold`: frames before and after it that must play without a cut. `not_before`: scenes or shots of which
  nothing may be seen before the moment has played (what leads unbroken into the moment itself is allowed).
- `pin`: `hard` or `soft` (the default). `intervals` fix the distance between two moments in `frames` or `beats`.

What happens to it:

1. `1-show` reads the file (`timeline.load`), checks every moment against the scenes the showrunner planned
   (a scene that exists, a frame inside it, a bar inside the music) and publishes what is valid as
   `RUN/shared/timeline.json`. A moment that cannot be read is dropped and named in the stage record
   (`timeline.notes`); the film is not stopped for it. Moments are kept in the order of the scenes.
2. Each scene text gets the moments of its scene (frame, time, what is seen, whether it is held or pinned).
3. `3-edit`: the editor gets `TIMELINE.md` (each moment with the shot and frame that holds it and the film
   frame it is pinned to). `check_edl` runs `timeline.check` on the cut after the trim to the music's end:
   - a hard moment that is missing, off its pin, in the cut twice, out of order with another hard moment, cut
     inside its hold, or anticipated by material it withholds makes the edit invalid;
   - a soft moment may do any of these when `edit.json` carries `"moved": {"name": "why"}`; without a reason
     the edit is invalid; with one, the move and the reason are in the stage record (`timeline.moved`).
   A second editor session is told why the first cut was refused. When both are invalid the film is cut in
   the showrunner's order, as before.
4. `3-cut` records `timeline`: for every moment the film frame it plays at and the frame it was pinned to, and
   the problems of the cut that was really made. The planned order can itself break a timeline (scenes that
   came out longer or shorter than planned): that is recorded and logged, the film is still made.

A film without `timeline: true`, or whose showrunner wrote no file, has no timeline and nothing above runs.

### Music (`filmwork/beats.py`)

- `0-music` writes `music/BEATS.md` and `beats.json`. From a file: tempo, bars, sections with their loudness
  and what changes where each begins (louder, the bass comes in, brighter ...), and for every bar its loudness,
  bass (under 150 Hz) and treble (over 4 kHz) against the loudest bars of that kind. From a tempo alone: an
  even grid, and `BEATS.md` says that it is a plan. The stage record keeps the file's sha256.
- At the cut, `late_music` asks whether the file named by `music` is the one the plan was made on. If the film
  was planned on a tempo and the file is there now (or the file has changed), its beats are found into
  `film/music/` and `beats.conform` moves the cut: every cut keeps its place counted in beats, each part
  loses frames at its end, the last part stays whole, the end of the film (`music_to`) moves with its beat.
  Music with an even tempo is read as the even grid nearest to its beats; other music beat by beat.
- The conform is all or nothing. It is not taken when a part would have to grow (the music is slower than
  the plan; `conform_grow` allows growth into frames the shot still has), when a part would be left under
  twelve frames, or when it would keep the timeline worse than the planned cut laid under the file does.
  Then the cut stays as planned and the music is laid under it.
- The stage record has `conform`: `done`, `why` when not, the two grids, `on_planned_grid` (cuts on a planned
  beat), `before` (the planned cut under the real file) and `after` (the cut that was made), frames before
  and after, and one row per part. `on_beat` is always against the music that plays.
- A film that names `music` and cannot decode it at the cut fails the stage ("film mix failed"); take the key
  out of the config to cut without music.

### Sound at the cuts (`master.ambience`)

Two parts that follow each other in one scene's track are one piece of sound and are joined untouched.
Where the sound changes, the outgoing track runs on past the cut and the incoming one starts before it (both
are read from their scene's track), and they are crossed over `ambience_xfade_ms` centred on the cut: with
equal power for different sounds, with equal gain when the two are nearly the same wave. The film fades in
over 0.4 s and out over 0.6 s once, at its ends; scene tracks of a film are asked not to fade (`roles/SOUND.md`).
`sound.steps` in the stage record lists every cut: the level a tenth of a second before and after it, the step,
and the lowest level within a tenth of a second (a scene track that still fades out by itself shows there).

A part of the cut without sound of its own (its scene's track is missing, or silent under the part: a drawn
sequence, a title) is not left as a hole (`master.cover`, before the join; `ambience_cover`). The sound of the
part before it runs on under it: the track's own continuation where the track has it, otherwise the track
made longer (`master.run_on`: the track up to where it stops standing at its level, so a fade of its own is
left out, then its last seconds again and again, every join made by the same crossing). At the head of the
film, or where the track before is too short to be repeated, the sound of the part after starts early in the
same way. The covered part and the part that lends the sound are one piece of sound; the other side is an
ordinary cut. No level is changed, and a film without such a part is mixed exactly as before.
`sound.covered` in the stage record lists these parts: the clip, whose sound it plays, from which side, and
whether the track ran on by itself or was repeated (`looped`).

### The master (`master.py`)

`master.encode` is the one encode for a scene's film (`sched.stage_film`), the film's cut and the tools:
RGB to YUV with the BT.709 matrix in video range, the four properties set on the frames (`setparams`) and as
output options, and a sound file that already has the picture's length (no `apad`, no `-shortest`).
`master.check` then reads the file back and the stage fails without a success record when it is not what was
meant: the number of pictures, a sound stream, exactly 2,000 sample pairs per picture, all four colour tags
(range, matrix, primaries, transfer), the size, a first picture at 0, a picture stream that decodes, and
sound that is not silent when its source was not. A scene without a usable ambience gets a silent track of the
right length (its record says `sound.ok: false`, as before), so every master has a sound stream.

### The last steps: what a film goes without, and the peak of its masters (`deliver.py`, `filmwork/masterpeak.py`)

The steps after the farm either were never waited for or keep the plain picture when they fail, which is right
(the film must come out) and was silent. They now pass one place:

- `deliver.finish` after the wait for a finishing code task (the print of graphics `gfxp_<shot>`, the checks
  `ppl_<shot>` and `arc_<shot>`, the painting `design_frames`, the look pass `look_*`). A task that ran and
  failed is handed out once more as `NAME` + `r`, made from the first one's journal entry and its untouched
  inputs (`finish_retry`, default 1; 0: none; a larger number counts as 1). Not tried again: a task no node
  ran in time, one that used up its whole time, and a print past the graphics deadline. A second try that an
  earlier start handed out is read whatever the clock says now; nothing is waited for longer on its account.
  What a second try can cost: it gets the minutes the first try left of the task's own (a minute at least), so
  the two together cost no more than the one was allowed. The look pass is the exception: its second try has the
  whole clock again, also after one that used it up or whose node ended, and makes only the pictures that are
  missing; a check is waited for up to the check's own time
  (`lane_check_min` and 210 s). Why a try failed is read from what it
  left: the newest log under `out/` in the folder of the attempt (`work` points to the inputs after a failure,
  so the path the lanes used to name held no log), else the task's own output, with its exit code and seconds.
- `deliver.master` around every encode of a master (`sched.stage_film`, `film.make_cut`). A try that fails is
  made once more (`finish_retry`), except an encoder that used up its whole time (900 s and 2 s a frame); a
  master that is not there in the end is in the record and the last line (`master <file>`), also with
  `finish_retry` 0. Config `master_peak` (`"off"` by default): `"report"` decodes the sound of
  the encoded file as floating point (the read-back of `master.check` decodes to 16 bit, where a peak over
  full scale reads 0.0) and writes sample peak, true peak, loudness and the samples at full scale under `peak`
  in the master's record; `"fix"` also brings a track that is over `master_ceiling_dbtp` (default -1.0) to the
  ceiling by a plain gain before the encode and, when the encoded sound is over it all the same, lowers the
  track by the excess and 0.1 dB and encodes the sound again with the picture stream copied (at most
  `master_peak_tries` times, capped at 2). An encoder's peaks do not move with the track dB for dB, so the
  repair is bounded: each time by the measured excess and 0.1 dB and no more, and never more than
  `master_peak_most_db` (default 3.0) in all, the gain before the encode included. A master that is under the
  ceiling as first encoded is not touched; one that was lowered says by how much in the record and in the last
  line (`level <file>`: "... is 0.62 dB quieter than its sound was made ...", with its loudness and that of the
  sound as made); one that would need more than the bound, or is still over after the tries, goes out as it is
  with its sentence (`master <file>`). Each candidate must pass the sound and picture checks before it
  replaces the master, and must peak lower than the master does: an encoder can answer a lower track with a
  higher peak, and such a file is not taken (the master and its gain stay as they were, the repair ends, the
  sentence says "the repair failed: encoded again ... no lower than before"). Measured stages record audio inputs and peak settings before work starts and check
  them on every restart. The gain has no loudness target or limiter. The track that is lowered
  is the film folder's own (`film/sound.wav`, `film/mix.wav`, `film/ambience.wav`), never a scene's
  `sound/ambience.wav`, and only while a master is encoded: after each master the file holds the bytes it was
  made with again (what the sound lane holds a film to). The track, its stems (`film/stems/`, `RUN/sound/`) and
  the numbers of the sound's own check therefore stay those of the mix as it was made, and the masters are lower
  by one number: it is in each master's record (`peak.track.gain_db`), in the delivery record under `gain`
  (`{track, gain_db, masters}`) and in a file beside the track, `film/sound.gain.json` (`mix.gain.json`,
  `ambience.gain.json` in a film), written only when a master was lowered. Whoever makes a mix again from the
  stems takes `gain_db` (the lowest of the track's masters; `soundcheck.mix_again(folder, gain_db=...)` where
  the sound kit is there) and is then no louder than the scene's own master.
  `python3 filmwork/masterpeak.py FILE ...` measures any file by hand (in a job).
- `deliver.lack` for a loss that is no task's: a shot that stays plain for any reason but the keep rule, a
  check that did not run, a design sequence that became a built scene, a look that was not applied.
  `deliver.lack(key, sentence, why)`, `deliver.have(key)` and `deliver.told(key, sentence=None, why=None)` (both
  in one call: no sentence takes the row back) are the door for any other module that knows of something the
  scene was asked to carry and goes without; called in the scheduler's process before the scene ends, the
  sentence is in the last line. A tool outside the scheduler names the folder (`where=RUN / "film"`).
- `deliver.audio` around the local sound steps of a cut (reading a scene's track, joining, mixing): one that
  fails is made once more, and a scene whose track cannot be used is named in the film's record even when a
  neighbouring part covers it.
- A scene that was to have sound (a sound task, a solo or design role that asks its author for the track, or
  `sound: "follow"`) and is encoded silent has ONE row `sound` in its record and one sentence in its last
  line. The late sound writes that row with its own reason before the encode
  (`deliver.lack('sound', sentence, reason)`); `deliver.scene_sound` in `stage_film` keeps a reason that is
  there, writes the row when it is not, and takes it back when the scene has its track. A scene that was never
  to have sound has no row.
- A measured film stage is bound to what was asked (mode, ceiling, repairs) before it begins (`master_request`
  in the record, taken out when the stage is complete) and to its sound when it ends (`master_inputs` in the
  stage's result): an answer made under another request or from other sound raises `QuestionChanged` and
  needs a redo of the stage. A scene's track may be published by the stage itself (the late sound): one that
  appears during the stage is the stage's own.
- The last line and the record are written before `stop.flag`; a record that cannot be read or written fails
  the run (`failed.flag`) instead of passing as a film that lacks nothing.

Not every step after the farm passes here. The notes of a scene, the pilots, the check of the frames
(`qcheck.py`) and the tools that work on a finished film outside the pool (`tools/recut.py`,
`tools/addmusic.py`) are advice or tools of their own: none is tried again by this module, and a failure of
one is not a loss in this record. With `master_peak` off (the default) no master is measured, so a master over
the ceiling is not found.

The record is `RUN/film/delivery.json` (`tasks`, `lacks`, `masters`, `retry`, and for a film `scenes`); it
exists on failure, repair or the start of a measured stage. The scene and the film end with one line,
`THIS SCENE|FILM LACKS N THING(S) IT WAS ASKED TO CARRY: ...`, when there is anything to say (a film names its
scenes' losses too); `report.py` copies the record into `report.json` under `delivery` and prints it before
its numbers, `poolreport.py` prints a `LACKS <run>: ...` line for each. The check of finished films has the
kind `sound_true_peak` (threshold `ceiling_dbtp`, set from the run's config when `master_peak` is on).
Tests: `deliver_tasks`, `deliver_print`, `deliver_peak`, `deliver_master`, `deliver_film`, `deliver_sound`,
`deliver_door`, `deliver_encodes` (harsh sounds through real encodes: what a repair may cost),
and the fault tests `deliver_replay`, `deliver_audio_faults`, `deliver_edges`, `deliver_sources`,
`deliver_interrupt`, `deliver_swap`.

### Hooks and tools

- Quality check: when `kit/qc/qc.py` exists, the cut calls `python kit/qc/qc.py film FILMDIR OUT` with
  `OUT = FILMDIR/qc` and records its exit code and the plain values of `OUT/qc.json` under `qc`. It is a
  report: it never fails the cut. Without the kit the record has no `qc` entry.
- Extra frames ("handles"): a group of a scene's `farm/plan.json` may carry `handle: H`. Frame f of the shot
  is then picture `base + f` for f from `1 - H` to `frames + H`; `frames` stays the shot's own length, so
  everything that counts a scene's frames is unchanged. `clips_of` gives the clip `handle` (as many as are
  there on both sides), the editor may use `from` below 1 and `to` above the length by that much, and a
  conform may grow a part into them. Without the key a clip has no `handle` and nothing changes.
- `tools/recut.py POOL FILM OUT [--edit FILE] [--music FILE] ...` cuts a film again outside the pool with
  `film.make_cut`, the driver's own code (check of the edit, timeline, conform, sound, masters and their
  check), without sessions or judges. `tools/addmusic.py MUSIC OUT TAG=FILMDIR ...` puts music on a finished
  cut without encoding the picture again and reports how its cuts sit on the beats. Both have a job script
  (`tools/job.sh tools/recut_job.sh ...` from the root of the install), write only into OUT, and take `--ffmpeg PATH`.

### Sources that stand still (`editsafe.py`)

The spare frames of a shot (`handle`) are rendered after the shot's own frames, by whichever worker is still on
the scene's farm: they arrive after the scene has ended, minutes later or never (nobody starts a worker for a
farm whose own frames are complete). Set `edit_wait_min` to enable source snapshots and count them once.
Zero takes a snapshot immediately. Omitting the setting leaves the existing edit workflow: such a film never
waits and fixes no count. One thing it keeps under `RUN/sources/`, and only when a shot asks for spare frames:
the list its edit was made on (`edit-<fingerprint>.json`). Where the film's list is not the edit's, and the
two differ in nothing but counts of spare frames, and every range of the edit is inside what its shot has
now, the edit stands (the log says `kept as made`) and the film goes on, also when it is started again. Any
other difference stops it with "edit sources changed" and the name of what changed (a spare frame the edit
uses that is gone, another fingerprint of a scene's frames). A film whose scenes have a `handle` should still
set the key: only with it are the spare pictures themselves compared, is an edit that no longer holds made
again by itself, and is the cut bound to its list.

1. After `2-scenes` the film waits until the work on spare frames is over in every scene that asked for some:
   for each shot its worker's note (`farm/handles/gNN.json`), or all its spare pictures and receipts, or no live worker on
   that farm (no heartbeat in `farm/workers/` younger than 90 s). It waits at most `edit_wait_min` minutes
   a scene, counted from the first time it asked and kept over a restart of the driver. When the time is up
   the film goes on with what is there. `RUN/sources/spare.json` holds, per scene, `state` (`closed`: the work
   was over; `bound`: the time was up), `waited_s`, `open` (the shots still in work then), `shots` (the
   count of each shot) and `asked` (the original request). A reduced request also lists `planned`, the number
   that fit. The cut repeats this record under `spare`
   (`counted`, `asked`). Only this wait writes the file: `tools/recut.py` reads the same counts.
   While it waits the film keeps what it sees on disk (`seen`). A driver that is started again after the time
   is up counts what the driver before it last saw, not what has come since, and names a shot of which more
   has come as still in work (`bound`). A scene whose look after the farm is applied (`farm/look.json`) is
   not waited for: the film sets aside what its farm publishes after the pass, and only a spare picture with
   the look's receipt is counted.
2. From then on a shot has at most the spare frames that were counted: pictures that come later are not
   counted and nothing is compared against them. A scene whose farm is made again (another record of its
   stage `6-farm`, or another plan) is waited for and counted anew. This is decided when the film takes its
   list and not at the scene's end, because a scene ends before its spare frames by design.
3. A scene without spare frames (`handle` 0 or none) is not waited for and leaves no record; a film without
   any has no `spare.json`, no line in its log and no `spare` in its cut.

A stop for changed sources names what changed. Every list of sources the film takes is kept under its
fingerprint (`RUN/sources/list-<fingerprint>.json`; `RUN/sources/cut.json` says which list and which edit the
cut was made of), so `edit sources changed` and `cut sources changed` say which scene and shot, which field
(with its plain name) and both values. A plain `--resume` then goes on by itself:

- an edit that was made on an older list is kept when the shots are the same in the same order, every picture
  of every range the edit uses is the same picture (each clip of a list carries the receipts' hashes of its
  frames, spare ones too, under `pictures`, and the hash of the scene's sound), every other field of a shot it
  uses is unchanged, and every range still fits the count of spare frames (the log says `kept as made` and
  what differs). A change in a shot the edit does not use changes nothing for it;
- otherwise an edit of which no cut was made yet is set aside into `RUN/redo-<time>/` (the stage record, the
  editor's sessions with their task and result records, the folder `edit/`; the film's record gets a `stage`
  line with `what: again`) and the stage runs again on the new list. The editor who makes it again gets the
  earlier cut (`EARLIER.json`), what was written about it (`EARLIER.md`) and why it was set aside, and keeps
  its order and ranges where nothing changed: a first cut that plays shots which did not change the other way
  round is refused with the pair named; the second editor's cut is the last there is, and is taken with a note
  (`RUN/sources/again.json` holds this until the replacement stands);
- a film that was already cut is never made again by itself: it stops with the reason, and a plain `--resume`
  stops there again. To have the edit and the cut made again, move aside by hand: `stage/3-edit.json`,
  `stage/3-cut.json` (and `stage/.3-edit.start`, `stage/.3-cut.start`), the folders `edit/` and `film/`, and
  every session of the edit and of the cut with its two records (`s/NAME`, `tasks/NAME.json`, `q/done/NAME.json`
  for `edit`, `edit2` and every `cont_*`); then `--resume`. A session folder that stays keeps its old question
  and the film fails with "session inputs changed". (`redo.py` is for scene runs and does not do this.)

Two cases fail the film (`failed.flag`, exit 1) instead of stopping it, and both are mended by hand in the same
way, by moving the edit aside (`stage/3-edit.json`, `stage/.3-edit.start`, the folder `edit/`, and `s/NAME`,
`tasks/NAME.json`, `q/done/NAME.json` for `edit` and `edit2`) and `--resume`: an edit whose list of sources is
not on disk (it was made before the film had `edit_wait_min`), and an editor's answer that waits without its
stage record (the driver died in between) while a picture of the list changed: the fingerprint of the list is
part of the editor's question (the last line of `CLIPS.md`), so the answer to another list is not taken
("session inputs changed"). Set `edit_wait_min` before a film's first edit.

A revision (`revfilm.py`) runs through the same lines of `main()`, so it waits and stops in the same way.

### Readings that run (`timeline.py`, `editsafe.py`)

Something a film shows that only runs one way while the story goes on (a clock, a countdown, a counter, a
level) is a run, and what a shot shows of it is a reading. With `timeline_runs: true`:

1. `1-show`: the showrunner is told how to declare runs in `~/work/out/timeline.json`, beside the moments or
   alone: `{"runs": [{"name": "wall clock", "order": "up", "unit": "s", "what": "...", "slack": 0, "resets":
   ["C", "D.S2"]}]}`. `order` is `up`, `down` or `any` (free: listed, never checked); `resets` names scenes or
   shots at which the run may start again. What is valid is kept in `RUN/shared/timeline.json` under `runs`
   and in the stage record (`runs.declared`, `runs.notes` for what was dropped).
2. Every scene's config gets `shot_readings` (the declared runs, or `true`). If a scene has its own
   declarations, the film overrides only those that share a name with a film run. In the scene
   (`sched.py`) the lead registers `"readings": [{"run", "from", "to", "shows"}]` per shot in the contract
   (`from` and `to`: the value at the shot's first and last frame; `"channel": name` in their place for a
   read-out that follows a channel of the scene's data, read from `RUN/set/data/channels.npz` on the scene's
   clock), the plan review flags a reading that runs back in the order of the plan
   (`reading_back`, with a section in PLANREVIEW.md), the author of a shot is told the values and states what
   was set in `shot_<id>_readings.py` (one literal, `READINGS = [...]`, read without being run), and a version
   whose statement differs from the contract or is missing is no candidate at the lock (its row says why).
3. `3-edit`: each clip of the list of sources carries its `readings`; `CLIPS.md` gets a table of the shots
   that show each run with their values, and the editor is told the rule. `check_edl` refuses a cut in which
   a part that shows a later reading plays before a part that shows an earlier one, naming both shots and both
   values. The second editor is told why. Plan warnings in `CLIPS.md` apply to the full shots. The film checks
   the actual ranges again before encoding, including any spare frames or changes to fit the music.
   Only shots that register a reading are compared. A run the film declares (`up` or `down`) of which no
   shot registers one was not looked at, and that is said: the record of the edit names it
   (`readings.unread`, beside `ok`, which speaks of the runs that are read), the notes of the edit's check
   have a line for it, and `CLIPS.md` tells the editor, who sees the pictures, to keep it in order by eye.

A run the film declares is one run through all its scenes; a run only a scene's contract names is that scene's
own, and goes the way its contract declares (`"runs"` beside `"shots"`) or, undeclared, the way its values go.
`shot_readings: true` works in a scene without a film: registered, flagged in the plan review, stated and
compared at the lock. Without the two keys no text, record or check differs from before.

### Tests

`tests/more/film_*.py` (run with `tools/job.sh tests/ck.sh TREE NAME`): `film_master` (encode, check, matrix, the
scene's film), `film_timeline` (the file, the check, replays of the archived films' cuts), `film_music`
(analysis, conform on click tracks and on the archived cuts), `film_sound` (joins, steps, fades, mix),
`film_cut` (a small film end to end: late music, failed mixes and checks, the hooks), `film_edit` (the
showrunner's file to the editor's cut with stand-in sessions), `film_tools` (the two tools run as programs).
No model is called and no real film is rendered: pictures are a 256 x 144 test pattern, music is a click track
made in the test. The replays read `tests/data/films/*.json`, numbers only, collected by `tests/data/collect.py`.
`editsafe_late` (spare frames that arrive while the film looks and edits), `editsafe_unset` (the same without
`edit_wait_min`: the edit stands, a real change stops the film with its name), `editsafe_bound` (the wait and its
bound over a restart), `editsafe_stop` (the named stop, resume, an edit kept or made again), `editsafe_readings`
(runs from the showrunner to a refused cut), `editsafe_unread` (a declared run that no shot reads is named), `edit_again` (what an edit that is made again keeps),
`editsafe_scene` (contract, role texts, plan review, lock, data),
`editsafe_off` (a film and a scene without any of it against a tree without `editsafe.py`), `editsafe_guard`
(what a review found: the cut as it is laid, spare frames with receipts, pictures of the ranges an edit uses, a
set-aside that is interrupted, a driver that dies when the time is up, the sentence of a film that was cut).

## Revising a delivered film

A film that was delivered can be taken up again from a revision brief: free text, in the client's words. The
film driver does it when its config has `adopt` (the run folder of the delivered film) and `revise_text` (the
brief, or the path of a file with it). The logic is in `revfilm.py`; `drivers/film.py` calls it at a few places, and
without `adopt` every call returns the empty value its caller ignores (`tests/more/revfilm_off.py` shows that
such a film gets the same tasks, prompts and files as on a tree without the revision). The delivered film is
only read: everything the revision needs of it is copied, and the digests of its masters are taken at the start
and compared again at the end.

### Starting one

    I=<the install>; P=<a pool>                    # a pool of its own, or the pool of other films; not the delivered film's run folders
    cat > rev.json <<'JSON'
    {"adopt": "/path/to/pool/of/the/film/FILM", "revise_text": "/path/to/brief.md",
     "scene_runs": ["rev_1", "rev_2", "rev_3", "rev_4", "rev_seq1"],
     "scene_cfg": {"kit": "@INSTALL@/kit"}, "wave": 5, "nolimit": true, "time_scale": 2.0,
     "design": "full", "people": true, "music": "/path/to/the/music/file"}
    JSON
    $I/tools/launch.sh $P init && $I/tools/launch.sh $P check
    $I/tools/launch.sh $P film rev rev.json        # makes the scene runs (on hold) and the film run $P/rev
    $I/tools/launch.sh $P supply ...               # as for a new film (docs/TRIAL.md)
    $I/tools/launch.sh $P status                   # which scene waits for a person, as for a new film
    $I/tools/launch.sh $P resume $P/rev            # after the film stopped to wait

`scene_runs` names one run for each scene of the delivered film, in its order, and one more for each sequence
the revision may insert (none: the director is told that it cannot insert any). The names must not be the run
folders of the delivered film. What the revision's config leaves unset is taken from the delivered film's own
config: `film_text`, `tempo`, `music_seconds`, `music` (when that file is still there) and the timeline when
the film had one. The film's reference pack is copied and not researched again (`research` is off for the
revision), and the archive lane reads the pack of pictures the film had (`archive_pack`) unless the config names
another. `scene_cfg` is the revision's own (the kit of this install, not the one that made the film). A run that
continues a delivered scene also takes over the settings that scene was made with, as far as this install reads
them and the revision's `scene_cfg` does not set them: a revised shot is made and judged under its scene's own
render budget, clocks and cards, at the size the scene was delivered in (`res`). Never taken over: the kit, what the film driver writes for every scene (texts,
reference pack, clocks of the film), a look after the farm, what the lanes did in the delivered scene, and who
worked in the old run (`adopt.CREW`: `no_codex`, `authors`, `fable`, the efforts and homes, where that run stopped
for a person). Those come from this film's own config, as for a new film, and what it leaves unset is the
default; the driver's log names what stayed behind.

### What happens

| stage | what |
|---|---|
| `0-adopt` | The first stage, before anything else is made. The delivered film is read (`revfilm.delivered`): its show, its cut, its scene runs. Its guide, shared module, scene texts and reference pack are copied into the run, a contact sheet of every delivered shot is made on the CPU (first, middle and last frame; `revise/sheets/`), and the digests of its masters are written down. |
| `0-music` | The beat grid the film was planned on, as it is: not found again, so that the delivered cut stays on its beats. An even grid (no file) is made longer by `revise_grow` bars. |
| `1-show` | One revision director session (`roles/REVDIRECTOR.md`, Codex; `revise_plan_min`) gets the brief, the guide, the scene texts, the contracts, the sheets, the table of the delivered cut (`revise/CLIPS.md`: every part with its film time and whether it begins on a bar line), the beats, the timeline and the reference pack, and writes `revision.json`. The plan review may have read the delivered shot list cold before (`revise_read_min`); its file is handed to the director as advice. `revfilm.check_plan` makes the plan valid: what cannot be read is dropped and named, a plan that changes nothing is refused and a second director is told why. The result is `revise/plan.json` and a show record of the usual shape: the delivered scenes in their order with their letters, then the sequences as scenes of the kind `graphic`. |
| `2-scenes` | As for a new film (waves, clocks, a scene that waits does not stop the others). A delivered scene with a note or a lane trigger becomes a run with scene config `adopt` (its delivered scene run); its notes are written to `RUN/notes/<shot>.md` before the run is registered, each with its hints as first lines and the director's "what must stay" under it, every sentence of it (the words of a note never unlock the camera, the blur, the lens opening or the focus: only its `unlock` line does). A delivered scene without one is never registered: its frames are copied (`revfilm.seed_kept`), each with a receipt made at the copy (digest, size, the file it came from), its plan vouches for each shot's frames with one fingerprint (the form the scene level writes for a shot whose delivered frames stand), and the film reads them with the same check as rendered frames. A sequence is a scene like any other of its kind. |
| `3-edit` | No session. `revfilm.revised_cut` starts from the delivered cut, part for part: a revised shot plays the frames its delivered version played; a sequence goes in at a cut that lies on a bar line (the nearest one), as whole bars; what it adds beyond `revise_grow` comes off in whole bars, first where the director said, then at the tails of the parts nearest to it (so that the rest of the film stays on its bars); no part gets shorter than one bar or loses more than half of its length. The film's own check of a cut (`check_edl`: footage, the end of the music, the timeline with its pins) decides: where it does not hold, the bars are taken from one side only or further away, and a sequence for which no room can be made is left out, with the reason in the record. A shot whose note gave it another length (`frames`) and whose scene kept a version of that length plays its new length where it played: the part of the delivered cut that played the shot's latest frames keeps its first frame and ends as far from the shot's last frame as it did. What a longer shot adds is paid like a sequence (never off the longer shot itself; a trim the director marked `"for"` that shot is made only then); what a shorter one frees makes the film shorter or pays for something else. When no version of the new length was kept, the shot has its delivered length, the cut there is the delivered one and nothing is taken off for it; when a longer shot cannot be paid, it plays as many frames as it played. The record lists every such shot (`revision.lengths`). A part that no note, trim or sequence names plays the frames it played. Where a scene run has fewer frames of its shot now (the extra frames of a shot, `handle`, or a shot that is not rendered), no shorter cut is laid: the film stops (`WAITING_FOR_SCENES`) and names each such part with the frames it played and the frames it would play; a film that may be partial (`allow_partial_film`) is cut, and its record lists them (`revision.lost`). A scene that is used as delivered and a scene that is continued (`drivers/adopt.py`) bring the extra frames that its delivered scene has on both sides of a shot, so that the cut can play them. A cut that breaks a hard pin of the timeline which the delivered cut kept is not laid either: the film stops and names the pin and what differs from the delivered cut. `revision.delivered_frames` is the length of the delivered cut. |
| `3-cut` | As for a new film: music that arrived after the plan is conformed, the masters are encoded and read back, the cuts between scenes are judged. |
| `4-revision` | Two advisory checks and the change list (below). It never stops the film. |

The plan the director writes (`revision.json`): per scene the notes by shot id (a text, or `note` with `kind`
and the hints `stage` `fix|motion|shot`, `candidates` 1 to 3, `risk`, `part`, `unlock`, `people` and `frames`, which the
scene level reads from the note's first lines, and `fallbacks` where the film permits them; `frames` is the shot's
new length, taken only with the stage `motion` or `shot` and up to `revise_length_max` times the delivered length) and
what the scene asks of the lanes in their own row format (`info`, `archive`, `people`: docs/LANES.md);
`inserts` (the file with its text, the part of the cut it follows, its length in bars, what it must say, and
`archive`: the items of the film's archive pack the sequence may show, as a scene's row names its own; an item
the pack does not have is named and left out, in a row and in an insert alike);
`trims` (whole bars off the head or tail of a part; with `"for": "<shot>"` a trim that pays for that shot's new length); `keep` (what must not change); `words_style` (the scheme
of the words the revision adds, when the film was given none). A lane trigger without a
note starts no render: words on the picture are laid over the delivered shot. A sequence needs `graphic` (the
film's own key, or `design: "full"`).

A delivered shot on which a lane printed graphics that were kept (the film played those frames, not the plain
ones): the director's table says what it carries, its contact sheet and its "before" pictures show it as it
played, and a scene that is used as delivered copies exactly those frames. A scene that is continued gets its
plain frames back from the scene level, so the film asks that scene's lane for the same words on the same shots
again, unless the director asks for other words there; if the revision has graphics on the picture switched
off, the show record says which shots will play without their words. Where the shot keeps its delivered frames
(it has no note, or its revision was not kept) and is asked for the same words, the lane designs and prints
nothing: it takes the frames the delivered film played into `RUN/lanes/delivered/<SHOT>/`, checked against the
run's own plain frames, and the film plays them byte for byte (`lanerun.delivered_print`).

The cold reader: before the director starts, the plan review reads the delivered film's shot list
(`revise_read_min`), and its findings are one of the director's files; once every scene of the revision has
its contract (the sequences included) the review runs as it does for any film. The notes themselves are not
part of what the readers see.

Two of the hints carry a decision that the words of a note cannot carry. The camera, the motion blur, the lens
opening and the focus of a delivered shot change only under the line `unlock` that names them: the director is
told to write it whenever a note asks for such a change (a camera shake is a change of the camera), and the
words of a note never unlock anything; what the director wants left alone goes under every note whole. A note
for a shot that is to show people moved by motion capture carries `people` with what is asked in one line; the
row of its scene must ask for people too. Where it does not, the plan check says so, the scene refuses the
request, and the change list (`REVISION.md`, under the shot) says why, as it says how each note was read.

A note can say what is tried next if its first way fails. The film's `revise_rounds` (1 to 3; unset: 1) says how
often a note may be tried, and the film driver writes it into the config of every scene it continues. Above 1
the director is told that a note may carry `"fallbacks"`: each a note of its own for the same shot, with its
own `stage`, `candidates`, `risk`, `people` and `unlock` (a `risk` it names keeps the note's `part` unless it
names its own), to be written where the brief itself names what to
try if the first way fails or says that a shot must come right. The plan check keeps at most `revise_rounds`
minus one of them and names the rest. In the note file each fallback is a further part after a line
`--- fallback ---`, written as a note is (its own first lines, its text, what is to stay, the language); the
scene level works a part only when no version of the part before was kept. The change list names the
fallbacks a note had and, from the scene's record (`rounds`, the `round` of each candidate, `fallbacks`), which part
the kept version was made from and, in the scene's own words, why a fallback part was not tried.

The words a film shows (laid on a picture, in a sequence, readable in a set) are in the language of the brief.
A film that must not leave this to the brief names the language in its config (`words_language`, for example
`"English"`). It is a film setting, not one of the revision: `lib.words` keeps one line, between the marks
`<!--WORDS-->`, in each text whose session decides or makes shown words (the showrunner and what it is told
about `says`, the lead and the solo author, the lane text of a scene, the sessions of graphics on the picture
and of a sequence, the director's question whether a shot needs a label), and the film driver writes the key
into the config of each of its scenes. Without the key the line is cut with its marks, and every text is byte
for byte what it is without it. In a revision the director is told as well, each sequence's text says it, and
each note carries it.

The words a film lays on its pictures and draws in its sequences are set by one scheme, when the film has one
(`words_style`): one paragraph of plain text that names the typeface (a family of the asset library's
`fonts/`), the sizes as shares of the frame height, where each kind of words stands, how words come and go, and
that they do so on a beat where a team has the beats. It is a film setting like the language. It is given in
the film's config, or written once by whoever plans the film's words: the showrunner of a film with the design
lane on (`"words_style"` in `film.json`) and the director of a revision (in `revision.json`) are asked for it,
with the font families named, when the config gives none. The film driver writes it into the config of each of
its scenes, and `lib.words` keeps one line with it, between the marks `<!--WORDSTYLE-->`, in each text whose
session sets such words (graphics on the picture, a sequence drawn or built, the lane text of a scene), and in
the planner's text when the scheme was given with the film. Without a scheme the line is cut with its marks
and every text is what it is without it. The texts that decide what is said and not how it is set (the lead,
the solo author of a built scene, the question whether a shot needs a label) do not carry it: lettering that
belongs to a set follows the set. Where the film driver knows the place of a scene's shots in the film (a
scene that a revision continues, in a film with a beat grid), it also writes where the beats fall in each
shot (`words_beats`, frames of the shot as it plays in the delivered cut), and the same line shows them: a
revised shot keeps its place, and what a revision puts in or takes out is whole bars. The text of an inserted
sequence says that its first frame is on a bar line and how many frames a beat and a bar are.

### What the scene level must leave

The film reads a continued scene as it reads any scene: `stop.flag`, `stage/6-farm.json`, `stage/7-film.json`,
`farm/closed`, a `farm/plan.json` that lists every shot of the contract in its order with the contract's frame
counts, and for every frame a receipt of this install's form (a delivered frame that stands: `adopted_from` in
its receipt and `adopted` with the fingerprint of the shot's frames in its group). Shots keep their ids, their
order and their lengths, so that the delivered cut still names them. `RUN/revise.json` (what happened to each
shot: kept as delivered or revised, why, the candidates with their votes) is copied into the change list under
each shot, and its votes are listed in `REVISION.md`.

### The delivery

`film/revision.json` and `film/REVISION.md`, beside the new masters:

- every shot that has a note or whose pictures are not the delivered ones any more (decided by the digests of
  its first, middle and last frame, not by what a record says), with the note, its kind, whether it is in the
  cut, the scene's own record of it, and before/after stills and strips in `film/revision/`;
- every sequence, and the cut's record: where each went in, which bars came off where and by whom, what was
  left out and why;
- "which shot was made later": three shots in a row of the new cut, the middle one revised and its neighbours
  not, one frame each (whole, and a piece at full size); as many trios where nothing was revised stand beside
  them as the measure of what judges name anyway. Colour, grain and blur are asked for each (`judge/MADELATER.md`);
- the new cut against the delivered film: two contact sheets of sixteen moments, sides swapped from judge to
  judge (`judge/RECUT.md`), through the pair path (identical sheets are not sent; control twins as configured);
- the tokens the revision used, by the `kind` of each note (sessions of a continued scene whose name carries a
  shot's id), the sequences and the film's own sessions, from `usage.py`;
- whether the masters of the delivered film are still the files that were read at the start.

The checks decide nothing. A judge that cannot be asked is written down as not asked.

### A delivered film of an older install

What such a film lacks is supplied when it is adopted; no check was loosened for it:

| the older film | what the revision does |
|---|---|
| the show record has no `sources`, the edit no `slate`, the cut no `request`, `receipt` or digests of the masters | the revision writes its own records in this install's form; the delivered ones are only read for the cut, the titles and the lengths |
| farm receipts hold `frame, shot, f, render_s, mean, std`: no digest, no size | the copy of a scene writes a receipt for each frame from what it read while copying; the delivered receipt's render time is kept beside it |
| groups of `farm/plan.json` carry the path of the scene file and no digest | the group of a copied scene carries none either, and the receipt none: the check compares the two |
| `0-music` has no digest of a music file; the film may have been planned on a tempo alone | the grid is copied; a music file named in the revision's config is conformed at the cut, as for a new film |
| a shot may play in two parts of the cut | a sequence is placed by the number of the part, not by the shot |
| a cut that was moved onto the music afterwards (`conformed`) | the revision starts from the cut as it was planned (`3-edit`), and the conform is made again |
| `scene_cfg` names the kit of the install that made the film | not taken over: the revision's `scene_cfg` is its own |

### Tests

`tests/more/revfilm_*.py`: `revfilm_plan` (the director's material, the plan made valid, notes and configs
before registration, the scene without a note copied with real evidence and never started), `revfilm_cut` (the
rule: bar lines, trims, `revise_grow`, pins; frame for frame through the driver), `revfilm_wait` (main(): a
scene that waits, the release, a restart in the middle), `revfilm_film` (late music, the two checks as asked
and recorded, the change list), `revfilm_off` (no `adopt`: the same film as on a tree without the revision).
`words_language` (the language of shown words: the marked line in each text, the scene's and the film's prompts
with the key equal to those without it plus that line, the key in each scene's config).
`words_style` (the scheme of shown words: the same for its marked line; the planner asked for it only where the
design lane is on and the config gives none; a scheme from the config, from the showrunner, from both).
`tests/revreal.sh` makes a small copy of a real delivered film in a CPU job (its records as they are, every
frame made small; never in place) and runs the revision's stages on it with stand-in sessions. Given the
config of a real start, it runs under that config as written: the lanes' start as the film driver has it (an
archive pack the config names is checked and copied, and no session is started for it), notes with fallbacks
up to the film's `revise_rounds`, a scheme for the film's words, archive items in a row and in a sequence.
