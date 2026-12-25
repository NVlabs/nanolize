# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The joined scene: every package of the harness switched on in one scene that no package ran alone, on a CPU with
stand-in sessions (_scene.py with _all_plug.py), from its lead to its film.

One long take of 240 frames led by data, in a team: `data`, `farm_hold`, `sound: "follow"`, `proof`,
`closure: "act"` (with a stand-in lead that names targets), `qc_act: "act"`, `camera_kind`, `operator_kit`,
`settings` with one variant, `kit_cards: "all"`, `master_peak: "fix"`: the keys of trials/dry_all.json, which a dry
start takes to the opening of the farm; here the farm, the late sound, stage 6b-qc, the film and what follows it
are reached too. The scene must stop once for the go-ahead before its farm, go on after `gate.py --resume` and end
well, and every package must have left what it is there for (the checks are in _joined.py). The run is kept in
~/work/joined/all/run and a short form of every record is printed, whatever the outcome."""
from _joined import Checks, config, make, summary, trial, whole

ck = Checks()
ck.true('trials/dry_all.json has the keys of this scene', not trial(), trial())
run, starts = make('all', config())
print('\n'.join(summary(run, starts)), flush=True)
whole(run, starts, ck)
ck.end('all_joined: one long take of 240 frames led by data, with late sound, proof, closure and the quality check acting, a small camera, '
       'the operator kit, a setting with one variant, every kit card and master_peak, waited before its farm and ended with its film')
