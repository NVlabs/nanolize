# Experimental options: what the real runs of this round showed

**None of these is switched on by `production.json`, by `minimal.json` or by a default of the tree.** Every key
below is off unless a config names it, and this release changed no default, also where the advice says a default
should change: that is a decision for a later release, after the checks named in the last column.

The evidence is 17 real runs (real model sessions, frames rendered on GPUs, from brief to film) of four briefs,
each one take of 10 seconds at 960 x 540: a watch movement, a robot arm, a seated figure, steam. Each key was on
in some of them, with a run of the same brief without it beside.

How to read it. A run with a switch on and a run with it off differ by more than the switch: two runs of the
same brief with the same config were judged 85 : 15 against each other. One pair of films therefore proves no
gain in picture quality for any switch, and none is claimed here. What holds is what a switch did inside a run:
the sessions it started, the minutes it took, the findings it raised and what became of them.

| Key | What it adds | What the real runs showed | Advice |
|---|---|---|---|
| `hard_versions` | a package the lead marks hard is made in 2 to 6 independent versions; a blind pair vote picks one | two briefs, 3 hard packages x 3 versions each: 17 of 18 versions usable; in 4 of 6 packages the vote chose another version than the one a run without the key would have used; every vote had an identical pair as control, all answered as ties; no wall time added (the versions are made side by side); 10 to 20 % more tokens of the author model | the one switch whose value shows inside a single run. Recommended to turn on; a candidate for a default |
| `lock_queue` | the renders of a lock are shared with idle farm workers; the chosen shots are rendered while the fixes run | locks 3.9 to 4.0 minutes down to 1.4 to 2.9 (watch), 8 to 11 down to 4.8 to 5.7 (robot arm); the farm's frames were done before the farm stage began; no side effect seen | recommended to turn on; a candidate for a default once it is measured on a heavy scene (in the figure scene two locks took 36 to 39 minutes on one GPU, which is where it should pay most; not measured there) |
| `owner_rounds` | a finding of the review goes back to the author of the package that caused it | both times the whole round was thrown away, 16 to 18 minutes each: once by the rule that one finding which cannot be verified voids the round (two repairs that had worked went with it), once at the seam with `compose` (that fault is repaired in this tree) | leave off until a round keeps its verified repairs one by one |
| `compose` | what must hold between parts is declared and measured on the assembled scene | 10 declared relations, none violated; 829 findings inside packages, all judged "meant so" and none routed to a package author; 19 minutes longer because its measuring tasks were put on a small CPU node | leave off until its tasks are placed by cores and its findings reach the authors |
| `frame_tiles` | one reader goes over the whole frame tile by tile at delivery size | two runs: 4 findings and 1 finding, each answered by the fix author; one seat, 58 s, 0.22 dollars, not on the critical path | may be turned on |
| `outcome_notes` | checklists ask for the outcome a viewer must see, not the recipe | both times the checklist came back empty: 7 questions, 0 notes, against 14 questions and 8 to 9 notes without the key | **do not turn on** as it is: it replaces the checklist instead of adding to it |
| `asset_scout` | matched library items are shown to every builder | two runs: 51 items offered, 1 used; the match is by keyword | not recommended as it is |
| `asset_supply` | one live request for a library item per builder | two runs: 10 requests, 9 answered with an item, 7 of them in the film | may be turned on (needs `assets` and the library) |
| `texture_check`, `texel_check` | repeated patterns and texture scale are measured in the set views | no finding; at 960 x 540 every surface is seen smaller than its texture | no conclusion; to be looked at on a 4K scene |
| `sim_cands: 2` with `motion_review` | two simulations, ranked on drafts before one is chosen | both times the one a run without the keys would have used was chosen; the second cost 13 to 14 session minutes and 5 to 6 dollars | no evidence of a gain; leave off |
| `time_preview_min` | each shot version gets a preview that is read for flicker and timing | no finding before delivery in two runs; 6 to 7 minutes more on the critical path; what it found on the farm's frames came after delivery and went nowhere | leave off until its findings have somewhere to go |
| `figure_kit` | a human figure is planned by its size on screen | two pairs of runs: the film without it was judged the more real both times (80 : 20 and 92 : 8); runs of the same config differ about as much, so this does not show harm, and nothing shows a gain. The skeleton, the grasp solver and the contact measures come from `operator_kit`, not from this key | leave off |
| `medium`, `medium_repairs` | gas, smoke, dust and liquid as baked media; a refused medium is revised | the repair worked as designed (a scene that failed without it was delivered with one round of 11 minutes that changed three numbers). The film with the lane lost its one blind comparison 19 : 81 against the film without (one pair, and the delivered versions were not equal); the lead stage grew from 12 to 55 minutes, about 16 of them bakes placed on a small node and 12 the repair | leave `medium` off; if it is on, never without `medium_repairs` (2 by default in this tree) |
| `photo_floor`, `sound_library`, `asset_ledger`, `profile`, `accept_off` | see their guides in `docs/` | not used in a real run of this round: tests and dry starts only | – |

What the same runs showed that no switch changes, and that sets the time of a one-shot scene: five author
sessions follow each other (lead, the slowest builder and the integrator, the shot, the fix, the late sound),
75 to 80 minutes together, and each lock renders on a single GPU. `lock_queue` is the only switch above that
shortens either.

To try one: copy `production.json`, add the key, and compare inside the run (the records under `RUN/stage/` and
`RUN/findings.json` say what the switch did), not film against film. To compare films, plan three or four runs
per side.
