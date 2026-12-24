# nature.md: woods, verges and undergrowth, from one plant to a kilometre (kit/flora/)

    import sys; sys.path.insert(0, "/home/c2v/kit"); from flora import scatter, trees, under, wind

| the shot needs | take | why |
|---|---|---|
| one plant, trunk or rock the camera passes within 2 m | a scan: `assets.model(name)` (cards/assets.md); many of it: `scatter.library(name)` | photographed detail, but few individuals: never a wood of them |
| trees of any height and age; ferns, grass, moss, stones, litter | `trees.make`, `under.make`: read `~/kit/flora/CARD_trees.md` and `~/kit/flora/CARD_under.md` | as many individuals as you ask for, three levels of detail each |
| the floor of one place, tens of metres across | `under.cover` (CARD_under.md) | recipes per habitat, placed at once |
| a route: hundreds of metres past a moving camera | `scatter.field`, below | density by rules, culled to the path, a measured budget |

**The calls.** A field is one object that instances, stored in the file: no Python on the farm. `wind.sway` moves it.

    G = scatter.Ground(ground_objects)        # the meshes the film is rendered on (or a function z(xy)): every builder the same
    spruces = [trees.make('spruce', seed=i, crowding=.35 + .08 * (i % 4)) for i in range(24)]
    wood = scatter.field('B_wood', [dict(name='spruce', of=spruces, weight=6, spacing=1.5), dict(name='birch', of=birches, weight=2, spacing=1.5)],
               G, 0.4 * scatter.slope(30, 45) * scatter.band(C, [(6.5, 9.5, .5), (9.5, 1e9, 1)], fade=2) * scatter.noise(70, 11, open=.1),
               zone=scatter.along(C, 0, 600, -100, 100), course=C, layer='wood', seed=7, align=0, lean=2.5, sink=.1)
    fern = scatter.field('B_fern', [ferns], G, 0.2 * scatter.gather(wood, 3, 1.5) * scatter.away(wood, .15), zone=..., course=C, seed=7, align=.5)
    scatter.backing('B_far', [wood], on=G, path=C)    # the far side: no daylight between the last trunks; `path`: no wall near the way
    scatter.keep(scatter.fields(), [cam], on=G)      # in the shot's module (`shot_<id>.py`), never in a region or in `base.py`
                                                     # (a camera the data leads has its keys only there): hides what the shot never sees
    scatter.check([cam], on=G); scatter.report()     # before the lock: keeps again if a camera or lens changed; the budget

- **Density** is things per m2 times rules: `slope(full_below, none_above)` degrees, `height(lo, hi)`, `hollow()`,
  `band(course, [(from_m, to_m, factor), ...])` by distance from a centre line, `kind(course, {'forest': 1})`,
  `noise(big_m, small_m, open=share left empty, sharp=0 for clumps with clearings)`, `painted(map, bounds)`,
  `exclude(box | circle | polygon | object, margin=)`, `away(field_or_points, radius)`, `gather(field, reach, gain)`.
  `spacing` costs up to half of what you ask near its limit; a band begins half its `fade` before its limit. On
  a course (give `course=C` beside its meshes: the pieces say where the road is, the course where water stands) nothing grows on the road or in standing water unless `land=False`.
- **The edge** of a wood along a way is other trees: `edge = [trees.make('birch', seed=i, light_from=0, crowding=.3)
  ...]`, then `scatter.edge(C, 10, edge, birches, name='birch', weight=2, spacing=2.2, lean_out=4, jitter=60)` in
  place of the kind's dict: within 10 m of the line the edge individuals, open side to the way, tops leaning out
  over it; beyond, the others. **The far side:** stems close a level view only after `scatter.depth(per_m2,
  trunk_m)` metres (480 a hectare: oak 166 m, spruce 263 m; 1,500: 53 and 84 m), so `backing` stands dark, torn
  walls behind the trees a camera can tell apart: free to render, to be hidden for a camera above the crowns.
- **Culling waits for the shot.** A region is built before its cameras are final, so a field is made whole;
  `keep` in the shot's module looks at every frame of the range and of the camera's keys, shutter included. It
  hides and never deletes: `keep` and `check` decide again for a changed camera. A thing counts up to 40 times
  its size from the path (a 0.4 m tuft 16 m; further for a long lens), is thinned from half of that, dropped
  where the ground hides it, and keeps one level of detail for the whole shot: nothing appears, goes or changes.
- **Several builders, one forest:** fields with the same `layer`, `seed` and ground in zones that touch are parts
  of one whole, in any order of building: no thing twice, no seam, no trunk nearer than the spacing across the
  border. Put the layers once in `base.py` as a dict, `NATURE = scatter.plan({...})` (a file in `out/` is not
  handed over and is refused); each builder calls `NATURE.field(name, layer, sources, G, zone=...)`.

**How much grows** (stems per hectare = 10,000 per m2; `spacing` is the least distance, not the mean one).
*Plantation:* 2,500 planted; unthinned 2,300 at 20 years, 1,400 at 50, 1,050 at 75; thinned 730 at 33, 420 at 48,
270 at 78 (Forestry Commission yield tables for Sitka spruce, from a summary): 0.45 with `spacing` 1.4 to 1.6 m
gave 1,470 in a review. *Open old wood:* 270 to 480 (0.11 with 2.4 m gives 480; the sky shows through 100 m of
it). *Thicket:* thousands; *hedgerow:* 4 to 6 plants a metre in two rows (no source checked). Low plants: `under.mix`.

**What it costs** (one H100; a route of 1,220 m in a strip 200 m wide; 15 fields of 34 trees with 160,000 to
340,000 triangles each, 7 young trees, 88 low plants and stones, 8 scanned rocks and stumps): built in 86 s, a
file of 570 MB, culled while made (whole fields take more of both); of 5.9 million things the path keeps 1.25
million. A 4K frame at 128 samples: 224 to 268 s and 7.0 GB of the 80 GB card; without `keep` 1.5 times as long.
With a course, a paved way, a floor, standing water and rain of the other packages and 144 individual trees:
440 s (163 to 231 s at 64 samples) and 11.6 GB. Time and instances are the limit: `report()` warns above 2 million.
`scatter.keep` plays the shot through, three settings of the scene a frame, with all but the camera's carrier
hidden: for one shot of 960 frames on a stand-in set (a lane of 400 m, 137 objects, one field of cover) 0.9 s,
where setting those frames plainly took 7.7 s; `scatter.check` 0.3 s. Its time follows the rig that carries the
camera and the number of fields, not the set: time one build before you judge, and leave the call in when it
runs long.

**Three mistakes that give a rendered landscape away.**
1. **Even spread.** One density everywhere and the wood starting like a wall. A real edge is graded: mown verge,
   long grass, bracken and bushes, young trees, then the stand, with clearings and clumps at two sizes: `band`
   for the grading, `noise(..., sharp=0, open=1 - cover)` for every low layer, `gather` and `away`.
2. **The same tree twice.** Two copies side by side at one size and turn are caught at once, and so is one green
   for all. `field` deals individuals, turns and sizes so that two things alike stand far apart (12 to 24 of a
   kind of tree: 25 to 44 m); make 6 to 8 of each low plant. `report()` prints the nearest two alike of every
   field, `repeats()` counts twins in a frame, `scatter.tint(materials)` shifts the colour from thing to thing.
3. **Clean ground and an end of the world.** Bare soil between upright plants, nothing dead, a line where the
   grass stops, sky between the trunks. Add litter, branches, stumps, stones and seedlings as layers, let trees
   `lean` and `sink`, fill the view between the trunks with young trees and bushes, close the far side (`backing`).
