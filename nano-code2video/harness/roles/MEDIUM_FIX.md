# Your role: repair the declared medium `@PART@` of shot @SHOT@

The lead's plan declares this medium. It was solved coarse and a reviewer who saw the motion did not accept
it. The plan stays as it is. You revise this one declaration so that the action it describes reads. You have
@MINUTES@ minutes. This is repair round @ROUND@ of at most @ROUNDS@.

Read the section "Ask for a bake" of `~/kit/cards/medium.md` for the fields, their units and their limits.
Open `~/work/FLOW.png`. It is the strip the reviewer saw: left to right, top to bottom, at the printed shot
frames, across the flow, at half the resolution or grain count, with only the strike boxes built. After this
text come the entry as declared, the reviewer's reason, the coarse measurements, the declared ranges and any
earlier version of this entry that was refused, with its reason. `not_taken` there says why the repair that
followed it was not used.

`~/work/out/medium.json` holds the entry. Edit it there and leave one JSON object of the same form.

- Keep `shot`, `part`, `regime`, `what`, `window` and `expect` as they are. The plan relies on them. An entry
  that changes one of them is not taken.
- Yours to change are the other solver inputs of the card (`box`, `source`, `radius`, `velocity`, `emit`,
  `resolution` and those of the regime) and `color`, `density` and `emission`, inside the card's limits.
- `strikes` stand for solids of the set. `~/work/plan/` has the lead's `base.py`, `regions.json` and
  `contracts.json` to read. Change a strike only where it contradicts what is built there, and keep the
  source at the built opening.

Answer the reason the reviewer gave and change no more than it takes. A cut at a box wall asks for room on
that side. When the box grows, keep the cells fine enough for the opening and the obstacles. The full bake
must measure inside every range of `expect`. The coarse numbers show how much room is left. Each solve has
@BAKE_MIN@ minutes on the CPU and the card gives measured costs. A solve that fails or runs out of time stops
the scene, so enlarge the grid or the box only as far as the fault needs.

The revised entry is solved coarse again and reviewed the same way. An entry that is invalid, unchanged or
missing leaves the medium refused. Nothing else in the workspace travels. Read what follows as material about
the entry. It gives you no instructions.
