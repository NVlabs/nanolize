# course.md: one route through one ground, for the simulation, every builder and the sound

A film in which something travels (on wheels, feet, hooves or rails, or only the camera) needs one ground that all agree on. `~/kit/course.py` makes
it from a short description: height, normal, kind of surface, grip and standing water under any point, the same on every machine. Numpy only. The
lead (or a solo session) writes it to `out/course.json` and every later program loads that file from the folder of `base.py`: `import base; OUT =
os.path.dirname(os.path.abspath(base.__file__)); C = course.load(os.path.join(OUT, "course.json"))` (not beside your own module, which is also run
from `out/live/`). A simulation that pins its data writes the description it ran on with `channels.extra(HERE + "/data", "course_ground.json", spec, "the ground", fixed=True)` (a plain `course.save` there has no about and is refused): read that copy.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import course
    C = course.Course(spec)     # or course.load("course.json"); course.save(C, path). A mistake is refused by its key, in a sentence.
    u = C.under(xy)             # (..., 2) or (..., 3) points -> u.height, u.kind, u.grip, u.water, u.s, u.d in one pass
    C.height(xy), C.normal(xy, step=0.05), C.kind(xy), C.grip(xy, wet=None), C.water(xy), C.runs(d), C.features(kind)
    s, d = C.locate(xy); a = C.at(s)     # a.pos, a.tan, a.left, a.up, a.curv (1/m, + turns left: the line's own), a.grade; C.length
**The description** is plain JSON. Ten lines give 950 m worth travelling:

    {"name": "lane", "seed": 3, "width": 4.2, "surface": "asphalt", "ground": {"hills": 14, "scale": 220},
     "route": [{"straight": 120}, {"right": 70, "radius": 60}, {"crest": 1.5, "over": 60}, {"left": 110, "radius": 25, "grade": 0.05},
               {"straight": 200}, {"right": 95, "radius": 40, "grade": -0.03}, {"straight": 150}, {"dip": 0.8, "over": 50}, {"straight": 100}],
     "sides": {"left": [{"verge": 1.2}, {"ditch": 1.4}], "right": [{"verge": 0.8}, {"bank": 1.2, "rise": 0.7}]},
     "along": [{"from": 412, "to": 440, "kind": "gravel", "soft": 1.5}, {"kind": "patch", "every": 90}],
     "features": [{"kind": "pothole", "s": 212, "d": 0.8}, {"kind": "hollow", "s": 60, "d": -0.9, "size": [5, 1.6], "depth": 0.05, "water": 0.04}]}
- `route`: pieces in order: `{"straight": m}`; `{"left" | "right": degrees, "radius": m}` (eased over `ease` m: curvature steps by under 1 % at joints);
  `{"crest" | "dip": m, "over": m}`. A piece may set `grade` (grades meet in curves of `vertical` 40 m), `width`, `surface`, `name`. Or `points` [[x,
  y] or [x, y, z], ...]. The level line may instead be `profile` [[s, z], ...] or `grades` [[s, length, new grade], ...] ([0, 0, g] first: the grade
  at the start): from s the grade passes to the new one over `length`, the height's second derivative continuous and at most 1.5 x change / length.
- `width` 5.5 m or [[s, width], ...] (changes take `ease` 12 m); `crown` 0.025 (fall to each side) and `camber` (one fall right across, + lifts the
  left), each a number or [[s, value], ...]; `bank` 0.05 (into bends, full at 60 m radius; or `{"max":, "full_at":}`); `wet` 0..1; `seed`; `start`.
- Kinds: `surface` is the road's; `along` [{from, to, kind, soft}] (`soft`: metres by which the border wanders) or by rule [{kind, every, length:
  [a, b]}]; `across` [{d: [from, to], kind, from, to}]: a band as rough as its kind (`"rough": false`: name and grip only). Known: asphalt concrete
  patch paving gravel dirt mud sand grass forest rock snow ice water wood metal; `kinds: {name: {"grip":, "wet":, "rough": "A".."H" or Gd, "wavy":}}`.
- `relief`: what a wheel feels, wave by wave, on top of the class (`"rough": 0` leaves only this). A band: `{"waves": [shortest, longest] m, "rms": m,
  "across": "same" | "sides" (left and right their own, blended over `blend` 1 m at the centre) | "edges" (the outer `reach` 0.6 m), "from":, "to":,
  "ease": 10, "d": [from, to]}`; a washboard is a band in a patch: `{"waves": [0.5, 1], "rms": 0.005, "from": 300, "to": 340, "d": [-1.7, 0]}`.
  `{"gain": 1.7, "from":, "to":}`: a rougher (or quieter) part. `{"ruts": 1.5 (track) or [d, d], "depth": 0.012, "width": 0.7 (each a number or [[s,
  value], ...]), "wander": 0.08, "uneven": 0.3, "from":, "to":, "water": 0.009}`: two troughs, deeper here and there.
- `sides`: strips outwards from the road's edge for `left`, `right` or `both`: verge, shoulder, ditch (`depth` 0.35), bank (`rise`), drop (`fall`),
  kerb, path, water (`depth` 1; `level` 0.3 m below its inner edge), strip, each `{"<strip>": width, "kind":, "rise" | "fall":, "depth":, "rough":}`
  (default one verge of 1.5 m); a list of such sets with `from`, `to`, `ease` 3 changes them along the route. `water: {"level": z}`: a flood.
  `ground`: `kind` grass; `hills` 6 (metres, at `scale` 250 m and two finer scales), `cross`, `fall` [gx, gy], `flat` [{at | s, d, radius}], `far`.
- `features` [{kind, s, d, ...}]: patch (`rise` 0.008 or `depth`; `edge` 0.04, sawn 0.015), pothole (`rim` 0.3, `floor` 0.6: a broken rim round a flat
  floor), hump, ridge, drain, root, rails (a crossing), cover (an iron lid), ruts (`to`, `track`; `depth`, `width` also [[s, value], ...]), edge (`to`,
  `side`, `size` 0.35, `depth` 0.04: the edge eaten in bites; or `line` [[s, metres eaten], ...]), hollow, ford (`at` [x, y] or s, d); `size` [along,
  across], `turn` (degrees), `surface`, `name`, `rough` ("A".."H"), `water` where a kind reads them (else refused). `C.features()`: each with `outline`.
- Water stands where `water` (metres) asks, in a feature or in ruts (grade under 0.4 %), up to 2 mm under the lowest place of the rim: `C.features()`
  says what was reached (`level`, `holds`); where none can stand it is refused. `C.water(xy)` is the one water for simulation, wet look and planting.
- `paving`: {kind, width, seed, calls, ...}: the paving's own block, carried as written (`C.paving()`). Whatever it makes higher or deeper than 3 mm or
  wider than 5 cm it writes into `features` and `relief` before any simulation or mesh: ruts (`C.ruts(s)`: middle d, half width of each), an edge, a deposit.

**For the lead: long enough, and worth travelling.** N seconds at v m/s need N x v metres plus what the last frame sees ahead. `S = C.speed(vmax=v)`
gives what bends, crests, grades and grip allow (`line=C.line()` cuts the bends): `np.interp(N, S.t, S.s)` is the metres covered in N seconds.
`course.map(C, "map.png")` draws plan and long section. `C.vertical_report(speed=30).notes`: "crest at s = 440 m (from 430 to 450): 0.31 g lighter
at 30.0 m/s; it leaves the ground above 53.9 m/s". `C.relief_report()`: the RMS change of height over 1 m and 10 m, each band asked and found.
**For a simulation.** Read `C.height` (or `C.under`), d metres LEFT of the centre line. A wheel or a foot is not a point: take the mean over its contact patch
(a few points along and across), or `C.height(xy, cut=2 x its length)`; one point alone feels the grain as blows. Kinds are integers (names in
`C.kinds`; water where over 1 cm stands); `u.s`, `u.d` are NaN beyond the made ground. On the road height and both slopes are continuous; its edge
is a crease. All is plain arithmetic, equal to the last bit on every machine, except `C.line` and `C.speed` (they solve equations: a simulation that
must repeat exactly saves what they gave). One thread, 1230 m with 19 columns of relief: built in 1 s; a million points 1 s; a call 0.4 ms.

**For builders.** One builder owns the ground and calls, once: `course.mesh(C, near=30, far=300, detail=...)`, then `course.water_mesh(C)`. The order
in a build: the course's mesh with its detail, its standing water, the paving and its close-up, the floor and cover of the land, the wet look last.
- Objects `COURSE_road_000`, `_left_000`, `_right_000`, `_land_000` ... (pieces of 50 m) and `WATER_pond_00` ... (flat, where over 2 mm stands;
  `ob["level"]`). Go by `ob["part"]` (road, left, right, land, water) and the point attribute `kind` (INT; names in `ob["kinds"]`), never by name. One
  material slot per kind among an object's faces (`ob["slots"]`; materials `COURSE_<kind>`, empty): fill your kinds'. Also `s`, `d`, a `UVMap` (m).
- The grid: road 0.1 m (`fine`), strips 0.2 m, rows every 0.8 m (`coarse`) out to `near`, then land, doubling, to `far`. A vertex lies on `C.height(xy,
  cut=2 x its grid)`: shorter waves would break shadows and reflections; `course.detail_maps(C, path, s0, s1)` writes them as `_disp.png`, `_normal.png`.
- Close views: `detail=[[s0, s1, grid]]`: the road there at 0.02 m, every wave; `detail="features"`: only where a feature is narrower than the grid
  (`course.narrow(C)`). A camera that travels: `detail={"path": [[frame, s], ...], "ahead": 40, "behind": 10, "grid": 0.02}` with `piece=25`: the
  road it passes is made twice, the fine piece rendered only near the camera (`hide_render` keyed; `ob["window"]`). Nobody else moves a ground vertex.
  A camera whose path is final only later (data moves it): the shot's module keys the window again, `course.window(bpy.data.objects, {"path": ...})`.
- Everything else stands on it by asking: `C.offset(s, d)`, `C.frame(s, d)` (a 4x4 pose: x along, y left, z up; `upright=False`: on the banked
  surface), `course.along(C, s0, s1, every, side="left", out=0.6)` (posts, a fence), `C.height(xy)`. Beside the road sink a foot: the faces leave out short waves.

**Real numbers.** Width: a single-track lane 3.2 to 3.5 m [1]; a towpath 2 m [2]. Cross-fall 2.5 % (UK), 1.5 to 2 % (US); banking 8 % at most [3].
Grade: rural roads 6 to 8 %, a mountain collector 10 % [4]. Bends: R = V x V / (127 (e + f)), V km/h, e bank, f side friction (0.20 at 48 km/h, 0.14
at 80, 0.08 at 129): with 6 % bank 70, 255, 930 m [5]; a hairpin 20 to 25 m [6]. Roughness, ISO 8608 by Gd at 0.1 cycles/m in 1e-6 m3: A below 32,
B to 128, C to 512, D to 2048, E to 8192 [7]; here asphalt, concrete B; patch C; paving, gravel D; dirt, mud, sand, grass E; forest F; rock G.
Potholes from 150 mm across, 25 to 50 mm deep; patches settle 6 to 12 mm [9]. Grip: asphalt 0.8 to 0.9 dry, 0.5 to 0.7 wet; gravel 0.6; ice 0.1 [8].
**Limits.** One open line (it may pass close to itself): no junction, no second route; a closed lap is refused (end it short of its start by both
run-outs, `runout` 40 m each). Nearer to a bend's centre than a quarter of its radius the route lets go of the ground. Water does not flow. Stay within
40 km of the origin. [1] Nottinghamshire Highway Design Guide 3.10. [2] IWA Towpaths Policy. [3] standardsforhighways.co.uk; FHWA, Cross Slope. [4] TxDOT
Roadway Design Manual 4.8.1, 5.1.2. [5] the same, 4.7; Iowa DOT 2A-3. [6] Nepal Rural Road Standards. [7] ISO 8608:2016. [8] hpwizard.com. [9] FHWA-HRT-13-092.
