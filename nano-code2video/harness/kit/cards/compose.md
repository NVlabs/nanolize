# compose.md: what must hold when the parts come together

Build to the action. Try the reach and the path before placing the parts for good. Keep their exact
object names and the full motion. If a neighbour makes the action impossible, say which part would have
to move. Hiding it from the camera, limiting the data or turning off a check leaves the conflict open.

## Declare it

In `contracts.json`, beside `shots`, the lead can put this block. Here the clamp has hard faces modelled
coincident when closed. Its pad can travel along the guide by the length of one slot.

    "compose": {
      "relations": [
        {"id":"grip", "shot":"S1", "window":[3,8], "kind":"touch",
         "a":"ARM_pad", "b":"JIG_work", "move_by":[["ARM","shot"],[]],
         "gap_mm":0, "depth_mm":0, "source":"coincident hard faces in the blockout"},
        {"id":"release", "shot":"S1", "event":"the stop lifts", "kind":"clear",
         "a":"ARM_pad", "b":"JIG_stop", "move_by":[["ARM","shot"],["JIG"]],
         "gap_mm":2, "source":"room for the 2 mm spacer in the drawing"},
        {"id":"guide", "shot":"S1", "window":[1,9], "kind":"slide",
         "a":"ARM_pad", "b":"ARM_rail", "move_by":[["ARM","shot"],["ARM"]],
         "gap_mm":0, "depth_mm":0, "slide_mm":10, "vertices":[0,4],
         "source":"flush hard guide with 10 mm of travel in the slot"}
      ],
      "fatal":["lost_contact","dropped"]
    }

The three lists `relations`, `layout` and `fatal` default to empty. Give each relation a unique id and
the exact names of two separate objects. `window` includes both endpoints, starting at frame 1 of the
shot. Instead, `event` names the unique `what` of an event on that shot and checks its one frame.
`move_by` gives a list for a and one for b. Each names the packages or passes allowed to change that
part's placement between versions. Use [] for a fixed side. Pass names are `base`, `integration`, `look`,
`cams`, `surface`, `motion`, `shot`, `fix` and `finish`. Tell the builders which contact faces to keep separate.
In round two the prefix of the part identifies its package. Only a selected package can exercise that
permission. The measurement sees the combined result and cannot trace a write across package boundaries.
The check compares world transforms on each frame in the window. It reports the largest movement of
a current vertex from that placement change, including rotation. A change in shape alone can break a
contact but does not change the placement.

- `touch` limits the largest gap and depth. `clear` requires at least the stated gap and forbids a crossing.
- `slide` adds a bound on relative travel over a window of at least two frames.
  Give one zero-based evaluated vertex index on each part.
  Track matching material points near the join, on meshes that keep their vertex order. The measure is
  the change of their relative vector from the first frame of the window, in the turning frame of b.
  It includes motion normal to the surface. A changing topology makes this test unobserved.
- All limits are in millimetres. State in `source` which measurement, reference or design constraint
  gives each number. A tolerance is never inferred from a candidate or from this example.

## Measure it

Save the shot, then from `~/work` try the same check the scheduler runs. For a nine-frame shot use

    blender -b --factory-startup --disable-autoexec -t 8 --python-exit-code 1 -P ~/kit/compose_scan.py -- S1 1 9 out/scene_s1.blend

Append the path to a previous saved file to check for new or deeper crossings as well. Look in
`out/check/compose.json` at the rows for the frames involved. The check uses the evaluated surfaces at
integer frames, including instances, in world metres. It does not see subframes, shader displacement,
volumes, or the difference between viewport and render tessellation. A small convex solid has a separating
distance. On a general mesh, depth is the largest witnessed cut or sampled intrusion. It can miss a cut
or understate the depth, particularly at seams or in a mesh with holes. A sheet has no inside. The
numerical band `epsilon_mm` allows for Blender's single precision in the world transform. Look at the
join in motion as well.

The first assembly establishes a baseline. For every later merge, the check visits the parts whose
evaluated geometry or world placement changed and their neighbours with overlapping bounds. An old
overlap is allowed to stay at its old depth. A new crossing or an increase beyond numerical precision
is a finding. It stays in the comparisons until a measurement shows it has gone back to the original
depth or less. `nearest` keeps the smallest gap among the non-crossing neighbours that met the
bounds test, with that pair's earlier reading. A smaller positive gap alone is allowed.
A declared join is measured even when neither part changed or the parts are far apart.
Its absolute limits still apply when the baseline already fails them.

For a copy made by an instancer, look up the name in `fingerprints` in the check file. It includes
the instancer, the pattern and Blender's persistent id. An ambiguous name or a missing part is
`unobserved`. If a revision adds frames, the previous version provides no comparison on them.
The join limits still apply. A revision cannot shorten the shot through a declared window.

## Report it

A module can keep a partial result and tell the build exactly what it could not do. For example

    from compose_warn import warn
    warn('dropped', 'No room to turn the latch.', where='JIG_stop', frames=[3,5], amount=2, unit='mm')

The build records the calling package. Read `warnings` and `warning_count` in
`out/preview/build_report.json`. Never substitute a print, a private timeout or a disabled refusal.
Try the strict solve first and record any unresolved conflict, even if the module still builds.
For the `operate` kit, `~/kit/operate/README_compose.md` says how. Read it in place of that kit's `README.md`.

In a session, write unresolved issues in `out/LIMITS.md`, one line per issue. Use `LIMIT`, a kind in
lower case with digits or underscores, the shot or *, the inclusive first-last frames or *, then your
reason and what would need to change. For example

    LIMIT clearance S1 3-5 JIG_stop would have to move 2 mm to let the latch turn.
    LIMIT dropped * * The return spring was left out.

The scheduler reads these lines independently of the build. The contract can make a kind fatal for
the lock. Include `unobserved` in `fatal` if an incomplete comparison must also stop it. A session
line from a selected contributor stays with the assembly, even if a later round edits that package.
Report a fault that can be retested by the build in the module that detects it. Warnings from the
current build are checked again at lock. Measured kinds include `new_crossing`, `deeper_crossing`, `lost_contact`, `clearance`,
`penetration`, `slide`, `moved` and `unobserved`. Kits also report `dropped`, `operate_beyond`,
`operate_slip`, `operate_check`, `scatter`, `fitout`, `panels`, `wear`, `sim`, `wet` and `sky`.

## Layout

Lead, before fixing the layout, try every chain or operator that changes holds. Use your blockout's
actual numbers. In `contracts.json`, `compose.layout` is a list, one entry per moving end. For a clamp
that shifts its grip between two pins, one entry could be

    {"owner": "ARM", "kit": "closeup", "width_m": 0.04,
     "source": "base.py dimensions, including the full width of the moving jaw",
     "reach": {"root_m": [0, 0, 0], "links_m": [0.3, 0.2]},
     "holds": ["JIG_left", "JIG_right"],
     "parts_m": {"JIG_left": [-0.1, 0.3, 0, 0.01], "JIG_right": [0.1, 0.3, 0, 0.01],
                 "JIG_stop": [0, 0.2, 0, 0.03]}}

Use one frame of reference, metres. `parts_m` gives a ball `[x, y, z, radius]` for each hold and
each nearby obstruction. `holds` names the balls in travel order. Leave at least `width_m` between
the surfaces of a hold and any other ball. A ball of that diameter must also clear all third parts
on the straight way from one hold centre to the next. The probe tests reach at the holds.

- `closeup` tests the range of a chain with freely turning joints from its root to each hold centre.
- Only if offered, `operate` uses its own arm solver. Give all points in the seat frame, and in place
  of the chain's `reach` give `{"side":"R", "stature_m":1.72, "wrists_m":{"JIG_left":[...],
  "JIG_right":[...]}}` with the wrist's planned xyz at each hold. Use the same `seed` and `recline_deg`
  as the builder if different from the kit's defaults. Check the pose and grip separately.

Run `~/blender/4.5/python/bin/python3.11 ~/kit/compose_feasible.py out/contracts.json out/regions.json`.
Move the parts and try again. If a conflict must stay, add `"high_risk": "why and how to test it"` to
that entry. The scheduler checks again before builders start. A conflict without this answer sends the
plan back. With it, the owning package gets the measured shortfall and your reason in its brief.
These tests see only the proxies you list. Keep the relations on the actual moving parts.
