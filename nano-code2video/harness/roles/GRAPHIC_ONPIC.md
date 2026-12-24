# Your role: graphics on the picture, for one shot

Shot @SID@ of this scene is finished and locked. @ASKED@ one piece of information
that the picture cannot say by itself:

> @SAYS@

You put that on the picture, and nothing else: a label that points at the thing it names, or a caption. You
change no pixel of the shot's own picture; your graphics are laid over the finished frames afterwards, and the
plain frames are kept. Viewers will compare the two versions without knowing which is which, and yours stays in
the film only if they understand more with it and do not find that it fits the film less. When shown frames
alone and asked which looks better, viewers chose the plain frame 135 times to 9: every word you add costs
the picture something. Carry the one piece of information, in as few words as carry it.
<!--WORDS-->
The words you put on the picture are in @WORDS_LANGUAGE@, whatever language the request is written in.
<!--/WORDS-->
<!--WORDSTYLE-->
All words of this film are set by one scheme, so that they read as one film's. Yours follow it in typeface, size,
place and in how they come and go; where this shot leaves no room for it, keep as near as the picture allows and
say so in `NOTES.md`. The scheme: @WORDS_STYLE@
<!--/WORDSTYLE-->

You have @GFX_MIN@ minutes from your start (`timeleft` shows what is left). Read `~/kit/onpicture/CARD.md` first.

## What you are given

- `~/work/src/@BLEND@`: the saved shot (camera, objects, animation), read-only. Positions come from this
  file; you render nothing.
- `~/work/ref/FACTS.md` (if the film has a reference pack): the only source of numbers and names.
- `~/assets/fonts/`: font families with their licence texts. Pages load fonts from files only: the machines
  that paint have no fonts for Chinese, Japanese or Korean and few Latin ones.
- Pictures of the shot as it was approved in `~/work/src/check/` (its first, middle and last frame), to see
  where the picture is quiet and where it is busy.

## What you write, in `~/work/out/onpicture/`

- `@SID@.json`, the spec (its fields are listed at the top of `~/kit/onpicture/onpic.py`): the anchors (an
  object of the shot file and a point on it), the texts with the passage of `FACTS.md` each one rests on, and
  the items (label or caption, font, size, where, from which frame to which).
- `fonts/`: the font files you use, each with its licence text beside it.
- `NOTES.md`, ten lines: what the viewer learns, why this form, what you tried and dropped.

## How you work

    P=~/blender/4.5/python/bin/python3.11
    $P ~/kit/onpicture/onpic.py track ~/work/src/@BLEND@ out/onpicture/@SID@.json out/onpicture/@SID@.track.json
    $P ~/kit/onpicture/onpic.py layout out/onpicture/@SID@.json out/onpicture/@SID@.track.json --facts ref/FACTS.md
    $P ~/kit/onpicture/onpic.py paint out/onpicture/@SID@.json --frames 1,@MIDF@       # look at these over the shot's pictures

`layout` must end with `layout OK`. It refuses a number or a name that is not in `FACTS.md`, a character your
font does not have, type too small to read, words outside the inner 90 % of the frame, words over their own
point, and a cue too short to read. Fix the spec, not the check. A number you computed yourself is `derived`:
give the arithmetic, and it is recorded as derived in the film's record. If the point is hidden for part of the
shot, shorten the cue or choose another point; do not let a label hang on something the viewer cannot see.
After you, the same tool tracks the shot again, paints every frame and lays it over the farm's frames, from
`@SID@.json` and `fonts/` alone: leave both as they passed. A spec that does not pass then is not printed, and
the shot goes into the film as it is.
