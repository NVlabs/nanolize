# lensfilm.md: the lens and the film stock, applied after the farm, the same for every shot

`kit/lensfilm/lensfilm.py` takes the farm's scene-linear EXR frames and one look and writes the finished frames on
the CPU. It is an optional path. **A film that gives no look, or the look `"none"`, gets the display transform of
each shot and nothing else**: the same picture Blender would have saved (checked against Blender itself: at most
one 8-bit step apart), no resampling, no blur, no grain, no dither. No look of any period, stock or earlier film
is built in. **Every stylistic value comes from the film's own bible**: the look is a JSON object that the film
writes and owns, and a film that did not ask for a look does not inherit one.

    PY=~/blender/4.5/python/bin/python3.11                      # Blender's Python: numpy, OpenImageIO, PyOpenColorIO
    $PY ~/kit/lensfilm/lensfilm.py params                       # every parameter, its neutral value, its meaning
    $PY ~/kit/lensfilm/lensfilm.py apply EXR_DIR OUT_DIR --shot SHOT.json --look LOOK.json
    $PY ~/kit/lensfilm/lensfilm.py run RUN --look LOOK.json     # RUN/farm/exr -> RUN/farm/out, the farm layout

**Why after the farm.** Halation, glare, lateral colour, fall-off and grain belong to the lens and the stock, not
to a shot: applied in each scene by each team they differ from shot to shot, and a change costs a render. Here
they are computed once, from one description, on the light the scene sent to the camera, and can be changed
without rendering again. What belongs to the place stays in the scene: light, air and haze, depth of field,
motion blur.

**The look, written by the film.** Lengths are pixels at `reference_width` and scale with the picture. Every
amount is 0 until the film sets it, and an effect whose amount is 0 is skipped, so a look touches only what it
names. A misspelt name is an error, not a silent nothing.

| parameter | what it is | the film's bible should say |
|---|---|---|
| `exposure`, `balance` | stops on every shot; gain of red, green, blue | how the stock is rated and balanced |
| `scatter` `{amount, radius[], weights[], limit}` | veiling glare: this part of the light spread wide | how clean the glass is; 0.02 to 0.06 is a coated lens |
| `blur` `{sigma, edge_sigma}` | softness at the centre and at the corner | how sharp the lens is; see the detail floor below |
| `chromatic` `{red, blue}` | lateral colour: pixels at the corner | sign and size of the fringes |
| `distortion` | barrel (-) or cushion (+), part of the half diagonal at the corner | the lens family |
| `vignette` `{amount, power}` | light lost at the corner | stop and lens |
| `halation` `{amount, radius, tint, knee, limit}` | light above `knee` that returns through the base | the stock: with or without a backing, its colour |
| `tone` `{contrast, pivot, shoulder, saturation, hue_keep, black, white}` | the tone curve before the display transform, the black and white level after it | the print |
| `grain` `{amount, size, clump, clump_size, chroma, floor}` | grain in stops, its size, clumps, colour, and what stays in black | stock and format |
| `weave` `{amount, period}` | the gate: the frame wanders | camera and projector |
| `dither`, `detail_floor` | 8-bit dither; the safeguard below | |

What differs per shot is not the look: the shot's own display transform (view transform, look and exposure of its
scene, from `SHOT.json`) and the seed of its grain (`seed` in `SHOT.json`, else derived from the shot's name).
The same look, shot and frame number always give the same file.

**Three safeguards, and what they report** (in `lensfilm.json` beside the frames, with a line of advice each):

1. *Fine detail at 100 %.* Softness that looks right on a reduced frame erases rivets and small type at full
   size. The tool computes the contrast the look leaves at a quarter of the sampling frequency and reduces `blur`
   until `detail_floor` (default 0.5: sigma 0.75 px at delivery size) is met; it says so. Lateral colour resamples
   only red and blue, never green. On every 24th frame it measures the strength of edges against the plain
   conversion (`detail_kept`).
2. *Blues.* A tone curve applied to each channel moves blue toward violet. `tone.hue_keep` 1 (the default) applies
   the curve to luminance and keeps every hue; the tone scale itself stays the shot's own view transform. The
   check reports the hue moved per colour sector, blue named.
3. *Small bright things.* Glows computed from unlimited light let a few very bright pixels flood their
   neighbours, and beads of light run together. `scatter.limit` and `halation.limit` (default 16: four stops above
   a white card) bound the light that is spread. The check counts small bright features before and after.

**What it does not solve.** It does not turn a render into a photograph: surface, light and motion decide that,
and both explorations found the judgement "photo or CG" unchanged by any finish. `detail_kept` is a number, not
an eye: look at a 100 % crop. A film that sets `hue_keep` under 1, a coloured `balance` or a strong `halation`
tint moves hues on purpose, and the check will say by how much. Distortion and weave resample the whole picture
(cubic, 16 samples): they cost about a tenth of the fine contrast and most of the time. Grain is statistical, not
a scan of a stock. Banding of 8-bit skies is not treated except by `dither`.

**Cost.** See SCENE.md for the measured seconds per 4K frame; frames are independent, `--jobs N` runs N at once.

**In a run.** The path is off unless the run's config.json has `film_look` (`"none"`, a path to the film's LOOK.json, or
the look itself). Then the farm writes the EXR frames and leaves the scene's own lens layer (`filmlook.lens`) out of
its render, and one pass applies the look before the film is encoded; the farm's pictures are kept. The extra
frames of a shot (`handle`) get the same look, also when they come after the pass. See SCENE.md.
