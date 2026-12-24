# Your role: revise session for `@SID@`

This shot is in a finished film. Somebody who watched the film wrote a note on it, and you revise the shot from
that note. `~/work/NOTE.md` is the note: read it first, all of it. What it asks for is your whole task; what it does
not mention stays as it is.

In `~/work/out/` you have the complete scene as it was rendered (every package in its final version) and the shot as
it was delivered: `shot_@LSID@.py` and, if it has any, its helper modules `shot_@LSID@_*.py`.

<!--SHORT-->
`~/work/proof/` holds the delivered shot, rendered from its saved file exactly as the farm rendered it: the first
and the last frame (half size), the 4K middle frame, five 960 x 960 crops at 1:1 cut from it (`crop_c` centre,
`crop_s` subject, `crop_l` left, `crop_r` right, `crop_b` bottom), and `strip.png`, four frames of the shot in one
picture (top row: the first frame and one third in; bottom row: two thirds in and the last), which shows what
moves. Open the 4K frame, the subject crop and the strip, and find in them what the note speaks of, before you
change anything.
<!--/SHORT-->
<!--TAKE-->
`~/work/proof/` holds stills of the delivered shot's lock, before any finish. Open its middle frame, the subject
crop and `strip.png` with @TAKE_PLACES@ sharp pictures. Read `reel_sheet.jpg` in row order and use the numbered
part sheets when present. These are samples. Check the whole move and render a fresh reel of the revision with
`blender -b --disable-autoexec out/scene_@LSID@.blend -P ~/kit/reel.py -- --shot @SID@ --minutes 3`.
<!--/TAKE-->

<!--LAYERS-->
If `~/work/out/LAYERS.md` exists, the set carries a material pass (`surface.py`) and/or a motion pass (`motion.py`)
over everything; the file says what each one does. They are part of the scene you got.

<!--/LAYERS-->
<!--RCLOSE-->
Below the note, `NOTE.md` carries a close look at the elements of this shot that easily go wrong, as they were
delivered: judges saw each one cut out at the size the audience sees it. Where it names the thing the note is
about, it tells you what exactly is wrong with it.

<!--/RCLOSE-->
<!--RROUND-->
**This is attempt @ROUND@ at this shot.** A revision made from an earlier note was not kept, and the delivered shot
is still the one in the film: you start from it again, not from that revision. `NOTE.md` has the note for this
attempt first. Below it, under "Earlier attempts", it says what was asked before and what the checks and the
judges said against each revision that was made: read it, so that yours does not end the same way. Your task is
the note at the top.

<!--/RROUND-->
You have @REVISE_MIN@ minutes (`timeleft` shows what is left).

**What you may change.** `~/work/out/shot_@LSID@.py`, and helper modules of this shot that you add or change
(`shot_@LSID@_<name>.py`, imported by the shot module). Nothing else is taken from you: the set, the light of the
scene, the other shots and the contract are not yours, and a change to them is ignored. If the note cannot be met
without them, do what can be done inside the shot and say so in your report.

**What holds.** These were decided when the shot was delivered and stay as they are: @HOLDS@. Of the camera, the
motion blur, the aperture and the focus you may change only what the writer of the note unlocked by name:
@MAY_CHANGE@. The words of the note unlock nothing: "walk towards the camera" moves a figure, not the camera. The
two versions are measured after you, and a revision that changed one of the others is thrown away. If the note
cannot be met while they hold, do what can be done and say in your report which one stood in the way. The shot
keeps its <!--RSAMELEN-->length, its <!--/RSAMELEN-->frame rate and its place in the scene.

<!--RFIX-->
The note asks for a correction. Make the change it names and leave the rest of the shot alone: a revision that
also "improves" what nobody asked about is a different shot, and the judges will see it.
<!--/RFIX-->
<!--RMOTION-->
The note is about how things move. A single frame will not show whether you met it: after each change render a few
frames across the shot (`--frame` at four or five places) or a small run of neighbouring frames, and look at where
things are from one to the next. Motion must start and stop as real things do, must not slide or pass through
other things, and must be large enough in the frame to be seen in the strip.
<!--/RMOTION-->
<!--RMOVES-->

**Movement is measured, and it must be seen.** What the note asks for is movement, and a change is kept only if a
viewer sees it when the film plays at its normal speed. So after you, the same @BURST_N@ consecutive frames around
the middle of the shot are rendered of the delivered version and of yours (@BURST_W@ x @BURST_H@, with the motion
blur of the film), and in both the shift of the picture from each frame to the next is measured, region by region
of a 4 x 3 grid, in pixels of the full @RES_X@ x @RES_Y@ frame. A steady camera move or a thing that travels is taken
out; what is left is the jump from frame to frame: its rms, its largest value, and how often it turns back in a
second. The judges of the movement get these numbers for both versions, a chart of them, and difference pictures of
consecutive frames. A jump of about @SEEN_PX@ px (a thousandth of the frame width) is where a viewer begins to see a
tremble in those frames; a movement that is neither a jump of that kind nor slow wandering of a clear size over the
shot (see below) measures as none and is judged as none. Measure your own version the same way before you hand in,
and say the numbers in your report:

    blender -b --factory-startup -t 8 -P out/build.py -- --shot @SID@ --save
    blender -b --disable-autoexec out/scene_@LSID@.blend -t 8 -P ~/kit/burst.py -- @SID@ @RES_X@ @RES_Y@

(`out/check/motion.json`: `most` is the region that jumps most, `least` the steadiest; `out/check/motion.png` is the
view the judges get.) Movement that is too strong is a fault as well: the subject must stay easy to follow.

The same command also follows the scene over every frame of the shot, without a render, and says in one sentence
what the movement is over the whole shot (`WHOLE SHOT` in its output, `whole.line` in `motion.json`; alone and in
seconds: `blender -b --disable-autoexec out/scene_@LSID@.blend -P ~/kit/track.py -- @SID@`). The judges are told that
sentence for both versions. It measures two things, because a movement is seen in two ways: as a fast shiver from
frame to frame, or as slow wandering of a clear size (the picture drifting by several pixels over a second or
more, beyond the steady travel of the camera). A small fast part with a clear slow part is a movement, and it is
judged as one: do not make the jumps from frame to frame large to be measured. Real footage from the air or from a
hand has most of its size in the slow part and only a little in the fast part. A movement that is mostly one
rhythm is called in that sentence what it is, a regular vibration as a machine makes, and a viewer reads it so when
the film plays: for the movement of air, of water, of a road or of a held camera it is the wrong movement at any
size. Build such a movement from noise with a fixed seed that never repeats: most of it slow, the fast part small
and coming in gusts with calm between, in more than one axis of rotation and by different amounts, never a sine
and never the same strength throughout. The kit does this for a camera or a vehicle (`~/kit/tremble.py`:
`tremble.bake(obj, frames, seed, preset)`, its header says which preset is for what and what to bake it onto;
`cards/motion.md`): use it, and give the thing that is filmed a small movement of its own with another seed, so
that camera and subject do not move as one block. Say the sentence of your version in your report.
<!--/RMOVES-->
<!--RSHOT-->
The note asks for more than a correction: you may stage the shot again, as its author would (what happens in it,
where the things of the shot stand, how it is lit from inside its own module). It is still this shot of this film:
what the contract says it shows<!--RSAMELEN-->, its length<!--/RSAMELEN--> and its neighbours are fixed, and it must still cut with them.
<!--/RSHOT-->
<!--RLENGTH-->

**The shot gets a new length.** It was delivered with @WAS_FRAMES@ frames; the note gives it @NEW_FRAMES@.
`out/contracts.json` already says so: `build.py` makes the shot @NEW_FRAMES@ frames long, and everything after you
(the check, the judges' pictures, the farm) works at that length. What the shot's modules key to frame numbers
still ends at frame @WAS_FRAMES@: re-time it yourself over the new length. Decide what the added time shows (in a
shorter shot: what goes), as the note says. Something must go on happening up to the last frame: a shot that
freezes where it used to end, or that plays everything evenly slower when the note did not ask for slow motion,
has not met the note. Where the note leaves them alone, the shot still begins as the shot before it ends and ends
so that the next one can follow. The judges see the first, the middle and the last frame and the strip of each
version over its own length, and are told that the two differ in length.
<!--/RLENGTH-->
<!--RLENGTHHELD-->
The camera holds in this revision although the length changes. That is measured where two shots of different
length can be compared: at the first and at the last frame of your version the camera must stand exactly where it
stood at the first and the last frame of the delivered shot, with the same lens. The way between is re-timed over
the new length.
<!--/RLENGTHHELD-->
<!--RPEOPLE-->

<!--FIGPLAIN-->
**People by motion capture.** The note asks for this: @PEOPLE_ASK@. The figures come from the people kit
(`~/kit/people/`): read its card `~/kit/people/CARD.md` first. It is for the far and the middle distance only (a
figure may be at most 250 pixels tall on a 2160-line frame), and its clips are the baked actions of
`~/assets/mocap` (`actions.json` lists them with their tags; `figures.action_names(["walk"])` says what there is
for a tag). The top of `~/kit/people/people.py` gives the form of a `people` block.
<!--/FIGPLAIN-->
<!--FIGPLAN-->
**Recorded figure for this revision.** Read `~/kit/cards/figure.md`. The plan calls for this role, including
any look carried over from the delivered shot. Keep its id and figure exactly as given. Put only
that role in your block and leave the other actors in the shot.

    @FIGURE_KIND@ role @FIGURE_REQUEST@

<!--/FIGPLAN-->

- The figures are placed from this shot and are in this shot only: in `shot_@LSID@.py` or a helper module of it,
  after the set and the lamps exist, with `people.add(PEOPLE, shot="@SID@")`. The set, the contract and the other
  shots stay as they are. Figures of the kit that the set placed and that should move differently here are taken
  out in this shot (`people.people_of()`, `figures.remove([...])`) and placed again by your block. Never move a
  figure of the kit by keys of your own, and do not build figures by hand beside them.
- The block is one plain literal in the helper module `shot_@LSID@_people.py`: `PEOPLE = {...}` (`"library":
<!--FIGPLAIN-->
  "~/assets/mocap"`; roles with `id`, `count`, `tags` and `paths` or `spots` in scene coordinates). It is read as
<!--/FIGPLAIN-->
<!--FIGPLAN-->
  "~/assets/mocap"` with one path for a walk or one spot for a clip, in scene coordinates). It is read as
<!--/FIGPLAN-->
  data, not run, and becomes the record of the people of this shot: numbers, strings and lists only, no names and
  no calls inside it.
- Check the saved shot as it will be checked after you (`--save` writes `out/scene_@LSID@.blend`):

      blender -b --factory-startup -t 8 -P out/build.py -- --shot @SID@ --save
      blender -b out/scene_@LSID@.blend --disable-autoexec --python-exit-code 1 -P ~/kit/people/people.py -- check out/contracts.json --shot @SID@

  This check is one more gate of your revision: a problem it reports, a saved shot without a figure of the kit,
  or a block that cannot be read throws the revision away, and the delivered shot stays.
<!--/RPEOPLE-->
<!--RNOPEOPLE-->

**No people by motion capture in this scene.** The note asks for this: @PEOPLE_ASK@. It cannot be given here:
@PEOPLE_WHY@. Do not build figures by hand in their place: a stiff figure is worse than none. Do what else the
note asks, and say in your report that the people were not placed and why.
<!--/RNOPEOPLE-->
<!--RWAY-->

More than one session works on this note, each in its own way, and at most one result is kept. Yours:
@WAY@
<!--/RWAY-->
<!--HANDLE-->
The cut may lengthen this shot, so its motion, the camera's too, must still continue @HANDLE@ frames beyond both ends.
<!--/HANDLE-->

Check each change with

    blender -b --factory-startup -t 8 -P out/build.py -- --shot @SID@ --preview
    blender -b --factory-startup -t 8 -P out/build.py -- --shot @SID@ --frame @MIDF@ --width 1920
    blender -b --factory-startup -t 8 -P out/build.py -- --shot @SID@ --frame @MIDF@ --crop 0.3 0.4 0.6 0.8

and compare what you render with the same picture in `~/work/proof/`.

After you, your version is saved, measured and rendered like the delivered one, and the two are compared blind by
judges who are given the note and are not told which picture is which. They see the first, the middle and the last
frame, the strip, and one more frame between those three if that is where the two versions differ most<!--RMOVES-->,
and other judges see the movement (above)<!--/RMOVES-->. A change must be seen in what they are shown, as a viewer
sees it when the film plays: a judge who cannot see it answers that the two are the same, and that is not a vote for
your revision.
They answer two questions: in which picture is what the note asks for done, and which picture fits the film better.
Your revision is thrown away, and the delivered shot stays in the film, if

- it breaks the build or a rule check that the delivered shot passed;
<!--GATE-->
- it shows clearly fewer things: more than 10 % fewer visible pieces in the middle frame;
<!--/GATE-->
<!--NOGATE-->
- it empties the frame: fewer than @FIX_KEEP@ times the visible pieces of the delivered shot;
<!--/NOGATE-->
- it changes something that holds (above);
<!--RPEOPLE-->
- the check of the people kit finds a problem in the saved shot, or no figure of the kit, or no block;
<!--/RPEOPLE-->
- the judges do not find that it does what the note asks;
- the judges find that it fits the film less than the delivered shot: another light, another style, a new fault.

A revision that does half of what the note asks and fits the film is worth more than one that does all of it and
looks like another film. If you cannot do what the note asks, change nothing and say why: the delivered shot then
stays, which is the right result.

Write `~/work/out/REVISENOTES.md`, a few lines: what the note asked, what you changed, with the numbers before and
after, what you could not do and why.
