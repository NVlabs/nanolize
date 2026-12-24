# People by size, visible detail and action

**Before committing to a shot**, try the largest view and the whole performance. Give
`px` as full standing height at the depth of the pelvis, in a frame 2160 lines high.
Scale by 2160 divided by your image height. Count the whole stature even for a crouch
or a crop. List in `visible` what must read. Give the exact action in
`~/assets/mocap/actions.json` (descriptions in README.md), or `operate` for seated work.

    ~/blender/4.5/python/bin/python3.11 ~/kit/people/routing.py '{"px":490,"visible":["cloth","hands"],"action":"wave_a","pose":{"R":"open"}}' 96

The last argument is the number of shot frames at 24 fps. Read the reason and limits.
An outside result calls for a different angle, action, layout or licensed asset and a new
check. Tell the lead what is missing. Never substitute a frozen actor or a hand built of rods.

| What has to read | Choice and limits |
|---|---|
| Outline, `[]`, 40–250 px | Existing people rig, mitt hands. See `~/kit/people/CARD.md` for this rig. |
| 251–600 px, or at least 40 px with `cloth`, `skin`, `hands` or a choice of dress or build | Dressed adult on the same rig. Skin on head, neck and hands only. One male base, fixed hair and face, two outfits. Use a side or back view. Static incidental hands. Cloth bends with the bones. No free folds, bare limbs, contact grips or independent finger work. |
| Seated reach, including a close view over the shoulder | `operate` with gloves, side or back only. Standing scale at least 40 px, up to 3700 from behind and 10700 from the side. Test the layout below. |
| `face`, `fingers`, a bare hand as subject (`action: hand`), or a higher demand | Outside. The closeup hand has yet to pass its own review. No stack has an acting face. |

The crowd band comes from its card. 600 is the largest scale tried on the dressed body
in stills and short strips. It is a working ceiling. The seated sizes are the frame
coverage tried on the stand in `operate/look.py`, rounded down. They say how close the
lens got. Demand the evidence below at *your* size.

## Place a captured person

With `people` on, give each person a role in the `people` block of `contracts.json`.
The dressed rig also needs `assets`. Keep one author responsible for appearance,
motion, props and contact. For example, the block could be

    {"ground":0, "roles":[
      {"id":"guide","shots":["S1"],"spots":[[2,1,130]],
       "figure":{"px":490,"visible":["cloth","hands"],"action":"wave_a",
                 "height":1.72,"build":-0.2,"wear":"shirt","pose":{"R":"open"}}},
      {"id":"walker","paths":[[[-8,5],[6,5]]],
       "figure":{"px":150,"visible":[],"action":"walk_a"}}]}

One spot (XY and optional heading in degrees from −Y towards +X) or one path for a
cycle. Metres, level floor. Spots and headings refer to the start of the recording.
A one-shot may begin at a later clip frame `at` (1 by default). Allow for the cut's
handles at both ends. Give each person a different performance. Check the travel,
floor and props yourself. A sitting recording needs a seat at the recorded pelvis,
a carried load must be supplied and attached. Keep such contacts out of detail.

In Blender after setting this shot's frame range, set and lamps, replace your cast
when you set up each shot. For a block in `contract["people"]` use

    import sys
    sys.path.insert(0, "/home/c2v/kit/people")
    import people, figures
    ids = {r["id"] for r in contract["people"]["roles"]}
    figures.remove([a for a in people.people_of() if a.get("people_role") in ids])
    people.add(contract["people"], shot=sid)

Give dressed actors height in metres (1.45–2.05, default 1.76), build from −1 to 1
(default 0), shirt or jacket with trousers, optional `tint` (linear RGB multiplier)
and `tone` (skin sRGB), channels 0–1. Each hand can be relaxed, open or point.
The hands reuse the closeup mesh under the cuffs. Creases stay with the cloth. See `~/kit/people/hm08/SOURCE.md`
for proportions, measured flexions and CC0 sources. Keep the motion credit and
release check in `~/assets/mocap/LICENCE.md`. A film with separate rights can
supply performances, wardrobe or a face rig under its own licence. Keep restricted
models and data out of the shared kit.

For a revision put one role id and its figure fields in the note's one-line hint.
For example, `people: {"id":"guide","action":"wave_a","px":490,"visible":["hands"]}`.
The same id inherits the delivered role's look unless you change it. Give only that role
and its plan in the shot's literal `PEOPLE` block. Keep other actors in place.

## Test seated work

With `operator_kit`, try the same question with this request, then put it under
the responsible package id in `contracts.json`'s `figures`. Keep the shot target too.
A target calling for the operator kit (`body`, `hand` or `contact` with a word such
as gloved or clothed in `what`, see `operate/kit.json`) needs a matching package
prefix in `part`, for instance `BB_hand` and `"figures":{"BB":{...}}`. For a
captured person use `PEOPLE_guide_00` for role `guide` instead. On revision keep
the shared layout. Try any new camera scale with the same question first.
One example in metres from the seat reference point (+X right, +Y forward, +Z up)

    {"px":1230,"action":"operate","visible":["hands","cloth"],"view":"side",
     "layout":{"side":"R","statures":[1.6,1.8],
       "holds":[{"name":"first","center":[0.08,0.41,0.38],"radius":0.03},
                {"name":"next","center":[0.38,0.41,0.38],"radius":0.03},"first"],
       "obstacles":[{"name":"shelf","min":[0,0.3,0.1],"max":[0.5,0.6,0.25]}]}}

Use the actual ordered holds, nearby solids and at least two distinct adult statures.
Read the samples. One mean-proportioned arm and glove are tested at each stature,
including clearance through transfers. No inference between heights or about the
other arm, cloth, moving parts or final meshes. See `~/kit/operate/feasible.py` for
bar and rim shapes. Build and check against the actual meshes with
`~/kit/operate/README.md`, including every transfer.

## Review in the saved shot

Use `~/kit/people/people.py check` with `--out out/people.json` on the saved file.
The per-person `motion` rows flag joints, time with a raised elbow, velocity jumps
and planted sole travel. See `~/kit/people/measure.py` for ranges and recordings.
Inspect flagged frames and unobserved items. The size check uses evaluated skinned
mesh bounds on each shot frame. It cannot see occlusion. Sole markers cannot see
shoe deformation. Inspect both handles separately if the cut uses them.

Apply **[the figure review](../people/REVIEW.md)** at `~/kit/people/REVIEW.md` to
a native crop at maximum size and a consecutive strip through the event, then play it.
Check only the promised visible items. Send close hand and acting face requests back to planning.
In shuffled standing controls at both 159–203 and 394–493 px, readers passed 4/4
photo readings, 0/4 planted faults, 0/4 crowd and 4/4 dressed (3/4 in an earlier
reading before adding creases). Two readers of one model, repeated subjects, stills only.
The card advises. No score accepts a shot.
