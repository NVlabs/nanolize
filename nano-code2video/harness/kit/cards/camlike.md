# camlike.md: a shot filmed by a small camera (action, dash, phone, security, broadcast)

**When.** The story says who or what holds the camera: one on a helmet, a chest, a pole or a bracket; one behind
a window that records all day; a phone in a hand; one under a ceiling; the camera of a news or sports crew. Such
footage is recognised in a second, and not by its subject: by a lens that bends straight lines, by everything
being sharp, by an exposure that the camera sets itself and a moment too late, and by what a tiny sensor and its
processing do to the picture. **When not.** Every other shot: a film camera is a person's choice of lens, stop
and stock (`lens.md`, `lensfilm.md`), and a wide film lens is not a small camera. Never both on one shot: no
`filmlook.lens()`, grain, vignette, focus pull or opened stop on top of a small camera.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import camlike
    rec = camlike.apply(scene, scene.camera, 'action', light='overcast')    # in shot_<id>.py, after camera and light are set
    got = camlike.expose(scene)                                             # the exposure follows the picture: plain keys
    print(rec['say']); print(got['say'])

A shot whose entry in `contracts.json` carries `"camera_kind"` gets both from `build.py` without a call (the
exposure in the build that saves the file); call `apply()` yourself where you want to say more, and the build
keeps yours. The lock then adds the rule `camera_kind_ok`.

| kind | lens at the centre, 36 mm frame | picture across | straight lines | sharp from | exposure answers in (brighter / darker) | what it is |
|---|---|---|---|---|---|---|
| `action` | 16 mm | 110° | bow | 0.3 m | 0.35 s / 0.9 s | on a helmet, a chest, a pole: hard, punchy, short shutter |
| `dash` | 17 mm | 112° | bow more | 0.4 m | 0.5 s / 1.3 s | behind a window, records all day: metered on the lower part, cheap glass |
| `phone` | 26 mm | 69° | straight | 1.7 m | 0.3 s / 0.7 s | in a hand: heavy processing, quick exposure |
| `security` | 15 mm | 127° | bow most | 0.4 m | 0.8 s / 1.5 s | under a ceiling: slow, soft, noisy, hard sharpening, steps of 1/16 stop |
| `broadcast` | 35 mm | 54° | straight | 1.4 m | 0.9 s / 0.9 s | a crew's camera: an operator on the iris, 1/50 to 1/100 s |

**The pieces** (each can be given to `apply()`, changed or left out; `rec['say']` reports what was set):

- **Lens.** A real bent projection, not a distortion of a straight picture: a Cycles panoramic camera with a
  polynomial fitted to the lens, so a 110° picture has no stretched corners and costs no resolution. `fov_deg`
  or `lens_mm` sets the width, `correct` how much of the bend the camera's own processing takes out (0 the lens
  as it is, 1 straight lines: then it is an ordinary perspective camera). `camera.data.lens` keeps the focal
  length at the centre. These lenses are short, and a bent one shows still more at its edges than a straight
  lens of the same number (110° against 97° at 16 mm), with what is near the edge smaller: **put the camera
  an arm's length to a few metres from its subject, and frame with a preview**.
- **Focus.** Fixed at the hyperfocal distance of the small sensor: sharp from the table's distance to the
  horizon, at every light. No pull, no soft background; focus keys on the camera are removed.
- **Shutter.** The exposure time follows the light you name (`light=`: sun, day, cloud, overcast, shade, dull,
  dusk, interior, room, street, night, or an exposure value): `action` takes 1/2000 s in sun, 1/650 s under an
  overcast sky, 1/50 s in a lit interior, and never longer; what the time cannot give is gain, and gain is noise
  (2.4 times in the interior, 55 times at night). So daylight frames are **sharp, each a frozen instant**, and
  the motion blur of a film camera in daylight is the first thing that gives a render away; `nd=3` (a filter in
  front of the lens) is how such a camera gets blur in daylight. It is written before the lock decides the
  shutter, so it is the author's; `"shutter"` in the contract wins. One value per shot: a change of light inside
  a shot is answered by the exposure, as gain. `roll=True` adds the rolling shutter of the kind's read-out
  (16 ms for `action`): upright things lean in a fast pan. It needs motion blur on, and costs what motion blur
  costs. The camera's pose is read at nine moments of the exposure (`motion_steps` 3, never lowered), so a swing
  or a hit inside one frame is in the picture; data that leads the camera raises it to one per simulation step.
- **Exposure.** The contract build meters four times a second, both ends of the shot included, then the frames
  between two readings that differ by a quarter stop, then every other frame: on a light set every frame is
  metered. The build that saves a shot meters for seven minutes at most (a preview: ninety seconds), so on a
  heavy set the grid is coarser: the `CAMLIKE expose:` line of the build log says what it became and how many
  frames were not metered. Where the look is applied after the farm (`film_look`), that pass meters every
  rendered frame and its exposure is the film's: the build's keys then expose only the lock's stills and the
  reel. The keys are the camera's own history (`expose()` by hand takes fewer
  samples unless you raise `most` or give `fill_s`). Each small render (96 pixels wide, 8 samples, no
  compositor) is the reading until the next metered frame. The meter finds
  for each the exposure this camera would rest at (centre-weighted, average, the lower part, or a box). It holds
  the highlights: no more than the kind's `burn` share of what it meters may clip (4 % for `action`), and for
  that it gives up at most `guard` stops (1.5), so a dark room with a bright window is exposed for the window
  and the room goes dark, but a small lamp cannot black out a room. Then it runs the camera's response over
  them (first order; quicker when the picture got brighter than when it got darker; inside a range of stops; no
  move for a change under a tenth of a stop; a frame is exposed before it is metered, so the first frame after
  a door opens is still wrong) and keys one compositor value, one key a frame. Nothing else in the file is
  animated by it, the camera's pose least of all. `expose(scene, reel='out/check')` meters the frames of a reel
  instead of rendering (rougher: a reel frame that is white all over says "darker" and not by how much);
  `wanted={frame: stops}` takes your own numbers. Light the shot for the contrast between its parts, not for
  a level: the camera sets the level.
- **Sensor and processing** (compositor nodes on `filmlook.lens()`'s chain, with its grain generator and its
  fringes: never a second one): glare that veils the picture and blooms round a window, softer corners, colour
  fringes, fall-off; noise that sits in the shadows and grows with the gain, cut off under black; the lift a
  small camera's processing gives its deepest shadows (`lift`, half a stop for `action`, fading out at
  mid-grey), which is why a dark interior is grey and noisy and not black; a highlight that rolls off to white
  as a small sensor clips (under the `Standard` view, which `apply()` sets: a small camera writes a plain video
  picture); a sharpening halo; the camera's saturation and contrast. `process=dict(...)` changes a value,
  `process=False` keeps the exposure with neutral processing; `layer=False` only with a pass after the farm.
- **A pane in front of the lens.** `camlike.pane(scene, dust=.3, smear=.25, film=.03, arcs=[(0, -.45, .15, .6, 20, 160)])`:
  dust, greasy smears and wiped arcs on glass a few centimetres from the lens. It scatters light, so it lights up
  against the sun or a bright sky and vanishes against the dark; look at both. Water on glass is another kit's
  (`wet.md`): behind a window that kit made, call no `pane()` as well. The fixed focus keeps such a window sharp
  from 0.3 m, drops and all. A window of your own that the camera looks through: mark it `ob['c2v_clear'] = 1`,
  or the lock's count of what the camera sees (`must_see`, near and far) stops at the glass.

**After the farm.** In a run whose look is applied after the farm (`film_look`), the layer is left out of the
render like every lens layer, and the pass after the farm finishes each such shot as its camera: it meters the
real scene-linear frames of the whole shot, runs the same response and applies the same processing in numpy,
plus two things the compositor has not: softness when the whole picture moves (compression) and marks on the
lens (`dirt`). The farm's own picture of a frame carries the saved keys; the pass meters the linear EXR, and the
camera takes the place of the whole look, its balance and exposure included.
**The exposure of a shot is one history**, however the farm delivers it: what each frame was metered at is kept
beside the EXR frames (`farm/exr/<SID>.meter.npz`), the first metering of a frame stands, and a frame is finished
only when every frame from the shot's first to it has been metered. So chunks in any order, a chunk rendered
again, a restart and frames that come later give the same pictures; a frame whose history has a hole is held
back and said, never finished with another exposure. If the pass fails, the scene stops: no film is made from
frames no camera finished.

**What it costs** (measured on one H100, on a test scene of a few hundred objects; not on a full set). `apply()`:
nothing. `expose()`: 132 small renders in 4 s, 9 in 2.7 s; the scene stays on the GPU between them, so a heavy
set pays its loading once and what it animates each time. The layer (about 90 nodes) adds 0.9 s to a
3840 x 2160 frame (17.4 s against 16.5 s; `filmlook.lens()` adds 0.5 s). Rolling shutter needs motion blur,
which the machine notes price at about 2.7 times on a full set. After the farm, per 3840 x 2160 frame in one
process: 0.3 s to read the frame, 0.04 s to meter it, 6.8 s for the camera (a film look of `lensfilm` takes 6.0 s).

**Three things that give a render away in such footage.**
1. *The exposure never moves.* The camera passes a door or turns to the sky and the level of the picture stays,
   or follows at once. A real one is half a second late: the outside is white for a moment, then comes down;
   going in, the room is black, then comes up noisy.
2. *The lens is too good.* Straight lines at 110°, corners as sharp as the centre, no veil when a window is in
   the frame, a soft background behind a near subject. A small lens bows, smears its corners, veils, and
   everything from half a metre on is sharp.
3. *Film motion and film noise.* A 180° shutter in daylight, an even grain, clean black shadows, no halo. A small
   camera's daylight frames are sharp and stutter, upright lines lean in a fast pan, the noise sits in the lifted
   shadows and swims in colour, and every edge has a bright and a dark line beside it.

**What works with a bent lens, and what does not.** Works: `shotcheck`'s subject checks, `track.py`, on-picture
tracking, the box of `closeup/look.py` and the figure heights of `people/` (they ask
`camlike.to_view(scene, camera, point)` and `camlike.ray(scene, camera, x, y)`, which you can use too;
`world_to_camera_view` and `Camera.view_frame` are wrong for it, by tens of pixels near a corner), the id pass,
`build.py --frame` and the lock's stills and strip, depth of field, motion blur, `tremble.bake()` (set the camera
kind and the lens before you bake: its sizes are those at the picture's centre; a camera aimed by a constraint
is shaken by lens shift, without roll). Does not: star fields and anything else of your own placed by the
straight-lens angle: use `to_view`, or `correct=1`. The animatic of the plan draws every shot with a straight
lens of the contract's `lens_mm`: a bent kind shows a little more at its edges than the animatic did.

**A camera on a mount: measure, do not guess.** `~/kit/cammount.py` says how a camera moves against what it is
fixed to in a camera person's units: degrees RMS and at the worst per cent of the time, the share of the picture
height that is from one frame to the next at this lens, where the power lies (bands from 1.5 to 15 Hz), and how
a swing dies after a hit (frequency and damping ratio).

    import cammount
    m = cammount.of_file(scene, cam)                         # the saved file: the camera against its parent
    m = cammount.of_channels('out/data', 'cam', carrier='body', lens_mm=16, frames_before=96, frames=120)   # a data channel, one shot
    r = cammount.of_track(shift, fps=30, height=1080, hfov_deg=100)     # a reference clip's measured track
    print(m['say']); print(cammount.compare(m, r)['say']); print(cammount.as_tremble(r, 'mount')['say'])

The presets of `tremble.py` are for a camera that is isolated or held. A camera fixed hard to something that
is shaken moves more and rings after a hit: `of_track` measures a tracked clip in the same units, `compare` sets
two measurements side by side, and `cammount.as_tremble(measure, preset)` gives the `strength` that makes a
measured movement; which numbers a film takes is said in its pack, not here.
**Where the ring and the hits matter, the movement comes from data** (`data.md`): the pose is bound to a
channel, nothing of this card moves it, and the picture gets the motion inside each frame: the data keys every
simulation step, Cycles takes as many poses inside the open shutter as the motion needs, and with `roll=True`
each row is read at its own moment, so a hit smears the frame and bends it as in a real one. Measure with
`of_file()` and `of_channels()` and change the data if the mount is wrong.

**Other films this is for.** A body camera on a rescuer in a stairwell; a camera bolted to a crane hook over a
harbour; a dash camera in a tram at night; a helmet camera in a rowing eight; a security camera over an arcade
hall; a phone filming a storm through a window; a crew's camera at a touchline.
