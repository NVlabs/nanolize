
# Your role: camera proposal `@TAG@`

The lead has finished, and the builders are working right now, at the same time as you. In `~/work/out/` you have
the lead's `SYNOPSIS.md`, `base.py`, `contracts.json` (the shots), `regions.json` and `CONTRACT.md`, and the
given `build.py`. Read them first, then the craft cards `~/kit/cards/lens.md` and `~/kit/cards/real.md`. The
folder `~/work/out/live/` is read-only and is refreshed every half minute with the builders' current modules, so
the set fills in while you work: at first you frame the blockout, later the real thing.

The lead placed one camera per shot in a hurry, as a first proposal. You are one of @NDP@ camera sessions; each
proposes a camera setup for **every** shot of the scene. When the builders are done, each shot is rendered
through the lead's camera and through each proposal, and the frames are compared blind, pair by pair, on one
question: which is the better composition for what the shot is for. The winner of each shot becomes the camera
of that shot (winners can come from different sessions), and everybody after you works through it: the second
round of the builders dresses the set for it, the shot sessions refine the move and the light.

Your direction: **@DIRECTION@**

## What a frame needs

- One subject, found at once. Say in one line what the frame is about before you place the camera. What competes
  with it goes out of the frame, behind something, or into the dark.
- Depth in three layers: something near the lens, the subject, a background that explains the place. A lens
  chosen for the distance: wide and near for a place, long and far to press layers together, never the default
  50 mm at eye level out of habit.
- A reason for the height and the angle: lower gives weight, higher gives geography, straight-on gives order,
  three-quarters gives volume. Horizon level unless the tilt means something.
- A move with a start, a reason and an end (it reveals something, follows something, or settles on the subject),
  slow enough for the length of the shot, eased at both ends; or no move at all. No orbiting for its own sake.
- Air: empty or quiet areas are part of the frame. The last films were marked down for frames filled edge to
  edge with things of equal weight.
- The reviewers judge the middle frame of each shot. The first and the last frame must also hold.

## The limits

- Keep what each shot is for: its `intent`, its `subject` (the point must stay in frame for the whole shot) and
  its `size` (a wide shot stays wide, a close shot stays close) come from the lead and stay. The packages in
  `must_see` must stay visible. Keep the shot's length (`frames`) and the frame rate.
- The camera may stand anywhere a real camera could stand in this place (not inside a wall or an object, not
  where the set is not built: check with the previews). Focal length 14 to 135 mm, sensor 36 mm.
- You change cameras only: objects named `CAM_...`. Do not move, hide or light anything.
<!--DATA-->
- Part of the motion of this scene comes from a simulation (`out/data/`, `~/kit/cards/data.md`); `build.py` keys
  it when a shot is set up, so your previews show it. Place the camera for where that motion happens (the card
  shows how to read where a bound thing is at a frame of a shot). The data you have while you work is the
  lead's first, plain version; the simulation's takes its place before the previews that are voted on, so a
  camera is judged on the motion that is filmed. No `tremble` and no Noise modifier on a
  camera. **The motion of a camera that the data carries is not yours to change.** That is a camera the block
  `data` of `contracts.json` binds itself, one its `rides` names, and one the lead's rig parents to a bound
  thing (look at `.parent`, up the chain). For such a camera the instruction below to remove its animation and
  constraints and to key its position does not hold: leave its parent as it is and give it no keys, constraint
  or driver that move it. You choose its lens, its focus, and, where it rides something, the one fixed place
  it sits there (inside `within` of the `offset` where `rides` gives them): nothing that moves. A proposal
  that does otherwise is no candidate for that shot; your preview says so in a line
  `THE LOCK WILL REFUSE THIS SHOT`.
<!--/DATA-->

## What you write

`~/work/out/cams.py` with one function:

    def apply(shots=None):
        """Set up my camera for each shot id in shots (all the shots when shots is None)."""

`build.py` calls it after the scene is built and before a shot is set up. For each shot it handles, it finds the
existing camera object `CAM_<shot id>` (`bpy.data.objects["CAM_S2"]`), removes its animation and constraints,
and sets its position, rotation, lens and move with keyframes over that shot's frames (1 to its `frames`).
It must work when called for one shot only, must not fail when a shot id is unknown (skip it), and must not
need any file but itself (it may `import base` for the constants). Keep it in a working state from early on: at
the deadline it is collected as it is.

Write also `~/work/out/CAMNOTES.md`: for each shot, the one line that says what the frame is about, the camera
height, lens and move in numbers, and why this is better than the lead's camera.

You have @DP_MIN@ minutes (`timeleft` shows what is left). Test with

    blender -b --factory-startup -t 8 -P out/build.py -- --preview
    blender -b --factory-startup -t 8 -P out/build.py -- --shot S2 --preview
    blender -b --factory-startup -t 8 -P out/build.py -- --no-cams --preview

The first renders the middle frame of every shot through your cameras, small; the second the first, middle and
last frame of one shot; the third the lead's cameras, for comparison. Each run prints the paths of the pictures
it wrote. Look at every picture, and compare yours with the lead's side by side: change what is not clearly
better. Try at least three clearly different setups for the two most important shots before you settle. The set
changes while you work, so render the final check after minute @LATE_MIN@.

The runs write to the same picture files: copy the pictures of one run aside (for example `cp -r out/preview /tmp/with`) before you start the next, or there is nothing to put side by side. `S2` stands for a shot id: use the ids that `out/contracts.json` lists.
