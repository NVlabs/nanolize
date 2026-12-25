# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Session homes of a run: how many are left, and taking one.

Every Codex session takes one home, the folder that becomes its CODEX_HOME: a copy of the login of the second
Codex account with the refresh token blanked (auth.json), and the model and effort of its pool (config.toml). A
run has a fixed number per pool (hi: production sessions, med: judges, ult), given by mkrun.py and raised by
morehomes.py. A run that has none left stops and waits; nothing is written off.

A run holds them in two ways, and both may be there at once:

  prepared    RUN/homes/POOL/NNN, one folder per home, made before the run starts. Tests make them by hand,
              mkrun.py --prepared makes them all, and morehomes.py makes them when the new homes are to differ
              from the run's own (another model or effort, or empty ones in a run with a login).
  on demand   RUN/homes/.seed/ holds one copy of the login (auth.json), the settings of each pool (POOL.toml,
              the text of a home's config.toml), how many homes a pool may make from them (POOL.budget) and how
              many it has made (POOL.taken). A home is made at the moment a session takes it.

Why on demand. 160 + 1,500 prepared homes are 4,980 small files per run, written on the login node before
anything can start. On the shared filesystem that took 5 seconds a run in a quiet minute and up to 7 minutes in
a busy one (2026-12-20: 10.5 minutes for the 11 runs of one film and 20.4 minutes for the 14 of another, while
the same program made a run in 5.7 seconds an hour later). The seed is a dozen small files whatever the numbers.
What a session gets is the same folder with the same two files, and the node agent still gives it the login as
it is at launch (hold.session_login).

Who writes what. POOL.budget and the seed's login and settings are written by a person's tools (mkrun.py,
morehomes.py); POOL.taken by the run's scheduler alone, the holder of the run's lease; each whole (a temporary
file renamed over it). So neither side can lose the other's count. Prepared homes are taken first. A home that
was made for a session which never got it (the scheduler ended in between) waits in RUN/homes/.seed/made and is
the next one taken: it is counted once."""
import base64
import json
import os
import sys
import time
from pathlib import Path

POOLS = ('hi', 'med', 'ult')
SEED, MADE = '.seed', 'made'
TOML = ('model = "%s"\nmodel_reasoning_effort = "%s"\napproval_policy = "never"\nsandbox_mode = "danger-full-access"\n\n'
        '[projects."/home/c2v/work"]\ntrust_level = "trusted"\n')


class NoneLeft(RuntimeError):
    """The pool has no prepared home and may make no further one."""


def _number(path):
    try:
        return max(0, int(Path(path).read_text().strip() or 0))
    except (OSError, ValueError):
        return 0


def _put(path, data, mode=0o644):
    """Whole or not at all: a reader never sees half a file."""
    path = Path(path)
    tmp = path.with_name('.%s.%d.tmp' % (path.name, os.getpid()))
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    try:
        os.write(fd, data if isinstance(data, bytes) else data.encode())
    finally:
        os.close(fd)
    os.replace(tmp, path)


def seed_of(run):
    return Path(run) / 'homes' / SEED


def prepared(run, pool):
    """The names of the homes that were made in advance and are still there."""
    try:
        return sorted(os.listdir(Path(run) / 'homes' / pool))
    except OSError:
        return []


def spare(run, pool):
    """How many homes the pool may still make on demand."""
    s = seed_of(run)
    return max(0, _number(s / (pool + '.budget')) - _number(s / (pool + '.taken')))


def waiting(run, pool):
    """Homes made on demand that no session has got (counted as taken already)."""
    try:
        return sorted(n for n in os.listdir(seed_of(run) / MADE) if n.startswith(pool + '-'))
    except OSError:
        return []


def left(run, pool):
    """How many sessions of this pool the run can still start."""
    return len(prepared(run, pool)) + len(waiting(run, pool)) + spare(run, pool)


def pools(run):
    """The pools this run has: a folder of prepared homes, or a budget."""
    return [p for p in POOLS if (Path(run) / 'homes' / p).is_dir() or (seed_of(run) / (p + '.budget')).exists()]


def has_seed(run):
    return seed_of(run).is_dir()


def seed_login(run):
    """The login copy of the seed as bytes, or None (a run of empty homes, or a run without a seed)."""
    try:
        return (seed_of(run) / 'auth.json').read_bytes()
    except OSError:
        return None


def seed_settings(run, pool):
    """The text of config.toml that the homes of this pool get, or None."""
    try:
        return (seed_of(run) / (pool + '.toml')).read_text()
    except OSError:
        return None


def write_home(d, auth, toml):
    """One home, as every home of a run is made: the folder for its owner alone, the login readable by its owner
    alone. auth: the bytes of auth.json, or None for an empty home (stand-in sessions)."""
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    if auth is None:
        return d
    fd = os.open(d / 'auth.json', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, auth)
    finally:
        os.close(fd)
    (d / 'config.toml').write_text(toml or '')
    return d


def login():
    """The Codex login (site file: `logins.codex`) as a new home gets it: the refresh token blanked. A login whose access
    token ends within eight hours is not copied: the program ends and says so."""
    import siteconf
    auth = json.loads(Path(siteconf.site().codex_login).read_text())
    tok = auth['tokens']['access_token'].split('.')[1]
    tok += '=' * (-len(tok) % 4)
    left = (json.loads(base64.urlsafe_b64decode(tok))['exp'] - time.time()) / 3600
    if left < 8:
        sys.exit('the access token expires in %.1f h; refresh the login first' % left)
    auth['tokens']['refresh_token'] = ''
    return auth


def seed(run, auth=None, settings=None, budget=None):
    """Write or renew the seed of a run. auth: the bytes of the login copy (refresh token blanked by the caller);
    None leaves the login as it is (and a new seed without one makes empty homes). settings: {pool: text of
    config.toml}. budget: {pool: how many homes the pool may make in all}; a pool that is named gets its folder
    RUN/homes/POOL, so that the pool exists for every reader."""
    s = seed_of(run)
    s.mkdir(parents=True, exist_ok=True)
    os.chmod(s, 0o700)
    if auth is not None:
        _put(s / 'auth.json', auth, 0o600)
    for pool, text in (settings or {}).items():
        _put(s / (pool + '.toml'), text)
    for pool, n in (budget or {}).items():
        (Path(run) / 'homes' / pool).mkdir(parents=True, exist_ok=True)
        _put(s / (pool + '.budget'), '%d\n' % max(0, int(n)))
    return s


def grant(run, pool, n):
    """Raise the number of homes a pool may make on demand by n. For a person's tools only (see above)."""
    s = seed_of(run)
    _put(s / (pool + '.budget'), '%d\n' % (_number(s / (pool + '.budget')) + max(0, int(n))))
    (Path(run) / 'homes' / pool).mkdir(parents=True, exist_ok=True)


def take(run, pool):
    """The path of a home that is ready to be moved into a session's folder. A prepared one first; then one that
    was made on demand and never used; then a new one from the seed. NoneLeft when the pool has none. Only the
    run's scheduler calls this."""
    run = Path(run)
    names = prepared(run, pool)
    if names:
        return run / 'homes' / pool / names[0]
    s = seed_of(run)
    kept = waiting(run, pool)
    if kept:
        name = kept[0]
    else:
        budget, taken = _number(s / (pool + '.budget')), _number(s / (pool + '.taken'))
        if taken >= budget:
            raise NoneLeft(pool)
        _put(s / (pool + '.taken'), '%d\n' % (taken + 1))    # counted before it is made: a scheduler that ends here loses a home, it never makes one too many
        name = '%s-%06d' % (pool, taken + 1)
    return write_home(s / MADE / name, seed_login(run), seed_settings(run, pool))
