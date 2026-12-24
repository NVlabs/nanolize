# CARD_trees.md: trees grown by code, three levels of detail, wind that is stored in the file
For where no scanned model fits: any height, age and number of individuals of six species, each at three
levels. Bark and leaves are painted by this code. `library=True` takes photographed ones instead and is refused
unless the run gives leave for external material. The saved file needs no Python: meshes, materials, packed pictures.

    import sys; sys.path.insert(0, "/home/c2v/kit"); from flora import trees, wind
    t = trees.make('birch', seed=4, crowding=0.6, light_from=-90)       # see the table for the other arguments
    t['lods']      # [near, middle, far] objects in the collection 'FLORA_sources' (not in the scene): sources to instance
    t['tris'], t['size_m'], t['reach_m']    # triangles of each level; (width, depth, height) m; [0, middle from, far from] m
    o = trees.place(t, (x, y, z), turn_deg=70, scale=1.05, lod=1, name='WOOD_birch_1', collection=col)   # a copy on
    # the same mesh, in the scene: give it your package's prefix and collection, or the shot check does not count it
    trees.place(dead, (x, y, z), turn_deg=200, lean_deg=35)             # hung up in its neighbours; 86 to 90: it lies
    wind.sway([o], strength=0.5, gust=0.6, seed=1, direction_deg=0)     # on placed copies, or on objects that instance trees

| argument of `make` | meaning |
|---|---|
| `kind`, `seed`, `height`, `age` | a kind of the list below; another seed, another individual; metres (0.6 to 60) or years: a young tree has its own habit |
| `crowding` | 0 grown alone .. 1 in a dense stand: high narrow crown, slender bare trunk, dead whorls and stubs below |
| `light_from` | the open side (degrees from +X towards +Y, or a vector): grows out over it, keeps low branches there |
| `season` | 0 summer, 0.6 autumn colour, 0.8 half bare, 1 bare (or 'autumn', 'late', 'winter'); spruce and pine keep theirs |
| `health` | 1 sound, 0.5 half dead (dead limbs, thin brown foliage), 0 dead (top broken off, grey wood) |
| `wet`, `wet_side`, `moss` | 0..1 rained on: bark dark in streaks, most on `wet_side`, where the moss is; leaves glint |
| `detail`, `library` | scales twigs and leaves of the near level (0.5 for trees behind); photographed bark and leaves |

Kinds (pictures `/home/c2v/kit/flora/thumbs/<kind>.jpg`): `spruce` (20 to 32 m, narrow dark cone), `pine` (18 to
26 m, bare orange trunk, irregular top), `larch` (19 to 30 m, open cone, gold in autumn, then bare), `birch` (15 to
23 m, white trunk), `oak` (16 to 26 m, broad), `alder` (13 to 21 m), `spruce_sapling`, `birch_sapling`, `spruce_dead`, `birch_dying`.

**Levels.** Near: real branches to the twigs, each sprig a cut-out, the lowest 2.4 m of trunk displaced, roots; at
most 450,000 triangles (spruce 90,000 to 175,000). Middle: every branch one or two flat cards, at most 20,000. Far:
boughs as cards, at most 2,000. Near up to 2 tree heights from the camera, middle to 7, far beyond (`reach_m`). A tree
in leaf grown alone covers the same share of the frame at each level within 4 %, a young birch or the thin crown of an
oak in a stand within 15 %, colours within 16 % a channel; bare crowns are a quarter denser far off: keep one level for
a tree through a shot, as a field does.

**The edge of a wood, and its depth.** The first row along a road, a ride or a shore: `light_from=0`, `crowding`
0.25 to 0.45, placed with `turn_deg=trees.toward((x, y), line)` (line: the (x, y) points of the road's middle). A
spruce is then green to the grass on that side with boughs 3 m out; a birch or alder leans out over the gap. Behind
them `crowding` 0.8 to 0.95 at the spacing of the place (planted spruce 2.4 m, pine 3.2, birch 3). Stems alone do
not close a wood: through D metres the share exp(-D * d / s**2) of the daylight behind shows (d their thickness, s
their spacing): 47, 28, 17 % through 20, 40, 60 m of spruce. Plant 60 m and end it with two rows of far-level spruce
2 m apart, `crowding` 0.1 to 0.25, `light_from=0`, turned to the road: 0.3 to 0.8 % shows.

**Wind.** `sway` puts a modifier `FLORA_wind` on each object: trunks lean (7 to 24 cm at the top of a 20 to 30 m
tree at strength 0.6), branches swing, twigs and leaves flutter (to 10 cm), gusts travel downwind over the scene.
Its inputs (Strength, Gust, Direction, Speed) can be keyed. On a field it bends the sources (all fields of one
source share that) and tilts every instance. Call it after placing; in a still shot leave it out.

**Cost** (one H100, Blender 4.5). A tree 0.1 to 4 s. A kilometre of road through spruce, 60 m deep each side, as
scatter fields: 17,000 trees placed in 7 s, 5.5 GB on the GPU, a 3840 x 2160 frame with motion blur in mist at 128
samples 194 s. The time goes into light crossing cut-outs, not triangles: levels save no time (a road through a wood, all
near 49 s, by distance 50 s, all middle 62 s). A third of it, unseen at full size in spruce: `cycles.adaptive_threshold` 0.05,
`transparent_max_bounces` 16 (`make` raises it to 32; with 8 crowns go black, with 16 broadleaf crowns darken), `sway(blur=False)`. `wet.wetten` skips trees made with `wet > 0`. Water on a pane and rain (`wet.py`) add the bounces
they need to what the scene has when they are called: make the trees first (the one order of a build, the wet look last),
or the count ends too low for the crowns behind the water.

**Three mistakes that make trees look made.** (1) *One tree many times, all upright, all one age:* eight or more seeds a species,
mixed heights and `season`, saplings under them, one dead stem in thirty that leans or lies, every copy turned and scaled. (2) *The wrong habit
for the place:* in a wood `crowding` 0.6 to 0.9, at its edge as above, 0 only for a tree alone. `trees.cover(sources, stems_per_hectare)`
gives how many times the crowns add up to the ground: about 2 is a closed wood, at 7 an oak wood rendered black; past 4.5 it says so. (3) *A bare
floor, sky between the trunks:* a wood is closed behind, with undergrowth and litter. Keep the camera 3 m from foliage: nearer, sprays are flat.
