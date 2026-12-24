# Give one failed lock more time

When a scene waits because a lock ran out of time, look at the task and its failure
in `tasks/NAME.json` and `q/done/NAME.json`. Use the same install that made the run.

    python3 drivers/take.py RUN --locks --dry
    python3 drivers/take.py RUN --locks --only lock_S1a --minutes 47 --by "the editor" --dry
    python3 drivers/take.py RUN --locks --only lock_S1a --minutes 47 --by "the editor"

The first line lists all the clock failures. The second checks a single retry without writing.
The last line gives this one task a **total** of 47 minutes and releases the waiting scene.
The usual scheduler starts it. A second lock that also ran out of time stays failed and the
scene may wait again. Without `--only`, the existing `--locks` puts all the expired locks
aside for a separate `gate.py RUN --resume`, using the clocks in the config.

Give more than the old task's `minutes`. For a long take include the build, the check and
the reel. The task must fit a node with the same spare time used at launch and leave
room for a requested settings variant. A finish reel (`reel_look_S1`) gets at most the
maximum `reel_min` plus one. The per-frame budget, sampling rules and config stay put.

Use this while the stage waits for its locks (solo, shot election, revision or a finish
reel). A settled stage, a lost task, a failed rule or a build error cannot be retried this
way. The failed attempt stays in `s/NAME/`. The old task, result and decision with the
operator's name go in `RUN/relock-*/`, and a hand entry goes in the event log. The
scheduler still checks the original inputs and command before queuing the task and judges
the new evidence as usual. A changed question stops the scene again.
