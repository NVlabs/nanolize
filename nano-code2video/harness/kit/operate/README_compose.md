# operate: a seated, clothed figure at work

A person in work clothes (a suit, gloves or mittens, and a helmet, a cap or a hood) who sits and works with
the hands: on anything that is held (a ring, a bar, two levers, a yoke, a tiller, a rope, a rail, a knob, a
flat handle) and anything a hand reaches for and comes back from. The things are parameters: you give their
shapes and where they are over time; the kit has no case of its own. Made for a camera close behind the
shoulder or at the side. Everything is built by code and everything it does comes from targets over
time: the hands lie on what they hold while it moves, the arms follow by an exact two-bone solution, the trunk
and the head answer to the seat's accelerations. The result is plain keys in the file: no expressions, no physics
modifier, nothing that needs Python on the farm.

It has **no face, no bare skin and no hair**, it **does not stand or walk** (it sits; the legs sit still),
and it is **not made to be seen from the front**: under an open helmet, a cap or a hood there is a knitted
head without features. Frame it from behind or from the side; a bare hand in close-up is another kit's
(`~/kit/closeup/`), and only where your task offers that one. Do not plan a shot on what is not here.

A small build that runs as it stands (a rim that turns, both hands on it, a seat that is pushed sideways).
`OP` stands for your package's letters: the figure goes into your package's collection and its name begins
with `OP_`, so that the shot check counts it as yours (`OP_worker.glove.R`, `OP_worker.suit`, ...).

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "kit"))
import bpy
import numpy as np
from mathutils import Matrix
import operate

scene = bpy.context.scene
coll = bpy.data.collections.get("OP") or bpy.data.collections.new("OP")
if coll.name not in scene.collection.children:
    scene.collection.children.link(coll)
fig = operate.figure("OP_worker", collection=coll, stature=1.78, seed=4, head="helmet", hands="gloves", detail=0.5)

rate, n = 120.0, 121                                # your data: one row per step, `rate` rows a second
t = np.arange(n) / rate                             # (with the data kit: D.rate, len(D.t), t0=D.t[0], D["name"])
ring = operate.rim("rim", (0.0, 0.50, 0.42), (0.0, -1.0, 0.35), radius=0.175, tube=0.016,
                   angle=0.3 * np.sin(2 * np.pi * t))                       # radians per step
bpy.ops.mesh.primitive_torus_add(major_radius=0.175, minor_radius=0.016, major_segments=120, minor_segments=32)
rim_mesh = bpy.context.object                       # the thing itself is a mesh of your scene
rim_mesh.name = "OP_rim"
for c in list(rim_mesh.users_collection):
    c.objects.unlink(rim_mesh)
coll.objects.link(rim_mesh)
rim_mesh.matrix_world = Matrix(ring.first().tolist())

plan = operate.Plan(fig.body, rate=rate, steps=n, t0=0.0)
plan.hold("R", ring, "wrap", clock=3)
plan.hold("L", ring, "wrap", clock=9)
acc = np.zeros((n, 3))
acc[:, 0] = 4.0 * np.sin(2 * np.pi * t)             # the seat's acceleration, m/s2: right, forward, up
plan.accel(acc)
motion = plan.solve()                               # see below when the data may change after your build
fig.bake(motion, fps=24, frames_before=0)           # frames_before: the frames of the shots before this one
fig.carry(rim_mesh, ring)                           # the mesh moves as the target does (or your own keys move it)
fig.press("R", rim_mesh)
fig.press("L", rim_mesh)
fig.readback()
found = fig.check(motion, meshes={ring: rim_mesh})  # the gloves against the scene's own mesh: read the lines
```

**The plan's rows are the data's rows.** The example makes its own clock from second 0. With a scene's data
`D` give `operate.Plan(body, rate=D.rate, steps=D.n, t0=D.t0)`: data that begins before frame 1 (a shutter
margin) has rows in front of second 0, and a plan with `t0=0.0` then raises on the shape of
`plan.accel(D["acc"])` or runs its holds off the clock.

**A target is not an object.** `operate.rim(...)` and the others describe a shape and where it is at every
step; the solver knows nothing of the meshes of your scene. The thing the hands hold is a mesh that you build
and that moves by the same numbers: `fig.carry(mesh, target)` keys it with the target's poses, or your own
keys do. `fig.check(motion, meshes={target: mesh})` then measures the gloves against that mesh where it
really is: a thing that was never moved, or is parented wrongly, shows as a gap of centimetres there, and
nowhere else before the farm.

**When the data may change.** A simulation can replace the data you tried. A thing may then turn further
than the hand can follow, or an event come too early. Try `plan.solve()` first. It raises
`operate.Unreachable` at the first such place and tells you which hold to repair. Keep the full motion and
the required contacts. With the compose check, report a conflict you cannot fix in your hand-in. To show a
partial solution for repair when the new data arrive, `plan.solve(strict=False)` keeps the figure and records
every refusal in the build report as `operate_beyond` (also in `motion.beyond`). It may let a rim slip through
a hand or put a wrist past its range. A slip you asked for is recorded as `operate_slip`. Check the meshes too.
An empty check, a check against ideal shapes alone or a disagreement with them gives `operate_check`.

Without the compose check, use `plan.solve(strict=False)` for data that will be replaced. A module that raises
loses the whole package. Read the `OPERATE BEYOND` lines and repair or report every one.

**Which module does what.** The package's module builds the figure and the things, plans and bakes with
`frames_before=0`: that is right for the first shot. A shot's module is the first to know how many frames
lie before its shot (B; with the data kit, `channels.shot(out, sid)["before"]`), and it runs in the same
Blender process after yours: there `fig = operate.attach("OP_worker")` gives the same figure again and
`fig.shot(frames_before=B)` puts the motion it was baked with, and everything `carry` keyed, on that shot's
clock (a second bake replaces the first). Without it every shot plays the first seconds of the take. In a
file that was saved and opened again, `operate.attach` makes the figure from the measures kept on its
armature; plan and bake it there as in the example.

**Frames.** The seat's frame: origin where seat pan and seat back meet on the centre line, +X the figure's
right, +Y where it faces, +Z up, metres. It is the frame of `fig.root` (the armature object): parent or place
that object, and give every target and the acceleration in that frame. A target is a shape and a pose, one
4 x 4 or one per step: `operate.rim(...)`, `operate.lever(...)`, or `operate.Target(name, shape, pose)` with
`Rim(radius, tube)`, `Bar(radius, length)` (a lever's shaft, a rail, a rope), `Ball(radius)` (a knob),
`Slab(width, thick, length)` (a flat handle); `operate.mount(center, axis)` makes a pose. A pose is rigid (no
scale, no mirror) and finite, or it is refused. Times are on the scene's clock (t = 0 at frame 1 of the first
shot; `t0` of the data may be negative).

**Hands that hold.** `plan.hold(side, target, kind, t=...)` or `operate.grip(body.hand("R"), target, kind)`.
`kind`: `wrap` (the whole hand round a tube), `ball` (the palm on a knob), `flat` (fingers hooked round a flat
handle). Where: `clock=` on a rim (hours as the figure sees it for `operate.rim(...)`; on a
`Target(name, Rim(...), poses)` of your own the hours count in the ring's own frame, which turns with it),
`along=` on a bar. How the hand lies round a
tube is chosen so that the arm is at ease, on a bar or a lever that moves over the whole of its way; fix it
with `roll=` (degrees about the tube), `oblique=` (degrees the tube slants across the palm: 24 on a rim; 24,
12 or 0 on a bar, whichever leaves the wrist most room; a bar that leans back towards the figure wants it the
other way, `oblique=-10`, which is not chosen by itself), `thumb=` (a direction the thumb's side faces) and,
for a knob, `from_=` (the direction from the knob to the back of the hand). What is fixed to a thing is kept
out of the hand like the thing itself: `operate.lever(...)` knows its shaft (the thumb lies along it, not
through it), and for your own things `target.also = [other targets]` names them. Each finger joint closes
until its segment meets the surface, so the pads lie on it; the hand's frame is then carried by the target, so
it stays there exactly while the target moves or turns. Every grip prints
`OPERATE grip right hand, wrap on rim: largest gap of a pad 0.00 mm, inside the thing beyond the 0.8 mm press 0.00 mm, the thumb 0.2 mm off it`
(the thumb is laid on the thing where it can reach it clear of the fingers, else it rests against a finger: the
line says which). Sizes that are held with every pad on the thing: tubes of 8 to 30 mm radius (a rope, a
rail, a rim), knobs of 24 to 45 mm radius, flat handles 30 to 50 mm wide; a smaller knob or a wider handle
leaves pads off it, and the line says how far. These numbers are of the hand's round bars against the target's ideal shape; what the
gloves do on the meshes of your scene is what `fig.check(motion, meshes=...)` measures.
A rim that turns under fixed hands is followed to the limit of the wrist and the forearm (on the stand of
`look.py`: 50 degrees each way). Beyond it, `beyond=` decides: `"refuse"` (default: an error that says which
hand, when and which joint), `"shuffle"` (a rim only: the hand lets go, takes the rim again where it can ride
longest, one hand at a time, never across the hand that stays nor onto its fingers), `"allow"` (go on; the
excess is printed). What shuffling follows, measured on a rim of 175 mm radius with the hands at 9 and 3
(`tests/more/operator_repairs.py` prints the sweep): a steady turn of 90 degrees a second (270 degrees in
3 s, four re-grips), one bend to 90 degrees in 0.8 s or to 180 degrees in 1.2 s. Refused: 135 degrees a
second and more held steadily, 270 degrees in 1.5 s, 450 degrees in 1.6 s. A re-grip takes 0.22 to 0.30 s
and one hand always stays on the rim, so a rim that is thrown round faster than that is beyond the kit:
hand over hand is not made, and arms do not cross beyond the wrist's range. There a strict plan is refused
with the hand, the time and the joint. `solve(strict=False)`, and a hold given `beyond="slip"`, let the rim
slip through the hand instead: the hand goes with the rim exactly for the first six tenths of what its
wrist allows, then more and more slowly up to that limit, stays there while the rim turns on under the
glove, and comes back with it. The pads stay on the ring, which is the same all the way round (the arms of
a ring's mesh pass through the fingers then, and `fig.check` says so). A line `OPERATE BEYOND ...` (or
`OPERATE slip ...` when it was asked) says from how many degrees. This reads as hands that hold still while
the rim turns under them. Hiding the hands fails the action. Where the data lead the rim, leave its holds at
their default (or give them `beyond="slip"`), not `"shuffle"`: a plan that shuffles and then has to let the rim
slip can lay one hand in the other (a 40 s take led through bends of up to 400 degrees did, once, and said so
in an `OPERATE BEYOND` line; with the default holds the hands stayed 190 mm apart). A hand that has gone far
round with the rim and is then sent to a lever may pass through the rim on its way (the line says how deep):
send it while the rim is near straight. A rim spun at 1000 degrees a second stops the hand within 15 degrees
of turn: a jerk of two or three frames. The two hands are measured against each other at every step
(`OPERATE hands: nearest to each other ...`); a plan in which one would lie in the other is refused with the
time (`plan.solve(hands="allow")` goes on and says it).

**Arms that reach.** `operate.reach(body, side, wrist)` and every step of a plan: the two-bone solution is
exact; the elbow is swung to where shoulder and wrist are at ease and, over a series, takes the easiest way
through time (it does not jump); on a long reach the shoulder comes forward up to 50 mm. A target further than
the arm, or nearer than the folded arm, is refused with a sentence that gives both distances. A hand travels
between two holds on the path of least jerk (0.41 s for 30 cm; `pace=` 0.6 to 1.45 spans 0.25 to 0.6 s),
lifts off along the back of the hand, opens as it leaves, shapes itself for the next hold on the way and
closes as it arrives; it leaves and arrives without a jump in speed or acceleration:
`OPERATE travel right hand, rim to lever at 1.20 s: 21 cm in 0.35 s, fastest 1.2 m/s, ...` (the speed is the
solved wrist's, the distance to the two things is taken at every step of the way). `plan.events(...)` returns
how many events it took: an event outside the plan's time is left out, and so is one that names a target you
did not give (a line says which). A hold or an event must begin inside the plan; a hand that is still on its
way when the plan ends is on its way in the last frame. A hand that an event sends away comes back to the
place and the roll it had. Where a hand would pass through one of the two things on its way, it first lifts
off further and then opens its fingers all the way before it moves (the line says so); if it would still
pass more than 3 mm deep, the plan is refused with the depth (`strict=False`: an `OPERATE BEYOND` line).
The way itself is not led round a thing: from an upright bar to a rail above it a hand of a small figure
still passes 23 mm deep and is refused; give such a hold another place (`along=`, `roll=`) or send the hand
from a hold further off.

**Trunk and head.** `plan.accel(a)` (or `body.respond(a, rate)`; the seat's own acceleration, (N, 3) finite
numbers: a NaN is refused with the count of its rows, fill gaps first): each is a damped spring, see
`operate.RESPONSE`. Trunk in a harness: 3.0 Hz, damping 0.5, 0.20 degrees per m/s2 in pitch and roll, stopped
softly at 4.5 degrees forward and 3.5 sideways; head with a helmet: 1.8 Hz, damping 0.32, 1.1 and 1.25 degrees
per m/s2. `harness=False`, `helmet=False`, `strength=` change it; `plan.look(yaw, pitch)` turns the head by
will. The hands stay on their targets while the shoulders move.

**What is built.** `operate.figure(name, collection=, stature=, build=, seed=, recline=, head="helmet" | "cap" | "hood" |
None, form="open" | "full", visor="clear" | "smoke" | "mirror", peak=True, yoke=False, hands="gloves" | "mittens",
leather=False, harness=True, suit=, second=, shell=, stripe=, glove=, palm=, thread=, worn=0.35, patches=True,
detail=1.0)`. Proportions come
from `operate.MEASURES` (shares of stature; `seed` draws a person inside their spread, `build` -1..1 makes it
slighter or heavier). Every object is named `<name>.<part>` and goes into `collection` (without one, a new
collection named `name`); every material is new, named `<name>.<slot>` (Blender adds a number where that
name is taken: nothing that is in the file already is changed).
*Suit*: cloth of several layers, loose on the body: a few deep round folds inside the elbow that deepen as it
bends, drag folds from the shoulder, rings above the cuff, a roll at the waist (shape keys, keyed by the
bake); quilting lines down the sleeves and across the trunk with their stitches and the puckering beside
them; knitted panels of the colour `second` at the armholes, the wrists, the sides and the small of the back;
a collar that stands, a loop on each shoulder, a belt, knit cuffs, felled seams. The weave is relief close to
the camera and fades to plain roughness beyond 2.6 m, so it does not shimmer in a wide view.
*Gloves*: a long gauntlet that lies along the forearm over the sleeve, drawn in at the wrist by an elastic,
with its hem; seams sewn outside along both sides of every finger with the strip between them and from the
little finger to the hem; a palm of another material; padding on the knuckles and the fingers as stitched
panels; creases that deepen as each finger closes. `leather=True`: smooth leather instead of knit.
*Helmet*: a shell with a thickness (painted outside under a clear coat, padded inside, the padding's face all
round the edge under a rubber bead), pivot covers, vents with a mesh in a raised frame, a metal post low
behind each ear, a chin strap; `form="open"` leaves the face free under a peak (`peak=False`: none),
`form="full"` adds a chin bar and a curved visor 2.6 mm thick that mirrors what is round it: `visor="clear"`,
`"smoke"` (dark: nothing behind it is seen) or `"mirror"`. Where the camera looks into the helmet's opening
(from the side or the front), use `form="full"` with `visor="smoke"`: under an open helmet there is only the
knitted under-hood, without the relief of a face.
`yoke=True` (with the harness): a collar that stands behind the helmet and rests on the shoulders, a leg
down the chest under each shoulder strap, a slack tether to each post. The head is always covered (a knitted
under-hood shows in the opening and under the edge): there is no face.
*Harness*: straps over shoulders and lap with a buckle and adjusters; the suit is pressed in under them and
stands in a roll beside them. `strap=f` lets another kit make the four straps: f is called as
`f(path=[((x, y, z), normal), ...], width=0.048, thickness=0.0022, ends=("cut", "cut"), name=, collection=)`
and returns one mesh object (`fitout.parts.strap` is such a function; `functools.partial` sets its colour);
the figure ties them to its bones and keeps them as `fig.parts["strap.0"]` .. `["strap.3"]`.
*The seat is yours.* The figure's back is flat on the plane y = 0.012 m of `fig.body.up` (the seat's frame
leaned by `recline`) from the pan to the shoulders: put the seat's back there, pressed in a few millimetres.
The helmet is about 0.245 m wide and its back stands about 0.04 m behind that plane: wings beside the head want 0.33 m
between their inner faces, wings beside the shoulders 0.51 m. `look.furniture(body, coll, wings=True)` is
such a seat.
`detail=0.5` is for a figure that is small in frame; 1.0 is for a third of a 4K frame; per part,
`detail={"suit": 0.5, "gloves": 1.0, "head": 0.5}` keeps the full gloves for a camera that sees the hands
closely and little else (see Costs).

**Materials, wear, labels.** `fig.materials` is {slot: material}: `cloth`, `glove`, `helmet.paint`,
`helmet.trim`, `helmet.visor`, `helmet.strap`, `helmet.metal`, `helmet.liner`, `harness.webbing`,
`harness.metal`, `head.knit`, `yoke.plate`, `yoke.tether`, `yoke.metal`, `label`, `patch`.
`fig.dress(slot, material)` puts any material in a slot on every part that has it (it returns the one that
was there). `fig.parts` is {"suit", "glove.R",
"glove.L", "head", "helmet" | "cap", "harness", "yoke"}: mesh objects, each with the point attribute `rest` (a
vector: where the point was as modelled, in the part's own space, before the bones and the folds move it; it
goes through the rounding of the mesh). A pattern laid on `rest` (an Attribute node of that name) stays on
the cloth; one laid on object or generated coordinates swims as the part moves. The kit's own materials read
`rest`. What they read besides, and what a
material of yours may read: on the suit `sd`, `su`, `sm` (metres from the nearest seam, along it, and where
one may be drawn), `qa`, `qb`, `qm` (quilting), `panel` (0..1: the knitted second cloth), `rub` (0..1: where
it lies on the seat and under the straps); on a glove `palm`, `fork`, `pad`, `quilt`, `qu`, `qm`, `wear`
(0..1: where it holds: palm, the inside of the fingers, the tips, the web of the thumb); on the helmet `low`
(metres from the edge), `across`. `worn=` (0 new, 1 much used) is how much of that use the kit's own
materials show: the gloves darker and matted where they hold, the suit smoother and shinier where it rubs,
hairline scratches in the helmet's coat and chips near its edge. That is how worn cloth and worn gloves
are made on this figure: with `worn=` (and `leather=`, `patches=`, the colours) when it is built, or with a
material of your own in a slot (`fig.dress`) that reads `rest` and the attributes above. A kit that ages
the objects of a scene (`wear`) leaves a thing that bends alone and says so in one line, and it does not
read `rest`: do not plan on it for the figure's parts. Every material also carries the custom property
`wear_class` (cloth, leather, paint, rubber, metal, plastic, clear): a plain label of what it is.
`fig.patches` is {name: object}: the flat places where labels go, each a small grid with a UV map (0..1
across and up, as its reader sees it) that moves with the surface under it: `collar_back` (100 x 34 mm),
`back`, `arm_R`, `arm_L`, `cuff_R`, `cuff_L` (50 x 34 on the gauntlet), `strap_R`, `strap_L` (40 x 80 on the
shoulder straps). They are built hidden from the render: a blank label reads as a placeholder.
`fig.label("back", material)` puts your material with your own type on one and shows it (invented words
only; `fig.label(name)` alone shows the plain woven label with its stitched border). `patches=["back"]`
builds only those, `patches=False` none.

**Costs.** At `detail=1.0` the figure is 3.5 million triangles as rendered (suit 1.9, each glove 0.6, helmet
0.3), is built in 7 s and has then taken 0.9 GB; a plan of 4 s at 240 steps a second is solved in 2 s and
its keys are written in 0.1 s. The first time Blender works the figure out (the first `frame_set`, the first
frame of a render) every part is rounded at once: about 13 s, and for that moment the process holds 10 GB of
the machine's memory (not the GPU's). One H100 rendered a 3840 x 2160 frame in which the figure fills a
third in 37 to 45 s at 96 samples (Cycles: 2.9 GB in Blender at most, 2.4 GB on the GPU); a 1280 x 960
window of a moving hand with motion blur took 106 s. Lighter levels, measured on the same stand:
`detail={"suit": 0.5, "gloves": 1.0, "head": 0.5}` is 2.1 million triangles, built in 3 s, 5.7 GB at the
first frame, 2.2 GB on the GPU, the same frame in 35 s (the gloves are the full ones); `detail=0.5` is 1.1
million triangles, built in 2 s, 3 GB at the first frame. Triangles cost memory here, hardly time: the
seconds of a frame are the samples. What that means beside the rest of a scene: on a GPU of 80 GB the
figure's 2.2 to 2.4 GB are small beside a landscape of several GB, so the GPU is not where it hurts; the
machine's memory is, once, at the first frame of every render job (10 GB on top of what the scene itself
needs: where that is short, use the per-part level or 0.5), and so is time: at 40
s a frame for the figure alone, every thousand frames are about 11 hours of one such GPU before anything
else is in the picture. Use the per-part level for a camera behind the shoulder that sees the hands closely, 1.0 only
where the suit's cloth itself fills the frame, 0.5 where the figure is small. `fig.cost()` prints the
numbers for yours.

**In the file.** `fig.bake` writes one key per step of the data (`every=n`: every n-th), straight lines
between, through `channels.bake` when the kit has it, the same curves by its own writer otherwise (with the
data kit's writer `every` is a ceiling: it thins by its own rule and keeps more keys where a curve bends). Baking
again replaces what the bake before wrote, also for a bone that has gone back to rest. Numbers that are not
finite are refused before anything is keyed. `fig.readback()` reads the curves back over the whole length,
both ends included; with `every` above 1 its number is what the keys left out cost. `fig.bake` sets the
same motion steps on every part (`fig.blur(steps)` to change them: all parts alike, or one loses the motion
between frames). `fig.press(side, mesh)` lets the glove give where it lies on a closed mesh of the scene and
flatten and swell beside it (modifiers, no Python).
`fig.check(motion, meshes={target: mesh, ...})` measures the gloves on the meshes they hold, in the file as
it stands, at closed holds (twelve steps over the length and both sides of every change of hold; `steps=`
for more or for your own): `OPERATE check right hand at 13 steps, against the scene's meshes: a pad at most
0.03 mm from what it holds, the thumb's 0.21 mm, the glove at most 0.08 mm inside it`. More than a
millimetre means that the mesh is not where, or not the shape, the plan has it (a ring whose tube is
thinner than the plan's `tube=` leaves the glove floating: take the plan's sizes from the mesh), and the
line then says in capitals that the meshes are not the plan's shapes. Name every target a hand holds; a
thing of several meshes is a list (`{lever: [knob_mesh, shaft_mesh]}`). Without `meshes` it measures
against the meshes you gave to `press`; with neither, against the plan's ideal shapes only, and says so:
that cannot see a thing that is missing, misplaced or of another size in the scene. It measures the glove's own points (`rounded=True`: with
their subdivision, several GB at full detail), not crossings of faces, and not the way between two holds:
look at those frames.

**Look before you use it.** `blender -b --factory-startup -P ~/kit/operate/look.py -- --out DIR` renders the
figure on a stand (a rim, a lever) from behind the right shoulder, each hand at 100 %, six frames of a hand
that leaves the rim for the lever and comes back, the side view, and each hand from beyond the rim. Where
the run has the close look switched on, elements tagged `risk` `hand`, `body` or `contact` get it; it judges
by the harness's list of facts for that kind. With or without it, look at your own crops with those in mind,
at the frames where a hand leaves, arrives and is half way, and where the thing turns furthest: every finger
there and bent at its joints, the hand closed round the thing and not sliding on it, no part passing through
another (finger through finger, glove through sleeve, one hand through the other), weight carried by the
seat with no gap behind the back, clothing that folds where the body bends.

**Not in it.** A face, bare skin, hair, a figure that stands, walks or gets up, a view from the front; legs
that work anything with the feet (the legs sit still), a hand crossing over the other, a
rim turned hand over hand, a hand's way led round a thing, fingers that
operate small switches, a face, cloth that swings by itself. Where one of these is the subject of the shot,
build it yourself and say so in your report.
