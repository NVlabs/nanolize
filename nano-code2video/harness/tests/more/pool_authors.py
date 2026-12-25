# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Who writes and who reviews can be set apart (`authors`, `review_effort`, mkrun.py --med-effort).

1. The rule (lib.seat): without the key every seat is what its caller names; with `authors: "claude"` a seat that
   writes is a Claude session and a seat that judges keeps its family.
2. The scene driver (sched.session, sched.prod): a session asked as `codex` takes no prepared home and is a Claude
   task with the effort and the extra passes of the config; a Codex judge of the same run still takes a home from
   homes/med and is a Codex task.
3. `review_effort`: a Claude session that answers by a schema gets it; a production session does not; a session
   that names an effort keeps its own; in a run without Codex sessions the judge asked as `codex` gets it too.
4. Without the keys the tasks are what they were.
5. mkrun.py --med-effort: the review homes of the run's seed carry it, the default stays medium, and morehomes.py
   adds review homes with the effort the seed has."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import c2vtree  # noqa: E402,F401
import struct
import zlib
import ask

ask.FF = ff
lib.pace = lambda: None
left = lambda pool='med': len(os.listdir(run / 'homes' / pool))


def png(path, w, h, pixel):
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in pixel(x, y)) for y in range(h))

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))
    return path


pics = [(png(root / 'A.png', 64, 64, lambda x, y: (x * 3, y * 3, 90)), 'LEFT.png'), (png(root / 'B.png', 64, 64, lambda x, y: (y * 3, x * 3, 90)), 'RIGHT.png')]
for i in range(6):
    (run / ('homes/med/%02d' % i)).mkdir(parents=True)
for i in range(3):
    (run / ('homes/hi/%02d' % i)).mkdir(parents=True)

# ---------------------------------------------------------------- 1. the rule
lib.C.CFG = dict(control_share=0)
assert lib.seat('codex') == 'codex' and lib.seat('codex', author=True) == 'codex' and lib.seat('claude', author=True) == 'claude'
lib.C.CFG = dict(control_share=0, authors='claude')
assert lib.seat('codex', author=True) == 'claude' and lib.seat('codex') == 'codex' and lib.seat('claude') == 'claude'
assert not lib.codex_off(), 'the run still has Codex sessions: its judges'
lib.C.CFG = dict(control_share=0, authors='codex')
assert lib.seat('codex', author=True) == 'codex' and lib.seat('claude', author=True) == 'claude', 'only "claude" is a rule; any other word changes nothing'

# ---------------------------------------------------------------- 2. the scene driver
write(run / 'config.json', dict(res=[256, 144], frames=9, fable=False, view_s=1, authors='claude', claude_effort='xhigh'))
lib.C.CFG = None
s = module()
assert s.CFG.get('authors') == 'claude' or lib.cfg('authors') == 'claude', 'the scene driver reads the key'
d = s.session('p1', 'Build the lamp.', 'shot S1', model='codex', warm=False)
assert not os.listdir(d / 'home') and left('hi') == 3, 'an author of such a run takes no prepared Codex home'
s.prod('p1', d, 5)
t = lib.C.SUB['p1']
assert t['kind'] == 'claude' and t['effort'] == 'xhigh' and t['topup'] == int(s.CFG.get('claude_topup', 2)), t
d = lib.judge('j1', 'Which?', pics, 'better_schema.json', model='codex')
t = lib.C.SUB['j1']
assert t['kind'] == 'codex' and left() == 5 and 'effort' not in t, 'a Codex judge of the same run is a Codex session from homes/med: %r' % t

# ---------------------------------------------------------------- 3. the effort of the sessions that review
lib.C.CFG = dict(control_share=0, authors='claude', claude_effort='high', review_effort='xhigh')
d = lib.judge('j2', 'Which?', pics, 'better_schema.json', model='claude')
t = lib.C.SUB['j2']
assert t['kind'] == 'claude' and t['effort'] == 'xhigh', t
d = lib.judge('j3', 'Which?', pics, 'better_schema.json', model='codex')
assert lib.C.SUB['j3']['kind'] == 'codex' and 'effort' not in lib.C.SUB['j3'], 'a Codex judge takes the effort of its home'
d = lib.new_session('p2', 'Build the box.', 'shot S2', pool=None, warm=False)
lib.submit('p2', d, kind='claude', minutes=5)
assert 'effort' not in lib.C.SUB['p2'], 'a session without a schema is no review'
d = lib.new_session('c2', 'Look.', 'critic', files=[(tree / 'judge' / 'critic_schema.json', 'schema.json')], pool=None, warm=False, agents=False)
lib.submit('c2', d, kind='claude', ngpu=0, minutes=5, schema='schema.json', answer='answer.json', tools='Read', effort='low')
assert lib.C.SUB['c2']['effort'] == 'low', 'an effort that the caller names stays'
lib.C.CFG = dict(control_share=0, no_codex=True, claude_effort='high', review_effort='xhigh')
d = lib.judge('j4', 'Which?', pics, 'better_schema.json', model='codex')
t = lib.C.SUB['j4']
assert t['kind'] == 'claude' and t['effort'] == 'xhigh', 'the first family of a run without Codex sessions reviews with the review effort: %r' % t
d = lib.new_session('p3', 'Build the box.', 'shot S3', pool='hi', warm=False)
lib.submit('p3', d, minutes=5)
assert lib.C.SUB['p3']['kind'] == 'claude' and lib.C.SUB['p3']['effort'] == 'high', 'its authors keep the production effort'

# ---------------------------------------------------------------- 4. without the keys: as before
lib.C.CFG = dict(control_share=0)
d = lib.judge('j5', 'Which?', pics, 'better_schema.json', model='claude')
assert 'effort' not in lib.C.SUB['j5'], lib.C.SUB['j5']
write(run / 'config.json', dict(res=[256, 144], frames=9, fable=False, view_s=1))
lib.C.CFG = None
s = module()
d = s.session('p4', 'Build the lamp.', 'shot S4', model='codex', warm=False)
s.prod('p4', d, 5)
assert lib.C.SUB['p4']['kind'] == 'codex' and left('hi') == 2, 'an author asked as codex is a Codex session with a home'

# ---------------------------------------------------------------- 5. the review homes
import homes
pool = root / 'pool'
pool.mkdir()
py = sys.executable
for name, extra, want in (('plain', [], 'medium'), ('high', ['--med-effort', 'ultra'], 'ultra')):
    r = subprocess.run([py, str(c2vtree.find('mkrun.py', tree)), str(pool), name, '--no-auth', '--hi', '2', '--med', '3', '--effort', 'xhigh'] + extra,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    toml = homes.seed_settings(pool / name, 'med')
    assert 'model_reasoning_effort = "%s"' % want in toml, toml
    assert 'model_reasoning_effort = "xhigh"' in homes.seed_settings(pool / name, 'hi')
r = subprocess.run([py, str(c2vtree.find('morehomes.py', tree)), str(pool / 'high'), '--med', '4', '--no-auth'], capture_output=True, text=True)
assert r.returncode == 0 and 'homes/med 3 -> 7' in r.stdout, (r.stdout, r.stderr)
assert 'model_reasoning_effort = "ultra"' in homes.seed_settings(pool / 'high', 'med'), 'the seed keeps the effort the run was made with'
assert not [p for p in (pool / 'high' / 'homes' / 'med').iterdir() if p.is_dir()], 'more homes of the same kind are a number, not folders'
print('PASS')
