# Can this person carry the shot?

Use this card for a second look. It reports, and cannot pass or stop a shot.
Review only the agreed subject, action and visible detail. For each promised
item write **pass**, **fail** with the place and frame, or **unseen** with why.
An unseen item calls for another view. Do not count a hidden digit as missing.
Give one result for the still and one for the action. Each fails for any
visible fault on its list, passes only if every promised item passes and is
unseen otherwise. Keep the answers even when the numbers all look good.

## Standing form

* **Shape**. Do the lengths and thicknesses of the head, trunk, arms and legs
  agree? Trace the visible limbs. Is one missing, fused, repeated or stretched?
* **Pose**. Do the joints bend where they should? Are the elbows and wrists
  plausible for the task, or held at an awkward angle without a cause?
* **Support**. Follow the weight down to the ground. Are the soles planted
  where the ground and their shadows put them, or floating or buried?
* **Dress**. Do sleeves, cuffs and trouser legs wrap and fold where the body
  bends? Look for stiff tubes, gaps, skin breaking through and clothing painted
  onto the person.

## Visible detail and action

* **Hands**. Trace finger order and bends, the shorter thumb, fleshy base and
  web, nails on the backs and pads on the fronts. Do the pads close on the
  object? Does the cuff stay on the wrist? A closed grip can hide fingers.
* **Head**. Check how ears, jaw, neck and collar join. If a face must read,
  check both eyes for a common gaze and the mouth for a matching expression.
  An unsupported view goes back to planning.
* **Weight**. Does the pelvis settle on the seat? Does a knee take the load
  as the other foot leaves? Follow each planted sole relative to the floor.
  Does the weight move before the load or do they both jump?
* **Action**. Describe the action and its order before reading the intended
  timing. Can you tell who starts it, who responds and when? Watch the
  approach, hold and release for a gap, a crossing, a grip that slips, a
  joint that snaps, a frozen ending or identical gestures in a group.

## Evidence

Use the intended camera and light in the assembled shot. Look at the whole
frame, then a 1:1 crop at the greatest size and at each important event.
Include the support, anything being touched and a fixed landmark. Take a
strip of consecutive frames through each event in the **same box**. Play
the whole action at speed with the film's shutter and finish. Sharp stills
help with form. A strip alone cannot settle timing through a whole shot.

Reuse full-size PNGs if available, or render a short interval from the saved
shot. For example, for frames 30 through 36 of a 3840 by 2160 shot, run in
Blender's Python from the work folder. Give your paths, event frame and
box (left, top, right, bottom in pixels from the top left).

    import sys
    sys.path.insert(0, '/home/c2v/kit/people')
    import review
    images = {f: 'out/preview/S2_f%03d.png' % f for f in range(30, 37)}
    review.proof('read', images, 32, (3840, 2160), (1150, 830, 1680, 1550))

Open `read/event.png` and `read/strip.png` at full size. `read/view.json`
records the frames, paths, size and box. Use a fresh folder per view.
The helper checks sizes and frame coverage. Confirm the camera, frame labels,
look and subject yourself. Any missing required evidence leaves that item
unseen unless a visible fault already fails it.

## Controls

For a fresh reading, fix the promised items first. Mix unlabeled photographs
of the action and renders with a known fault among the renders under review
at the same projected size. Use a real sequence for motion. Keep the key
away from readers until each has answered. Count a planted fault as detected
only when the right item fails. With one answer dictionary per reader,
including an empty one for a missing reader, use for example

    cases = {'a': ('far', 'photo'), 'b': ('far', 'bad', 'support'), 'c': ('far', 'render')}
    print(review.tally(cases, [{'a': {'support': 'pass'}, 'b': {'support': 'fail'}}], ['support']))

The pass rate is passes divided by passes plus failures. Keep the unseen
count beside it. If all readings are unseen the rate is `None`.

Two subagents of one model independently read shuffled standing stills for
**shape, pose, support and dress**. Each cell counts readings of two cases
by two readers. No unseen replies. The same cases recur at the other size.
Heights are projected pixels at 2160 lines. The first column gives the
two render heights, the next the approximate photo heights.

| Renders | Photos | Photos passed | Planted faults passed | Intended faults found | Crowd passed | Dressed passed |
|---|---|---|---|---|---|---|
| 159, 162 | 177, 203 | 4/4 | 0/4 | 4/4 | 0/4 | 4/4 |
| 394, 402 | 430, 493 | 4/4 | 0/4 | 4/4 | 0/4 | 4/4 |

Same camera, light and clip for both bodies. The new body wore a jacket
on `stand_a` from behind and a shirt on `stand_b` from the front, frame 34.
The front view and larger size deliberately stress the crowd kit beyond
its intended use. Both readers caught floating feet and a stretched arm
planted on the dressed body. On the crowd figures both readers saw
rigid clothing and, from the front, sharply bent wrists.

These are repeated views. Before adding fixed cloth creases we got 3/4
dressed passes at each size. One reader saw stiff jeans from behind at
both sizes. We then rendered the changed body and shuffled the cases
again for the same readers. The table gives this last reading alone.
The readers had also seen the reference photographs by F. Claudel and
Jim Lesurf with the same faults planted on the crowd figures. Photo and render were easy to tell apart. Use these
few stills to choose what to try. Motion, hands, faces and the rest of
the size range have no such readings. There is no calibrated gate.
