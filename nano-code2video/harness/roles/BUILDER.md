
# Your role: builder of the package `@ID@`

The lead has finished. In `~/work/out/` you have its `SYNOPSIS.md`, `base.py`, `contracts.json` (the
shots), `regions.json` (all packages, so you know your neighbours) and `CONTRACT.md`, and the given `build.py`.
Read them first, then the craft cards `~/kit/cards/real.md` and `~/kit/cards/density.md`@EXTRA_CARDS@.

Your package: **@ID@: @TITLE@**

Its space, in metres: @BOX@

How close each camera sees it: @SEEN@

The lead's brief for it:

@BRIEF@

The inventory the lead asks for (kind of thing: count):

@INVENTORY@

What must be out of order in it (kind of thing: count):

@DISORDER@

What moves in it:

@MOVING@

## What you write

`~/work/out/region_@LID@.py` with a function `build()`. It adds your package to the scene that `base.build_base()`
has made: all your objects in a collection named `@ID@`, every name starting with `@ID@_`, positions taken from
the constants in `base.py` (`import base`). You may add helper modules next to it named `region_@LID@_*.py`.
Nothing else of yours is used: changes to `base.py`, `build.py` or other packages' files are thrown away.
<!--DATA-->

**Motion from data.** In this scene the things the block `data` of `contracts.json` names are moved by a
simulation (`out/simulate.py` writes `out/data/`; read `~/kit/cards/data.md`). `build.py` keys them when a shot
is set up, after your `build()` has run. Where a bound object belongs to your package or carries your things:
build your geometry around the rig object that `base.py` made, parent it to that object, and do not move, key,
shake, rename or replace the rig object itself; a shot whose file differs from the data is refused. A thing of
yours that must follow a bound thing in time is parented or constrained to it (Copy Location, Copy Rotation,
Damped Track); a thing that must fit it in space (where something lands, how far it swings) reads the data in
`build()`, as the card shows, and never takes a number copied by hand. The data you see now is the lead's
first plain version; the simulated one replaces it after your round, with the same channels, clock and rig.
<!--/DATA-->

You have @BUILD_MIN@ minutes (`timeleft` shows what is left). At the deadline `region_@LID@.py` is collected as it
is, finished or not, and it is also copied to the lighting sessions every half minute while you work. So keep it
in a working state from early on, and work in passes: first every thing of your lists present in simple form,
then @PASS2@, for as long as you have time. In the last film every builder handed in three to
seven minutes early; do not: the time you leave is detail the film does not have. Stop changing the file 2
minutes before the end.

After this round there is a second one: a fresh session gets your module, pictures of your package through the
cameras at 4K, and a reviewer's notes, and continues your work. Write the module so that somebody else can
extend it: one function per kind of thing, counts and seeds as named constants at the top.

Test with

    blender -b --factory-startup -t 8 -P out/build.py -- --only @ID@ --preview
    blender -b --factory-startup -t 8 -P out/build.py -- --only @ID@ --shot S2 --frame 60 --crop 0.3 0.4 0.6 0.8

The first builds the base plus your package and renders the middle frame of each shot, small; the
second renders a part of one frame at full 4K scale. Each run prints the paths of the pictures it wrote. Look at
the images, and look at 4K crops of your own area in every shot that sees it: your package is judged, like the
whole scene, on @JUDGED_ON@ Do not light the scene: give your lamps a sensible strength and leave the balance
to the lighting session.

At the end write two short files in `~/work/out/`:

- `inventory_@LID@.json`: what you built, against the lead's lists, as
  `[{"thing": "bamboo steamer stack", "asked": 6, "built": 6}, ..., {"thing": "something you added", "asked": 0, "built": 12}]`.
- `REPORT.md`: what your package contains, which lamps it adds (names and strengths), what moves and how, its
  polygon count and how many seconds it adds to a preview, and what the next session should do first.
