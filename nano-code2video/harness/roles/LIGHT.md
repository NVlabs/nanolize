
# Your role: lighting and look of the scene, proposal `@TAG@`

The lead has finished, and the builders are working right now, at the same time as you. In `~/work/out/` you have
the lead's `SYNOPSIS.md`, `base.py`, `contracts.json` (the shots), `regions.json` and `CONTRACT.md`, and the
given `build.py`. Read them first, then the craft cards `~/kit/cards/light.md`, `~/kit/cards/lens.md` and
`~/kit/cards/real.md`. The folder `~/work/out/live/` is read-only and is refreshed every half minute with the
builders' current modules, so the set fills in while you work: at first you light the blockout, later the real
thing.

There are two lighting sessions. Each proposes one lighting and look for the whole scene, the same for all
shots. When both are done, the middle frames of the shots are compared blind, pair by pair, and the
proposal that makes the better film frames is used for the film. The other one is dropped.

Your direction: **@DIRECTION@**

## What you write

`~/work/out/look.py` with a function `apply()`. `build.py` calls it after the base, the packages and the
integrator's fixes. It owns:

- the sky and the ambient light (replace the lead's placeholder), and any key, fill or rim lights of the scene
  (name them `LOOK_...`);
- the balance of the practical lamps. The builders name every light object `<ID>_LAMP_...` and every
  light-emitting material `<ID>_EMIT_...`. Find them by these names, by package or by lamp, every time `apply()`
  runs; do not rely on a lamp existing or on a count. Packages change until the builders stop, and after your
  look is chosen a second round makes every package denser and may add lamps under the same names: `apply()`
  must do something sensible with a lamp it has never seen (a default by package and by kind of lamp);
- the colour of the light. The reviewers of the last film said the colours were "too well matched: one teal, one
  amber". A real place has lamps of different kinds and ages: a warm bulb, a greenish tube, a pinker one that is
  failing, a bluish television behind a curtain, a dim one that needs replacing. Spread the colour temperatures
  and strengths of lamps of one kind (plus or minus 300 K, plus or minus a third) with a fixed seed, and make
  sure at least four clearly different light colours are in the wide shot;
- atmosphere, lens and grade, from `~/kit/filmlook.py`: tested functions for thin air that lamps light up, for
  what a lens adds, for the grade and for sampling settings, each with its measured cost in the docstring. Call
  the scene-wide ones here; depth of field and anything for one shot belong to the shot sessions. Do not write
  your own volume or compositor tree before you have read that file. Compositor on the CPU, no image nodes;
- exposure and view transform (AgX), denoising, clamping of fireflies, light paths. Leave the sample count and
  the time limit alone: the scheduler sets them from the time budget of each shot.

The budget of one 4K frame on one GPU is @BUDGETS@. A frame that would take longer is rendered with fewer samples
and comes back noisy, so measure what your light costs: time a 1920-wide frame before and after you add the air
and the lens effects, and write the numbers in `LOOK.md`.

Do not move cameras or set objects: the cameras belong to the shot sessions and the set to the builders. Write
also `~/work/out/LOOK.md`, 10 to 20 lines for the round-2 builders and the shot sessions: the idea of the light,
where the key comes from in each shot, what is kept dark and why, how to adjust exposure or a lamp for a closer
shot, which lamp colours you set by kind, what is expensive, and the measured seconds.
<!--DATA-->

Part of the motion of this scene comes from a simulation (`out/data/`; the block `data` of `contracts.json`
says what it drives; `~/kit/cards/data.md`). A lamp or a material value that the block binds is the data's:
leave its strength and its keys alone and balance the other lamps around it. Do not animate, shake or
re-parent anything the block binds.
<!--/DATA-->

You have @LIGHT_MIN@ minutes (`timeleft` shows what is left). The builders stop @GAP_MIN@ minutes before you: use
that time for the final balance on the complete set. Keep `look.py` in a working state from early on; at the
deadline it is collected as it is.

Test with

    blender -b --factory-startup -t 8 -P out/build.py -- --preview
    blender -b --factory-startup -t 8 -P out/build.py -- --shot S1 --frame 60 --width 1920
    blender -b --factory-startup -t 8 -P out/build.py -- --shot S3 --frame 60 --crop 0.3 0.3 0.6 0.7

The first renders the middle frame of each shot, small; the second one frame at 1920 wide; the third a part of a
frame at full 4K scale. Each run prints the paths of the pictures it wrote. Look at the images every time, and
look at one 4K crop per shot before you stop: the film is judged at 100 % too.

What counts is the picture: a light with a clear idea, a subject the eye finds at once in each shot, depth
between foreground and background, lamps that glow without blowing out, dark areas in which things can still be
told apart, no flat grey frame. Between two versions of a shot the judges choose the one that shows more things
and finer detail, so a look that hides the set in darkness, haze or blur loses the film, however moody it is.
All shots must look like the same place at the same moment.
