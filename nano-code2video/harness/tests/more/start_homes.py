# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Session homes made when a session takes one (homes.py). Before, mkrun.py wrote every home of a run in advance:
4,980 small files for 160 + 1,500 homes, which on the shared filesystem took 5 seconds a run in a quiet minute and
up to 7 minutes in a busy one (10.5 and 20.4 minutes for the runs of two films on 2026-12-20, before anything
could start). Now a run is a dozen files however many homes it may use, and what a session gets is the same
folder with the same two files:

  1. a run with the numbers of a film's scene writes a seed, not homes, and no refresh token
  2. a session's home is, file for file and mode for mode, the home a run made in advance gives (--prepared)
  3. a pool that has made its number says so as before (the run waits; the same words), also a pool it never had
  4. morehomes.py raises the number and renews the login; homes that differ from the run's own are made as
     folders and are taken first
  5. a home made for a session that never got it is the next one taken, and is counted once
  6. a run of empty homes (--no-auth) gives empty homes"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import c2vtree  # noqa: E402,F401
import base64
import stat
import time
import homes

lib.pace = lambda: None
home = root / 'home'
# The login the programs copy is the one the site file names (logins.codex). The test gives them a site file of its
# own (the one in force, with the login under the home made here): no login of this machine is read or written.
import siteconf
_site = json.loads(siteconf.path().read_text())
_site['logins']['codex'] = '~/login/auth.json'
(root / 'site.json').write_text(json.dumps(_site))
os.environ[siteconf.ENV] = str(root / 'site.json')
LOGIN = home / 'login' / 'auth.json'
pool = root / 'pool'
pool.mkdir()


def login(mark, hours=200, refresh='SECRET-REFRESH'):
    body = base64.urlsafe_b64encode(json.dumps(dict(exp=time.time() + hours * 3600, mark=mark)).encode()).decode().rstrip('=')
    LOGIN.parent.mkdir(parents=True, exist_ok=True)
    write(LOGIN, dict(tokens=dict(access_token='h.%s.s' % body, refresh_token=refresh)))
    return 'h.%s.s' % body


def tool(name, *args, ok=True):
    p = subprocess.run([sys.executable, str(c2vtree.find(name, tree))] + [str(a) for a in args], capture_output=True, text=True, env=dict(os.environ, HOME=str(home)))
    assert (p.returncode == 0) == ok, p.stdout + p.stderr
    return p.stdout + p.stderr


def use(r):
    lib.C.RUN, lib.C.S, lib.C.Q = r, r / 's', r / 'q'
    for d in ('s', 'lease', 'tasks'):
        (r / d).mkdir(exist_ok=True)
    return r


def session(name, which):
    return lib.new_session(name, 'Build it.', 'lead', pool=which, warm=False, agents=False)


def shape(h):
    return stat.S_IMODE(h.stat().st_mode), sorted((p.name, stat.S_IMODE(p.stat().st_mode), p.read_bytes()) for p in h.iterdir())


mode = lambda p: stat.S_IMODE(p.stat().st_mode)     # noqa: E731

# ---- 1. the numbers of a scene of a film: a seed, not 1,660 homes
token = login('one')
said = tool('mkrun.py', pool, 'big', '--hi', '160', '--med', '1500', '--effort', 'ultra', '--hold')
big = pool / 'big'
made = list((big / 'homes').rglob('*'))
assert len(made) <= 12, 'a run with 160 + 1,500 homes wrote %d files and folders for them before it could start' % len(made)
assert '160 + 1500 homes' in said and homes.left(big, 'hi') == 160 and homes.left(big, 'med') == 1500 and homes.pools(big) == ['hi', 'med']
seed = big / 'homes' / '.seed'
assert mode(seed) == 0o700 and mode(seed / 'auth.json') == 0o600, 'the login copy is for its owner alone'
assert not [p for p in big.rglob('*') if p.is_file() and 'SECRET-REFRESH' in p.read_text(errors='replace')], 'the refresh token never leaves the login'
assert tool('morehomes.py', big).strip().endswith('homes left: hi 160, med 1500')
assert (big / 'release.sha256').exists() and json.loads((big / 'sched.json').read_text()) == dict(script='sched.py')

# ---- 2. what a session gets is what a home made in advance is
tool('mkrun.py', pool, 'old', '--hi', '2', '--med', '3', '--effort', 'ultra', '--hold', '--prepared')
old = pool / 'old'
assert sorted(os.listdir(old / 'homes/hi')) == ['001', '002'] and len(os.listdir(old / 'homes/med')) == 3 and not (old / 'homes/.seed').exists()
use(big)
lead, judge = session('lead', 'hi'), session('judge', 'med')
assert shape(lead / 'home') == shape(old / 'homes/hi/001'), 'a production home made on demand differs from one made in advance'
assert shape(judge / 'home') == shape(old / 'homes/med/001'), 'a judge\'s home made on demand differs from one made in advance'
auth = lib.read_json(lead / 'home' / 'auth.json')
assert auth['tokens'] == dict(access_token=token, refresh_token='') and mode(lead / 'home') == 0o700 and mode(lead / 'home' / 'auth.json') == 0o600
assert 'model_reasoning_effort = "ultra"' in (lead / 'home' / 'config.toml').read_text() and 'model_reasoning_effort = "medium"' in (judge / 'home' / 'config.toml').read_text()
assert lib.homes_left('hi') == 159 and lib.homes_left('med') == 1499 and not os.listdir(seed / 'made')
assert session('lead', 'hi') == lead and lib.homes_left('hi') == 159, 'a session that exists is the same session when the scheduler starts again'
use(old)                                             # a run made in advance works as it did
assert shape(session('lead', 'hi') / 'home')[1] == shape(lead / 'home')[1] and lib.homes_left('hi') == 1 and os.listdir(old / 'homes/hi') == ['002']

# ---- 3. a pool that has made its number
tool('mkrun.py', pool, 'two', '--hi', '2', '--med', '1', '--hold')
two = use(pool / 'two')
session('a', 'hi'), session('b', 'hi')
for which, ask in (('hi', lambda: session('c', 'hi')), ('ult', lambda: lib.take_home('ult'))):
    try:
        ask()
    except lib.NoHome as exc:
        assert str(exc) == 'no CODEX_HOME left in pool ' + which, exc
    else:
        raise AssertionError('a home was given from pool %s, which has none left' % which)
assert lib.homes_left('hi') == 0 and lib.homes_left('ult') == 0 and lib.homes_left('med') == 1

# ---- 4. more homes: a number, and the login as it is now; homes that differ are folders and go first
token2 = login('two')
said = tool('morehomes.py', two, '--hi', '3')
assert 'homes/hi 0 -> 3' in said and not os.listdir(two / 'homes/hi'), said
assert 'session homes added: homes/hi 0 -> 3' in (two / 'sched.log').read_text()
c = session('c', 'hi')
assert lib.read_json(c / 'home' / 'auth.json')['tokens'] == dict(access_token=token2, refresh_token=''), 'homes made after morehomes.py carry the login it found'
assert 'model_reasoning_effort = "high"' in (c / 'home' / 'config.toml').read_text() and lib.homes_left('hi') == 2
said = tool('morehomes.py', two, '--hi', '1', '--effort', 'xhigh')
assert 'homes/hi 2 -> 3' in said and os.listdir(two / 'homes/hi') == ['001'], said
e = session('e', 'hi')
assert 'model_reasoning_effort = "xhigh"' in (e / 'home' / 'config.toml').read_text() and lib.homes_left('hi') == 2 and not os.listdir(two / 'homes/hi'), \
    'a home made in advance is taken before one is made'
assert 'model_reasoning_effort = "high"' in (session('f', 'hi') / 'home' / 'config.toml').read_text(), 'the run\'s own homes keep the run\'s settings'
said = tool('morehomes.py', two, '--med', '2', '--no-auth')
assert 'homes/med 1 -> 3' in said and sorted(os.listdir(two / 'homes/med')) == ['001', '002'] and not os.listdir(two / 'homes/med/001'), said
login('late', hours=1)
said = tool('morehomes.py', two, '--hi', '2', ok=False)
assert 'refresh the login first' in said and lib.homes_left('hi') == 1, 'a login that ends within hours is not copied'

# ---- 5. made, and the scheduler ended before the session had it
use(big)
h = homes.take(big, 'hi')
assert h.parent == seed / 'made' and lib.homes_left('hi') == 159 and homes.spare(big, 'hi') == 158
(h / 'auth.json').unlink()                           # it ended while the home was being written
assert homes.take(big, 'hi') == h and lib.homes_left('hi') == 159, 'a home that waits is taken again, not counted again'
nxt = session('next', 'hi')
assert shape(nxt / 'home') == shape(lead / 'home') and not os.listdir(seed / 'made') and lib.homes_left('hi') == 158

# ---- 6. empty homes for stand-in sessions
said = tool('mkrun.py', pool, 'bare', '--no-auth', '--hi', '1', '--med', '1', '--hold')
bare = use(pool / 'bare')
assert '(empty)' in said and not list(bare.rglob('auth.json'))
x = session('x', 'hi')
assert (x / 'home').is_dir() and not os.listdir(x / 'home') and lib.homes_left('hi') == 0
said = tool('morehomes.py', bare, '--med', '2', '--no-auth')
assert 'homes/med 1 -> 3' in said and not os.listdir(bare / 'homes/med') and not list(bare.rglob('auth.json')), said
print('start_homes ok: %d files and folders for 160 + 1,500 homes' % len(made))
