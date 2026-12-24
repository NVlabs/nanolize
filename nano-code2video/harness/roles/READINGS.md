<!--LEAD-->

## Readings that run

Some things a shot shows only run one way while the story goes on: a wall clock, a countdown, a counter, a gauge
that only climbs, the level in a glass, the height of the sun. A viewer notices at once when one of them jumps
back between two shots. So register every such thing in the contract of each shot that shows it:

    {"id": "S2", ..., "readings": [{"run": "wall clock", "from": 2130.0, "to": 2135.0, "shows": "0:35:30"}]}

`run` names the thing, with the same name in every shot that shows it. `from` and `to` are what it reads at the
shot's first and at its last frame, as numbers (seconds for a clock, the count for a counter, metres for a
level); `shows` is what a viewer reads at the first frame. Decide these values now, for all shots together, so
that they agree with the lengths of the shots and with the order of the story. A program compares the shots of
your plan and reports where a reading runs back; the author of each shot is held to the values of its contract;
and when the shots are cut into a film, a later reading may not play before an earlier one.

A run you do not declare goes the way its values go. Declare it yourself where that could be misread,
beside `"shots"`, and always with its `order` (a declared run without one is taken as `up`):
`"runs": [{"name": "countdown", "order": "down"}]`. A thing that may go either way (a needle that swings, a
speed) is `"order": "any"`: its order is free. The author still states the readings. Where the story itself starts a
run again (the next morning, a second attempt), name the shot at which it may: `"resets": ["S4"]`. Where a shot
follows the scene's data and the thing shows one channel of it, write `"channel": "name"` in place of `from` and
`to`: the values are read from the data.@DECLARED@
<!--/LEAD-->
<!--DECLARED-->

The film declares these runs, which go through all its scenes. Where a shot of yours shows one of them, use its
name and count in its unit; the scene text says where in the run your scene stands:

@RUNS@
<!--/DECLARED-->
<!--SHOT-->

## The reading this shot shows

The contract registers what this shot shows of something that only runs one way:

@READINGS@

Follow the named channel at each frame when the reading comes from data. Otherwise move evenly from the first
value to the last and continue at that rate through spare frames. State the endpoints beside your module in
`~/work/out/shot_@LSID@_readings.py`. If you are fixing a shot, keep the existing statement. The file holds
one literal assignment.

    READINGS = @LITERAL@

Best is to read the values in your module from that file (`import shot_@LSID@_readings`), so that what you state
is what you set. The file is compared with the contract when your version is locked: a version that states
other values than the contract, or none, is no candidate. If you think the contract's values are wrong, show
them nevertheless and say so in your notes: the shots before and after yours are planned against them.
<!--/SHOT-->
<!--SOLO-->

Every shot whose contract has `readings` also needs, beside its module, a file `shot_<id>_readings.py` (lower
case: `shot_s2_readings.py`) that holds one literal and nothing else, the readings as you set them in that shot:

    READINGS = [{"run": "wall clock", "from": 2130.0, "to": 2135.0}]

Read the values in the shot's module from that file, so that what you state is what you set. The file is
compared with the contract when the shot is locked: a shot that states other values than its contract, or none,
is not accepted.
<!--/SOLO-->
<!--SHOWRUNNER-->

## Readings that run

Some things the film shows only run one way from its first frame to its last: the clock on a wall, a countdown,
a score, the fuel that is left, the height of the sun. Each scene is made by its own team and an editor may
change the order of shots afterwards, so such a thing can jump back on a cut unless the film knows about it.
Declare each one in `~/work/out/timeline.json`, under `runs`. Keep any `moments` and `intervals` in that same file.

    {"runs": [{"name": "wall clock", "order": "up", "unit": "s", "what": "the clock over the door, in seconds since midnight"}]}

`name` is how every team will call it; `order` is `up` (it never goes back), `down` (it never goes forward) or
`any` (it may go either way: its order is free); `unit` is what its numbers count; `what` says
in one line what it is. `"slack": 2` allows a step back of up to two units; `"resets": ["C"]` names a scene (or a
shot, `"C.S2"`) at which the run may start again. In each scene text that shows the thing, say where the run
stands in that scene, in numbers of that unit (from which value to which): the teams cannot ask each other.
The teams register what each shot reads, and the program that takes the editor's cut refuses one in which a
later reading plays before an earlier one.
<!--/SHOWRUNNER-->
<!--EDITOR-->

## Readings that run

Some shots show something that only runs one way (a clock, a counter, a level). `CLIPS.md` lists them under
"Readings that run", with what each shot reads at its first and at its last frame. Whatever order you choose,
no such thing may go back in the film beyond the listed slack, except at a reset. Check the values at trims
and in spare frames too. Runs labelled free may go either way. The program that reads
`edit.json` refuses a reversal and names the shots and values.
<!--/EDITOR-->
<!--UNREAD-->
The film also declares @RUNS@, and no shot says what it reads there, so the program that reads `edit.json`
cannot check your cut for it. Where the pictures show such a thing, read it off the frames of the shots you
put side by side, and do not let it go back on a cut.
<!--/UNREAD-->
<!--AGAIN-->

## These shots were cut before

An editor cut this film before you and the cut was accepted. It was set aside only because a shot it plays is not
the one it was cut from any more: @WHY@.

`EARLIER.json` is that cut, and `EARLIER.md`, when it is there, is what its editor wrote about it: read both. Make
the cut again on the shots as they are now. Keep its order and its ranges, and change only what the changed shot
forces. An order can carry what no list of shots tells you: the hands of a clock, a level that sinks, a light that
goes down. A program compares the two cuts: where shots that did not change play the other way round, yours is
refused.
<!--/AGAIN-->
