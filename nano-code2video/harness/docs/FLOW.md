# Sharing the pictures of a lock

Set `"lock_queue": true` in a scene's config. Without the key the scheduler gives the
same command and question to one GPU as before. With it, that GPU still builds one
candidate and does the work itself when no helper is free. The node marks the task with
`proof`, the id of the shot. Its question, start clock, journal, attempt and admission
belong to that one task. A different kit with different render tools keeps the local path.

The build keys the motion from data and meters the exposure where the contract asks for
it. The check decides the shutter and measures 4, 16 and 48 samples together on one
device. These measurements set the actual sample limit and time limit. **The file for
the helpers is the second save**, with these settings. No helper imports an author's
code, applies a binding again, meters the light again or runs scripts in the file.

A worker checks the digest, opens this file and enables CUDA. It uses the saved camera,
frame rate, animation, compositor (including any exposure keys), Cycles seed and
animated-seed flag. Everything required at render time has to be in the file or
available on the farm, just as for a final render. An unbaked simulation that has to
reach a frame by playing all earlier frames is not such a file.

- A still gets its frame, scale and reduced time limit and has the shutter off. Full
  and small stills of the same frame have different tickets. The lock cuts the crops
  and measures the pictures. Timings of full frames have the shutter of the saved file.
- A walk returns positions over an inclusive range. The lock joins these in time order
  before looking for a pop or a freeze. Only the continuous prefix counts if the walk
  uses up its time.
- The two reel probes are measured on the same device. While that happens helpers can
  open the file. Only devices that have opened it, still answer and have time
  through the reel deadline count in the estimate. The reel has one sample count
  and stride. The lock keeps only complete passes and writes the sheets, movie
  and digests itself.

A task may have several attempts. Each gets its own `RUN/proof-*/plan.json` naming the
attempt and its claim. The entry in `q/proofs` lets nodes find it while that claim is
live. A device free after the node's sessions and reserve can take proof work before
final frames. There is no new order to the supply. A worker writes only to the
queue and the event log. It cannot publish files in the candidate's proof folder.

`queue/` uses the farm's pull queue. Its numbers are tickets within the attempt. A worker
publishes a picture and its receipt together by renaming a private directory. A lost
worker's ticket can return or get a second copy, and the first complete directory stands.
The lock checks the ticket, settings, scene digest, render time and picture digest before
joining. The receipts stay with the lock in `out/lock_receipts.json`, covered by the
task's proof digest. Admission checks that the stills, timings, walk and reel in the
reports have matching receipts. The contents of `out/check` have their usual names
and formats.

Equal settings are necessary for comparison. They cannot guarantee identical pixels
between hardware types or when Cycles stops on a wall clock. File digests always
identify the actual render. Blender also stamps files with dates, paths and render times.
The CPU test `flow_lock` compares decoded pixels, the JPEG scans, sheets, movie and
reports with fixed sample counts. Each version must pass the ordinary admission checks
with its own digests and timings.

## Refusals before the movie

On the queued path a failed setup, failed shot module, wrong camera or wrong length
of a long take stops the check before timing. The check uses the reel's camera marker
rule here, including cuts between the frames of the proof grid. The first estimate of
the remaining time allows for helpers joining later. Even with a device for every
picture the lock must still render a full frame and do both visibility passes.

A dark required proof, bad contract camera or failed data check stops the command
before the reel. Advisory rules stay advisory. The final admission checks still run.

On a repair of a long take the lock can also ask the scheduler to check the stills
against the version being repaired. The scheduler applies the same new-failure and
visible-piece rules as after the lock. With `closure: act`, it can start the existing
close look and target probe on these stills. A completed comparison can veto a repair.
Only the comparison vote with a complete reel can select a repair.

The task's `against` names the previous proof or proofs and the keep and drop rules.
Only a live attempt can ask for this comparison. Its probes and seats have private
names. A refusal records the reason and the attempt on the task. On replay the
scheduler checks the probe, counted ballots and outcome again. A winner can reuse a
completed look on its own attempt only. A GPU probe with no free device is left until
after the vote. The early wait is bounded by the existing close-look wait and task
grace, and ends earlier if needed to leave the reel its allowance. If the scheduler
cannot answer, the lock goes on to the full proof and the usual gates.

## Setting variants

A setting variant of a queued long take has no voters. When the source journal and
kit match, the variant omits the exact movie command and records `stills_only`.
It still builds at the source resolution and checks the full take, target stills,
camera path, data and three timings, even for a short clip. The camera comparison
still covers the delivered range. If it resaves at another size, the queue ledger
identifies the source file and the camera report identifies the file for the farm.
No scene election can admit such a lock. An older journal or another command keeps
the original movie and checks.

## When a lock can start

The scheduler still waits for the final common set, including any accepted layers.
As soon as the set and a shot author's final result are both present it can start
that lock, even while other authors are working. This also applies to changed fixes,
later repairs and revisions. A draft, an intermediate pass or an unsuccessful session
is never a hand-in. Voting and the candidate records keep contract order. A restart
checks the same task questions and reuses any lock already submitted.

## Rendering during repairs

When the fix sessions start, the scheduler can offer the elected files to workers.
It checks the election, the proofs, the saved files and any data first. These are
ordinary farm chunks in a separate directory under the run. The pointer in
`farm/ahead.json` moves away with the farm on a redo. This queue requests no nodes.
Workers take it last and check between frames for other work. Only body frames are
offered here. A shot with handles keeps one body frame for a worker on the final farm
to take before it looks for extra frames.

The final farm still waits for all the votes, looks, holds and checks. Before opening
it the scheduler closes the early queue and checks completed frames against the final
plan. It requires the same shot in the same place, frame list, resolution, version,
file name and file digest. A fix or a new finish replaces the whole shot. An unchanged
shot keeps only pictures with a valid receipt and a matching worker record including
the thumbnail. These records count towards the farm price. `farm/promoted.json` lists
the frames kept. An interrupted import starts again before the farm opens.

With `film_look` the scheduler first checks for space for both sets of renders, including
extra frames of the final one. The workers keep the scene-linear EXR beside each PNG.
The final farm also requires the digests of that EXR and of the shot's display settings
and seed. The normal look pass still runs once on the chosen set of frames.

A scene with a farm hold gets no early farm even if someone has given it the go-ahead.
Solo and continued scenes have no such repair round. A worker may have spent time on
pictures that are never used. These stay in the early directory with its own records.
