# onpicture: a label or a caption laid over a finished shot

**When.** Only on the shot whose contract carries `"info"`: the one thing the viewer must learn there that
the picture cannot say. One label or one caption usually carries it. The plain frames stay; viewers compare
the two versions blind, and the graphics stay only if they understand more (72:0 in the exploration) and do
not find that it fits the film less. Asked which frame merely looks better, they chose the plain one 135:9.

**How it is made.** Nothing is rendered again. `track` opens the saved shot file and computes, for every
frame, where your point lands in the picture and whether the camera can see it; `layout` places the words
and checks everything that can be checked without a picture; `paint` has a browser draw transparent pictures;
`print` lays them over the farm's frames into another folder; `verify` proves that nothing changed outside
the graphics. On a CPU node: tracking is a matter of seconds for a whole shot (it only moves the camera
through the frames), a 4K overlay frame takes about half a second to paint.

    P=~/blender/4.5/python/bin/python3.11; O=~/kit/onpicture/onpic.py
    $P $O track  src/S2.blend out/onpicture/S2.json out/onpicture/S2.track.json
    $P $O layout out/onpicture/S2.json out/onpicture/S2.track.json --facts ref/FACTS.md
    $P $O paint  out/onpicture/S2.json --frames 1,63
    $P $O all    out/onpicture/S2.json out/onpicture/S2.track.json --plates farm/out --base 2000 --out farm/out_gfx --facts ref/FACTS.md

The fields of the spec are listed at the top of `onpic.py`.

**The point.** An anchor is an object of the shot file and a point on it in the object's own space (or a
vertex): choose the thing the words name, and a point on its surface that the camera sees. The track tells
you, frame by frame, `visible`, `outside`, `hidden`, or `occluded by NAME`; glass that stands in front goes
into `"through"`. A label is shown only while its point is visible; if that leaves less than reading it needs,
`layout` refuses the cue. Choose another point or a caption.

**How long words stay.** Long enough to be read while the picture is looked at too: 12 frames to arrive, then
settled for two frames a character (spaces not counted) and never under 36 frames, 8 to leave. A place and a
date (25 characters) are settled for 50 frames; a comparison of two numbers with their units (50 characters)
for 100. `show` gives the frames; `layout` refuses words that are given less, so give a longer line more
frames or fewer words, and do not give every text the same time.

**The lens.** The farm's frames have been through the compositor, and the film look bends them there (the
archived films use distortions of -0.002 to -0.007: a point moves by up to about 13 px on a 4K frame). The
track follows that bend by itself: it finds the look's lens node (`FILM_lens_glass`, or the only lens
distortion node in use) and applies that node's own formula. Checked against rendered frames: 0.3 px behind a
lens seven times stronger than a film uses, where the unbent position was 7.6 px off; 0.2 px without a lens.
The unbent position is kept beside it (`pinhole`), and what was found is recorded under `"lens"`.
`"glass": false` in the spec switches the following off; a shot with several lens nodes stops the track
until you say so. Compare one painted frame with the delivered frame at the label's point all the same.

**Words.**
- Every text is a row of `"texts"` with its basis (`sourced` with the passage of `FACTS.md`, `derived` with
  the arithmetic, `plain`): the same check as for design sequences (`~/kit/graphic/facts.py`).
- Fonts are files with their licence text; capitals at least 36 px high on a 2160-line frame; everything
  inside the inner 90 % of the frame; words never over their own point or over other words. `layout` checks
  all of these and names the frame.
- Words stand still (`"follow": true` only for something that crosses the whole frame); the end of the line
  follows the point and stops a little short of it.
- Start from a light neutral ink and move the words to a quiet part of the picture before you think of a
  dark backing. Look at the first and the last frame of the cue over the preview frames: a place that is
  quiet at frame 20 may be the brightest thing in the picture at frame 100.

**After you.** The printed frames go to their own folder with a receipt each (digest of the plate, of the
overlay and of the layout); the farm's frames are not touched. `--soften 0.8` blurs the overlay by that many
pixels so that vector edges sit in a film frame (the exploration used 0.78 to 0.86 at 4K); the default is off.

**Not built:** grain under the graphics, counters that change value, and a second crop after the farm. If
the shot is reframed in the edit, track again.
