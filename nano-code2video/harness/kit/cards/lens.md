# lens.md: what a real lens and camera add, what it costs, and what the judges punish

**What happened last time.** In two of three shots one version had opened the aperture wide (f/1 in the medium
shot). It won "the better film frame" 4 to 2 and 5 to 1 on whole frames, and lost "more things" 0 to 10 and
"finer detail" 0 to 10 and 1 to 9: the background, with everything the builders had made, was blur. This time
the rule is the other way round: a version that clearly shows more things and finer detail wins before mood is
asked. Blur, darkness and softness that hide the set lose the shot. A lens should make the frame read as
photographed, not empty it.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import filmlook      # read its header and docstrings

1. **Depth of field.** Checked floors: not wider than f/2.8 in a wide shot, f/2.0 in a medium shot, f/1.8 in a
   close shot. Real lenses for these sizes are used well above the floor: `filmlook.dof(camera, 'wide')` keeps
   the f-stop in a real range (wide f/4 to f/11, medium f/2.8 to f/8, close f/4 to f/11) and returns the f-stop
   and the sharp zone in metres at the present focus distance. Know the sharp zone before you choose. With a
   blur circle of 0.024 mm on the 36 mm sensor (2.5 pixels at 4K), for lens f mm, f-stop N, focus distance s:
   - far subjects: everything from half the hyperfocal distance H = f x f / (N x 0.024) mm is sharp. 28 mm at
     f/4: H = 8.2 m; focused there, the frame is sharp from 4.1 m to the horizon;
   - near subjects: the zone is about 2 x N x 0.024 x s x s / (f x f). 35 mm at f/2.8 focused at 3 m: 1.0 m.
     50 mm at f/4 focused at 0.5 m: 19 mm; at f/8: 38 mm. A bowl is 150 mm across: a close shot needs f/8 to
     f/11, or more distance, and the focus on the nearest important surface, not on the centre of the object.
   Set the focus by distance or by an empty at the subject (`dof.focus_object`), and check it on a 1:1 crop of
   the subject: sharpness is judged there, not on the reduced frame. A wide view with strong blur reads as a
   miniature. Measured in a blind test on the last film (8 votes a pair): stopping the wide and medium shots
   down from f/1.65 and f/1.8 to f/4 and f/2.8 won "finer detail" 6 to 1 and 8 to 0 and lost "more like a
   photograph" 2 to 6 and 0 to 8. Both pulls are real: stay inside the floors, keep the subject and what is
   near it sharp, and let only the far background go soft.
2. **The move.** Slow and motivated: over 120 frames a push of 0.2 to 0.6 m in a wide shot, 0.1 to 0.3 m in a
   medium one, a few centimetres or a slow focus shift in a close one. A move that starts and stops inside the
   shot (Bezier keys) reads as a demonstration; a shot cut from a longer move has constant speed: set the keys'
   interpolation to `LINEAR`. Stay inside `camera_zone`, keep `subject` in frame, and keep the focal length
   within 30 % of `lens_mm`; real primes are 24, 28, 35, 50, 85 mm.
3. **A hand, or a tripod that is not perfectly still.** A camera that is mathematically still is another mark of
   a render. One pixel of a 4K frame is 0.0094 / f radians (0.00027 at 35 mm):
   `craft.sway(cam, 'rotation_euler', 0, amplitude=.0015, frames_per_swing=35, seed=1)` and the same with index
   2 and another seed give a drift of about 5 pixels: a heavy tripod. 0.004 is a held camera; more is a fault.
   If the camera aims through a Track To constraint, sway its location by 2 to 4 mm instead.
4. **Motion blur.** `filmlook.motion_blur(scene)` opens the shutter for half the frame interval (180 degrees), as
   film does. It is what makes drops, insects, fans and a moving camera look filmed; without it anything that
   moves more than about 20 pixels per frame strobes. Measured on the three shots of the last film: 0.3 to
   2.5 s more per 4K frame (1 to 2 %). Its gain shows in motion only: on a single frame it makes whatever
   moves softer. So the stills you and the judges see (your previews, the lock's proofs) are rendered without
   it, and the film with it: the shutter is fixed when your shot is locked (the contract's `shutter` if it
   names one, else what your file sets, else half the frame interval) and is not changed afterwards.
5. **Lens and stock.** `filmlook.lens(scene)` adds, in the compositor, just before the output: grain (0.05 of the
   pixel's brightness: seen at 100 %, not on the whole frame; different on every frame), halation (a red-orange
   glow around lamps and bright reflections), colour fringes towards the corners and a slight barrel
   distortion; softness and vignette are off by default (pass `vignette=0.22` if the look has none of its own).
   Under 1 s per 4K frame, on the CPU. It is the one render-side step that won on every shot of the last film in
   a blind test against the frame as delivered: "more like a photograph" 8 to 0 and "the better film frame"
   8 to 0 on the wide, the medium and the close shot. It lost "finer detail" 0 to 8: grain covers pixel-level
   detail, so stay at or under the defaults. The 1.5 pixel softness lost "finer detail" 8 to 0 against the
   same layer without it and won nothing: leave it off, and never use softness to hide noise. It belongs in
   `look.py`, once, so that all shots share one camera; calling it again replaces what it made. Halation only
   shows where something is brighter than white: give lamp cores an emission well above 1.
   `filmlook.standard(scene, size)` is the set that test supports, in one call: motion blur and this layer.
6. **Grade.** `filmlook.grade(scene)`: a contrast curve nearer to a camera's own and saturation 0.88. Not a
   default. Blind, against the high-contrast frame as delivered, it won "more like a photograph" 6 to 2, 8 to 0
   and 7 to 1 and lost "the better film frame" 0 to 8 on all three shots. Use it only if the look reads as a
   saturated two-colour picture, and then put both versions side by side on whole frames before you keep it.
7. **Sampling by shot size.** `filmlook.quality(scene, 'close')` (or `'wide'`, `'medium'`) sets light paths,
   noise threshold and denoising for the shot size: more glossy and transmission bounces where the camera looks
   through liquid, glass and steam. Call it in the shot package. Leave the sample count and the time limit
   alone: the lock step sets the time limit to the shot's budget. More samples helped only the close shot of
   the last film: the wide and medium shots had finished all their samples inside the budget (88 and 65 s), the
   close shot was cut off at 299 of 2,048; rendered out (227 s) it won "finer detail" 5 to 2. If your close
   shot is noisy at its budget, make the liquid, the glass or the steam cheaper; do not blur it.

**What a frame costs** (H100, 3840 x 2160, the last film's set): 0.41 to 0.53 s per sample plus 5 s; a budget of
80 to 150 s buys about 170 to 300 samples. Out-of-focus highlights, glass, liquids and volumes are where the
noise stays longest, so a wide aperture is paid twice: fewer things, and more noise in the blur.

**Check before you hand in**: a 1:1 crop of the subject (sharp over its whole depth?), a 1:1 crop of the
background (can things still be told apart?), frames 1 and 120 (does the move read, does the subject stay in
frame?), and the seconds of a 1920-wide frame with and without each effect you added.
