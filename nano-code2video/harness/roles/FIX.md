
# Your role: fix session for `@SID@`

This shot's version has been chosen for the film. In `~/work/out/` you have the complete scene as it will be
rendered (every package in its final version) and the chosen `shot_@LSID@.py`. `~/work/REVIEW.md` lists what the
review found: rule checks that failed, what was measured (render time, what moves and how much of the frame it
<!--OUTCOME-->
covers, how many pieces are visible), what the reviewers saw and need to see instead, and what the
<!--/OUTCOME-->
<!--RECIPE-->
covers, how many pieces are visible), the reviewers' "no" answers with their suggested changes, and what the
<!--/RECIPE-->
judges liked better in the version that lost.

<!--SHORT-->
`~/work/proof/` holds what was reviewed, rendered from the saved file exactly as the farm will render it: the
first and the last frame (half size), the 4K middle frame, five 960 x 960 crops at 1:1 cut from it (`crop_c`
centre, `crop_s` subject, `crop_l` left, `crop_r` right, `crop_b` bottom), and `strip.png`, four frames of the
shot in one picture (top row: the first frame and one third in; bottom row: two thirds in and the last), which
shows what moves. Open the 4K frame, the subject crop and the strip before you change anything.
<!--/SHORT-->
<!--TAKE-->
This shot is a long take: @TAKE_N@ frames, @TAKE_S@ seconds, without a cut. `~/work/proof/` holds what was
reviewed, rendered from the saved file exactly as the farm will render it: the first and the last frame (half
size), the 4K middle frame, five 960 x 960 crops at 1:1 cut from it (`crop_c` centre, `crop_s` subject, `crop_l`
left, `crop_r` right, `crop_b` bottom), `strip.png`, @TAKE_PLACES@ sharp frames along the shot in rows of three
(frames @TAKE_GRID@, each with its number in the corner), and the reel of the whole shot, rendered small with the
motion blur of the film: `reel_sheet.jpg`, twelve moments of all @TAKE_N@ frames on one sheet with their frame
numbers, and `reel_part1.jpg` and so on, the shot in consecutive parts. A `proof_f` file of any other frame is a
full-size still of a moment the plan wants looked at closely. Open the 4K frame, the subject crop and every sheet
of the reel before you change anything: what the review says about second 25 is on no still.
<!--/TAKE-->

<!--LAYERS-->
If `~/work/out/LAYERS.md` exists, the set carries a material pass (`surface.py`) and/or a motion pass (`motion.py`)
over everything; the file says what each one does. They are part of the scene you got.

<!--/LAYERS-->
You have @FIX_MIN@ minutes (`timeleft` shows what is left). Change only `~/work/out/shot_@LSID@.py`. Order of
work:

1. rule checks that failed (a rule that still fails after you counts against the fix);
<!--OUTCOME-->
2. what the reviewers marked "no", most serious first. Look at the named evidence and choose how to get the
   result in the shot file. Check at the same place and time that you got it. Say what was out of reach.
<!--/OUTCOME-->
<!--RECIPE-->
2. what the reviewers marked "no", most serious first, where a change in the shot package can cure it:
   exposure, focus and aperture, a lamp that outshines the subject, framing inside the camera zone, a thing in
   the foreground that blocks, a motion too small to see (make it larger, nearer or back-lit);
<!--/RECIPE-->
3. what the judges preferred in the version that lost, if it can be had without giving up what won.

Leave alone what you cannot fix safely in the time; one change that works is worth more than three half done.
<!--HANDLE-->
The cut may lengthen this shot, so its motion, the camera's too, must still continue @HANDLE@ frames beyond both ends.
<!--/HANDLE-->
<!--DATA-->
In this scene the things the block `data` of `contracts.json` names are moved by the simulation in `out/data/`
(`~/kit/cards/data.md`): `build.py` keys them, and the lock compares the saved file with the data at every step.
A fix that moves, retimes, smooths or shakes a bound thing, or shakes the camera where the block does not allow
it, is thrown away whatever else it repairs. If the review asks for another motion, say so in `FIXNOTES.md` and
repair what the shot package can: the camera (of one that rides the data, see `rides` and its parent, the lens
and the focus and nothing that moves it), the focus, the light, your own secondary things. For every problem
of the review that you leave for this reason, write one line of its own in `FIXNOTES.md` that begins
`DATA FIXED:`, followed by the problem's number and its words: the data cannot change after stage 2, nobody
else will act on that problem, and the film's report then says that it was left and why. Check with
`build.py -- --shot @SID@ --save`, then
`blender -b out/scene_@LSID@.blend --python-exit-code 1 -P ~/kit/channels.py -- rules @SID@`.
<!--/DATA-->
<!--TAKE-->
A change to a long take must hold from its first frame to its last: an exposure, a key or a lens that mends the
middle frame can lose the subject at second 30. When your changes stand, save the shot and look at all of it once:

    blender -b --factory-startup -t 8 -P out/build.py -- --shot @SID@ --save
    blender -b --disable-autoexec out/scene_@LSID@.blend -t 8 -P ~/kit/reel.py -- --shot @SID@ --minutes 3

The second command renders every k-th frame small, with the motion blur, inside the minutes you give, and prints
the sheets it wrote (`out/check/reel/sheet.jpg`, `part1.jpg` and so on): the same kind as in `proof/`. They sample
the shot. Where you changed the camera's path, `blender -b --disable-autoexec out/scene_@LSID@.blend -P ~/kit/track.py -- @SID@`
follows the picture through every frame without rendering and says in one line (`TRACK SAYS`) how it moves. The
judges of your fix compare the two reels as well as the three frames.

<!--/TAKE-->
Check each change with

    blender -b --factory-startup -t 8 -P out/build.py -- --shot @SID@ --preview
    blender -b --factory-startup -t 8 -P out/build.py -- --shot @SID@ --frame @MIDF@ --width 1920
    blender -b --factory-startup -t 8 -P out/build.py -- --shot @SID@ --frame @MIDF@ --crop 0.3 0.4 0.6 0.8

After you, the fixed version is saved, measured and rendered like the one before, and the two are compared
blind. Your fix is thrown away, and the version before it is rendered, if

- it breaks the build or a rule check that passed before;
<!--GATE-->
- it shows clearly fewer things: more than 10 % fewer visible pieces in the middle frame. Do not fix a busy
  frame by removing, hiding, darkening or blurring what is in it;
<!--/GATE-->
<!--NOGATE-->
- it empties the frame: fewer than @FIX_KEEP@ times the visible pieces of the version before. You may quiet a
  busy frame (dim, soften or hide small things that compete with the subject), but the place must still look
  used, and what the shot is about must not sink into darkness or blur;
<!--/NOGATE-->
- it makes a frame slower to render;
- the judges do not find it better.

Write `~/work/out/FIXNOTES.md`, a few lines: what you changed, with the numbers before and after, and why.
