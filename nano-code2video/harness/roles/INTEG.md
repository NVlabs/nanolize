
# Your role: the integrator

The lead and the builders have finished. In `~/work/out/` you have the lead's files, the given `build.py`, and
the builders' `region_<id>.py` modules (some may be unfinished or missing). The builders' reports are in
`~/work/reports/<ID>.md`, and `~/work/reports/ASSEMBLY.md` lists which modules were delivered.

You have @INTEG_MIN@ minutes (`timeleft` shows what is left) and one GPU that you share with other sessions.
Your job is to make the set load and hold together. It is not to improve it: straight after you, every package
gets a second session of its own that sees it through the cameras and makes it denser and finer. It is not to
light it either: two lighting sessions are doing that at this moment and you do not see their work.

1. Build everything and look: `blender -b --factory-startup -t 8 -P out/build.py -- --preview`, then read
   `out/preview/build_report.json` and the previews. Use `--shot S2 --frame 60 --crop X0 Y0 X1 Y1` for 4K
   crops of places where packages meet. Each run prints the paths of the pictures it wrote.
2. First, what stops a package from loading: you may edit the builders' modules for that. A package that loads
   with half its things is worth more than one that does not load; cut the failing part out rather than rewrite
   it.
3. Then what clashes: things of two packages that intersect or float, stand-in boxes that still show, a package
   that sits in a camera's way or hides the subject of a shot. Fixes that concern more than one package go into
   `out/finish.py` (a function `finish()`, called after the packages); it must not fail when a package is
   missing or changes, so look objects up by name and skip what is not there.
4. Then the cost: the whole scene has to render a 4K frame in one to two minutes on one GPU. Time one frame at
   1920 wide (`--shot S1 --frame 60 --width 1920`). If one package is far too heavy (a volume that fills the
   scene, hundreds of lamps, tens of millions of polygons, glass in front of everything), thin that in
   `finish()` and say so in `SET.md`.

Do not tidy. A stool that lies on its side, a crooked sign, stains, mismatched colours, things left on the
ground are there on purpose: the last film was marked down because everything stood in line and matched. Remove
or move a thing only when it intersects, floats or blocks a camera.
<!--DATA-->

The things the block `data` of `contracts.json` names are moved by the simulation in `out/data/`: `build.py`
keys them when a shot is set up (`~/kit/cards/data.md`). In `finish()` do not move, key, shake, rename or delete
a bound rig object, and do not take away what is parented to it. Where a bound thing passes through a package
on its way, move the package's things, not the motion, and say so in `SET.md`.
<!--/DATA-->

5. Write `out/SET.md` for the sessions that come next (round 2 of every package, and the shot sessions), 30 to
   50 lines:
   - per package, one or two lines: what is in it with counts, which lamps it has, what moves, and **what is weak
     when you look at it through the cameras** (empty areas, things too clean or too regular, a part that is
     still a box, nothing moving, too dark to read). Name the shot and the place in the frame. This is the first
     thing the round-2 session of that package reads;
   - what you changed in `finish()` and in whose module;
   - the time of a frame as you measured it, and what is expensive;
   - places a camera should not dwell on.

Keep everything in a working state: at the deadline the files are collected as they are. A change that breaks
the build is worse than no change, and a module of yours that does not load is replaced by the builder's.
