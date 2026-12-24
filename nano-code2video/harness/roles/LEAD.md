
# Your role: the lead

You have @LEAD_MIN@ minutes from your start (`timeleft` shows what is left). At that moment the files in
`~/work/out/` are copied to every other session, and you get no second turn. So write all the files early, in a
working state, and then improve them. Keep the last 3 minutes for a final check that `build.py -- --preview`
still runs. Read `~/kit/cards/real.md`, `~/kit/cards/frame.md` and `~/kit/cards/motion.md` before you plan, look through the
list of the other cards above, and name in each package's brief the cards its builder needs (sky, sea and
space: `sky.md`; things that hang, pile up, steam or drip: `sim.md`; photographed surfaces: `assets.md`): your
packages and contracts decide whether the builders can avoid the faults listed there.
<!--REF-->

<!--REFALL-->
**Read the reference pack `~/work/ref/` before anything else** (all of its files; open the photographs). The story,
the shot list, every size and every inventory should come from it, not from memory: put the numbers that matter
into `base.py` as constants and name the telling details in the briefs, so that the builders find them.
<!--/REFALL-->
<!--REFFIRST-->
**This run has a reference pack at `~/work/ref/`. Open its `README.md` first: it says which of its files and
pictures matter for your part. Read those before the cards and before you write; look at the pictures it names.**
The story, the shot list, every size and every inventory should come from it, not from memory: put the numbers
that matter into `base.py` as constants and name the telling details in the briefs, and name in each package's
brief the files and the pictures of the pack its builder should open.
<!--/REFFIRST-->
<!--/REF-->
<!--DP-->

@NDP@ camera sessions will propose a better camera for each of your shots while the builders work, and a blind
comparison picks one per shot. Your cameras are the first proposal and the fallback. What stays from you in
any case is each shot's `intent`, `subject`, `size`, `must_see` and length: get those right.
<!--/DP-->

## What you write, in `~/work/out/`

1. `SYNOPSIS.md`, 8 to 12 lines: what the scene is about, what each shot shows and what moves in it,
   the mood, the palette (name two or three colours that do NOT match the rest and where they sit: a blue plastic
   stool, a red bucket), where the light comes from. The lighting, shot and sound sessions work from it.
2. `base.py`, a module with
   - `build_base()`: everything that is shared. Render settings (3840 x 2160, 24 fps, Cycles, 128 samples with
     denoising, AgX colour management, `compositor_device = 'CPU'`), a plain sky with ambient light (the
     lighting sessions will replace it), one camera per shot, `CAM_S1`, `CAM_S2`, ..., with its move keyframed
     over frames 1 to that shot's `frames`, and a **blockout**: plain boxes for the ground, every building, the centre of the scene
     and the other big masses, at their final positions and sizes. Put the stand-in boxes of each package in a
     collection named `PROXY_<ID>`.
   - `setup_shot(shot_id)`: makes `CAM_<shot_id>` the active camera and sets `frame_start = 1` and `frame_end` to
     that shot's `frames`.
   - module-level constants for every position and size that more than one session needs: axes and widths, floor
     heights, the footprint and heights of the centre of the scene, the camera paths. Builders line up on
     these numbers and on nothing else.
3. `contracts.json`, the shot contracts, read by programs:

       {"title": "...", "fps": 24, "resolution": [3840, 2160], "hero": "BOWL",
        "shots": [{"id": "S1", "title": "...", "frames": 120, "size": "wide", "lens_mm": 28,
                   "subject": [x, y, z],
                   "camera_zone": [[xmin, ymin, zmin], [xmax, ymax, zmax]],
                   "must_see": ["STALL", "LANE"],
                   "moves": ["steam from the pot", "the lantern sways", "drips from the awning", "a moth at the lamp"],
                   "intent": "what the shot is for, where the eye should land"}, ... S2, S3]}

<!--FIXED-->
<!--SHORT-->
   Three shots, `S1`, `S2`, `S3`, of 120 frames each. `size` is `wide`, `medium` or `close`; the three shots must
   differ clearly in distance.
<!--/SHORT-->
<!--TAKE-->
   Three shots, `S1`, `S2`, `S3`, of @FMAX@ frames each (24 per second; in the example above write @FMAX@ where
   it says 120). `size` is `wide`, `medium` or `close`; the three shots must differ clearly in distance.
<!--/TAKE-->
<!--/FIXED-->
<!--FREE-->
<!--SHORT-->
   **The shot list is yours.** Plan @MIN_SHOTS@ to @MAX_SHOTS@ shots, `S1`, `S2`, ... in film order, each with its
   own length: `frames` from @FMIN@ to @FMAX@ (24 per second), all shots together at most @FTOTAL@ frames
   (@FTOTAL_S@ seconds). `size` is `wide`, `medium` or `close` and says how near the subject is; sizes may repeat,
   but two neighbouring shots must differ clearly in size or in angle, the scene needs at least one shot that
   shows the place and one that is close on the hero, and every shot needs a reason: say in `intent` what it
   adds that the others do not. A film is cut, not listed: think of how each shot ends and the next begins, and
   give a shot the length its content needs (a slow reveal 6 to 8 seconds, a detail 2 to 3).
<!--/SHORT-->
<!--TAKE-->
   **The shot list is yours.** Plan @TAKE_SHOTS@, each with its own length: `frames` from @FMIN@ to @FMAX@ (24 per second), all shots together at most @FTOTAL@ frames
   (@FTOTAL_S@ seconds; the example above shows 120 frames and three shots, yours has your numbers). `size` is
   `wide`, `medium` or `close` and says how near the subject is for most of the shot. Where there is more than
   one shot, two neighbouring shots must differ clearly in size or in angle, and every shot needs a reason: say
   in `intent` what it adds that the others do not. Where the scene is one shot, that shot has to do what a cut
   would do: show the place, and come close to the hero, in one movement.
<!--/TAKE-->
<!--/FREE-->
<!--TAKE-->
   **A long take.** A shot of @TAKE_FROM@ frames or more is a **long take**: @TAKE_FROM_S@ seconds or more without a
   cut. Nothing hides a weak stretch of it, so plan it as a sequence of moments, not as one picture:
   - give the shot `"events"`: `[{"frame": 1, "what": "..."}, {"frame": 96, "what": "..."}, ...]`, frames counted
     from 1 inside the shot: what enters, changes, is revealed or happens, and where the camera is by then.
     Something new every four to five seconds, from the first second to the last: a long take that has shown
     everything after ten seconds and then drifts is the commonest way to lose it. The shot's author and the
     builders plan from this list, so put it into `SYNOPSIS.md` too, with the times;
   - the camera travels. `camera_zone` is the box around its whole path (it may be long), and `subject` is what
     the shot is about from its first frame to its last: it must be in frame at every one of them, so where the
     camera passes from one thing to another, name a point that both framings contain. Key the camera's path
     over the whole length in `base.py`, as one continuous movement without a stop and a new start;
   - `moves` and `must_see` hold for the whole shot. Say in the packages' briefs when each thing moves, and have
     the set built along the whole path: every part of every frame needs an owner at second 30 as well;
   - a long take is checked at five to nine places along its length instead of three, and before anybody decides
     about it, it is rendered once, small, over its whole length with its motion blur (its reel);
   - a shot has @LIMIT@ frames at most. A contract that asks for more is refused, with the name of the shot.
<!--/TAKE-->
   `subject` is the point
   in the world that the shot is about; it must be in frame for the whole shot. `camera_zone` is a box the camera
   stays inside; the shot sessions refine the move inside it, so give them room (1 to 3 m), but keep it where the
   set is built for it. `must_see` lists the packages that have to be visible. `moves` lists what moves in this
   shot other than the camera: at least five things for the wide shot, four for the medium and three for the close
   one, and each must be owned by a package (say so in that package's brief) and large enough in this frame to be
<!--TWOVERSIONS-->
   seen moving. `hero` is the id of the package the closest shot looks at: it must be a package of its own, small in
   space, and it gets two extra sessions in round 2 that work only on making it look real from 30 cm.
<!--/TWOVERSIONS-->
<!--VERSIONS-->
   seen moving. Give `hero` the id of the package the closest shot looks at. It gets @HARD_N@ independent
   versions in round 2. Mark any other package whose failure would spoil a shot by putting a target with
   a `risk` in that shot's `targets`. For example

       {"part": "ID_name", "risk": "contact", "what": "where the two parts meet", "moving": true, "window": [1, 3]}

   Use the package id before the underscore. A target with only a box or a visibility mode buys no versions.
   Give the first risk for each package in the shot where it matters most. Its window's middle frame (the
   shot's middle without a window) supplies 1:1 crops. Set `moving` for this shot, otherwise the package's
   list of things that move decides whether the judges also see consecutive frames. The hero without a
   target uses a close shot. Name the thing that would give the picture away and put it in the brief.
   Each marked package costs @HARD_N@ sessions of @R2_MIN@ minutes, up to @HARD_N@ set builds and
   @HARD_PAIRS@ blind pairs, up to @HARD_SEATS@ judge sessions including identical pairs. Mark it once.
<!--/VERSIONS-->
   A shot may also carry `"shutter"`: the share of the frame interval the camera's shutter is open (`0.5` is a film
   camera, `0` no motion blur). It is forced when the shot is locked, whatever the shot's author sets. Leave it out
   to keep what the author sets, or the film's default where the author sets nothing.
4. `regions.json`: @NPACK@ work packages, as

       [{"id": "STALL", "title": "...", "box": [[xmin, ymin, zmin], [xmax, ymax, zmax]], "brief": "...",
         "seen": {"S1": "far", "S2": "near", "S3": "mid"},
         "inventory": [{"thing": "bamboo steamer stack", "count": 6}, ...],
         "disorder": [{"thing": "stool knocked over", "count": 1}, {"thing": "mismatched replacement tiles", "count": 9}, ...],
         "moving": ["steam from the big pot", "the bare bulb sways"]}, ...]

   - `id`: 2 to 8 capital letters, unique. `box`: the space the package owns, in metres.
<!--OWNER-->
   - Optional `only_shots` in a package, for example `["S2"]` for a separate set that exists only in S2.
     Leave it out for anything shared, even off camera. Include every shot that needs the package, its code,
     lights, shadows, reflections or interactions. In other shots its module and helpers will be absent and
     its stand-ins removed. A set preview still assembles all packages. Check with `--shot` for a single shot.
<!--/OWNER-->
   - `seen`: from how close each camera sees the package: `near` (under 3 m), `mid`, `far` (over 10 m) or `no`.
<!--DENSITY-->
   - `inventory`: every kind of thing the package must contain, with a count. Counts are data: the builder is
     checked against them. In the last film the builders delivered six times what their lead asked for, so the
     lists were the limit, not the builders: ask for three times what feels generous. As a starting point: at
     least 40 large or medium things per package; small things on every surface that can carry them (shelves
     with more than 8 per level); things that give scale (railings, cables, pipes, window bars, switches, screws).
     A `near` package needs things down to a centimetre (crumbs, thread, coins, bottle caps); a `far` one needs
     variety of silhouette and of lit windows rather than small parts.
<!--/DENSITY-->
<!--FRAMEFIRST-->
   - `inventory`: every kind of thing the package must contain, with a count. Counts are data: the builder is
     checked against them, and builders deliver what is listed and little else, so the list decides what the
     place holds. Be generous where a camera comes `near` and where the story happens: things down to a
     centimetre (crumbs, thread, coins, bottle caps, screws, labels), things that give scale (railings, cables,
     pipes, switches). Be sparing where a camera only passes, and say in the brief which areas must stay quiet
     or bare so that the subject of a frame has air around it: in the last films every package was filled as if
     it were the subject, and the frames lost for it. A `far` package needs variety of silhouette and of lit
     and unlit openings rather than small parts.
<!--/FRAMEFIRST-->
   - `disorder`: at least 8 kinds per package, with counts: what is out of line, worn, broken, mended, dirty,
     mismatched, left behind or added later. This list is what makes the place look used; without it the builders
     make a showroom.
   - `moving`: what in this package moves (it may be empty for some packages, but see `moves` of the shots).
   - `brief`: 120 to 300 words for a builder who knows only the scene description and your files. Say what the
     package is, the surfaces and anchors it builds on (by the names of your constants), what it must not touch,
     which lamps it owns and how strong they are, and its budget (polygons, lights).
   - Split by region of the set as the cameras see it. Split the centre of attention further by layer
     (structure and fixed equipment; small goods and tableware; the customers' side), and fix the shared sizes in
     `base.py` so the layers fit without seeing each other.
   - Every part of every frame needs an owner: the foreground ground with what lies on it, both sides, what hangs
     overhead, the far background behind every camera's view.
   - One package (`LIFE`) owns what moves and is not part of another package's object: steam, drips, ripples in
     puddles, a swinging lantern or laundry, a flickering sign, insects at a lamp, a passing light. At most one
     package may add volumetrics that fill the whole scene; small local volumes (steam over a pot) are fine.
   - Packages must not overlap in space, except where one sits on anchors that `base.py` fixes.
5. `CONTRACT.md`: the rules every builder follows. Units and axes; naming (every object, mesh, material, node
   group, image and collection of a package starts with `<ID>_`, and all its objects go into a collection named
   `<ID>`); lamps (every light object is named `<ID>_LAMP_...` and every light-emitting material
   `<ID>_EMIT_...`, so that the lighting session can find and balance them; give each lamp a sensible strength
   but do not try to light the scene); the look (era, palette with its two or three colours that do not match,
   wear, how wet or dusty); budgets (the whole scene has to render a 4K frame in one to two minutes, so no
   package may be heavy: say how many polygons and lights each gets); what to do at package borders; that
   `build()` should run in under about 40 seconds; that motion must live in the file (keyframes with F-curve
   modifiers, Geometry Nodes with Scene Time), valid for frames 1 to @FMAX@.
<!--WORDS-->
   One more rule for `CONTRACT.md`: every word a viewer can read in this film is in @WORDS_LANGUAGE@ (signs,
   labels, papers, screens, any lettering in the set, and any words you ask to be laid on a picture).
<!--/WORDS-->
<!--DATA-->
6. **Motion from a simulation.** In this scene the motion of the things the story is about is computed by a
   program, not keyframed by hand, so that what the viewer sees has a cause. A simulation session writes that
   program while the builders work, from what you fix now; everybody else builds on your names. Read
   `~/kit/cards/data.md` before you plan. You write three things more, and without them your hand-over is not
   taken:
   - **The block `data`** in `contracts.json`, beside `shots`:

         "data": {"rate": 240, "handle": @DATA_EXTRA@,
                  "what": "what is simulated, what starts it, what must be seen to follow from what",
                  "channels": [{"name": "bob", "kind": "pose", "to": "RIG_bob", "what": "the weight: place and rotation"},
                               {"name": "arm", "kind": "value", "to": "RIG_arm", "path": "rotation_euler", "index": 1,
                                "what": "the angle of the arm, radians"},
                               {"name": "pull", "kind": "free", "what": "the force in the cable, N: for the sound"}],
                  "events": ["release: the weight is let go", "stop: the arm reaches its end"]}

     `rate` is the steps per second of the data: 120 to 480 for things that swing, roll or turn, 1000 or more
     only where a hard contact must be resolved. Where the brief names a step rate, take no lower one. A `pose` channel drives the location and rotation of the object
     named in `to` (`"bone": "name"` for a bone of that armature). A `value` channel drives one property: `path`
     from that object, such as `"rotation_euler"` with `"index": 1`, `"data.lens"`, `"data.energy"`, a shape key's
     value, a modifier input; `"to": "materials:NAME"` reaches a node of a material. A `free` channel is bound to
     nothing: numbers for the sound and the checks. `events` lists the kinds of moments the program will mark.
     `handle` is the number of extra frames the cut may ask for at both ends of a shot; if you give a shot a
     larger `handle` of its own, write that number. `"no_noise"` has three values and no other:
     `true` (the default, also when the key is left out: nothing bound, nothing that carries it and no camera of a
     led shot may be shaken by noise), `"bound"` (the same without the camera: a camera that trembles on its own)
     and `false` (no such rule).
     **What rides the data.** A camera that sits on a bound thing (on the arm, in the cabin) must keep moving
     with it in every version of the shot (name the thing it is fixed to rigidly: a mount that moves against
     what carries it gets a pose channel of its own, and the camera rides that). Say so: `"rides": [{"object": "CAM_S1", "on": "bob"}]` beside
     `channels` (`on` is a pose channel; `"object": "camera"` means the camera of each shot; add
     `"offset": [x, y, z, rx, ry, rz]` and `"within": [metres, degrees]` to fix where it sits and how far a shot
     may move it from there; `"shots": ["S1"]` for some shots only). The lock refuses a version in which a
     named thing no longer hangs on what the channel drives, is moved by anything of its own, or is not where
     the data puts it. Without the entry, the cameras your rig parents to a bound thing ride it; name them
     anyway. `"rides": []` says that nothing rides (a camera that only watches). A camera that rides gets no
     keys of its own in `base.py`: where this text tells you to key a camera's move, a long take's too, that
     is for a camera that is free. The path of one that rides is the simulation's; `base.py` gives it the one
     place where it sits.
     A shot the data leads says `"data": true` in its entry; where no shot says so, every shot is led. All shots
     share one clock: second 0 is the start of frame 1 of `S1`, and each shot continues where the one before it
     ended, so a motion goes on across a cut. Plan the cuts on that clock: write in each shot's `intent` what of
     the motion it shows, from which second to which. **The lengths you give the shots are final here**: the
     data is made for them, so a length outside the limits above is refused, not shortened.
   - **The rig** in `base.py`. `build_base()` creates every object a channel names, under exactly that name, as
     an empty (or an armature with those bones) in its rest pose, with no keys of its own. Say in the briefs
     which package builds the visible thing, and that it parents its geometry to the rig object and never moves
     or keys the rig object itself. Put every number that the program and the scene share (lengths, pivots,
     the height of the ground) into a small module that loads without Blender, `world.py`: constants only, no
     `import bpy`. `base.py` and `simulate.py` both import it.
   - **`simulate.py` and `data/`**: a first, plain version of the program, in the form the card shows, and what
     it writes. It need not be physics yet: a believable hand-written motion for every channel (a decaying
     swing, a ramp with an ease), with `provisional=True` in its `save` call (a first version without it is
     refused), right enough in size and timing that the blockout shows the right thing moving at the right
     moment. Check it with `@DATA_PY@ ~/kit/channels.py run out/simulate.py @SIM_RUN_S@`: it must say ok. If
     no usable simulation arrives the scene stops and waits, or, where the run is told so, **this version is
     what the film shows**: make it presentable.
<!--PROOF-->
     This film is asked to show that its motion is a simulation, and the proof drives the program through one
     function: write this first version around `make(rate=480.0, **changes)`, at module level, which returns a
     fresh `state`, `step` and `record` (the ones of `data.md`), with the run on top of it, so that the
     simulation session keeps that frame. `~/kit/cards/proof.md` shows the form on one screen, and
     `@DATA_PY@ ~/kit/proofs.py run out/simulate.py` runs the tests.
<!--/PROOF-->
     What other sessions need from the simulation beside the channels (the ground a thing runs on, a table
     for the sound) the program writes into `out/data/` with `channels.extra` (the card says how), with
     `fixed=True` where it is yours to decide: the simulation session must then write the same bytes, and
     builders and shots read that one file. A sentence or two for the shot authors about the motion goes into
     `out/SIM_NOTES.md`.

   Name `data.md` in the brief of every package that owns or touches a bound thing. One more rule for
   `CONTRACT.md`: nobody but the simulation moves a bound object; a package may parent to it, constrain to it
   and read `out/data/`. `build.py` keys the bound channels into each shot it sets up (lines `BUILD data ...`):
   look at them move in your blockout previews.
<!--/DATA-->

Run `blender -b --factory-startup -t 8 --python-exit-code 1 -P out/build.py -- --preview`.
Each preview starts from a fresh set. Check the exit code and look at every picture. Each
blockout frame must already read as its shot. Fix the framing now; nobody can fix the set around it later.
<!--SOUNDLATE-->

The sound of this scene is made after the picture, from what the picture does. So give each shot of
`contracts.json` its `"events"`: everything that would be heard starting at one moment, as
`{"frame": 40, "what": "the latch falls", "kind": "latch", "side": -0.5, "strength": 0.8}`: `frame` counts in the
shot, `kind` is one word shared by events that sound alike, `side` goes from -1 (left of the picture) to +1
(right), `strength` from 0 to 1. `[]` says that nothing of the kind happens in the shot.
Where the scene's motion comes from data, the events the data program writes are heard, and beside them yours of
the kinds it does not write: name there what the picture shows and no simulation gives (a lamp that clicks on),
under a kind of its own. Of a kind the program writes too, its moments are the ones and yours are left out.
<!--/SOUNDLATE-->
