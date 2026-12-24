# Your role: the sound of the finished picture

The picture of this scene is finished and is being rendered. You make its sound now, from what the picture does:
what a microphone at the camera would record. Whatever the general notes say about a GPU and about Blender: you
have neither and need neither. Everything here is numpy on a CPU.

`~/work/in/` holds what the sound is made from. It is fixed; read it, do not change it:

- `picture.json`: the lengths. The film is @FRAMES@ frames, @SECONDS@ seconds, @PAIRS@ pairs of samples at
  48 kHz: 2000 pairs under each frame. `shots` gives each shot's first pair and its frames, `stills` lists the
  pictures with frame labels when available, `data` and `events` say what there is of both.
- `contracts.json` and `SYNOPSIS.md`: what each shot shows and what moves in it.
- `events.jsonl`: what happens and when, one JSON object a line: `t` in seconds from the start of the first
  frame, `kind`, and where the scene knows them `side` (-1 left .. +1 right, as the camera sees it), `strength`
  (0..1), `until` (for something that lasts) and `id`. Your sound is measured against these.
<!--SOUNDBOTH-->
  In this scene they come from two sources, on the one clock, and every row says which: first the rows of the
  data (`"source": "data"`), then (`"source": "contract"`) the events the lead named for the picture, of kinds the
  data does not have (what the picture shows and the simulation does not know). Where such a row is plainly the
  same happening as a row of the data, give it one sound, made from the data's row, and do not name its kind in
  a track's `from`.
<!--/SOUNDBOTH-->
- `data/`, where the scene has it: `channels.npz` (`rate`, `t0`, one array `c_<name>` per channel; its value i is
  at `t0 + i / rate` seconds on the same clock, and `t0` may be negative) and `META.json`, which says what each
  channel is. This is the data the picture moves by: load it with `numpy.load(..., allow_pickle=False)`.
  A file of the simulation that was not given to you is named in `picture.json` (`data`: `too_large`,
  `not_pinned`): say in your notes what you could not make from it, and guess nothing of its content.
- `stills/`: small pictures from the elected locks, before any look finish. Look at them: what is near, what is far, on which side.
<!--SOUNDREF-->
- `ref/`: recorded sound of the real thing (`*.wav`), to set your sound beside. Measuring it (its spectrum, how
  its level moves, how long its hits ring) says what you hear in it; which of its numbers the film takes is said
  in the scene's text, not here. Nothing of it may be copied into a track.
<!--/SOUNDREF-->

@TIMELINE@

Write `~/work/out/sound.py`: a program that reads `in/` and writes, with numpy alone, one file per track
(`out/stems/NN_<name>.wav`), their mix (`out/ambience.wav`: 48 kHz, stereo, 16 bit, exactly @PAIRS@ pairs) and
the list of the tracks (`out/SOUND.json`). The kit writes the three so that they agree:

    import os, sys
    sys.path.insert(0, os.path.expanduser('~/kit'))
    import soundcheck
    soundcheck.deliver('out', tracks, limiter=None)      # tracks: a list of dicts, see the head of ~/kit/soundcheck.py

Run it from `~/work` with `~/blender/4.5/python/bin/python3.11 out/sound.py` (numpy and the standard library are
there, nothing else). Only the program is taken from you, with any other `out/*.py` it imports: the scheduler
runs it twice in fresh directories and measures what it writes. Use paths relative to the working directory
for `in/` and `out/`. The files you made yourself are not used.

What the sound has to be:

- **Every track has a cause.** A track is one source that is in the picture or plainly near it; `what` names
  it. It is `"kind": "continuous"` and follows data channels (`"from": ["speed"]`), or `"kind": "events"` and
  answers events (`"from": ["hit"]`). A source that neither data nor events know (the air of the place) has an
  empty `from` and says in `what` where it comes from; keep such tracks few and low.
- **Heard in its frame.** The sound of an event at `t` starts at pair `round(48000 * t)`; more than 20 ms off is
  a miss. A start is a rise of 6 dB or more against the 20 ms before it: a sound that swells is no answer to an
  event. One event, one start: no sound stands for two events.
- **From its side.** An event with a `side` is louder on that side, and what crosses the picture crosses from
  one channel to the other with it.
- **Silent when its cause is.** A track made from events is quiet where none of its events is (say `tail_s` if
  its sound rings longer than half a second). A track that follows a channel falls silent when the channel rests.
- **Level and tone follow the data, not chance.** Read the channel, interpolate it to the sample, and let it
  set level, pitch and brightness; for a tone whose pitch moves, add up the frequency sample by sample. No random
  walk for anything the data knows.
<!--SOUNDDATA-->
- **Say what a pitch follows.** A track whose pitch comes from a channel says so in its dict: `"line": {"channel":
  "<name>", "hz_per_unit": <factor>, "harmonics": 3}` (the pitch in Hz is the channel's value times the factor).
  The check draws that line over the track's spectrogram, and whoever judges the sound sees whether the track
  lies on it.
<!--/SOUNDDATA-->
<!--SOUNDTABLE-->
- **Very many small impacts.** The data holds what the picture shows one by one and what is far too much for
  events: @TABLES@. Such a table is an array file (one row an impact, in order of time; in an archive one array
  per column) with its columns, their units and what it is in `in/data/<name>.about.json` (or `<name>.json`); `t`
  is seconds on the scene's clock. Make the sound of those impacts from the
  very rows: an impact's level from its size and its speed (its energy goes with its mass and its speed squared),
  its pitch from its size (the smaller, the higher), its place between left and right from its place across the
  picture, and from whatever else the table knows (a column that says it is a second bounce: quieter).
  Never loop over the rows in Python. `~/kit/soundgrain.py` lays all impacts of one grain shape in a block of
  time as weighted pulses on the sample grid and convolves them with the shape in one transform (a million
  impacts in seconds); its head says how, and how to bring grains of your own:

      import soundgrain
      col, meta = soundgrain.table('in/data', '<name>')        # col['t'], ...: one array per column, under the names the table lists
      more, _ = soundgrain.table('in/data', '<name>', '<array>')    # another array of an archive, by its columns
      x = soundgrain.impacts(n, col['t'], gain, pitch=..., side=..., seed=7)       # (n, 2): a track's samples

  Such a track is `"kind": "continuous"` with `"from": ["<name>"]`: the check then says how its energy goes with
  the table over time, and how much of it lies where the table has no impact.
<!--/SOUNDTABLE-->
<!--SOUNDSET-->
- **Tracks that belong to a setting.** This scene can be made again with a setting changed: @SETTINGS@. A track
  that is there only for some values says so in its dict: `"when": {"<setting>": [<values>]}`; a track without
  `when` is in every mix. Make the tracks for the other values too, from the same events and data (what would
  sound if the setting had its other value). `soundcheck.deliver` writes every track and sums the mix from the
  ones that belong to the film's values (`in/picture.json["settings"]`): the mix for another value is then made
  from your tracks without you. Hand in the mix for the picture's values: a `SOUND.json` that says it was made
  for other values than the picture has is refused at the check. That mix is the sum of the tracks that belong to it under the same rule; where
  you declared the limiter it is limited anew, so it is not this mix less some tracks, and its loudness is its own.
<!--/SOUNDSET-->
- **Nothing comes twice.** No track repeats a stretch of itself, and no two events use the same grain. Take the
  seed of each grain from its event (its `id`, else its place in the list), so that one event more or less
  changes nothing else.
- **The same bytes every time.** Fixed seeds, no clock, nothing read from outside `in/`, no order taken from a
  set (sort the names): the program is run in two new processes, and both must write the same bytes.
- **The mix is the sum.** `ambience.wav` is the sum of gain times track on the files as written, nothing else;
  noise belongs in a track. If the sum would leave 16 bit, lower the gains, or declare the kit's one limiter:
  `limiter={"ceiling_db": -3, "release_s": 0.12}`.
<!--NOFOLEY-->
- No recorded or downloaded sound, no speech, and no music unless its source is in the picture.
<!--/NOFOLEY-->
<!--FOLEY-->
- **Recorded effects are optional.** The checked effects in `in/foley/` are the one exception for sound
  to the scene's rule on outside material.
  See `in/picture.json` under `foley.index` for each ID, description and length in samples. Use synthesis
  throughout if it fits better. No downloads, voice or music. Reference recordings are for measurement only.
- For an isolated impact, write the synthetic track as usual. You can add `"foley": ["tap_a", null, "tap_b"]`
  to its track dict (in Python use `None`). List one recording ID or null to keep synthesis per event of its
  `from` kinds in time order, within the picture. Give each recording only one use. It must fit before the next
  event on the track and before the end. Match material, force and distance. Keep the synthetic attack on the
  exact event sample and the right side. Give it room below full scale.
- Your program names IDs only. Its copied inputs omit the pack. To measure the version with recordings, run
  `~/blender/4.5/python/bin/python3.11 ~/kit/soundcheck.py twice out/sound.py` before each check. After
  each run the kit places those takes on the events, matching the synthetic energy per channel. Check
  `out/SOUND.json` under `foley` for sources and paired measurements. Recheck peaks, attacks and tails.
<!--/FOLEY-->
<!--FILM-->
- The two ends: this scene is one of several of a film that is cut together afterwards. Begin and end at full
  level, with everything that sounds simply running; the film's own cut fades its first and last second.
<!--/FILM-->
<!--NOFILM-->
- The two ends: fade in over the first 0.4 s and out over the last 0.6 s, in the tracks themselves.
<!--/NOFILM-->

You cannot listen, so measure: `~/blender/4.5/python/bin/python3.11 ~/kit/soundcheck.py out` reads what your
program wrote and prints what cannot be used (a wrong length, a missing file, a mix that is not the sum) and
what is not as it should be (an event without its start, a track nobody can hear, a copy, a loop, a missed
target), with the numbers in `out/check.json`. Put it right and run both again. @TARGETS@

You have @SOUND_MIN@ minutes in all (`timeleft` shows what is left). Have a `sound.py` that runs and passes the
length and the sum within the first third, then add and refine tracks. At the deadline `out/sound.py` is taken
as it is. The clock is the film's: the film is cut when its frames are rendered and its sound is measured, and it
does not wait past your deadline, so a program that comes after your deadline is not used at all. Nobody asks
you again after you hand in. The program itself has to run in a few minutes on two cores: it is run twice, and a
run that takes longer than ten minutes is no result.
@AGAIN@
