## Render a different locked version

Use this after the fix vote when you want to see another version through the same farm and cut.
For example, in a scene in `$POOL/weave` a fix of shot S1 lost its vote. To render the scene
with the fix, leave the first run where it is and give the second a fresh name.

    ~/blender/4.5/python/bin/python3.11 drivers/second.py "$POOL/weave" detail --version S1fix --by Mira

Use the same install as the stopped team scene. It must have reached `stage/5-fix.json`
(a wait for the go-ahead to farm is fine). Use the run with the original election, before any
adoption or second version. Leave that run stopped while the command checks and copies it.
The command takes the run first and uses Blender's Python as the scene scheduler does.

* Pick one of the successful candidates in `stage/4-shots.json` (for example `S1b`) or a
  fix that reached a vote in `stage/5-fix.json` (`S1fix`, or `S1fix2` for the next round).
  The name with `lock_` in front also works. An operator can overrule the vote, including a
  loss in the close look. A failed lock, a new rule failure in a fix or a loss beyond
  `fix_keep` still stops the command.
* The new run is a sibling in the same pool. The command registers it in `runs.txt`. With
  `--hold` it waits for you to append its absolute path there. For stand-in tests only,
  `--no-auth` makes empty homes as in `pool/mkrun.py`.
* Allow space for another copy of the scene, its successful authors' inputs, locks, evidence
  and new frames. The command checks the election and each lock going to the farm against its
  author and the current set. The second run keeps the original election unchanged. Its
  `second.json` names the parent, operator, shot, prior decision, chosen version, files and
  receipts. The decision is also in the event log. The scheduler checks the record again
  on resume.

### What runs again

The second run starts with its own `5-fix` record. Other shots keep their versions from that
stage. With `look_pass` the normal finish comparison runs again for all shots, so even another
shot could get a different finish. With `farm_hold` inspect this run's dailies before giving
its own go-ahead.

    python3 gate.py "$POOL/detail" --resume

The whole scene goes through the usual farm, checks, and `7-film` cut. It uses the same worker,
the scene's frame selection and the sampling saved in each lock. Locks timed independently
can have different sample counts. With `film_look`, a file of look settings is saved as values
in the new config. The second run and its variants keep the first run's seed for grain and
weave. Existing ambience is copied. Sound that follows the picture runs again.

The result is in `$POOL/detail/film`. The parent keeps its own film and any place it has in a
larger cut. Resume or redo the farm and cut on the second run as usual. To change an earlier
stage, return to the original scene and make another second run. There is no new election on
this copy.
