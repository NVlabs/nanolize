# wet.md: water on a pane, thrown over it, standing on the ground, in surfaces and in the air, from its causes

Reviewers keep naming the same tells: "the wet ground shines too evenly", "the rain looks pasted on", "the
drops on the glass are white dots", "the thrown water is a brown decal". `~/kit/wet.py` works water out from
its causes while you build (numpy, the same result for the same seed) and puts it into the file as plain data:
points and meshes with attributes, Geometry Nodes that read Scene Time, packed pictures. The saved file needs
no physics, no cache and no Python. Every call prints a line that starts with `WET`. LOOK at a 100 % crop.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import wet

| the tell | call |
|---|---|
| drops that are dots, one size, the same inside a blade's reach and outside | `res = wet.pane('W', pane_obj, rain_mm_h=5, camera=cam, surface='filmed', sweeps=[dict(arm=arm_obj, a=(0, -.18, 0), b=(0, -.9, 0))])` |
| thrown water that is a decal | `wet.pane(..., splashes=[dict(frame=27, at=(.45, .5), size=2.4, strength=1, dirt=.6, way=(1, .4))])` |
| a puddle that is a glossy patch | `wet.puddles('P', ground_objs, amount=3, rain_mm_h=5)`; on a course see "One water" |
| everything equally dark and shiny | `wet.wetten([ground, wall, rail], 0.6)` |
| rain as white lines over the picture | `wet.veil('V', cam, rain_mm_h=5, shelter=[room_obj])` |
| the same scene dry | `wet.dry(1.0)` before every other call (a pane with `drops=` makes nothing either) |

## On glass: `wet.pane`

Call it AFTER the pane, the camera and the sweeping arm have their keys: the pane's motion over the shot
decides where drops land and which way they run (for a pane that stands in the file while the world moves
past, give `speed=(0, 28, 0)`). A pane that is one sheet of faces needs `wet.glass('G')` as its material.
`pane` marks the pane `c2v_clear = 1`: a pane a view looks through is marked clear, and a pass that tells the
things of a picture apart looks through it too. Where the pane is the shot's subject, take the mark away
(`pane_obj["c2v_clear"] = 0`, before or after the call).
Do not scale a pane unevenly (apply the scale). It makes up to three objects, all children of the pane:

- `W`: the drops, each a small lens (dark top, bright base on a raked pane). Outside a blade's reach they are
  round beads that grow, join and creep; inside it they land as flat splats that the air draws out.
- `W_runs`: what a running drop leaves is one body of water behind its head, not a string of beads.
- `W_skin` (where a blade sweeps or water is thrown): thrown water as ONE sheet with thickness and dirt. It
  comes as a front from the side `way` points from, bends the view, thins, tears open into patches and
  fingers where it is thin, leaves droplets and a film of dirt; a blade pushes it aside and lays it down
  where it turns. `dirt=` 0 is clear water (a wave, a hose, a bucket); muddy water tints and blurs the view
  and hides it only where it lies millimetres thick (`dirt=1`: a fifth of it at 1 mm, two thirds at 4 mm). Each
  throw is kept for at most `sheet_frames=168` frames from the throw on, however late in the shot it comes. The
  skin also carries the film behind a blade and, as specks, the drops too small for a lens of their own.

`surface=` is how water sits: `'untreated'` (flat wide drops, a film that stays), `'filmed'` (a thin oily film
of dirt: most glass outdoors), `'repellent'` (high beads that run early, no film). `fan=0.3` lets the air push
runs outward.
`sweeps`: the arm object and the two ends of its blade in the arm's own space, or `dict(pivot=(u, v),
reach=(near, far), angle=function_of_seconds)`. `warm=` seconds of rain before the shot: with the rain rate it decides how
large the beads have grown. 0 is a dry pane, 2 to 10 one that was swept a moment ago or stands in an air
stream, 60 and more glass that stood in the rain (beads up to the size at which they run). Measured widths: a
window at rest after 120 s of 10 mm/h has a median of 1.5 mm, nine in ten under 3 mm, one in a hundred over
5.7 mm, merged patches up to 9 mm; a pane in a stream of 28 m/s after 4 s of 5 mm/h has a median of 1.6 mm,
nine in ten under 2.4 mm, the largest 7 mm (larger ones run). `amount=` scales rain
and thrown water (0: nothing is made). Keep 4 transmission bounces; the kit raises the transparent bounces
itself (skin, sticks and far sheets each take some from a ray that only passes).

`max_drops=120000` is a budget for every ten seconds of water (rain before the shot included), so a long shot
shows the rain its short proof showed; when the smallest drops must be left out a line says from what size
(they stay in the skin as specks). On a pane that moves (it or what it hangs on has keys) the drops are one
mesh that rides with the pane (`realize='auto'`): a shaking pane then costs about what a standing one does;
their creep within one frame is not blurred. A pane beside the way it goes needs the air that passes it:
`wind=(x, y, z)`.

**The table.** `res['table']`, written as `out/wet/wet_W.jsonl` (in a shot's build `wet_W_<shot>.jsonl`): one
event a line on the scene's clock, `t` = seconds from frame 1 of the first shot. `wet` (first line: digest of
the simulation, which binds pieces, sheet, placement and clock), `drop` {id, u, v, side -1..1 in the picture,
size mm in the air, r_mm on the glass, speed m/s into the glass, strength 0..1 (tenfolds of mass x speed
squared), swept: when a blade took it}, `wipe` {until, cleared, ml, blade, side, strength}, `splash` {id, u, v,
side, size, strength}. It lists every drop that lands, at the moment it lands; a frame shows what is on the
pane at its own moment. `skip=[ids]` takes drops out of picture and table and changes nothing else.

**The same water in every shot, and for the sound.** The data program (`out/simulate.py`, numpy only) makes it
and gives its events to `channels.save`:

    d = wet.simulate(wet.chart_flat(1.6, 1.2, origin=(.8, -.6, 0), right=(-1, 0, 0), up=(0, 1, 0)), seconds,
                     rain_mm_h=5, seed=3, surface='filmed', speed=(0, 28, 0),
                     sweeps=[wet.sweep_arc((.8, .05), (.1, .66), angle, seconds=seconds)], splashes=[dict(t=1.1, at=(.45, .5), size=2.4)])
    events += d.table(pane='w', recipe=True, heard_mm=1.5)   # the chart is the pane's own space (wet side +Z)
    chans.update(d.channels(P['rate'], P['steps'], t0=P['t0'], name='w'))   # the t0 channels.save gets; w_rate, w_power: drops and strength a second, left, right
    wet.save(d, 'out/data', 'w')                             # wet_w.npz (all of it) and wet_w_hits.npz (every impact)

In the program a blade is `wet.sweep_arc(pivot, reach, angle, seconds=)` (the axis and the blade's two distances
from it in the chart's metres; `angle`: radians from the chart's x towards y, a function of the seconds) or
`dict(pivot=(u, v), reach=(near, far), angle=function_of_seconds)` as `pane` takes it; a throw carries `t=` seconds
or `frame=` (frame 1 is second 0); an arm object (`arm=`) works in `wet.pane` only. The channels get the data's
own `t0` (`P['t0']`, negative: without it their rows lie a frame early), the same that `channels.save` gets.
Give the pane's pose as `motion=` (one 4 x 4 matrix, local to world, or `dict(t=, M=)` over time) and its travel
once, in `motion` or in `speed`, not in both: without `motion` the example's chart lies flat and its speed runs
along it.
Give such a pane a lower-case name: the data folder carries no other. `heard_mm` keeps as events only the
drops heard one by one; the mass of the rain is in the channels and, drop by drop (`t, u, v, side, size_mm,
speed, r_mm, strength, swept, id`, the blade's passes, the splashes), in `wet_w_hits.npz`. Each build then
calls `wet.pane('w', pane_obj, camera=cam, drops='out/data')`: it reads `wet_w.npz` where the folder carries
it, or else makes the simulation again from the recipe in `out/data/events.jsonl`, and refuses to go on
unless it is the same water to the bit. A shot that makes water of its own for a pane the events already
name is refused too.

## On the ground: `wet.puddles`, `wet.pond`, `wet.wetten`

`wet.puddles(name, ground, amount=3, rain_mm_h=0, events=[...])` finds the hollows of the ground's own mesh
(give `area=` of what the camera sees so the grid stays at 1 to 2 cm), fills ruts first, never above the brim,
and soaks the ground beside the water (do not call `wetten` on that ground again: a material that is wet already
is left as it is. A ground with a wet look of its own, a paving's `wetten(P.material, 0.7, cavity=2.5)`, gets that
call BEFORE `puddles` and keeps it; the soaked margin is then not laid on it). Rings are made only where
the water is deep enough to carry them. `events=[dict(t=, at=(x, y), size=, strength=, speed=)]` are things
that pass through: rings on the water and rows `wake` {t, x, y, size, strength, depth, speed} in
`out/wet/wet_<name>.jsonl`. `wet.wetten(target, 0.6)`: 0.3 damp, 0.6 wet, 1 running; porous things darken
first and shine when full, hard things carry beads and runs; the kind is guessed and printed. Ground that
drinks carries a rough bright sheen once its pores are nearly full, before any sheet stands on it: weak from
above, strong at a grazing angle, smearing the sky and what stands on it (`sheen=1`; `sheen=0` is the matt,
dark ground between the sheets that this kit made before). A paving that
names its pits (`PAVE_OUT_*`) gets the broken mirror between its stones; a material with a knob `UNDER_wet`
has the knob turned.

**One water.** Where a course owns the ground, it owns the water. One order in a build: the course's mesh with
its detail windows; the standing water from the course; the paving and its close-up; the floor and cover of
the land; the wet look over everything last:

    water = course.water_mesh(C)                    # the course's surface: ONE call in a build, the ground owner's (later: the objects with ob["part"] == "water")
    wet.puddles('P', road_pieces, depth_fn=C.water, water=water, area=((x0, y0), (x1, y1)), rain_mm_h=5,
                events=[dict(t=1.2, at=(x, y), size=.4, speed=22)])

Nothing is found then: water stands where `C.water` says, as deep as it says, and the same numbers are in the
`wake` rows. Ground pieces are found by `ob["part"]`, so a piece that a close-up cut out later is included.
Without the ground's margin: `wet.pond(water, depth=C.water)`.

## In the air: `wet.veil`

Call it after the camera has its keys. Near drops are streaks as long as the drop's way past the camera
while the shutter is open (they follow the scene's shutter); from a fast camera they come from where it
heads. They are water, not lamps: dark against the sky, light against dark things. `backlight=` (default 0)
only for rain that a lamp lights from behind. Far rain is five sheets that take contrast away with distance
and shine with the sky's light read from the world when you call it: set the world first. `far=False` for a
short view, `visibility=300` for mist, `shelter=[objects]` keeps rain out of rooms. For a camera inside a thing that
moves (a cabin, a wheelhouse, a lift) pass as `shelter` the closed volume it sits in: one box mesh as large as
the whole interior, a child of what carries it (it may be hidden from the render), not a sheet of its roof,
and call `veil` after the carrier has its motion; a drop is left out when any part of the streak it draws
while the shutter is open would lie in that box or nearer than `clear`. Where the scene's data moves the
carrier or the camera (`data.md`), that is in the shot's module and not before: `build.py` keys the data
after `base.setup_shot()`, so a veil made there or in a region's build sees them standing still. A veil is
made round one camera: where another camera films, set `hide_render` on `v['object']` and on each of
`v['sheets']` (in a dry scene there are none), or give that camera a veil of its own.

## One value for dry

`wet.dry(1.0)` before the other calls: `pane` and `veil` make nothing (a pane given saved water with `drops=`
makes nothing either, and the pinned data is not touched), `wetten` leaves materials alone, `puddles` makes no
water (`damp=True` keeps dark patches), a course's water objects are hidden. With settings:

    import settings; wet.dry(1.0 if settings.get('weather', 'rain') == 'dry' else 0.0)

## Costs (H100, 3840 x 2160, 128 samples, motion blur; a pane of 1.9 m2 that shakes, 28 m/s, 5 mm/h)

A frame without water 22 s, with all of it 44 s: the pane's water 10 s (skin 7.5, runs 2.5, drops 3), near rain
12 s, the five far sheets 7 s (`far=False` saves them; `max_count=20000` thins the near rain). Building that
pane for a shot of 3.5 s takes 40 s and adds 200 MB to the file. Build time and file grow with the shot's
length, a frame's time does not: one shot of 40 s of this pane with two throws builds in 4.5 minutes (7 GB
while it builds, 15 GB while it renders), its file is 1.5 GB, its frames take 46 to 55 s. `max_drops=40000`
saves little of that (half a minute, 0.2 GB, the same frames): what weighs is the water that runs. For a long
take make the water once in the data program; a shot's build takes only the drops and runs of its own frames.

What `pane` and `veil` cost before a frame is rendered, measured once on a stand-in set (a lane of 400 m with
its paving, floor, cover and standing water, 137 objects; one shot of 960 frames, the pane and the camera on a
keyed carrier; one CPU job): setting the 960 frames plainly 7.7 s, `wet.pane` with a blade at 5 mm/h 7.1 s (two
settings of the scene a frame), `wet.veil` 0.3 s. While they play the shot through they hide all but what carries the
pane, the camera and the arms, so their time follows that rig (its keys, drivers and constraints), not the size
of the set. On your set time one build before you judge; a call that runs long stays in.

## What not to do

- Do not judge the water's shapes with the lens focused far away (each bead is then a soft disc: right in the
  shot's own picture, where a small camera close behind glass is focused on the world, but it hides faults),
  and not without a dark room round the camera: a bright thing behind the camera mirrors in the pane and turns
  the view milky.
- Do not use `never=` to take a drop out of a picture (it changes drops far away); `skip=` is the filter.
- Far from the world's origin the water's foot is held further off the glass (a line says how far): keep a
  close look within a few hundred metres of it. Do not lower the transparent bounces after the calls.
- Do not expect a wheel in a pond to throw water: `events` give rings and table rows, no spray.
- Wet scenes are overcast, low in contrast far away, and wet everywhere at once.
