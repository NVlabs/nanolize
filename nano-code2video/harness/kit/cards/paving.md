# paving.md: worn roads, yards, tracks and paths (`~/kit/paving.py`)
A surface that a camera travels over at knee height is not one material: it is a history. Build it in that order.

## What real surfaces look like, and why
- **Never one tone.** Asphalt is laid black and greys over the years as the binder oxidises and wears off the tops of
  the stones. It is laid in stretches and lane by lane: tone and texture jump at a straight joint across and along.
- **Lanes.** Wheels polish two bands per lane: paler, smoother, the stones standing clean; where the binder has risen
  (*bleeding*) the band is black and smooth instead. The bands wander and are strong for a while, then nearly gone.
- **Distress has causes** (names from the FHWA manual [1] and ASTM D6433 [2]): *fatigue ("alligator") cracking*, small
  pieces in the wheel tracks: the base gave way, a pothole follows; *longitudinal cracks* along the wheel tracks and
  the paver joint; *transverse cracks* at fairly even spacing: the mat shrinks in the cold; *block cracking*,
  rectangles of one to two metres over the whole width: the binder has gone hard; *edge cracks*, after which the
  edge breaks off in bites; *patches*: a few saw-cut rectangles, far more shovelled by hand, of no straight edge,
  overlapping, each of its own age, with binder sprayed past their outline; *potholes*, bowls 3 to 8 cm deep with a
  broken rim; *sealing*, bands of bitumen poured along cracks; on concrete *spalled joints* and *faulting*.
- **The edge is not a line:** nibbled all along, grass leaning over, soil and moss on the outer third of a metre.
- **What lies on it came from somewhere:** gravel in a fan below a track mouth, coarsest where it came on, swept thin
  where wheels run; mud thick across the road at a gate, then a film with two cleaner lines; soil pulled out of the
  verge on the inside of a bend; silt where water stood; leaves along the edges and between the tracks.

## The calls
    import sys; sys.path.insert(0, "/home/c2v/kit"); import paving
    P = paving.surface(ground, 'asphalt_old', width=3.4, seed=3)     # ground: mesh(es) with point attributes s, d
    paving.cracks(P, long=0.5, cross=14, alligator=0.2, edge=0.4, block=0.4)   # every layer: rules with a seed,
    paving.patches(P, per_100m=8, potholes=1, blobs=0.75,            #   and at=[...] for things placed at (s, d)
                   at=[dict(kind='pothole', s=31.0, d=-1.4, length=0.7, width=0.5, depth=0.06)])
    paving.seams(P, share=0.4); paving.edges(P, breakup=0.8, creep=0.8)
    paving.paint(P, centre='dashed', edge=True, wear=0.6); paving.marks(P, skids=1.0)     # paint is off until called
    paving.deposits(P, gravel=[dict(s=40, side=1)], mud=[dict(s=120, side=-1, length=30)], drag=[(200, 230, 1)])
Kinds: `asphalt_fresh`, `asphalt_aged`, `asphalt_old` (each `aggregate='coarse'|'fine'`), `concrete` (slabs), `setts`,
`gravel`, `dirt_track`, `loam` (a forest path). `width=None`: a yard without an edge. `paving.plane(name, length,
width)` makes a flat ground. `P.off('cracks')` / `P.on('cracks')` switch a layer and leave the others exactly as they
were; `P.features()` lists what is there; any entry of `paving.RECIPES[kind]` can be given (`tone=`, `ruts=`, `bleed=`).
It needs the asset library (its stuff is photographed). In a package give `name='<PREFIX>_road'`: the material and the
loose things carry that name. A control out of its range is refused. The same calls in any order give the same road.

## With a course: one ground, the course's
    P = paving.Paving('asphalt_old', s=(0, length), width=3.4, seed=3)        # no Blender: when the spec is written
    paving.cracks(P, block=0.4); paving.patches(P); paving.edges(P)
    paving.deposits(P, drag=paving.bends(course.Course(spec)))                # soil on the inside of every bend
    paving.write_back(P, spec)        # patches, potholes, ruts, the edge's drop, mud and gravel: course features;
                                      # spec['paving'] = P.block(): kind, seed and the calls, as plain data
    P = paving.from_block(spec['paving']); paving.surface(objects, P)         # a builder, later: the same surface

Everything higher than 3 mm or wider than 5 cm is the course's shape after `write_back`; the paving draws its colour
and adds only finer relief. Rules first, `write_back` last: after it a rule is refused. **The order of a build:** the
course's mesh with its detail windows; the standing water from the course; the paving and its close-up; the floor and
cover of the land; the wet look over everything last. Of a course's objects the paving takes the road's made kinds
and its own margin beside it, never the land; faces that are not its own keep an empty slot. A lane that must be clear: `paving.surface(objects, P, loose=False)` (no loose stones, leaves or grass in the cracks).
The course makes road before s = 0 and behind s = length too (its `runout`, 40 m each), and a paving with `s=(0, length)`
leaves that road bare: where a camera sees an end of the road, give the paving `s=(-40, length + 40)` from the start
(another range places other patches and holes, so it is not changed late).
**Wet:** `wet.wetten(P.material, 0.7, cavity=2.5)`: the film stands between the stones and their tops break the mirror
(the Bump height is 0..1 about 0.5). Call it before `wet.puddles`, or use `wet.pond`: `puddles` soaks the road itself,
a material that is wet already is left as it is, and a later `wetten` prints so and changes nothing (called first,
the paving keeps this look and the water's soaked margin is not laid on it). Standing water is the course's: `wet.pond(water, depth=C.water)` on the objects of the ground owner's one call of `course.water_mesh(C)` (`ob["part"] == "water"`; a second call lays a second sheet at the same level). Ask
for it in holes and ruts with `write_back(P, spec, water=0.02)`. Without a course: `wet.puddles('p', P.height_fn(), ...)`.
A rule, `off`/`on` or `close_up` called later makes the material again, dry: the wet look comes last.
`paving.hooks(P.material)` gives sockets: `height` (m), `cavity`, `hold`, `seal`, `porous`, `color`, `rough`.

## Relief and cost (H100)
- **Shading**: stones, cracks, saw cuts, always; without a course also ruts, patches, potholes, setts. **Instances**
  with shadows, from a table of points: grass, loose stones, clods, leaves, needles.
- **`close_up(P, grid, s=(s0, s1))`** divides the paving's faces where they are (a modifier; nothing is cut out) and
  moves them by the large shapes the ground does not have (`relief='true'` alone: the whole mesh). A face costs 2.5 KB
  at render: over 8 million faces (300 m of a 6 m road at 2 cm) a call is refused, with the length it can have. A long
  take: the window that follows its camera is the course's (`course.mesh(detail=...)`, both copies of that road count here); give `close_up` one short stretch `s=(s0, s1)` or none. 4K, 48 samples, blur, wet, 32 m at 2 cm: 19 s, 10 GB; trees: 4 times.

## Three mistakes that give a rendered road away
1. **One photograph, one tone.** A tiled set shows its repeat within seconds at a grazing angle. Use a kind.
2. **History without cause.** Random cracks, square patches anywhere, mud everywhere. Give `at=` a reason, or let the rules.
3. **A clean, hard edge and a dry-looking wet road.** Call `edges`; and when it rains, wet it with `cavity=2.5`.

[1] Miller, Bellinger: Distress Identification Manual, FHWA-HRT-13-092. [2] ASTM D6433, Pavement Condition Index Surveys.
