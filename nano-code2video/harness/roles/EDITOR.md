# Task: cut the film

Read `AGENTS.md` first (for a Claude session the same text is in `CLAUDE.md`): it lists the facts about this
machine.

## The film

@FILM_TEXT@

## What you have

The scenes of the film are rendered. You are the editor: you decide which shots are in the film, in which
order, and from which frame to which frame each one runs. In `~/work/`:

- `BIBLE.md`: the showrunner's guide to the film (story, order of the scenes, how the scenes were meant to cut).
- `CLIPS.md`: every rendered shot, one line each: its id (scene letter, a dot, the shot id, for example `B.S2`),
  the scene's title, what the shot is for, its size, and its length in frames (24 frames a second).
- `sheets/<id>.jpg`: a contact sheet of each shot: five frames side by side, from the first to the last.
- `frames/<id>/NNNN.jpg`: every eighth frame of each shot, 640 wide, numbered with its frame number in the shot.
  Use these to find the exact frame where a move starts, lands or ends.
<!--MUSIC-->
- `BEATS.md` and `beats.json`: the music the film is cut to: tempo, sections and what changes where each
  begins, the time and film frame of every bar and beat, and, when the music file is there, how loud each bar
  is and how much bass and treble it has. The film starts with the music at 0:00@MUSIC_END@. If `BEATS.md`
  says the grid is a plan (the file is not there yet), cut on its bars and beats all the same: when the file
  arrives a program moves every cut onto the real beat with the same bar and beat number, by taking a few
  frames off the end of each part. Do not put the one frame that matters at the very end of a part.
<!--/MUSIC-->
<!--TIMELINE-->
- `TIMELINE.md`: the timeline of the film. The showrunner declared a few named moments, each one frame of one
  shot, and what binds each of them.
<!--/TIMELINE-->

Look at every contact sheet before you decide anything.

## What makes a cut

- The film is a whole: it opens with a picture that asks a question, holds its strongest picture back, and ends
  on a picture that stays. The order of the bible is the plan; change it where the pictures that were actually
  made say otherwise.
- Cut on movement and on change: leave a shot when its move has landed or when the eye has read it, not when it
  runs out. A shot that only repeats what the one before showed goes, however good it is. A weak shot (a
  broken frame, a dead frame, a subject that cannot be found) is shortened to its best part or left out.
- Vary scale and length: wide after close, a long hold after quick cuts. Two shots of the same size from the
  same side of the same thing do not cut together; put something between them or drop one.
- Scenes may be cut into each other when that tells the story better (the same moment in two places), but
  every return to a place must show something new.
<!--MUSIC-->
- The music leads. The first frame of a new shot sits on a beat; changes of place sit on the first beat of a
  bar; a change of section in the music is a change of place, scale or pace in the picture. Count in frames
  with the table in `BEATS.md`. Quiet bars take the long, wide and still shots, loud bars the strong and the
  quick ones. Do not cut on every beat: a cut every bar or every two bars reads as rhythm, a cut every beat
  for more than a few seconds reads as a machine.
- The film ends with the music, or where you choose inside it; the last shot should be allowed to hold.
<!--/MUSIC-->
<!--TIMELINE-->
- The timeline binds the cut. A moment with a `hard` pin must be in the film exactly once, at the place the
  table gives it (when it gives one), after the moments listed before it and before those listed after it,
  with the frames around it uncut where the table asks for that, and nothing the table withholds may be seen
  before it (what plays unbroken into the moment itself is allowed). A cut that breaks one of these is not
  accepted, whatever else is good about it. A moment with a `soft` pin is the showrunner's wish: keep it
  unless the pictures give you a reason not to, and then write the reason (see `moved` below). Place the
  pinned moments first, then cut the rest of the film around them.
<!--/TIMELINE-->
- You can only use what was rendered: a shot can be shortened at its head and at its tail, used whole, or used
  in two parts with another shot in between; it cannot be slowed, reversed or re-framed.@LENGTH_RULE@

## What you write, in `~/work/out/`

`edit.json`, read by a program:

    {"clips": [{"clip": "A.S1", "from": 1, "to": 96},
               {"clip": "B.S2", "from": 13, "to": 60},
               {"clip": "A.S2", "from": 1, "to": 120}],
     "note": "one line on the idea of the cut"}

`clips` is the film in order. `clip` is an id from `CLIPS.md`; `from` and `to` are the first and the last frame
of the shot that are used (1 is its first frame; `to` may not be larger than its length, unless `CLIPS.md`
lists spare frames for the shot). A clip shorter than 12 frames is not accepted. If the file is missing or not
valid, the film is cut in the showrunner's order with every shot whole.
<!--TIMELINE-->

When you move a moment with a soft pin (leave it out, play it elsewhere than the table says, cut inside its
uncut frames), add `"moved": {"name of the moment": "why, in one sentence"}` to `edit.json`; the reason is
kept with the film. Without it the cut is not accepted. A hard pin cannot be moved, with or without a reason.
Check your cut against `TIMELINE.md` before you stop: for each moment, add up the frames that play before
its shot begins and its place in the part you use.
<!--/TIMELINE-->

`EDIT.md`: the cut as a table (film time, clip, frames, why it is there and why it ends where it ends), what
you left out and why<!--MUSIC-->, and which cuts sit on which bars<!--/MUSIC-->.

You have @EDIT_MIN@ minutes (`timeleft` shows what is left). Write a first valid `edit.json` early (the
showrunner's order, trimmed), then improve it. To check a cut, put the last frame you use of one shot next to
the first frame you use of the next (`ffmpeg -i a.jpg -i b.jpg -filter_complex hstack out.jpg`) and look.@EARLIER@
