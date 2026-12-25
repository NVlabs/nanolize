# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Session homes. A run that has used up its prepared homes stops and waits instead of failing; advisory seats (a
pilot's shadow judges and close looks, the readers of the plan) leave the last homes to the seats that count; and
morehomes.py adds homes to a run that exists, made as mkrun.py makes them."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import c2vtree  # noqa: E402,F401
import base64
import struct
import time
import zlib
import ask
import gate
import pilots

ask.FF = ff
lib.pace = lambda: None
med = run / 'homes/med'
for i in range(1, 22):
    (med / ('%03d' % i)).mkdir(parents=True)
(run / 'homes/hi').mkdir()
left = lambda pool='med': len(os.listdir(run / 'homes' / pool))


def png(path, pixel, w=64, h=64):
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in pixel(x, y)) for y in range(h))

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))
    return path


pics = [(png(root / 'A.png', lambda x, y: (x * 3, y * 3, 90)), 'LEFT.png'), (png(root / 'B.png', lambda x, y: (y * 3, x * 3, 90)), 'RIGHT.png')]
quiet = lambda *a: None

# ---- 1. advisory seats leave the last twenty homes of the judges' pool
lib.C.CFG = dict(control_share=0)
pilots.card_text = lambda contract, sid, notes=None: 'One lamp from the left.'
pair = [('pj_S1_f2_%d' % j, 'Which is better?', pics, 'better_schema.json', 'codex', False, 'f2') for j in range(3)]
shadows = pilots.card_shadow(run, 'S1', pair, {}, {}, log=quiet)
assert left() == 19 and [t[0] for t in shadows] == ['pj_S1_f2_0_card', 'pj_S1_f2_1_card'], \
    'advisory seats took homes that are kept for the seats that count: %d left, asked %s' % (left(), [t[0] for t in shadows])
try:
    lib.judge('adv', 'Which?', pics, 'better_schema.json', model='codex', advisory=True)
except lib.NoHome as exc:
    assert '19 prepared homes left' in str(exc), exc
else:
    raise AssertionError('an advisory seat was asked with 19 homes left')
assert lib.judge('pj_S1_f2_0_card', 'Which is better?' + pilots.CARD_BLOCK % 'One lamp from the left.', pics, 'better_schema.json', model='codex', advisory=True), \
    'a seat that was asked before the homes ran short is the same seat when the scheduler starts again'
assert lib.judge('adv_f', 'Which?', pics, 'better_schema.json', model='claude', advisory=True) and left() == 19, 'a Claude seat takes no prepared home'
assert lib.judge('b1', 'Which?', pics, 'better_schema.json', model='codex') and left() == 18, 'a seat that counts takes one'
lib.C.CFG = dict(control_share=0, home_reserve=5)
assert lib.judge('adv', 'Which?', pics, 'better_schema.json', model='codex', advisory=True) and left() == 17, 'the reserve is a key of the configuration'
lib.C.CFG = dict(control_share=0)

# ---- 2. a scheduler that finds no home left stops and waits
s = module()
lib.init = lambda *args: setattr(lib.C, 'T0', time.time())


def no_home():
    raise lib.NoHome('no CODEX_HOME left in pool hi')


s.stage_lead = s.stage_solo = s.stage_ref = no_home
rc = s.main()
m = gate.waiting(run)
assert rc == 2 and m and m['kind'] == 'NoHome' and not (run / 'failed.flag').exists(), \
    'a run without a home left failed instead of waiting: rc %s, %s' % (rc, (run / 'failed.flag').read_text() if (run / 'failed.flag').exists() else m)
assert 'morehomes.py' in m['resume'][0] and '--resume' in m['resume'][0] and m['reason'] == 'no CODEX_HOME left in pool hi', m

# ---- 3. morehomes.py: the login copy as mkrun.py makes it, the homes moved in whole, the run released
home = root / 'home'
# The login the programs copy is the one the site file names (logins.codex). The test gives them a site file of its
# own (the one in force, with the login under the home made here): no login of this machine is read or written.
import siteconf
_site = json.loads(siteconf.path().read_text())
_site['logins']['codex'] = '~/login/auth.json'
(root / 'site.json').write_text(json.dumps(_site))
os.environ[siteconf.ENV] = str(root / 'site.json')
LOGIN = home / 'login' / 'auth.json'


def login(hours, refresh='SECRET-REFRESH'):
    body = base64.urlsafe_b64encode(json.dumps(dict(exp=time.time() + hours * 3600)).encode()).decode().rstrip('=')
    LOGIN.parent.mkdir(parents=True, exist_ok=True)
    write(LOGIN, dict(tokens=dict(access_token='h.%s.s' % body, refresh_token=refresh)))


def more(*args):
    return subprocess.run([sys.executable, str(c2vtree.find('morehomes.py', tree)), str(run)] + list(args), capture_output=True, text=True, env=dict(os.environ, HOME=str(home)))


p = more()
assert p.returncode == 0 and 'homes left: hi 0, med 17' in p.stdout and 'waits for homes' in p.stdout and gate.waiting(run), p.stdout + p.stderr
login(1)
p = more('--hi', '2', '--model', 'gpt-test', '--effort', 'xhigh')
assert p.returncode != 0 and 'refresh the login first' in p.stderr and left('hi') == 0, 'a login that ends within hours is not copied'
login(20)
p = more('--hi', '2')
assert p.returncode != 0 and '--model' in p.stderr and left('hi') == 0, 'nothing to read the model from'
p = more('--hi', '2', '--med', '3', '--model', 'gpt-test', '--effort', 'xhigh')
assert p.returncode == 0 and 'homes/hi 0 -> 2, homes/med 17 -> 20' in p.stdout and gate.waiting(run), p.stdout + p.stderr
assert sorted(os.listdir(run / 'homes/hi')) == ['001', '002'] and sorted(os.listdir(med))[-3:] == ['022', '023', '024'], 'numbered on from the last one'
for d, effort in ((run / 'homes/hi/001', 'xhigh'), (med / '024', 'medium')):
    auth = lib.read_json(d / 'auth.json')
    assert auth['tokens']['refresh_token'] == '' and auth['tokens']['access_token'].startswith('h.'), 'the refresh token is blanked'
    text = (d / 'config.toml').read_text()
    assert 'model = "gpt-test"' in text and 'model_reasoning_effort = "%s"' % effort in text and (d.stat().st_mode & 0o777) == 0o700, text
assert not list(run.glob('.homes-new-*')) and 'SECRET-REFRESH' not in p.stdout + p.stderr
# the settings are read from the run's own homes: the ones left, or, when a pool is empty, the ones sessions took
(run / 's' / 'lead').mkdir(exist_ok=True)
for n in ('001', '002'):
    os.rename(run / 'homes/hi' / n, run / 's' / 'lead' / 'home') if n == '001' else os.rename(run / 'homes/hi' / n, root / 'taken-002')
p = more('--hi', '1', '--resume')
assert p.returncode == 0 and 'homes/hi 0 -> 1' in p.stdout and 'a node of the pool starts the scheduler again' in p.stdout, p.stdout + p.stderr
assert 'model_reasoning_effort = "xhigh"' in (run / 'homes/hi/001/config.toml').read_text()
assert gate.waiting(run) is None and lib.read_json(run / 'previous-block.json')['kind'] == 'NoHome'
assert 'session homes added: homes/hi 0 -> 1' in (run / 'sched.log').read_text()
print('review_homes ok')
