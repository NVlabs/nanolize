# under: what grows and lies on a ground, and the ground's own surface
Floors, rocks and bark use `~/assets` textures and `scan_*` kinds imported geometry: the scene must allow assets.
C below: the linked collection named for your package ID (review crops then count your region); solo: leave it out.

    import sys; sys.path.insert(0, "/home/c2v/kit"); from flora import under
    G = under.Ground([terrain], passes=[centre_line_xy], pass_width=3.0, near=camera_path_xy)
    G = under.of_course(Co, pieces)                                  # or a course's ground; pieces = course.mesh(Co)
    fl = under.floor(G, kind, seed=1, collection=C)                  # the land's material and its litter
    fields = fl['fields'] + under.cover(G, place, seed=1, collection=C)   # wet=, dry=, season=: the scene's choice

Order in a build: the course's mesh with its detail windows; the standing water from the course; the paving and
its close-up; the floor and cover of the land; the wet look over everything last. Keep Ground, floor, cover in
that order. Beside a paving this plants the verge: `paving.edges(P, grass=0, stones=0)`; `pass_width`: paved width.
(On a course that call is one of the paving's rules before `write_back`, in the program that writes the spec: later it is refused.)
- `Ground(objects, passes=None, pass_width=2.0, near=None)`: the terrain as numbers. `passes`: polylines (N, 2) of
  what drives or walks there. `near`: the camera's path (N, 2); levels of detail are fixed by the distance to it,
  so none changes in a take. `of_course(Co, objects, near=None, width=None, reach=30.0)` reads the course itself (`width=`: the paved width, where the road's own is not it; to keep a layer further back, `cover(..., only=[names], zone=lambda xy: abs(Co.locate(xy)[1]) > width / 2 + .45)`).
  Paths given to `floor` for a Ground that exists stay with it; given to `cover` they hold for that call only.
- Parts. On pieces of a course (`ob['part']`) the floor fills the slots of land and of the bed under water beside
  the road (`ob['slots']`; without slots, faces whose corners are all such; `under.LAND`: grass forest dirt mud
  sand), never a material with the property `paving`. It keeps every other slot, cuts and displaces only land (no
  relief at the paved edge), plants nothing on the road or in water, makes no water: `course.water_mesh(Co)`.
- `floor(G, kind, seed=0, wet=0.0, litter=1.0, relief=True, scale=1.0, verge_m=2.5, water=None, fine_m=None)` (`relief=False`: the surface is not moved, so what stands on it meets the faces that are rendered) ->
  `{'material', 'fields', 'ground', 'sets', 'water'}`. Kinds: `conifer broadleaf heath meadow verge ditch bank
  moor`; beside a road through a wood `roadside`, as floor and as place. Within `fine_m` of the camera's path
  (2.5 m; 0 on a course: it cuts its own) faces are cut to 3 cm. `water=0..1` fills a plain terrain's dips.
- `cover(G, place, seed=0, density=1.0, wet=0.0, dry=0.0, season=None, lod_m=(6, 18), only=None, zone=None)` -> a
  list of objects, one per layer. `place`: a name of `under.places()` (the nine above) or your own list of
  `under.layer(name, [(kind, weight), ...], per_m2, pattern, ...)`: pattern `even`, `clumped`, `edge`, `away` or two
  joined by `+`; `band=(lo, hi)` metres off the edge of what passes; `begin=` metres from the camera's path where
  a far mass starts. `zone`: a function of points (N, 2) -> 0..1 (a room of a route). `season='autumn' | 'winter'`
  turns bracken, ferns and shrubs and bleaches rank grass. `under.mix(place)`: your own copy of a recipe to edit.
- `make(kind, seed=0, size=None, trodden=0.0, wet=0.0, dry=0.0)` -> `{'name', 'kind', 'seed', 'lods': [3 objects],
  'size_m', 'tris'}`; the objects are linked to no scene and share their meshes: instance them.
- Wet: give one `wet=` (0 dry, 1 soaked) to floor, cover and make when they are made (turning the `UNDER_wet`
  node later moves all its users and not their marker): soil darkens where water gathers, blades get a film,
  leaves lie flat. `wet.wetten` afterwards leaves these alone; a floor made dry needs its `kind='soil'`.
- What passes: `tread='flatten'` plants lie pressed on it; else only small litter and a hand of grass reach into it.
Kinds (`under.kinds()` lists what this tree has). Pictures: `kit/flora/thumbs/under_N.jpg`, rows of three, left to
right in this order; in each, four individuals, a stick of 1 m (20 cm for small things), then levels 1 and 2.
1. `turf seedgrass tussock | rush moss scan_grass | scan_tallgrass scan_tuft scan_sprig`
2. `bracken deadbracken fern | scan_fern heather scan_broom | bilberry seedling_conifer seedling_broadleaf`
3. `nettle scan_nettle dock | umbel scan_herb scan_shrub | bramble bush scan_sapling`
4. `scan_dandelion scan_celandine scan_rosette | pebble stone scan_stone | boulder scan_rock scan_boulder`
5. `twig branch scan_branch | scan_bark log scan_trunk | stump scan_stump root`
6. `scan_roots litter_birch litter_oak | litter_beech litter_maple needles | cone_spruce cone_pine`, then ivy:
   `under.climb(trunk, height=3.0, cover=0.5, collection=C)` grows it on a trunk or a wall as one mesh.
No picture yet: `sward` (leaning blades in mass: the far field), `brackenbed` (a collapsed bed), `stalks`. `scan_*`
are library scans (`assets.model`; no `size=`, no `dry=`). A tree without the library gets the made kind of each
in a recipe, none of `scan_dandelion scan_celandine scan_rosette scan_sprig` (the log says so); `make` raises.
Cost, measured with scans: `verge` 247 instances and 204 / 50 / 9.2 thousand triangles per m2 at level 0 / 1 / 2.
A course of 524 m, 40 m of land each side (`roadside`, `moor`, `fine_m=0`, camera on the route): 566,000 instances,
21 s to build; with 1,874 trees a 4K frame with motion blur at 128 samples 143 s on one H100, 11 GB in the
process, 8 GB on the card (1920 wide). The same over 1,204 m: 1.39 million instances, 38 s to build.
Three mistakes that make a ground look made: (1) one surface and an even sprinkle: call `floor`, keep the
`clumped` patterns, give `passes`; (2) a lawn beyond the near strip: keep the far layers, the dead stems and
`season=`; (3) plants on a clean line on top of the soil: keep litter and thatch, give `near=`, lift no origin.
Limits: a bank is the course's shape with this material and plants (no overhang, slump or cut roots). Off a
course, water can slope with its bed and coarse faces are cut only roughly: start from a fine mesh. Nothing
moves in wind. Small plants stop 12 m from the camera's path; without `near=` all is full detail.
