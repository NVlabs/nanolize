## Other views of a finished scene: a mesh view, one setting changed, a part again, side by side

This page is for whoever makes such a view with `drivers/variant.py`, declares settings for a scene, or changes the
programs. It is not a prompt: no session reads it (what sessions are told is `roles/SETTINGS.md`).

Nothing here is a rule about one film. A scene that uses none of it is made exactly as before: the same tasks,
the same prompts byte for byte, the same contract and records.

| config key (scene) | default | what it does |
|---|---|---|
| `settings` | none | `true`: whoever writes the contract is told to declare the scene's settings in `contracts.json`. An object: the settings the film wants (the block below), which are then in the handed contract whatever the lead wrote. Every other session that writes code or a program for the scene is told the settings whenever the handed contract has some. The scene's sessions get `kit/sets/build.py` as `out/build.py` and `kit/sets/settings.py` as `out/settings.py`. Without the key: no text, no block, and the kit's `build.py` alone, byte for byte as before |
| `variants` | none | a list of `drivers/variant.py` arguments without the run (`["mesh", "--view", "mesh"]` or one text); the folders are made after `7-film` and handed to the pool the scene runs in. A failure there never fails the scene |

Three films, and what each would ask of this:

- a lighthouse on a cove in fog (the test scene, `tests/more/_cove.py`): the mesh view beside the film for a
  making-of (`--view mesh --beside film --layout wipe`), and the same film on a clear day (`--set weather=clear`);
- a glacier front calving into a fjord, its ice computed by the scene's data program: `--set ice=thin`, declared
  with `"data": true`, gives a second film whose data is computed again and whose camera is the first film's;
- a clockmaker's bench with a hundred small parts: only the eight seconds in which the movement is assembled,
  as a mesh view on paper for a printed plate (`--view mesh --style paper --frames 97:288 --res 1920 1080`).

### 1. Settings (`kit/sets/settings.py`, `kit/sets/build.py`)

Only a scene whose config has `settings` has any of this. Such a scene is given two files beside its task
(`variant.given`): `out/build.py`, the build script that knows `--set` (it reads the settings and then runs the
kit's `build.py` unchanged), and `out/settings.py`, the module its code imports. Every other scene is given the
kit's `build.py` and nothing else: the kit has no module named `settings` on any path, and `kit/build.py` does not
know the word.

A scene whose build script is not the kit's own (another part of the harness made it: a scene led by data gets
the kit's script with a tail) keeps that script: `variant.given(KIT, CFG, base=THAT_SCRIPT)` gives it as
`out/build_base.py` beside the two files, and `out/build.py` runs it in the place of the kit's. Without `settings`
the same call returns that script as `out/build.py` and nothing else.

**Who is told** (`variant.settings_note`, called by `sched.role()` for every role text): a role that writes the
contract is told how to declare settings: its file name starts with `LEAD` or has `SOLO` in it (`LEAD.md`,
`SOLO.md`, a long take's `TAKESOLO.md`), or the config names it as `solo_role`. Every other role is told which
settings there are and how to read them, once the handed contract has some, because it writes code or a program
that must read them (builders, shot authors, the author of the data program `SIM.md`, a role another package
adds), except the roles in `variant.QUIET`, which write neither (judges, the sound session, the editor, ...). A
role text that does not go through `sched.role()` gets nothing: a package that builds its prompt elsewhere calls
`variant.settings_note(NAME, HAND/'contracts.json', CFG)` itself and appends the result.

A setting is a named value the same scene can be built again with. The contract declares them, beside `shots`:

    "settings": {"weather": {"default": "fog", "values": ["fog", "clear"], "what": "a bank of fog, or a clear day"},
                 "boat": true,
                 "ice": {"default": "thick", "values": ["thick", "thin"], "data": true}}

- `default` is the film. `values`, when given, are all the values there are; without it any value of the kind of
  the default is taken (a number for a number, true/false for a switch). `what` is a line for people.
  `"data": true` says that the setting changes what the scene's data program computes.
- Short forms: a list is the `values` with the first as default; a single value is a default.
  `settings.norm(block)` returns the block as every reader wants it, `{name: {default, what, data[, values]}}`,
  and what was wrong with it as written (an entry that cannot be used is left out and named; at most 12 settings).
  The scheduler puts the normalised block into the contract it hands on and the notes into the stage record
  (`settings`). A contract without the block is handed on untouched.
- Code reads a setting in one way: `import settings` and `settings.get('weather')`. That is the value given with
  `--set`, else the one in `C2V_SET`, else the default. A name the contract does not declare gives the caller's
  default and is reported.
- A build takes `--set NAME=VALUE`, more than once: `blender ... -P out/build.py -- --shot S1 --set weather=clear`
  (`--preview` without `--shot`, which builds every shot in a Blender of its own, passes it on). Programs outside Blender take the same flag anywhere on their
  line (`python3 out/simulate.py --set ice=thin`) and find the contract next to themselves.
- `C2V_SET='{"weather": "clear"}'` (a JSON object) is a convenience for a person at a shell. The harness never
  relies on it: `node/box.sh` starts tasks with an empty environment, so every command the harness writes carries
  `--set`.
- A `--set` that names a setting the contract does not have, or a value that is not among its `values`, ends the
  build at once with the reason. A variant that silently renders the film again is worse than none: when no build
  of any shot read any of the settings that were given another value (and none of them changes the data), the
  variant fails before the farm and names them.
- The report: `out/preview/build_report.json` has `settings`: `values` (all), `given` (those asked for),
  `unread` (declared, and no code of this build asked for them), `undeclared` (asked for by code, not in the
  contract). The build prints the same (`BUILD settings ...`), and a saved file carries the values as the scene
  property `c2v_settings`.
- A program that is not Blender (the data program) does `import settings` too: it finds `out/settings.py` beside
  itself, because the file is among the lock's files, and the contract next to it.
- A scene without the config key: the kit's `build.py` refuses `--set` as an unknown option, `build_report.json`
  has no `settings` entry, and a `settings.py` of the scene's own is an ordinary module of the scene.

What a setting may not do: move the camera, change its lens, shutter or focus, change the length of a shot, or
change the scene's data unless it says `"data": true`. `drivers/variant.py` checks each of these and refuses the variant.

### 2. The mesh view (`kit/meshview.py`)

    blender -b --disable-autoexec SHOT.blend --python-exit-code 1 -P meshview.py -- OUT.blend [SPEC]

The saved shot is opened and saved again under another name with every surface drawn as its mesh. Geometry,
camera and animation are not touched: every material keeps its slot and its displacement and gets one node group
in front of its output; the world becomes the ground colour. What the camera does is read before and after, frame
by frame (`kit/samecam.py`), and the file is not saved when anything differs. The file header lists every key of
SPEC; the ones a person reaches for:

- `style`: `lines` (the default: thin light lines on a dark ground, surfaces faintly shaded so that a form with
  few polygons still reads), `solid` (lit grey-blue surfaces with the mesh over them), `paper` (dark lines on a
  light ground).
- `accent`: name prefixes of objects and collections drawn in the accent colour. `drivers/variant.py` passes the
  `targets` of the shot's contract; `--accent A,B` gives a list, `--accent none` none.
- `blur`: `keep` (the default) or `off`. `dof`: `off` (the default: out of focus a line is a haze) or `keep`.
- `res`: another size of the same picture. Lines are as wide in the frame at every size (1 pixel of a 1920 wide
  frame, 2 at 3840).
- `samples`: 64 by default, which a line that moves during the exposure needs; 24 are enough with the blur off
  (`--samples N`).
- `post`: what becomes of the shot's compositor. `auto` (the default) keeps a lens distortion that lies on the path
  from the render to the one Composite output and nothing else; a compositor with more than one Composite output
  is refused (`--post off` or `--post keep` say what is meant). For a variant that gets the film's look after the
  farm the default is `off`: the lens comes from that pass, as the film's did.

Glass and water are drawn as lines only and show what is behind them where it is, not where the film shows it:
no refraction is traced, so what the film sees through a pane that bends light, a lens or water does not lie on
the film in this view (things on the glass and beside it do). Every object of the file with geometry is drawn,
also one that is hidden at the frame the file was saved at or is only the source of scattered copies, and a
surface without a material gets the plain one. Two check frames are rendered; a view whose check frame is black
or one tone is not admitted. Hair is drawn as a third of its strands,
darker towards the root. A volume is not drawn. Scattered copies are drawn like any mesh; where a mesh is so
dense in the frame that its lines would merge they are thinned in the shader, so a far forest is an even tone.
Far things fade towards the ground colour between `near` and `far`, taken from where things are in the frame.

**Why a wire shader and not Freestyle or Line Art.** The view is emission only: no light is traced, so a frame is
priced by pixels and samples and not by what the scene holds. Measured on one H100 on the test cove (a terrain of
51,000 triangles, a scatter of instanced trees, 30,000 strands of grass, motion blur kept), 64 samples:
2.7 s a frame at 3840 x 2160 and 1.0 s at 1920 x 1080 once the file is loaded (the first frame of a process 3.3 s
and 1.6 s); at 32 samples 1.9 s and 0.8 s; with the blur off at 24 samples 1.7 s and 0.7 s.
A film of 960 frames at 4K is then
about 45 minutes of one GPU, a quarter of an hour of a four-GPU node (see "A long take at 4K" below for a
measured one). Freestyle and Line Art were not timed here.
They were not chosen because both compute their lines on the CPU from the whole view at every frame, so their
cost grows with the triangles in view where this one does not; both draw outlines and creases unless every edge
is marked; instanced scatter has to be made real for Line Art; and neither takes part in motion blur or lens
distortion, so their lines would not lie on the film's picture. The wire shader is the film's own render with
another surface: same camera, same shutter, same lens, pixel on pixel.

Its limit: Cycles draws the mesh it renders, which is triangles after every modifier. A quad shows its diagonal
and a subdivided surface shows its subdivided mesh.

### 3. `drivers/variant.py`

    python3 drivers/variant.py RUN NAME --view mesh [--style lines|solid|paper] [--accent A,B] [--blur off] [--dof keep]
                                            [--samples N] [--post auto|off|keep]
    python3 drivers/variant.py RUN NAME --set weather=clear [--set NAME=VALUE ...]
              both: [--frames A:B] [--shots S1,S2] [--res W H] [--look none] [--beside film|OTHER] [--layout pair|halves|wipe]
    python3 drivers/variant.py RUN NAME --beside film|OTHER [--layout ...] [--beside-width W]     (added to a variant that is there)
              to start it: [--submit] [--kind gpu4] [--minutes 120] [--pool POOL]
    python3 drivers/variant.py RUN NAME --plan ...     what would be built and rendered; nothing is written
    python3 drivers/variant.py RUN NAME --status       what is there and what is left

RUN is a scene run whose farm has rendered. `--frames A:B` counts the frames of the film from 1, both ends
included; `--shots` keeps whole shots. `--res` is another size of the same shape.

Nothing is written into the run's own folders. A variant is a small run of its own at `RUN/variants/NAME`, with
`drivers/variant.py` as its scheduler and its own pin (`release.sha256`). It holds:

| file | what |
|---|---|
| `ask.json` | what was asked, by whom |
| `plan.json` | what that means: shots, source files and digests, frames, the commands of the tasks, warnings |
| `q/ s/ tasks/ stage/ farm/` | the folders of a run; `farm/out/NNNN.png` are the frames with their receipts |
| `film/seq/`, `film/sound.wav`, `film/frames.json` | the frames in film order, the sound cut to them, which film frames they are |
| `sound/` | the variant's own mix (`ambience.wav`, `SOUND.json`, the tracks), when its settings change which tracks belong |
| `farm/exr/`, `farm/plain/`, `farm/look.json` | with the film's look: the scene-linear frames, the farm's own pictures, the record of the pass |
| `blocked.json` | the variant waits: why, and the ways on (`gate.py`) |
| `film_4k.mp4`, `film_1080.mp4` (or `film_<H>p.mp4`) | the masters, encoded and read back by `master.py` |
| `beside_<of>_<layout>.mp4`, `beside_<of>_<layout>_w<W>.mp4` | the side by side films (the second name for a width other than 1920) |
| `variant.json` | the record: what was made from what, digests, the checks, seconds per frame, GPU hours, notes |

**A view** (`--view mesh`) is made from the farm file of each shot (the file the film's frames were rendered
from): one code task a shot (`mk_<SID>`, one GPU) runs `meshview.py` in the sandbox with the film's folder
read-only. Its minutes are 25 and one more for every 40 frames the camera is compared over, and they count from
the moment a node starts it, not while it waits for one. The result is admitted only when its report says the
camera is the film's at every frame that is delivered, the source digest is the farm file's, the size and the
view are what was asked, and its check frames are neither black nor one tone.

**A setting** (`--set`) builds every shot again from the files its lock was built from (the seed of the lock
task), by the lock's own command with `--set` added and nothing else changed, and through the same finish when
the film's file was a finished one. Then `kit/samecam.py` compares the new file with the film's: the camera at
every frame that is delivered and at the moments of its exposure between frames (absolute tolerance 1e-6), with
its lens, sensor, shift, clipping and the picture's aspect, and every value the shot protects (`protect` of the
config, the contract and the fix or revision stage, as far as the scene scheduler itself keeps an entry;
`camera`, `shutter` and `focus` when nobody says otherwise), the frame range and the frame rate. A difference
fails the variant with the first differences in the message.

Nobody looks at a rebuilt shot before the farm, so it is admitted only as far as the film's own lock was. What
the film's build did and this one did not (the base, a region, a pass over the set, the shot's module) fails the
variant with the part and the reason the build gave (`build.py` reports such a failure and goes on, for an author
who then repairs it; a variant has none). Then everything the scene's own lock gate asks: the build report without
an error, the lock's check without errors, frames that are not black, a verdict on every technical rule, the data
rules; and every rule on the scene's data (`data_...`) that the film's lock passed must be passed again: one that
is gone or was not judged fails the variant. Any other rule the film's lock passed and this one fails
(`rules_lost`) is a note in `variant.json`. The record keeps the settings the build reported; a setting that was asked for and that no code of
a shot read is a note, and when that is true of every setting asked for in every shot the variant fails (see 1).
A variant at the film's own size is held to the scene's whole lock check as well (`evidence.lock` with the scene's
hand-over: the stills and, for a long take, its grid and its reel; the camera kind of the contract with its layer
or a pass after the farm; in a scene led by data the three data rules, the motion of the contract, and the
lock's own record of the data equal to the files it was built on and to the chosen version, file by file).
With `--res` the shot is built, timed and checked at the film's size, as the film's shots were, and
`samecam.py` saves it at the smaller size once it is the same shot; the file is saved again after the lock,
so the whole check above is not made for it.

**Data.** For a scene with `out/data` (`META.json` names its program):

- a setting that does not say `"data": true`: the shot is built on the film's own data files, and the data
  program is run with the setting in a copy of the lock's files without the data folder; both the files built on
  and the files the program wrote there must have the film's digests, file for file, or the variant fails (a
  program that ends well and writes nothing proves nothing: `wrote no data`). The files compared are everything
  that lies in `out/data` except `META.json` and `NOTES.md`: the two standard files and whatever a program wrote
  beside them. In a scene led by data the lock's files must still be the version the scene chose (every name of
  the stage record's `data.pin`);
- a setting that says `"data": true`: the task is given no data files; the program runs first and writes them
  anew in the task's own folder. The film's data is never written over. The record has both sets of digests.

The program is started as the data lane starts it (`variant.DATA_PY`: one thread, the kit on the path, the folder
above `out/` as the place), because the same bytes need the same start.

**Sound.** The sound under a variant is the scene's track cut to its frames. Where the scene's sound was
delivered as tracks (`RUN/sound/SOUND.json` with `tracks`, the sound package) and a track belongs to a value of a
setting (`when`), a variant built with another value gets its own mix: `soundcheck.remix(RUN/sound,
RUN/variants/NAME/sound, {setting: value})` sums the tracks that belong to the variant's values with the film's
own gains and limiter, and that mix is cut to the frames. The record says so (`film.sound.mixed`: the tracks, the
values, the digests of the scene's files it was made from, the word of the sound check on it). Where nothing can
be mixed the sound is the film's and `mixed.why` says why: no track belongs to a setting, the install has no
`kit/soundcheck.py`, or the mix failed (then `notes` says in capitals that the sound is the film's). In a scene
whose sound is made after the picture (config sound "follow") a variant is cut only under the published mix that
the film's check found in the film (or under none where the scene may be silent), a mix that failed is no
reason to take the film's sound (the variant stops), and each of its masters goes through the peak policy of the
scene (`master_peak`), as the film's do. The tracks
themselves are never made again: for a setting that changes the scene's data the mix is of the tracks made for
the film's data, and the record says that too.

**The film's look.** A scene whose film got a look after its farm (config `film_look`, `lanework/lookfarm.py`) hands that
look to its variants: the variant's own config carries the look as an object and every `film_look_*` key of the
scene, its farm writes the scene-linear frames and leaves the lens layer of the shot file out as the film's farm
did, and the same pass lays the same look on them before the variant's film is cut, with the grain and the gate
weave of the scene's own frames (the seed is the scene's). A mesh view goes through the same pass, so its lines
are bent by the film's lens and lie on the film. A pass that fails does not deliver frames without the look: the
variant waits (`blocked.json`), and the pass can be tried again. `--look none` asks for the farm's own picture,
and the plan and the record say that it differs from the film by the look. A scene whose own film did not get its
look gives none to its variants, and says so. Where a shot of the film is filmed by a small camera (`camera_kind`),
the pass after the farm is that camera: it sets its exposure by the picture it is given. A variant made with a
setting is filmed by it again; a mesh view is not, because the camera would meter the mesh and not the film, so
it keeps the farm's own picture as with `--look none`, and its plan says so (the camera's bent lens is in the render
itself and stays; a lens layer of `film_look` on top of it is then not on the mesh view).

**Side by side** (`--beside film`, or the name of another variant of the run): `pair` is both whole pictures
next to each other, `halves` the left half of one and the right half of the other, `wipe` a border that travels
across the frame and back in eight seconds. The film's picture is the frame the film showed (`film/seq`, with
what was printed on it). Each picture is 1920 wide, or the variant's width when that is less, unless
`--beside-width` says otherwise; another width is another file. Beside another variant the side by side waits
for that variant's film. The sound is there once. It is encoded with ffmpeg on a node; no GPU is needed for a `--beside` added later (`--kind cpu`).

**How it is rendered.** Any node that is given the folder makes it: the node's agent hosts the variant's
scheduler, runs its code tasks in the sandbox and renders its frames with the farm worker on every GPU it has.

- One batch job: `drivers/variant.py` prints the `sbatch` line and `--submit` runs it (`node/variant_job.sh`). `--kind` names
  a kind of node of `pool/supply.py` (`supply.KINDS`, read from `slurm.kinds` of the site file, `docs/SITE.md`); that
  kind gives the partitions, the resources and the most minutes. The default is `gpu4`: four GPUs and, as the
  site file's template writes it, 60 CPUs, 240 GB, the site's GPU partitions, at most 120 minutes.
  `--minutes` asks for less. A second job beside the first adds its GPUs; a `farm*` kind renders frames only and
  makes nothing alone.
- A pool: `--pool POOL` adds the folder to `POOL/runs.txt` and the pool's nodes make it between their other work.
- Frames per chunk: a chunk is about four minutes of one GPU, `clamp(round(240 / seconds per frame), 2, 24)`
  frames: 24 frames of a mesh view, 6 of a 40-second frame. There is no fixed number of frames per job: a job
  renders what its time allows.
- Preemption: submit the job again. Stages that are done are not repeated, but none is taken on trust: the files
  a recorded stage made must still be there with their digests, made from a scene that is still the scene; a
  frame that has its receipt is not rendered again (a picture that was written and has no receipt yet is); the
  queue of chunks is made in one step, so no frame is ever in two chunks; chunks a dead worker held go back into
  the queue; a code task lost with its node is asked again under a new name (`mk_S1r1`), twice at most.
- A frame that two GPUs refuse closes the farm and stops the variant with the reason; one refusal does not.
- The cost in `variant.json` (`farm.gpu_hours`) counts every frame that has a receipt, also one whose worker wrote
  no line of its own (`frames_without_record`).
- The job starts no model session: `node/variant_job.sh` sets `PILOT_FAKE=1`, and a variant asks for code tasks and
  frames only.

**What is refused before anything is written**: a run without a farm plan; a setting or value the contract does
not have; a scene that declares no settings; `--res` of another shape or with an odd side; a style or a number of
samples the view does not have; a shot taken over from a delivered scene (leave it out with `--shots`); a farm
file that is gone; a lock that was not started by `out/build.py`; data that is not the version the scene chose;
settings that change the data together with settings that must not; a second request under a name that was asked
for otherwise; `--beside film` for a run that cut no film; a job that could not do what is left.

**A variant belongs to the film it was made from.** `plan.json` keeps under `inputs` what of the scene the
variant stands on (the farm's files of its shots, the order of the film, the contract, the protections, the
chosen data, the look, the keys of the config it reads). When any of it changes, the variant is `stale`: it is
not continued, not handed out as done, and nothing stands beside it. `redo.py` takes `RUN/variants` into the
redo's folder with the farm and the film they were made from. A variant whose own files were exchanged is
`broken`. A scheduler that finds either, or a look pass that failed, stops and waits (`blocked.json`, with the
ways on; `gate.py RUN/variants/NAME --resume` after a repair) and does not fail. `--status` says `to be made`,
`done`, `failed: ...`, `stale: ...`, `waiting: ...` or `broken: ...`; a request for a variant that is none of the
first two ends with exit status 1 and starts nothing. A variant that failed stays failed: ask for it under
another name (there is no `--again`).

**A long take at 4K.** A mesh view of one shot of 960 frames at 3840 x 2160 is one `mk` task (the camera is read
at all 960 frames; 49 minutes at most from its start on a node) and 40 chunks of 24 frames. The chunks are
rendered by every GPU of every node that has the folder, so the time is the frames times the seconds a frame
takes, divided by the GPUs: measured on H100 at 64 samples with the
motion blur kept, the `mk` task took 13 s on its node, a frame 3.9 s to render (14 frames a minute for one GPU),
and two nodes of one GPU each on the same queue made 27 frames a minute, no frame twice. That is about 70
GPU-minutes for the take: about 18 minutes of rendering in one `gpu4` job (the default `--kind`), about 9 in a
`gpu8` job or in two `gpu4` jobs (`--submit` a second time: a second job beside the first adds its GPUs), after
about a minute for the start and the make. Plan with 25 minutes from the start of one `gpu4` job. A job that is
ended early leaves the receipts of its frames, and the next one goes on from them. (What was
run: the whole take over four jobs of one GPU each, at most two at a time, the first two ended from outside: 960
frames, none twice, 65 GPU-minutes of rendering, 26 to 27 frames a minute while two rendered, and the films
`film_4k.mp4` and `film_1080.mp4` cut in 1.1 minutes at the end. The figures for four and eight GPUs in one job
are computed from that, not run.)

A run that rendered only chosen frames (`farm_frames`) has no film and no moment of its sound that belongs to
those frames: its variants are made of the same frames, one after the other, silent, and say so in `warnings`.
When the install is not the one the scene was pinned with, the plan and the record say so (`same_install`):
the shots are then built by other programs than the film's.

Use even dimensions for both sides of `--res`. For scenes with data, request data-changing settings
separately from changes that must preserve the data. A setting requested at its default grants no exemption.
For a comparison with another variant, make that variant first. Use a single width for each layout and
counterpart. On a changed source run, make a fresh request under another name.

### 4. Variants a scene asks for itself

    "variants": [["mesh", "--view", "mesh", "--beside", "film"], "clear --set weather=clear --res 1920 1080"]

After `7-film` the scheduler makes each folder and adds it to `runs.txt` of the pool the scene runs in. An entry
that cannot be made is a line in the scene's log (`variant ... LEFT OUT: why`) and the others go on. The scene
has ended well before any of it and its records do not wait for the variants. A scene outside a pool gets the
`sbatch` line in its log.

### 5. What it does not do

- The sound program is not run again: a variant's own sound is another mix of the tracks the film has (see
  Sound). A setting whose value needs a track the scene never made has none, and a setting that changes the data
  keeps the tracks of the film's data.
- The look pass of a variant is one CPU task, as the film's is.
- A variant that failed is not made again under its name (no `--again`).
- A scene taken over from a delivered one (`adopt`) has no files to build its shots from.
- A finish that was made in more than one step after the lock is refused (`made in more steps than this program
  repeats`); a lock and one finish are repeated.
- The mesh view shows triangles (see above), and a material that hides its surface by nodes this program does
  not know is drawn as a surface: `clear`, `hide` and `solid` in SPEC name materials by hand.
