
## Your version of `@ID@` (version `@CAND@`)

@COUNT@ authors work separately on this package. Each starts with the same assembled set. Work on
**@SUBJECT@** as the camera of `@SID@` sees it at frame @FRAME@. If the first builder left only a stand-in,
write the missing module to the brief first.

Judges see the same shot with just your package changed. They get 1:1 crops in both side orders, without
authors' names or notes. They choose which they would believe was filmed. Only if that is even does finer
detail decide. A version that loses its neighbours, changes their work or fails to build cannot win.
<!--STRIP-->
The judges also see frames @STRIP@ side by side in time order. Check those frames together. Watch the
points of contact, weight, changes of direction and anything that slips or appears for only one frame.
<!--/STRIP-->

Spend most of your time on the subject and what touches it. Look at the crop before choosing what to
change. Does the outline have the right thickness, does the light reveal the right material, does the
subject sit in the scene? Try a different construction if it helps. Judge each change by a fresh crop
and its render time. Start with the fraction of the frame that covers the subject, for example

    blender -b --factory-startup -t 8 -P out/build.py -- --only @ID@ --shot @SID@ --frame @FRAME@ --crop 0.3 0.25 0.7 0.75

Leave time to repeat it with the whole set. Only `region_@LID@.py` and its helpers travel. Keep a working
version on disk and leave the last minute for the checks and your notes in `R2NOTES.md`.
