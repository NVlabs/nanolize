# sim.md: let gravity place it, then keep only the result

Reviewers keep naming the same tells: "everything stands too tidily", "the cloth is stiff, like a plastic
model", "nothing hangs or sags", "the steam looks like cotton wool", "the wontons look like plastic". Each is
what a hand-placed scene looks like, and each goes away when gravity does the placing. `~/kit/sim.py` runs a
short physics simulation while you build (seconds), then bakes what came out into plain data and removes the
simulation. Nothing in the saved file needs physics, a cache or Python, so it renders on the farm as it is.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import sim

| the tell | call | build time | render cost |
|---|---|---|---|
| things in rows, stacks aligned, nothing leans | `sim.settle(objs, ground=0.0, colliders=[wall])` | 34 crates 0.7 s | none |
| a crate, basket or bowl "filled" with a tidy layer | `sim.fill(crate, [orange, lemon], 150)` | 150 copies 11 s | none (copies share the mesh) |
| cloth as a flat or evenly waved plane | `sim.drape('tarp', size=(2.2, 1.9), location=(x, y, z), over=[crates], ground=0.0, cloth='canvas')` | 0.5 x 0.95 m 5 s; 2.2 x 1.9 m 33 s | none |
| cloth that never moves | `sim.drape(..., pin='top', flutter=6, wind=(0, -3, 0))`, or `sim.flutter(my_mesh)` | 2 to 18 s in all | none |
| straight cables, ropes, hoses | `sim.hang('cable', a, b, sag=.05, radius=.005, sway_deg=3)`, `hang_run`, `bundle` | none | none |
| soft food like plastic (wonton, dumpling), a tied bag | `sim.soft_wrap('wonton', (x, y, z), seed=1)` | 50 to 70 s each | 3 in a close-up: +16 s at 4K |
| steam like cotton wool | `sim.plume('steam', (x, y, z_rim), radius=.1, height=.8)` | none | about 6 s per plume at 4K |
| a light with no air in it | `sim.beam('proj', origin, target, spread_deg=16)` | none | about 12 s at 4K |
| a wet scene with nothing falling | `sim.rain('rain', box)`, `sim.drips('drips', points, fall=2.4)` | none | 9,000 streaks 6 s at 4K |
| a workshop with nothing flying | `sim.sparks('sparks', origin, direction)` | none | not measured |

Render costs were measured alone on an H100 at 3840 x 2160 and 128 samples, as the difference between one
frame with the thing and one without (frames of 17 to 31 s). Files stay small: the test files hold 0.13 MB
(55 settled objects and 68 copies), 2.2 MB (six sheets, three with six shapes each), 0.14 MB (lines), 0.43 MB
(wontons), 0.2 MB (plumes and a beam), 0.26 MB (rain, drips, sparks). All of them were saved, reopened with
scripts off and rendered at frames 1 and 60; nothing in them remembers an earlier frame, so the order of the
frames does not matter. Every call prints one line that starts with `SIM` and says what it did, how long it took and, for the
ones that can fail quietly, a number to check (how far things were still moving, how far the cloth swings).

**At rest: `settle`, `fill`.** Build the things, put them roughly where they belong and a little above what
carries them, and call `settle`. Start a heap as loose layers over one spot; start a plank that should lean
already tilted towards the wall; `drop=.1, tilt=.3` makes a wilder heap. `colliders` are the things that stay
(table, shelf, wall), `ground` is a floor height. Objects that intersect at the start are lifted apart first
(the `SIM` line says how many); what falls out of the world is put back and counted. Small things (under 25 cm)
are simulated enlarged, you need not care. `fill` makes the copies itself and drops them into a container with
real walls. Known limit: the copies that stay lie as they fell, all inside, but the lowest ones are pressed
through the container's thin bottom and deleted, so the container ends up part full and nothing lies beside it
(150 asked for a 0.5 m crate: 68 stayed, the crate looked half full). `count` is an upper limit: read the
number in the `SIM` line, look at a crop, and for a heaped crate or oranges on the ground beside it place a
few by hand and `settle` them.
Use it at the END of your build for everything a person put down: a third of the things in a place people use
are not where a designer would put them.

**Cloth: `drape`, `flutter`.** A sheet falls or hangs for 70 frames and stays as it came to rest, with real
folds, thickness (Solidify) and a UV map. `pin` says what holds it: nothing (it falls over `over`), `'top'`
(a curtain: start it vertical with `rotation=(pi/2, 0, 0)`), `'top_corners'` (laundry on two pegs),
`'corners'` (an awning on four poles), `'ends'`, points or a function. `cloth` is the fabric: `silk`, `cotton`,
`towel`, `canvas` (tarpaulin, awning), `denim`, `leather`, `plastic`, `wet`. A curtain that is as wide as its
rail hangs flat: make the sheet a third wider than the rail and pin it with a function that brings the top edge
together, or accept a flat blind. With `flutter=6` the simulation goes on in a gusting wind and six shapes are
stored as shape keys, keyed on every frame so that the cloth passes smoothly through them and loops (36
frames): this survives the farm, and cloth is the cheapest large moving area a frame can have. The `SIM` line
says how many millimetres it swings (measured with the default wind of 2.5: a curtain 36 mm, a pegged cloth
8 mm, a free flag 0.8 m); under 20 mm will not be seen from 5 m, so raise `wind` and look: winds above the
default were not tested. `flutter(obj)` does the same for a cloth mesh of your own (a flag, a banner, strips of a door curtain).

**Lines: `hang`, `hang_run`, `bundle`.** A catenary between two points with `sag` as a share of the span
(a tight wire .01 to .02, a cable .03 to .06, a slack rope or hose .1 to .3), small irregular bends, an
optional loose end (`tail=.5`) and an optional endless swing about its fixing points (`sway_deg=3`). A lamp on
a cord: `hang` with `sag=0`, `sway_deg=6`, and parent the lamp to the cord at its lower end. Twenty cables cost
nothing; a street, a workshop, a hangar or a ship without hanging lines reads as a model.

**A wet skin round a filling: `soft_wrap`, `skin`, `filling`.** The sheet is laid over a lumpy filling, a ring
of it is gathered and pinched behind the lump, and the wet sheet clings and sags; every seed gives another
wonton. The material is physical instead of painted: more than half of the light goes through the sheet, the
filling is a real object inside (meat-coloured lumps, green and orange specks), and thin folds glow against a
back light. Seen in the test picture (two on a plate, 4K): a pleated neck, a thin frilled tail that lets the
light through, wrinkles along the body and wet highlights: it reads as boiled dough, not plastic. The filling
shows only as a faint tint with the defaults; for more of it raise `clarity` in `sim.skin(...)` from .62 towards
.8 or give `sim.filling` a darker colour, and look at a crop (neither was tried). Use it INSTEAD of
`craft.wonton` wherever a camera comes nearer than a metre; `craft.wonton` (no simulation, instant) is enough
for the bowls at the back. Rules that decide whether it reads as food: put a lamp behind and to the side (the
glow through the folds is the whole effect); give the scene 8 or more transmission bounces; simulate three or
four with different seeds and copy those, turned (`ob.copy()`, and copy the child filling too); in soup use
`rest='float'` and put `location` 3 to 5 mm under the surface, on a plate or spoon `rest='plate'` with the
filling's lowest point on the support. `craft.dough()` works on the same mesh (it reads the same `under`
attribute) if you want the older, more opaque look; `craft.broth`, `craft.liquid` and `craft.tuck` go with both.

**Air: `plume`, `beam`.** `plume` is a thin volume made of filaments that rise, curl and thin out (noise that
moves with Scene Time: no cache). It scatters forward: put a lamp BEHIND it, seen from the camera, and keep
what is behind it dark; lit from the front it nearly vanishes, as real steam does. `kind='smoke'` for incense,
a cigarette, a chimney (it is also seen in front light). In the test picture the first setting gave filaments
but a dense white column that ended in a flat top; the default was then halved and its fade to the top made
stronger, and that setting has NOT been seen in a picture. So look at a crop and set `density` yourself (about
.4 over a cup, 1 over a pot, 2 over a steamer); if it is white with a hard outline, it is too dense: that is
the cotton wool. `beam` makes a spot lamp, a cone of haze
exactly where the light is (a tenth of the cost of a room full of haze) and drifting dust motes. Use it only
in a dark place where this spot is the main light: the haze scatters every light, and in the bright test scene
the cone showed as a flat grey wedge with a visible end. Lower `haze` (default .10) before anything else. Both are volumes and cost render time in proportion to the frame area they
cover; one or two per shot, placed where the shot looks.

**Falling: `rain`, `drips`, `sparks`.** Geometry Nodes that read Scene Time; endless, each drop with its own
rhythm. A falling drop is recorded as a streak, and the functions draw streaks. Rain is seen only against the
dark with a lamp behind or beside it; keep the box to what the camera sees. `drips` wants many points (20
along an eave) and the height each drop falls. Sparks light nothing and pass through the floor: add a small
flickering lamp at their source (`craft.flicker`) and aim them where they leave the frame before they land.

**What not to do.** Do not leave a simulation in the file (no Cloth, Rigid Body, Soft Body or Fluid modifier,
no particle system): the farm opens the file with Python off on another machine and renders frames out of
order, so anything with memory renders as its rest state or not at all; these functions leave none. Do not
simulate what no camera sees close: a drape is seen from 20 m as a silhouette, and `cells=40` gives that in two
seconds. Do not settle things one by one: one call with all of them lets them lean on each other. Do not
trust the call, look: render a crop after each (`build.py --shot S2 --frame 60 --crop ...`), and for anything
that moves compare frames 1 and 60 of the SAVED file (see `motion.md`, "Check it yourself").
