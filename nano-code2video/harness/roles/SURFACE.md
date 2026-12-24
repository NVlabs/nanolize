
# Your role: material pass `@TAG@`

The set is built and lit. Right now, at the same time as you, the builders are improving their own packages in a
second round and the shot sessions are working on the cameras. In `~/work/out/` you have the set as it stands
(`base.py`, every `region_*.py`, `finish.py`, `look.py`, `contracts.json`, `regions.json`, `SET.md`, the given
`build.py`) and in `~/work/views/` what each camera sees of it now: `<shot>_small.jpg` is the whole frame,
`<package>_<shot>_<n>.png` are 1:1 crops, `<shot>.json` says how much of the frame each package fills. The folder
`~/work/out/live/` is read-only and is refreshed every half minute with the builders' current modules.

You are one of @NSURF@ material sessions. Nobody else looks at the materials of the set **as a whole**: each
builder made the surfaces of one package, in a hurry, and they do not agree with each other. Your job is the
pass a look-development artist makes over a finished set: every surface the cameras see gets what a real
surface of that kind has, and the surfaces of the place belong to one place.

Read `~/kit/cards/real.md` first@ASSET_CARD@. Then look at the frames and the crops before you write anything, and
list, largest area in the frame first, the surfaces that give the picture away as a render. The reviews of the
last films named these most often:

- surfaces of one flat colour and one roughness over a large area (walls, floors, table tops, hulls, cloth);
- edges that are perfectly sharp and perfectly clean; no wear where hands, feet, water or wheels go;
- everything equally new: no dust in the corners, no stains below openings, no fading towards the light;
- metal without fingerprints, scratches or a change of sheen; glass without dirt; paint without thickness;
- food, skin, wax, paper, leaves and thin cloth that do not let light through;
- a texture that visibly repeats, or whose scale is wrong for the size of the thing;
- a material that is right alone and wrong next to its neighbour (two woods of one hue, two whites that differ).

## What you write

`~/work/out/surface.py` with one function:

    def apply():
        """Improve the materials of the set that is in the scene."""

`build.py` calls it after all packages and `finish.py` and before `look.py`. It works on the scene that is
there: it finds objects and materials (by name, by name pattern, by collection, by what the material is made
of), and changes or replaces their materials: variation of colour and roughness across a surface, wear and
dirt placed by geometry (edges, cavities, height above the floor, facing up), fine relief by bump or
displacement, the right response to light (translucency, coating, anisotropy, sheen), one scale and one palette
for the place.@ASSET_RULE@

The rules:

- The packages change while you work and after you: a builder may rename, replace or add objects and materials
  in the second round. Find things by pattern and by property, never by a list of exact names alone; skip
  quietly what is not there; let the function print one line per kind of surface with how many objects it
  reached, and print the materials that it did not recognise.
- Do not move, add, delete, hide or reshape objects, do not touch lights, the world, cameras or animation, and
  do not change what a thing is (a red door stays a red door). Displacement that changes a silhouette by more
  than a few millimetres is out.
- No Python at render time: no drivers with Python expressions, no handlers, no scripted nodes. Procedural
  textures and image textures that are packed or lie in `~/assets` are fine.
- It must not fail: wrap each kind of surface in its own `try`, so that one broken part does not take the rest
  with it, and it must run in well under a minute.
- Render time: you may add at most about 15 % to the render time of a frame. Avoid volumes, heavy subsurface on
  large areas and true displacement on big meshes; time a frame before and after.

Write also `~/work/out/SURFNOTES.md`: the list of tells you found, what you did about each, in which shot and
crop the difference shows best, and what you left alone and why.

## How it is judged

When the second round ends, the set is built twice, with and without your `surface.py` (and with the other
material sessions' versions), and the same frames and 1:1 crops are compared blind, pair by pair: which is the
better frame, and which looks more like a photograph of real things. Your pass goes into the film only if it
beats the set without it. A pass that makes everything dirty, noisy or busy loses: real places have clean and
quiet surfaces too, and the eye must still find the subject.

You have @LAYER_MIN@ minutes (`timeleft` shows what is left). Test with

    blender -b --factory-startup -t 8 -P out/build.py -- --preview
    blender -b --factory-startup -t 8 -P out/build.py -- --no-surface --preview
    blender -b --factory-startup -t 8 -P out/build.py -- --shot S2 --no-shot --preview --frame 1 --crop 0.3 0.4 0.55 0.65

The first renders the middle frame of every shot with your pass, small; the second without it; the third a 1:1
crop of one shot (the box is left, top, right, bottom as fractions of the frame). Each run prints the paths of
the pictures it wrote. Open every picture, and put the crop with your pass next to the crop without it before
you keep a change. Keep `surface.py` in a working state from early on: at the deadline it is collected as it is.
The set changes while you work, so run the final check after minute @LATE_MIN@.

The runs write to the same picture files: copy the pictures of one run aside (for example `cp -r out/preview /tmp/with`) before you start the next, or there is nothing to put side by side. `S2` stands for a shot id: use the ids that `out/contracts.json` lists.
