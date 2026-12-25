#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Make one run folder in a pool and register it, so that the pool's nodes start working on it.

    mkrun.py POOL NAME [--config JSON] [--hi 80] [--med 400] [--effort high] [--script sched.py] [--no-auth] [--hold]
                       [--allow-unknown] [--prepared] [--profile base|film]

  POOL/NAME/config.json     the run's configuration (see CFG in sched.py or film.py)
  POOL/NAME/homes/.seed     what the run's session homes are made from (homes.py): one copy of the login, the
                            settings of each pool, and how many homes each pool may make: --hi for production
                            sessions (effort as given: high, xhigh, ...), --med for review sessions (effort medium, or --med-effort)
  POOL/NAME/sched.json      which scheduler program runs it; any node of the pool starts it
  POOL/runs.txt             the run is appended (unless --hold: then append it yourself when it should start)
Each session gets a home of its own (its CODEX_HOME) at the moment it is made: a copy of the Codex login
(site file: `logins.codex`) with the refresh token blanked: a session can never rotate the real login. The node agent blanks
the copy as soon as the session has ended. --no-auth makes empty homes (plumbing tests with stand-in sessions).
--prepared makes every home in advance, as POOL/NAME/homes/hi/NNN and homes/med/NNN (the way of the first
installs: 4,980 small files for 160 + 1,500 homes, minutes on a busy filesystem; without it a run is a dozen
files). Light enough for the login node: it only writes small files.
A config key that no program of this install reads is refused (a misspelt key would do nothing, and nobody would
notice): the keys are listed in docs/CONFIG.md, found by configref.py. --allow-unknown lets such a key through.
Defaults are not copied into config.json: the run is pinned to its programs, so the defaults in them are part
of the pin, and config.json holds only what this run sets differently."""
import argparse
import json
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the install root: c2vtree.py and the folders it answers for
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import configref  # noqa: E402
import homes  # noqa: E402
import profiles  # noqa: E402
import fileio  # noqa: E402
import release  # noqa: E402
import siteconf  # noqa: E402

a = argparse.ArgumentParser()
a.add_argument('pool'); a.add_argument('name'); a.add_argument('--config', default='{}')
# A scene of the default shape (3 shots, 2 candidates, about 13 packages) took 40-43 hi and 82-88 med homes in one pass, and
# a redo from 4-shots takes 21 hi and 82 med again (measured on the scenes of pool p1). The advisory seats add up to about 90
# med per pass of the shot stages (shadow judges, close looks, control twins). The defaults cover one pass and one redo;
# morehomes.py adds homes to a run that needs more, and a run that has none left waits (sched.py), it does not fail.
a.add_argument('--hi', type=int, default=80); a.add_argument('--med', type=int, default=400)
a.add_argument('--ult', type=int, default=0, help='a third pool, homes/ult, with effort ultra')
a.add_argument('--effort', default='high'); a.add_argument('--model', default=siteconf.site().codex_model)
a.add_argument('--med-effort', default='medium', help='effort of the review sessions (homes/med)')
a.add_argument('--script', default='sched.py'); a.add_argument('--no-auth', action='store_true'); a.add_argument('--hold', action='store_true')
a.add_argument('--check-config', action='store_true', help='check the settings and exit before making a run')
a.add_argument('--profile', choices=('base', 'film'), help='use these defaults before the explicit settings (docs/PROFILES.md)')
a.add_argument('--allow-unknown', action='store_true')
a.add_argument('--prepared', action='store_true', help='make every home in advance (homes/POOL/NNN) instead of when a session takes one')
o = a.parse_args()
pool = Path(o.pool).resolve()
run = pool / o.name
if (run / 'sched.json').exists():
    sys.exit('%s exists already' % run)
cfg = json.loads(o.config)
if not isinstance(cfg, dict):
    sys.exit('--config must be a JSON object')
try:
    profile, cfg = profiles.expand(cfg, o.script, o.profile)
except (ValueError, OverflowError) as exc:
    sys.exit('invalid config: %s' % exc)
known = configref.known()
unknown = sorted(set(cfg) - known) + sorted('%s.%s' % (sub, k) for sub in cfg if sub.endswith('_cfg') and isinstance(cfg[sub], dict)
                                            for k in set(cfg[sub]) - known)      # scene_cfg, graphic_cfg: configs handed on to other runs
if unknown and not o.allow_unknown:
    sys.exit('config keys that no program of this install reads: %s (see docs/CONFIG.md; --allow-unknown lets them through)' % ', '.join(unknown))
import closure
import versions
try:
    versions.number(cfg)
    closure.validate(cfg)
    for key in ('scene_cfg', 'graphic_cfg'):
        if isinstance(cfg.get(key), dict):
            versions.number(cfg[key])
            closure.validate(cfg[key])
except (ValueError, OverflowError) as exc:
    sys.exit('invalid config: %s' % exc)
import qcheck  # noqa: E402
try:                                                # config qc_act and its bounds: a value written wrongly is refused here, not run as "off"
    qcheck.validate(cfg)
    for key in ('scene_cfg', 'graphic_cfg'):
        if isinstance(cfg.get(key), dict):
            qcheck.validate(cfg[key])
except ValueError as exc:
    sys.exit('invalid config: %s' % exc)
try:
    check = profiles.preflight(cfg, o.script, profile)
except (ValueError, OverflowError, TypeError) as exc:
    sys.exit('invalid config: %s' % exc)
if check:
    print('\n'.join(profiles.lines(check)))
if o.check_config:
    sys.exit(0)
auth = None
if not o.no_auth:
    auth = homes.login()
for d in ('q/todo', 'q/run', 'q/done', 'q/agents', 'homes/hi', 'homes/med'):
    (run / d).mkdir(parents=True, exist_ok=True)

login = None if auth is None else json.dumps(auth).encode()
want = dict(hi=(o.hi, o.effort), med=(o.med, o.med_effort), ult=(o.ult, 'ultra'))
if o.prepared:
    for name, (n, effort) in want.items():
        for i in range(1, n + 1):
            homes.write_home(run / 'homes' / name / ('%03d' % i), login, homes.TOML % (o.model, effort))
else:                                               # a home is made when a session takes it (homes.py)
    homes.seed(run, login, {name: homes.TOML % (o.model, effort) for name, (n, effort) in want.items()},
               {name: n for name, (n, effort) in want.items() if n or name != 'ult'})
release.pin(run, cfg, o.script)
if check:
    fileio.write_json_sorted(run / 'preflight.json', check)
(run / 'config.json').write_text(json.dumps(cfg, indent=1))
(run / 'sched.json').write_text(json.dumps(dict(script=o.script)))
if not o.hold:
    with open(pool / 'runs.txt', 'a') as f:
        f.write(str(run) + '\n')
print('run %s: %d + %d homes%s, effort %s, script %s%s' % (run, o.hi, o.med, '' if auth else ' (empty)', o.effort, o.script, ' (not registered yet)' if o.hold else ''))
