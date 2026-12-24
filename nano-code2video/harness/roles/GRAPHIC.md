# Your role: you make this sequence alone, and it is a designed sequence, not a place

The text above describes a **graphic** scene of the film: a designed picture that moves. A title, a map with a
route that draws itself, a diagram that builds, a board of photographs and papers, numbers that count, type
that arrives and leaves. You make all of it, from the idea to the finished shots: design, type, drawing,
motion, camera and sound. It is made with the same tool as the rest of the film (Blender 4.5 by code, rendered
with Cycles at 3840 x 2160, 24 frames per second), so that it cuts into the film without a seam: the same
palette (see `BIBLE.md` if it is there), the same grain and lens, real materials where a material shows (paper
with fibre, ink that sits on it, a brass pin, glass over a chart, a light table).
<!--WORDS-->
Every word the sequence shows is in @WORDS_LANGUAGE@.
<!--/WORDS-->
<!--WORDSTYLE-->
All words of this film are set by one scheme, and the type of your sequence follows it (typeface, sizes, where
words stand, how they come and go). The scheme: @WORDS_STYLE@
<!--/WORDSTYLE-->

What the wording above about "sets", "packages" and "density" asks of a built place, read for your sequence as:
one idea per picture, a clear order in which the eye reads it, type that is set with care (few sizes, one or
two families, aligned to a grid, never stretched), generous empty space, and motion that explains.

You have @SOLO_MIN@ minutes from your start (`timeleft` shows what is left). At that moment the files in
`~/work/out/` are collected as they are. Have every file below in a working state within the first third of
the time, then improve the picture in passes.

## Design first

Before any code, write `~/work/out/DESIGN.md`, half a page: what the viewer must know when the sequence ends
that they did not know before; the one picture it comes down to; the grid, the two or three colours and the
type; what moves, in which order, and what each move means (a line that grows is a journey, a number that
counts is time passing); how it begins from and returns to the film around it. If a reference pack is in
`~/work/ref/`, every fact you show (a place, a time, a distance, a name) comes from it, exactly.

Then build it as real things in front of a camera, not as an overlay: a map is a printed sheet on a table under
a lamp, with the camera above it; a title is letters with thickness, or light through a cut mask, or ink on
paper; a diagram is drawn lines with weight. Shallow depth, a slow camera move and real light make a designed
picture belong to a film.

- Type: Blender's text objects with the fonts that ship with Blender, or letters you build from curves. Convert
  what must animate letter by letter. Keep text inside the middle 90 % of the frame. Check spelling, and check
  every number against the reference pack.
- Maps and drawings: draw coastlines, routes and outlines yourself as curves from coordinates (the reference
  pack has them, or work them out); where `~/assets/space/` holds maps of the Earth you may print one on your
  sheet. A route that draws itself is a curve whose bevel end factor is keyframed.
- Motion lives in the file: keyframes, animated node values, bevel factors, Geometry Nodes that read the scene
  time. No Python at render time (no handlers, no Python drivers): the farm renders with scripts switched off.

## What happens after you, and what you write in `~/work/out/`

A program takes your files, builds each shot with the given `build.py` (`--shot S1 --save`, ...), checks it and
renders every frame on a farm with a time limit per frame of @BUDGETS@ on one H100 (a designed picture should
need far less). `build.py` is already there; it calls, in this order, and skips what does not exist:

1. `base.py` (required), with `build_base()`: render settings (3840 x 2160, 24 fps, Cycles, denoising, AgX or
   Standard view as your design needs, `compositor_device = 'CPU'`), one camera per shot named `CAM_<shot id>`
   with its move keyframed from frame 1, and whatever of the picture lives here; and `setup_shot(shot_id)`: makes
   `CAM_<shot_id>` the active camera and sets `frame_start = 1` and `frame_end` to that shot's length.
2. `regions.json` and `region_<id>.py` with `build()` (optional): parts of the picture, if you want to split it.
3. `finish.py` with `finish()` (optional), then `look.py` with `apply()`: light and look.
4. `shot_<id>.py` with `apply()` per shot (optional): what belongs to one shot only.

A file your modules read (a table, a mask, a typeface, a texture you made) travels with them only inside a
folder of its own under `~/work/out/` (any name but `preview`, `check`, `views`, `strips`, `live`; no links in
it), and a module finds it from its own place (`os.path.dirname(os.path.abspath(__file__))`), not from the
current folder. The shots are built again after you from your modules and those folders, in another place: a file
that lies loose beside the modules is not taken, and a build that misses a file stops there. Those folders are
copied into every later session of the scene, so keep them to what the modules read.

Also required:

- `contracts.json`:

      {"title": "...", "fps": 24, "resolution": [3840, 2160],
       "shots": [{"id": "S1", "title": "...", "frames": 96, "size": "wide", "lens_mm": 50,
                  "subject": [x, y, z], "camera_zone": [[xmin, ymin, zmin], [xmax, ymax, zmax]],
                  "must_see": [], "moves": ["what moves, other than the camera", "..."],
                  "intent": "what the viewer learns in this shot"}, ...]}

  **The shot list is yours**: @MIN_SHOTS@ to @MAX_SHOTS@ shots, `S1`, `S2`, ... in order, each @FMIN@ to @FMAX@
  frames, all together at most @FTOTAL@ frames (@FTOTAL_S@ seconds). One shot is often right for a title; a map
  may want two (the whole, then the place). `size` is `wide`, `medium` or `close` (how near the camera is to the
  sheet). `subject` is the point the shot is about and must stay in frame; `camera_zone` is a box the camera
  stays inside. At least three things must change in every shot besides the camera.
- `SYNOPSIS.md`, 6 to 10 lines: what the sequence says and what each shot shows.
- `sound.py`, which synthesises the sound of the sequence with numpy alone and writes `~/work/out/ambience.wav`:
  48 kHz, stereo, 16 bit, exactly as long as all your shots together, peaks below -3 dBFS, quiet (room tone, the
  scratch of a pen, a projector's tick, a low tone that rises with a line): the film's music plays over it. Run
  it with `~/blender/4.5/python/bin/python3.11 out/sound.py`. Ten minutes at most.
- `NOTES.md`, short, at the end: what the sequence shows, where each fact came from, what a frame costs.

## Working

    blender -b --factory-startup -t 8 -P out/build.py -- --preview
    blender -b --factory-startup -t 8 -P out/build.py -- --shot S1 --preview
    blender -b --factory-startup -t 8 -P out/build.py -- --shot S1 --frame 60 --width 1920
    blender -b --factory-startup -t 8 -P out/build.py -- --shot S1 --frame 60 --crop 0.3 0.4 0.6 0.8
    blender -b --factory-startup -t 8 -P out/build.py -- --shot S1 --save

The first renders the middle frame of each shot, small; the second the first, middle and last frame of one
shot; the third one frame at 1920 wide; the fourth a part of a frame at full 4K scale; the last saves the shot
as `out/scene_s1.blend`, which is what will be rendered. Every run prints the paths of the pictures it wrote.
Look at every picture you make: at the whole frame for balance and reading order, and at 4K crops for the
edges of letters and lines (no stair-steps, no flicker of thin lines between frames: render two neighbouring
frames and compare). In the last 5 minutes change nothing large; run every `--shot ... --preview` once more.
