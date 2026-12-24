# Recorded effects for a scene

With `sound` set to `"follow"`, `sound_library` can name the absolute path of a folder of dry, pre-trimmed
one-shot effects. Leave the key out or set it to false for synthesis alone. The grant is for this pack alone.
It does not turn on the archive lane or extend follow mode to a scene of a film.

Use `kit/archive/archive.py new` and `add` to make a local `MANIFEST.json` in the folder.
Give each take a distinct ID and file, kind `sound`, class `CC0`, a description of what made it and how
it was recorded, and the page, licence, quoted grant and verification required by the archive. The operator
must verify the rights and content of each file before selecting the folder. Exclude music and voices.
The harness checks the record and bytes, and cannot establish that a licence statement is true.

Every file listed must pass the archive's release check and be non-silent mono 48 kHz 16-bit PCM WAV.
Use paths relative to the folder. A pack travels with each sound task, so all its WAVs together must fit
the existing sound lane's budget for one data file (256 MiB). The scheduler checks the pack at startup,
pins the manifest and copies the listed recordings into `soundlane/in/foley/` when the picture is ready.
After that, a restart uses the frozen copy. Files in `in/ref/` remain for measurement alone.

For isolated hits the author can add `"foley": ["take_a", None, "take_b"]` to a Python event track passed
to `soundcheck.deliver`. Its samples are the synthetic control. Name one distinct ID or `None` per event
of that track's kinds, sorted by time within the picture. Leave out the field for a fully synthetic track.
A recording must fit between its event and the next event on that track or the end of the scene.
Use separate tracks for overlapping tails. Cut the attack to the start of the source before adding it to
the pack. The kit neither stretches nor trims it.

`soundcheck.py twice out/sound.py` runs the program with the index and without the recordings in its input
folder. After each run the kit places the selected takes at the event samples, matching the synthetic energy
separately for each channel over each event interval before rounding to 16 bits. It refuses a bad ID,
reuse (including identical PCM under different IDs), an unlisted stem, a silent control or overload. Both runs still have to match byte for byte. The independent checker tests the new sum, timing
and levels. Running `out/sound.py` alone gives the control.

`film/stems/SOUND.json` records the edits on each track, the source rows under `foley.sources` and the
measurements under `foley.comparisons`. This covers every supplied stem. The usual `when` and `settings`
say which stems are in the mix. For the changed intervals the judges get RMS level, onset matches, worst
lag and energy share in the first 20 ms (the sound check's onset window) and the check's six frequency bands
for both versions, before mixing. Onsets are matched on the intact stem before selecting events for comparison. Equal energy does not imply equal perceived loudness. No new vote or pass mark follows from these
numbers. Only a listener can judge how natural a recording sounds in the mix.
