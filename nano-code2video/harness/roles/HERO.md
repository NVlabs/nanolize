
## You hold the subject of the close shot (version `@CAND@`)

`@ID@` is what the close shot `@SID@` looks at, from a few tens of centimetres, for @DURATION@, at @RES@. In the
last film this was the weakest picture: the reviewers called the food "a plastic model", with folds "too hard
and too bright", pieces "all the same size" and a gloss "too even". Everything above still applies; this section
says where your time goes.

Two sessions work on this package at the same time, each on its own; one of them is a different model. When both
are done, frame @MIDF@ of `@SID@` is rendered with each version and judges who know nothing about either
compare @CROP@ crops at 1:1. The first question decides: **which one looks more like a photograph of the real
thing**. The second is which has the finer detail. The other version is dropped.

What makes a small object read as real at 100 %:

- **Thickness and irregularity.** Nothing is a shell and nothing is a perfect solid of revolution. Rims have a
  width, sheets have an edge, round things are out of round by 2 to 5 %, repeated things (pieces of food, beads,
  screws, leaves) differ in size by 20 % or more and in shape, and none lies at the same angle as its neighbour.
- **Layered materials.** At least three layers on every surface the camera is close to: what the thing is made of
  (with variation inside it), what use has done to it (scratches, chips, stains, a worn rim), and what lies on
  it now (drops, grease, dust, crumbs). Soft and wet things need light that goes into them: subsurface for
  dough, fat, wax, skin, leaves; real transmission with absorption for liquids. `~/kit/craft.py` has tested
  functions for this; call them and then look, do not rebuild them.
- **Contact.** The eye checks where things meet. A liquid climbs a little at every edge it touches; a wet thing
  leaves a dark line; things sink into what is soft, press on each other, overlap, hang over the rim; each casts
  a soft dark contact shadow. A thing that only touches at one mathematical point floats.
- **Small secondary things.** Around and on the subject: droplets on the rim, a smear, a chip, steam condensing,
  a used spoon or chopsticks at an angle, a crumb, a fingerprint of grease, the pattern of the table under it.
  Ten such things of five kinds do more than a perfect main shape.
- **Motion.** A close shot that is still is a photograph of a model. The surface of a liquid trembles, steam
  rises and is lit from behind, a drop runs, a light flickers on the glaze. All of it in the file (`motion.md`).

If the subject is food or a liquid, read `~/kit/cards/food.md` now; its functions are in `~/kit/craft.py`.

How to spend the time: at least two thirds on the subject itself and what touches it, the rest on what else of
your package is in the frame of `@SID@`. After every change render a 1:1 crop of the subject in `@SID@` and
open it; judge the crop, not the code:

    blender -b --factory-startup -t 8 -P out/build.py -- --only @ID@ --shot @SID@ --frame @MIDF@ --crop 0.3 0.25 0.7 0.75

Note the seconds this render takes. The close shot has the largest time budget of all shots, but subsurface,
transmission and steam together are what makes a frame slow, and a slow frame is rendered with fewer samples and
comes back as noise in exactly the materials you worked on. If a change doubles the time of the crop, keep the
look and find a cheaper way (a smaller steam box, fewer glass layers, a lower subsurface radius).

In `R2NOTES.md` add: the materials of the subject layer by layer, and the crop render time.
