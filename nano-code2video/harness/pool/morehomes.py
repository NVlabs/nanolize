#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Add prepared session homes to a run that exists.

    morehomes.py RUN                                   say how many homes each pool of the run has left
    morehomes.py RUN [--hi N] [--med N] [--ult N] [--model M] [--effort E] [--no-auth] [--resume]

Every Codex session of a run takes one prepared home: RUN/homes/hi for production sessions, RUN/homes/med for
judges, RUN/homes/ult where a run has that pool. mkrun.py makes a fixed number of them and refuses a run that
exists. A run that needs more than it was given (a redo pass makes every session of its stages again; more
candidates; more judges) uses them up: its scheduler then stops and waits (RUN/blocked.json, kind NoHome) and
nothing is written off. This tool adds homes, made as mkrun.py makes them: a copy of the Codex login (site file:
`logins.codex`) with the refresh token blanked, and the model and effort of the homes the run has (read from one of them;
--model and --effort say otherwise, and are needed when the run has no home left to read them from).

A run whose homes are made when a session takes one (homes.py: RUN/homes/.seed, the way mkrun.py makes a run) is
given a larger number, and the login copy of its seed is renewed: nothing else is written. Homes that are to
differ from the run's own (--model, --effort, or --no-auth in a run with a login) and the homes of a run without
a seed are made as folders, as before: each outside its pool folder and moved into it whole, so a scheduler that
is running never takes a half-made one; such homes are taken first. --resume also takes the marker of a run that
waits for homes away (as gate.py RUN --resume): a node of the pool starts the scheduler again. --no-auth makes
empty homes (plumbing tests with stand-in sessions). Light enough for the login node: it only writes small files."""
import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the install root: c2vtree.py and the folders it answers for
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import gate  # noqa: E402
import homes  # noqa: E402
import records  # noqa: E402
import release  # noqa: E402

EFFORT = dict(med='medium', ult='ultra')            # as mkrun.py makes them; the effort of homes/hi is the run's own
POOLS = ('hi', 'med', 'ult')


def login(no_auth=False):
    """The login copy every new home gets (None: empty homes). The same rules as mkrun.py."""
    if no_auth:
        return None
    return homes.login()


def settings_of(path):
    """(model, effort) of a home's config.toml, or None."""
    try:
        text = Path(path).read_text()
        return re.search(r'^model = "([^"]+)"', text, re.M).group(1), re.search(r'^model_reasoning_effort = "([^"]+)"', text, re.M).group(1)
    except (OSError, AttributeError):
        return None


def known(run, most=400):
    """What the homes of this run say: (model, effort of homes/hi); either may be None. First the run's seed, then
    the homes that are left, then the ones sessions have taken (RUN/s/NAME/home: their configuration stays when the
    login is blanked)."""
    model, efforts = None, {}
    for pool in POOLS:
        got = settings_of(homes.seed_of(run) / (pool + '.toml'))
        if got:
            model = model or got[0]
            if pool == 'hi':
                return model, got[1]
    for pool in POOLS:
        try:
            names = sorted(os.listdir(run / 'homes' / pool))
        except OSError:
            continue
        got = settings_of(run / 'homes' / pool / names[0] / 'config.toml') if names else None
        if got:
            model = model or got[0]
            if pool == 'hi':
                return model, got[1]
    try:
        names = sorted(os.listdir(run / 's'))
    except OSError:
        names = []
    for name in names[:most]:
        got = settings_of(run / 's' / name / 'home' / 'config.toml')
        if got:
            model = model or got[0]
            if got[1] not in EFFORT.values():
                efforts[got[1]] = efforts.get(got[1], 0) + 1
    return model, (max(efforts, key=efforts.get) if len(efforts) == 1 else None)


def make(d, auth, model, effort):
    homes.write_home(d, None if auth is None else json.dumps(auth).encode(), homes.TOML % (model, effort))


def left(run):
    """{pool: homes left}, prepared ones and those the pool may still make, for the pools the run has."""
    return {pool: homes.left(run, pool) for pool in homes.pools(run)}


def as_the_seed(run, pool, auth, model, effort):
    """Can this pool be given more homes by number alone? Only when the new homes are what the run's seed makes:
    with a login when the seed has one and without when it has none, and with the settings of the pool."""
    if not homes.has_seed(run) or (auth is None) != (homes.seed_login(run) is None):
        return False
    have = settings_of(homes.seed_of(run) / (pool + '.toml'))
    return have is None or auth is None or have == (model, effort)


def add(run, want, auth, model=None, effort=None):
    """want: {pool: how many}. Returns {pool: (left before, left now)}."""
    have_model, have_effort = known(run)
    model, hi_effort = model or have_model, effort or have_effort
    if auth is not None and not model:
        sys.exit('no home of this run says which model its sessions use: give --model')
    if auth is not None and want.get('hi') and not hi_effort:
        sys.exit('no home of this run says which effort its production sessions use: give --effort')
    stage = run / ('.homes-new-%d' % os.getpid())  # beside the pools: nothing there is ever taken
    before, out, renewed = left(run), {}, False
    for pool, n in want.items():
        d = run / 'homes' / pool
        seeded = settings_of(homes.seed_of(run) / (pool + '.toml')) if pool != 'hi' else None
        pool_effort = (seeded[1] if seeded else None) or EFFORT.get(pool) or hi_effort      # a run made with --med-effort keeps it
        if as_the_seed(run, pool, auth, model, pool_effort):
            if auth is not None and not renewed:        # the login as it is now, for every home made from here on
                homes.seed(run, json.dumps(auth).encode())
                renewed = True
            if auth is not None and homes.seed_settings(run, pool) is None:
                homes.seed(run, settings={pool: homes.TOML % (model, pool_effort)})
            homes.grant(run, pool, n)
            out[pool] = (before.get(pool, 0), homes.left(run, pool))
            continue
        d.mkdir(parents=True, exist_ok=True)
        first = max([int(x) for x in os.listdir(d) if x.isdigit()] + [0]) + 1
        for i in range(first, first + n):
            name = '%03d' % i
            make(stage / pool / name, auth, model, pool_effort)
            os.rename(stage / pool / name, d / name)        # whole or not at all
        (stage / pool).rmdir()
        out[pool] = (before.get(pool, 0), homes.left(run, pool))
    if stage.is_dir():
        stage.rmdir()
    return out


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('run')
    for pool in POOLS:
        a.add_argument('--' + pool, type=int, default=0)
    a.add_argument('--model')
    a.add_argument('--effort', help='of the new homes/hi (medium and ultra are fixed for homes/med and homes/ult)')
    a.add_argument('--no-auth', action='store_true')
    a.add_argument('--resume', action='store_true')
    o = a.parse_args()
    run = Path(o.run).resolve()
    if not (run / 'sched.json').exists() or not (run / 'homes').is_dir():
        sys.exit('%s is not a run made by mkrun.py' % run)
    release.verify(run)
    want = {pool: getattr(o, pool) for pool in POOLS if getattr(o, pool) > 0}
    if not want:
        print('%s: homes left: %s' % (run.name, ', '.join('%s %d' % kv for kv in left(run).items())))
    else:
        got = add(run, want, login(o.no_auth), o.model, o.effort)
        said = ', '.join('homes/%s %d -> %d' % (pool, a0, a1) for pool, (a0, a1) in got.items())
        print('%s: %s' % (run.name, said))
        records.manual(run, 'session homes added: ' + said)
    marker = gate.waiting(run)
    if marker is not None and marker.get('kind') == 'NoHome':
        if o.resume and want:
            gate.resume(run)
            print('%s waited for homes: the marker is now %s; a node of the pool starts the scheduler again' % (run.name, gate.PREVIOUS))
        else:
            print('%s waits for homes: add some with --resume, or python3 %s %s --resume' % (run.name, Path(__file__).resolve().parent.parent / 'gate.py', run))


if __name__ == '__main__':
    main()
