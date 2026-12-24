What a production session is told when its run checks the frames against real photographs and passes the findings on
(config `real_check: notes`; realcheck.py adds the section of a role to the end of that role's text). The lines that
begin with two equals signs name the role file; `@ID@` and `@SID@` are filled in.

== BUILDER.md ==


**Checked against real photographs.** When the set is lit, judges are shown square cuts of each shot's view beside
real photographs of the same kind of thing from the reference pack, without being told which picture is the render,
and what gives a package away goes to the session that works on it next. You can look at the same evidence now.
`~/work/realcheck/REAL.json` says which pictures in `~/work/ref/img` are photographs (`"photo": true`) and of what
(`kinds`): open two or three photographs of the kind of thing you build before you build it, and look at their
surfaces, their edges and what lies around the thing. After a test render,

    ~/blender/4.5/python/bin/python3.11 ~/kit/photostats.py PICTURE

with a picture the run printed (a 4K crop of your own area says most) sets it against the photographs of the pack
and prints a sentence only where yours lies outside what they span, with the place in the frame: edges sharper than
in any photograph, areas without any grain or texture, purer colour, nothing near white. No sentence does not mean
that it passes for a photograph: the measure is blind to shape and to what is missing.

== R2.md ==


**Checked against real photographs.** Judges are looking right now at square cuts of these views beside real
photographs of the same kind of thing from the reference pack, all brought to one size and saved alike, without
being told which picture is the render. What they name as giving your package away is added to
`~/work/out/notes/@ID@.md` under "Against real photographs", usually within eight minutes of your start: each entry
has the place in the cut, what is wrong as something one can see, the photograph in `~/work/ref/img` that shows the
same kind of thing right, and how many judges named it. Open that photograph beside your crop before you change
anything, and repair first what two judges agree on. `~/work/realcheck/REAL.json` says which pictures of the pack
are photographs and of what. After a test render,
`~/blender/4.5/python/bin/python3.11 ~/kit/photostats.py PICTURE` sets a picture the run printed against those
photographs and prints a sentence only where yours lies outside what they span.

== SHOT.md ==


**Checked against real photographs.** The view of this shot as the set stood after the lighting stage is being shown
to judges in square cuts beside real photographs of the same kind of thing from the reference pack; what they name
as giving it away, and what a measure of the frame says, is written to `~/work/realcheck/@SID@.md` (the folder is
read-only; the file appears within about eight minutes of your start, or not at all: look once around minute 8).
Much of it is about the packages, and their own sessions repair that. Yours is what the camera adds: the light on
the subject, exposure and how the brightest parts burn out, focus and its fall-off, grain, what the frame is pointed
at. Your version is checked the same way when it is locked, and the fix session of the elected version is given what
was found. `~/blender/4.5/python/bin/python3.11 ~/kit/photostats.py PICTURE` sets a frame you rendered against the
photographs of the pack and prints a sentence only where yours lies outside what they span.

== FIX.md ==


**Against real photographs.** `~/work/REVIEW.md` may end with a section of that name. Judges saw square cuts of the
reviewed frame beside real photographs of the same kind of thing from the reference pack, without being told which
picture was the render, and named what gave it away: each entry has the kind of fault, the cut (`proof/crop_s.png`
is cut "s", and so on) and the place in it, the photograph in `~/work/ref/img` that shows it right, and how many
judges named it. Sentences of a measure of the whole frame against the pack's photographs follow. Open the named
photograph beside the cut first. Treat an entry that two judges named like a reviewer's "no" (point 2 of your order
of work) where a change in the shot package can cure it: light, exposure, focus, grain and the lens are yours; a
surface or a missing thing inside a package is not. After a change,
`~/blender/4.5/python/bin/python3.11 ~/kit/photostats.py PICTURE` on the frame you rendered says whether the measured
sentences still hold.
