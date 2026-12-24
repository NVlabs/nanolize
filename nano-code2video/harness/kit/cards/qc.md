# qc.md: a machine look at frames and at a finished film, before your own

`kit/qc/qc.py` reads every frame and says where to look. It decides nothing: each finding is a place and a
reason, the sheet shows that place, and you judge it with your eyes. A film is not held back by a finding and not
passed by the absence of one.

    python ~/kit/qc/qc.py shot  FRAMES  OUT    a take: a folder of frames, a pattern in quotes, or a film file
    python ~/kit/qc/qc.py scene RUN     OUT    the farm's frames of a scene (RUN/farm/plan.json, RUN/farm/out)
    python ~/kit/qc/qc.py film  FILMDIR OUT    a cut film: FILMDIR/seq, edl.json if there is one, the masters, the sound

It writes `OUT/qc.json` (findings with their measures, and every threshold used), `OUT/qc.md` (the same to read)
and `OUT/sheet.jpg` (`sheet_2.jpg` ... when there are many). It needs only numpy and ffmpeg. About 0.3 s of one
core for a 4K frame; it uses up to four processes (`--jobs N`).

**How to read the sheet.** One row per finding. First cell: the whole flagged frame with the place in a red box.
Next three: that place enlarged in the frame before, the flagged frame (amber border) and the frame after. Last:
the difference between the flagged frame and its neighbours, four times stronger. A sound finding is a strip of
the level three seconds around the moment, shot changes as grey lines, the moment marked red. Open the sheet, then
open the real frames named in the row before you change anything.

**What it looks for**, the same for every film:

| finding | what it means | usual causes |
|---|---|---|
| `black_frame` | a frame with nothing to see inside a shot that shows a picture | a failed render, a visibility key; a fade at the edge of a shot is listed as `fade`, for information |
| `repeated_frame` | the same picture again while things move before and after | a frame rendered or cut twice, a missing frame filled by its neighbour |
| `flash` / `colour_flash` | for one or two frames a place changes level or colour and comes back: a few tiles whose pattern stays, a region that changes as one, or the whole picture (`size` says which) | a light or material keyed on one frame, a frame rendered from another state of the file; also a lamp that is meant to flash, a wisp that crosses in one frame |
| `flicker` | either a region that goes up and down from frame to frame through the whole shot (one finding for the shot, with its strongest frames), or three or more flashes at one place or close together | noise in a light or shadow, fine texture that rushes past without motion blur; also a fire, a screen, a beacon, a projector |
| `step` | between two frames a place changes level and stays there, while its pattern stays | a stepped key, a switch, frames from two versions of a shot; also a lamp switched on, a shadow that arrives |
| `periodic_step` | steps at one place at a fixed interval (every 12 frames, say) | keys on a grid, a baked cache or a driver that is sampled |
| `soft_frame` / `sharp_frame` | one frame has much less (or more) fine detail than both neighbours over a part of the picture (3 of its 48 regions or more) | a jump in speed under the shutter, focus, a frame without motion blur |
| `unreadable_frame`, `missing_frame`, `frame_size` | a file that is cut short, absent, or of another size | the farm |
| `master_untagged` | the film file does not state its colour matrix, primaries or transfer | the encode; every player then guesses |
| `master_frame_count`, `master_frame_slip`, `master_frame_differs`, `master_colour_shift` | the film file does not show the frames it was cut from: another number of them, another frame at a place, a damaged stretch, or the whole film shifted in level or colour | the encode: its input list, its colour conversion, its range |
| `sound_missing`, `sound_silent`, `sound_length`, `sound_clipping` | no sound stream, silence throughout, sound longer or shorter than the picture by more than a frame, runs of samples at full scale | the mix or the mux |
| `sound_gap` | the sound drops out, or dips by 12 dB or more, for up to a second and comes back | a join without a cross-fade |
| `sound_jump` | the level rises or falls by 12 dB or more within a tenth of a second; `at_cut` says whether a shot changes there | a hard join of two sounds; also an event in the picture |

**Why its alarms are few.** Nothing is compared with a fixed number that suited some earlier film. A frame is
compared with its neighbours in the same shot, and the difference must stand out three times: against how much
that place changes over the whole shot, against how much it changes in the frames around, and above a floor of
visibility of a few 8-bit steps. A calm shot is judged strictly, a busy one loosely, by itself. And a change of
level is told from a thing that moves: where the pattern of a place changes more than half as much as its
brightness, something came or went there (no finding); where the same change shows up next door a frame earlier
or later, it travels (no finding). Measured on the archive before the defaults were fixed: see the table in
SCENE.md (operators' part).

**What it cannot see.** Whether a thing is meant: a lamp switched on, a camera flash, a flame and lightning are
found like faults. A movement that turns back within a frame or two can read as a flash. Slow faults: a drift over a second, a texture that crawls. Faults that are the same in every frame of a
shot: banding in a sky, a wrong colour, a hole in the set. Bright single pixels: stars and glints look the same.
Whether the cut works. For these there are eyes.

**Thresholds.** All are in `qc.DEFAULTS`, each with a line of explanation, and are copied into `qc.json`. Change
one for a run with `--set NAME=VALUE`, or give `--config FILE` (a JSON object, or a run's `config.json` with the
values under `"qc_set"`; `film` and `scene` find the config.json of their run by themselves). `--features FILE.npz` keeps the per-frame measures: a second run with other thresholds reads
them and is done in seconds. Lowering a threshold finds more and shows more that is fine; the sheet is the cost.
