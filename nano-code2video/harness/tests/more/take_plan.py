# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One long unbroken shot: the plan, the config, the contract, the lock's command and the price (take.py and the
plain part of kit/reel.py). No Blender, no session.

1. The plan of a long take: five to nine places evenly over the shot, the first, the middle and the last frame
   among them, for every length from 12 to 999; the stills and the strip that follow from it; no plan for a shot
   under the threshold or under a contract that names none.
2. The reel's frames (every k-th and the last; the holds of the film add up to the shot), the coarsest reel that
   still is one, the sheets and their sizes (the judges' pair picture stays inside 1920 pixels for a 16:9 shot),
   and what a valid reel.json says: a whole manifest has no problems, each of a dozen changes to it has one.
3. The config: wrong values of `take_from`, `reel_min`, `reel_every`, `farm_hold` and a length over 999 frames stop
   the scene when its scheduler starts; `farm_hold` is refused for a run that continues a scene and for a scene of
   a film; mkrun.py takes a config with the four keys and refuses a misspelt one.
4. The contract of one long shot (max_shots = min_shots = 1, frames_min = frames_max = frames_total = 960): the shot
   keeps its length and its `events` with the pilots on and off; 999 frames pass; 1000 are refused by the shot's
   name before anything is clamped, as a refusal that waits and names no way on but a new run, also when an earlier
   version of the contract (.good) was fine; the hand-over writes `take` into contracts.json only where a shot is a
   long take, and a short contract is handed on exactly as before.
5. The lock: any other shot keeps its command and its clock; a long take gets the reel behind the same command and
   the time for it; `reel_every` reaches the command.
6. The price of the farm: the mean of the three timed frames, whatever the file as it is cost at the finish stage;
   scaled by the middle frame of a finish that won; a shot without the record is priced as before.
7. redo.py knows the solo stage, and takes the go-ahead away with the rest.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403
import c2vtree  # noqa: E402,F401

import take  # noqa: E402

reel = take.reel


def raises(kind, fn, *words):
    """fn() must raise `kind`, and the sentence must hold every one of `words`."""
    try:
        fn()
    except kind as e:
        assert all(w in str(e) for w in words), (str(e), words)
        return e
    raise AssertionError('no %s' % kind.__name__)


# ---------------------------------------------------------------- 1. the plan
assert reel.grid(240) == [1, 60, 120, 180, 240]
assert reel.grid(241) == [1, 61, 121, 181, 241]
assert reel.grid(960) == [1, 120, 240, 360, 480, 600, 720, 840, 960]
assert [len(reel.grid(n)) for n in (12, 240, 481, 482, 721, 722, 999)] == [5, 5, 5, 7, 7, 9, 9]
for n in range(12, 1000):
    g = reel.grid(n)
    assert g == sorted(set(g)) and 5 <= len(g) <= 9 and g[0] == 1 and g[-1] == n and (1 + n) // 2 in g, (n, g)
    assert max(b - a for a, b in zip(g, g[1:])) <= 125, (n, g)                      # never more than about five seconds between two places
    p = reel.plan(n, {'take': {'from': 12}})
    assert p['grid'] == g and p['timed'] == [1, (1 + n) // 2, n] and sorted(p['small'] + p['timed']) == g and p['n'] == n
    assert [f for f, _ in reel.stills(p)] == p['timed'] + p['small'] and [k for _, k in reel.stills(p)] == [2, 1, 2] + [4] * len(p['small'])
long = {'take': {'from': 240}}
assert reel.plan(239, long) is None and reel.plan(240, long)['start'] == 240
for none in ({}, None, {'take': None}, {'take': {}}, {'take': {'from': 11}}, {'take': {'from': True}}, {'take': {'from': '240'}}, {'take': 240}):
    assert reel.plan(960, none) is None and reel.start(none) is None, none
p = reel.plan(240, long)
assert reel.stills(p) == [(1, 2), (120, 1), (240, 2), (60, 4), (180, 4)]
assert [reel.still_name(p, f) for f in p['grid']] == ['proof_f001.png', 'small_f060.png', 'proof_f120.png', 'small_f180.png', 'proof_f240.png']
assert reel.strip_size(p, 256, 144) == (192, 72) and reel.strip_size(p, 3840, 2160) == (2880, 1080)
assert reel.strip_size(reel.plan(960, long), 3840, 2160) == (2880, 1620)
assert take.LIMIT == 999 and reel.MIN_FROM == 12 and reel.TAKE_FROM == 240
# full-size stills inside the windows of the shot's targets: one in each window that holds none of the three proofs
T = lambda *ws: [dict(part='LOAD_') if w is None else dict(part='HAND_', window=w) for w in ws]      # noqa: E731
assert reel.more(960, dict(targets=T([300, 420], None, [470, 500], 700, [690, 710], [1, 5], [950, 960]))) == ([360, 700], [])
assert reel.more(960, dict(targets=T([100, 110], [200, 210], [300, 310], [400, 410], [500, 510], [600, 610], [395, 405]))) == ([105, 205, 305, 405], [4, 5])
assert reel.more(960, dict(targets=T([0, 5], [5, 3], [900, 961], 'x', [1.5, 3], True, [2, 2]) + ['x'])) == ([2], []) and reel.MORE == 4
assert reel.more(960, None) == ([], []) and reel.more(960, {}) == ([], []) and reel.more(960, dict(targets='x')) == ([], [])
con = dict(long, shots=[dict(id='S1', frames=960, targets=T([300, 420], [240, 240])), dict(id='S2', frames=960)])
p = reel.plan(960, con, 's1')
assert p['more'] == [240, 360] and p['left'] == [] and reel.stills(p)[-2:] == [(240, 1), (360, 1)] and 240 in p['small']
assert reel.plan(960, con, 'S2')['more'] == [] and reel.plan(960, con)['more'] == [] and reel.plan(960, con, 'S9')['more'] == []
assert reel.plan(960, long, 'S1')['more'] == [] and reel.plan(960, long, 'S1')['left'] == []

# ---------------------------------------------------------------- 2. the reel's frames, its sheets, its manifest
assert reel.reel_frames(10, 1) == list(range(1, 11)) and reel.reel_frames(10, 3) == [1, 4, 7, 10]
assert reel.reel_frames(10, 4) == [1, 5, 9, 10] and reel.reel_frames(10, 50) == [1, 10] and len(reel.reel_frames(960, 4)) == 241
for n, k in ((10, 1), (10, 4), (48, 4), (960, 24), (999, 7)):
    fr = reel.reel_frames(n, k)
    assert sum((fr[i + 1] if i + 1 < len(fr) else n + 1) - f for i, f in enumerate(fr)) == n       # the film is as long as the shot
assert [reel.max_every(n) for n in (12, 24, 48, 240, 960)] == [1, 2, 4, 21, 24] and reel.max_every(960, 12) == 12
assert reel.spread(list(range(10)), 12) == list(range(10))
picked = reel.spread(list(range(1, 242)), 12)
assert len(picked) == 12 and picked[0] == 1 and picked[-1] == 241 and picked == sorted(set(picked))
assert reel.frame_size(3840, 2160) == [480, 270] and reel.frame_size(256, 144) == [256, 144] and reel.frame_size(1080, 1920) == [480, 854]
assert reel.mid_size(3840, 2160) == [1600, 900] and reel.tile_size(3840, 2160, 480) == [400, 225]
sh = reel.sheets_of(reel.reel_frames(960, 4), 3840, 2160, 480, True)
assert sorted(sh) == ['pair.jpg', 'part1.jpg', 'part2.jpg', 'part3.jpg', 'sheet.jpg'], sorted(sh)
assert sh['sheet.jpg']['size'] == [1600, 675] and sh['sheet.jpg']['frames'][0] == 1 and sh['sheet.jpg']['frames'][-1] == 960
assert sh['pair.jpg'] == dict(frames=sh['sheet.jpg']['frames'], size=[1600, 1575], tile=[400, 225], top=[1600, 900])
assert max(sh['pair.jpg']['size']) <= 1920, 'the pair picture of a 16:9 shot must reach a judge unreduced'
assert sh['part1.jpg']['frames'][0] == 1 and sh['part3.jpg']['frames'][-1] == 960 and sh['part1.jpg']['frames'][-1] < sh['part2.jpg']['frames'][0]
assert sorted(reel.sheets_of(reel.reel_frames(48, 4), 256, 144, 256, False)) == ['part1.jpg', 'part2.jpg', 'sheet.jpg']
assert sorted(reel.sheets_of(reel.reel_frames(12, 1), 256, 144, 256, False)) == ['sheet.jpg']
assert [reel.nth(k) for k in (1, 2, 3, 4, 11, 12, 21, 24)] == ['every frame', 'every 2nd frame', 'every 3rd frame', 'every 4th frame',
                                                                'every 11th frame', 'every 12th frame', 'every 21st frame', 'every 24th frame']


def manifest(n, k, rx=256, ry=144, pair=True, **more):
    """A reel.json as kit/reel.py writes it for a shot of n frames (the digests are stand-ins)."""
    frames = reel.reel_frames(n, k)
    size = reel.frame_size(rx, ry)
    sheets = reel.sheets_of(frames, rx, ry, size[0], pair)
    names = ['reel/f%04d.jpg' % f for f in frames] + ['reel/' + x for x in sheets] + ['reel.mp4']
    return dict(dict(shot='S1', length=n, fps=24.0, resolution=[rx, ry], frames=frames, every=k, size=size, samples=16, seconds_per_frame=0.5,
                     shutter=0.5, sheets=sheets, film=dict(file='reel.mp4', frames=n), sha256={x: 'a' * 64 for x in names}), **more)


whole = manifest(48, 4)
assert reel.problems(whole, 48, 256, 144, True) == [] and reel.problems(manifest(960, 24, 3840, 2160), 960, 3840, 2160, True) == []
assert reel.problems(manifest(48, 1, pair=False), 48, 256, 144, False) == []
changes = dict(
    other_length=dict(length=47), no_rate=dict(fps=0), too_coarse=dict(every=8, frames=reel.reel_frames(48, 8)), not_every=dict(every=3),
    frame_missing=dict(frames=whole['frames'][:-2] + whole['frames'][-1:]), other_size=dict(size=[480, 270]), odd_size=dict(size=[255, 143]),
    other_shot=dict(resolution=[3840, 2160]), no_samples=dict(samples=0), no_time=dict(seconds_per_frame=0), no_shutter=dict(shutter=3),
    short_film=dict(film=dict(file='reel.mp4', frames=47)), other_film=dict(film=dict(file='other.mp4', frames=48)),
    other_sheets=dict(sheets=dict(whole['sheets'], **{'sheet.jpg': dict(whole['sheets']['sheet.jpg'], frames=whole['frames'][:12])})),
    digest_missing={'sha256': {k: v for k, v in whole['sha256'].items() if k != 'reel/f0005.jpg'}},
    digest_extra={'sha256': dict(whole['sha256'], **{'reel/extra.jpg': 'b' * 64})}, digest_short={'sha256': dict(whole['sha256'], **{'reel.mp4': 'abc'})})
for name, change in changes.items():
    assert reel.problems(dict(whole, **change), 48, 256, 144, True), 'a reel.json with %s was taken for a whole reel' % name
assert reel.problems(whole, 48, 256, 144, False) and reel.problems(whole, 49, 256, 144, True) and reel.problems(whole, 48, 128, 72, True)
for junk in (None, [], 'reel', {}, dict(whole, frames=None), dict(whole, size='480')):
    assert reel.problems(junk, 48, 256, 144, True), junk

# ---------------------------------------------------------------- 3. the config
ok = dict(take_from=240, reel_min=12, reel_every=0, farm_hold=False, frames=120, frames_min=48, frames_max=192)
take.check_cfg(ok, False)
take.check_cfg(dict(ok, take_from=12, reel_min=1, reel_every=24, farm_hold=True, frames_max=999, frames=999), True)
take.check_cfg(dict(ok, frames_max=5000), False)        # a fixed shot list never reads frames_max: as before
for bad, word in ((dict(take_from=11), 'take_from'), (dict(take_from='240'), 'take_from'), (dict(take_from=240.0), 'take_from'),
                  (dict(take_from=True), 'take_from'), (dict(reel_min=0), 'reel_min'), (dict(reel_min=121), 'reel_min'),
                  (dict(reel_min='5'), 'reel_min'), (dict(reel_min=True), 'reel_min'), (dict(reel_every=-1), 'reel_every'),
                  (dict(reel_every=25), 'reel_every'), (dict(reel_every=1.0), 'reel_every'), (dict(farm_hold=1), 'farm_hold'),
                  (dict(farm_hold='yes'), 'farm_hold'), (dict(frames=1000), '999'), (dict(farm_hold=True, adopt='/x'), 'adopt'),
                  (dict(farm_hold=True, shared=['/x/BIBLE.md']), 'film')):
    raises(ValueError, lambda: take.check_cfg(dict(ok, **bad), False), word)
raises(ValueError, lambda: take.check_cfg(dict(ok, frames_max=1000), True), 'frames_max', '999')
raises(ValueError, lambda: take.check_cfg(dict(ok, frames_min=1000), True), 'frames_min')
assert take.long_run(ok, False, 120, 360) is False and take.long_run(dict(ok, take_from=96), False, 120, 360) is True
assert take.long_run(ok, True, 960, 960) is True and take.long_run(ok, True, 960, 200) is False


def load(name, **cfg):
    """The scheduler of a run of its own with this config."""
    r = root / name
    (r / 'hand').mkdir(parents=True)
    (r / 'set').mkdir()
    write(r / 'config.json', dict(dict(res=[256, 144], fable=False, view_s=1), **cfg))
    lib.C.RUN, lib.C.S, lib.C.Q = r, r / 's', r / 'q'
    return module(path=r)


ONE = dict(max_shots=1, min_shots=1, frames_min=960, frames_max=960, frames_total=960)      # the config of one long take
raises(ValueError, lambda: load('over', **dict(ONE, frames_max=1000, frames_total=1000)), 'frames_max', '999')
raises(ValueError, lambda: load('wrong', **dict(ONE, take_from=5)), 'take_from')
raises(ValueError, lambda: load('held', **dict(ONE, farm_hold=True, adopt=str(root))), 'farm_hold')
pool = root / 'pool'
pool.mkdir()
mk = lambda name, cfg: subprocess.run([sys.executable, str(c2vtree.find('mkrun.py', tree)), str(pool), name, '--no-auth', '--hold', '--config', json.dumps(cfg)],
                                      capture_output=True, text=True)
made = mk('one', dict(ONE, take_from=96, reel_min=6, reel_every=1, farm_hold=True))
assert made.returncode == 0, made.stdout + made.stderr
assert lib.read_json(pool / 'one/config.json')['farm_hold'] is True
made = mk('typo', dict(ONE, take_form=96))
assert made.returncode != 0 and 'take_form' in made.stdout + made.stderr, made.stdout + made.stderr

# ---------------------------------------------------------------- 4. the contract
s = load('short')                                   # the default shot list: three shots of 120 frames
assert s.LONG is False and s.FREE is False
t = load('long', **ONE)
u = load('quiet', pilots='off', **ONE)
assert t.LONG is True and u.LONG is True and t.FREE is True
lead = root / 'lead'
lead.mkdir()
(lead / 'base.py').write_text('def build_base(): pass\n')
EVENTS = [dict(frame=1, what='the hook goes down'), dict(frame=480, what='the load leaves the ground'), dict(frame=2000, what='too late'),
          dict(frame=960, what='the load is set down')]


def contract(frames, events=EVENTS, more=()):
    write(lead / 'contracts.json', dict(shots=[dict(id='S1', size='wide', frames=frames, intent='a load crosses the yard', events=events)] + list(more)))
    return lead / 'contracts.json'


for m in (t, u):
    con = m.norm_contracts(contract(960, more=[dict(id='S2', size='close', frames=100)]))
    assert [(x['id'], x['frames']) for x in con['shots']] == [('S1', 960)], con['shots']
    assert [(e['frame'], e['what']) for e in con['shots'][0]['events']] == [(1, 'the hook goes down'), (480, 'the load leaves the ground'),
                                                                           (960, 'the load is set down')], con['shots'][0].get('events')
    assert 'take' not in con                        # the threshold is the hand-over's to write
    assert m.norm_contracts(contract(960, events='none'))['shots'][0].get('events') in (None, [])
assert 'events' not in u.norm_contracts(contract(960, events=None))['shots'][0]
m = load('range', pilots='off', max_shots=2, min_shots=1, frames_min=48, frames_max=999, frames_total=1200)
con = m.norm_contracts(contract(999, more=[dict(id='S2', frames=100, events=[dict(frame=5, what='a door opens')])]))
assert [x['frames'] for x in con['shots']] == [999, 100] and 'events' not in con['shots'][1], con['shots']     # a short shot is left as it was
e = raises(take.TooLong, lambda: m.norm_contracts(contract(1000)), 'shot S1 asks for 1000 frames', '999')
raises(take.TooLong, lambda: m.norm_contracts(contract(100, more=[dict(id='S2', frames=5000)])), 'shot S2 asks for 5000 frames')
assert isinstance(e, ValueError) and m.ok_json(lambda p: True)(lead / 'contracts.json') is True
raises(take.TooLong, lambda: m.ok_json(m.norm_contracts)(contract(1000)), 'shot S1')
(lead / 'contracts.json').write_text('{ not json')
assert m.ok_json(m.norm_contracts)(lead / 'contracts.json') is False      # any other fault is "unusable", as before
con = s.norm_contracts(contract(5000))              # a fixed shot list never read the lead's lengths, and does not now
assert [x['frames'] for x in con['shots']] == [120] and 'events' in con['shots'][0]

# the hand-over: the refusal, and the threshold in contracts.json
lib.C.RUN = root / 'range'
(lead / '.good').mkdir()
write(lead / '.good/contracts.json', dict(shots=[dict(id='S1', size='wide', frames=96)]))
missing = take.said(m.hand_over, contract(1000).parent, {}, need_regions=False)
assert isinstance(missing, take.Said) and 'shot S1 asks for 1000 frames' in missing and json.loads(json.dumps(dict(missing=missing)))['missing'] == str(missing)
assert not (m.HAND / 'contracts.json').exists(), 'a contract that was refused was handed on'
e = raises(m.Refused, lambda: take.refuse(missing, m.Refused), 'shot S1 asks for 1000 frames', 'Make it two shots')
assert e.only is True and m.ways_on(e) == e.resume and len(e.resume) == 1 and 'start a new run' in e.resume[0] and '999' in e.resume[0], e.resume
assert take.refuse(None, m.Refused) is None and take.refuse('no base', m.Refused) is None and take.refuse(dict(base=False), m.Refused) is None
assert take.said(m.hand_over, contract(960).parent, {}, need_regions=False) is None
handed = lib.read_json(m.HAND / 'contracts.json')
assert handed['take'] == {'from': 240} and handed['shots'][0]['frames'] == 960, handed
assert take.is_take(960, m.HAND) and not take.is_take(239, m.HAND) and take.contract(m.HAND) == handed and take.plan(960)['grid'] == reel.grid(960)
assert take.said(m.hand_over, contract(96).parent, {}, need_regions=False) is None
handed = lib.read_json(m.HAND / 'contracts.json')
assert 'take' not in handed and not take.is_take(960, m.HAND) and take.plan(960) is None, handed
assert take.keys(dict(shots=[dict(frames=240)]), m.CFG) == {'take': {'from': 240}} and take.keys(dict(shots=[dict(frames=239)]), m.CFG) == {}
before = dict(m.norm_contracts(lead / 'contracts.json'), hero=None, **m.build_keys())
assert json.dumps(handed, sort_keys=True) == json.dumps(before, sort_keys=True), 'a contract without a long take must be handed on as before'

# ---------------------------------------------------------------- 5. the lock
CMD = 'cd ~/work && build && check'
cfg = dict(lock_min=16, reel_min=12, reel_every=0)
write(root / 'h1/contracts.json', dict(shots=[dict(id='S1', frames=960)], take={'from': 240}))
write(root / 'h0/contracts.json', dict(shots=[dict(id='S1', frames=960)]))
assert take.lock(CMD, 16.0, 'S1', 960, 80, cfg, root / 'h0') == (CMD, 16.0) and take.lock(CMD, 16.0, 'S1', 239, 80, cfg, root / 'h1') == (CMD, 16.0)
cmd, minutes = take.lock(CMD, 16.0, 'S1', 960, 80, cfg, root / 'h1')
assert cmd == CMD + (' && blender -b --disable-autoexec out/scene_s1.blend -t 8 --python-exit-code 1 -P ~/kit/reel.py -- --shot S1 --task '
                     '>> out/build.log 2>&1'), cmd
assert minutes == 16 + 12 + 1, minutes
assert take.lock(CMD, 23.0, 'S1', 960, 150, cfg, root / 'h1')[1] == 23 + 12 + 1
write(root / 'h2/contracts.json', dict(shots=[dict(id='S1', frames=960, targets=T([300, 420], 700)), dict(id='S2', frames=960)], take={'from': 240}))
assert take.lock(CMD, 16.0, 'S1', 960, 80, cfg, root / 'h2')[1] == (8 * 80 + 480) / 60.0 + 12 + 1      # two more full stills: their time on the lock's clock
assert take.lock(CMD, 16.0, 'S2', 960, 80, cfg, root / 'h2')[1] == 16 + 12 + 1
cmd, minutes = take.lock(CMD, 16.0, 'S2', 960, 80, dict(cfg, reel_min=7.5, reel_every=1, lock_min=40), root / 'h1')
assert '--minutes' not in cmd and cmd.endswith('-P ~/kit/reel.py -- --shot S2 --task --every 1 >> out/build.log 2>&1') and 'out/scene_s2.blend' in cmd and minutes == 48.5, (cmd, minutes)
sent = {}
for m, hand in ((t, dict(shots=[dict(id='S1', frames=960, size='wide')], take={'from': 240})), (s, dict(shots=[dict(id='S1', frames=120, size='wide')]))):
    write(m.HAND / 'contracts.json', hand)
    m.code_task = lambda name, files, cmd, **kw: sent.update({name: (cmd, kw)})
    m.lock('S1a', 'S1', [], 'wide')
    cmd, kw = sent.pop('lock_S1a')
    assert cmd.count('kit/shotcheck.py') == 1 and kw['excl'] is True
    if m is t:
        assert cmd.count('kit/reel.py -- --shot S1 --task >>') == 1 and kw['minutes'] == 16 + 12 + 1, (cmd, kw)
    else:
        assert 'reel' not in cmd and kw['minutes'] == 16 and cmd.endswith('-- S1 80 256 144 wide >> out/build.log 2>&1'), (cmd, kw)

# ---------------------------------------------------------------- 6. the price
shot = dict(id='S1', size='wide', frames=960)
d = root / 'lockdir'
timed = [dict(frame=1, seconds=10.0, by='frame'), dict(frame=480, seconds=20.0, by='still'), dict(frame=960, seconds=30.0, by='frame')]
write(d / 'check/check.json', dict(mid_frame_s=5.0, take=dict(frames=960, grid=reel.grid(960), timed=timed, mean_s=20.0)))
f = dict(dir=str(d))
assert t.price_of(shot, f) == (20.0, 'timed') and t.price_of(shot, f, asis=99.0) == (20.0, 'timed')
assert take.price('S1', f) == 20.0 and take.expect('S1', f, 77.0) == 20.0
# the first render of every farm worker is part of the price: 96 s for each of 64 workers, over 960 frames
write(d / 'check/check.json', dict(mid_frame_s=5.0, timing=dict(first_render_s=96.0), take=dict(frames=960, grid=reel.grid(960), timed=timed, mean_s=20.0)))
assert abs(take.price('S1', f) - 26.4) < 1e-9 and t.price_of(shot, f)[1] == 'timed', take.price('S1', f)
write(d / 'check/check.json', dict(mid_frame_s=5.0, timing=dict(first_render_s=96.0), take=dict(frames=32, grid=reel.grid(32), timed=timed, mean_s=20.0)))
assert abs(take.price('S1', f) - 32.0) < 1e-9           # a take of four chunks: four workers at most render a first frame
write(d / 'check/check.json', dict(mid_frame_s=5.0, take=dict(frames=960, grid=reel.grid(960), timed=timed, mean_s=20.0)))
(d / 'scene_s1.blend').write_bytes(b'x' * 1200)
write(str(d / 'scene_s1.blend') + '.json', dict(mid_frame_s=30.0))
fin = dict(dir=str(d), look='dim', blend=str(d / 'scene_s1.blend'))
assert t.price_of(shot, fin) == (30.0, 'timed') and take.expect('S1', fin, 77.0) == 30.0        # 20 s, times 30 / 20 of the finish's middle frame
write(str(d / 'scene_s1.blend') + '.json', dict(mid_frame_s=None))
assert t.price_of(shot, fin) == (20.0, 'timed')
write(d / 'check/check.json', dict(mid_frame_s=5.0))                                            # no long take: every branch as before
assert t.price_of(shot, f) == (5.0, 'measured') and t.price_of(shot, f, asis=99.0) == (99.0, 'measured')
assert take.price('S1', f) is None and take.expect('S1', f, 77.0) == 77.0 and take.expect('S1', {}, 77.0) == 77.0
write(d / 'check/check.json', dict(mid_frame_s=5.0, take=dict(frames=960, timed=timed)))        # a record without a mean prices nothing
assert t.price_of(shot, f) == (5.0, 'measured')

# ---------------------------------------------------------------- 8. what fits the reel's time, and the clocks
# (the subject is a pile of boxes in the other tests; here it is only numbers: a scene whose frame costs 41 s at the
# reel's size, 40.4 s of it before the first sample, and 288 s for the first render)
assert reel.strides(960, 24.0) == [4, 8, 16, 24] and reel.strides(960, 24.0, 1) == [1, 2, 4, 8, 16, 24] and reel.strides(960, 24.0, 24) == [24]
assert reel.options(['--shot', 's1'])['minutes'] is None and reel.options(['--shot', 's1', '--task'])['task'] is True and reel.options(['--shot', 's1', '--minutes', '7.5'])['minutes'] == 7.5
raises(SystemExit, lambda: reel.options(['--shot', 's1', '--minutes', '0']), '--minutes')
heavy = dict(cold=288.0, warm=41.0, per=0.037)
c = reel.choose(960, 24.0, 320.0, **heavy)              # what is left of twelve minutes after the two test frames
assert c['fits'] is False and c['every'] == 24 and c['samples'] == 16 and c['passes'] == [] and 1900 < c['needs'][24] < 1960, c
assert sorted(c['needs']) == [4, 8, 16, 24] and c['needs'][4] > c['needs'][8] > c['needs'][16] > c['needs'][24] and abs(c['fixed'] - 40.408) < 1e-6, c
c = reel.choose(960, 24.0, 3000.0, **heavy)             # fifty minutes: every 16th frame, and no second build of the scene for more samples
assert c['fits'] and (c['every'], c['samples'], c['passes']) == (16, 16, [16]), c
c = reel.choose(960, 24.0, 7000.0, **heavy)             # two hours: every 8th frame at 64 samples, coarse to fine
assert c['fits'] and (c['every'], c['samples'], c['passes']) == (8, 64, [16, 8]) and abs(c['cost'] - (40.408 + 64 * 0.037)) < 1e-6, c
c = reel.choose(960, 24.0, 2000.0, **heavy)             # the coarsest reel a second, where nothing finer fits
assert c['fits'] and (c['every'], c['passes']) == (24, [24]), c
c = reel.choose(960, 24.0, 600.0, 20.0, 0.07)           # a light scene, nothing known about its samples: as before
assert c['fits'] and (c['every'], c['samples'], c['passes']) == (4, 64, [16, 8, 4]) and c['fixed'] == 0.0, c
c = reel.choose(960, 24.0, 600.0, 20.0, 0.07, None, 1, 32)
assert c['fits'] and (c['every'], c['samples'], c['passes']) == (1, 32, [16, 8, 4, 2, 1]), c
c = reel.choose(960, 24.0, 7000.0, 288.0, 41.0, 99.0)   # a cost per sample that the test frame contradicts is capped by it
assert abs(c['per'] - 41.0 / 16) < 1e-4 and c['fixed'] == 0.0, c
w = root / 'clockwork'
w.mkdir()
assert reel.clock(dict(minutes=2.0), 100.0, w) == (220.0, 'asked') and reel.clock(dict(minutes=None, task=True), 100.0, w) == (280.0, 'default')
(w / 'DEADLINE').write_text('5000')
assert reel.clock(dict(minutes=None, task=True), 100.0, w) == (4985.0, 'task') and reel.clock(dict(minutes=2.0, task=True), 100.0, w) == (220.0, 'asked')
assert reel.clock(dict(minutes=None, task=False), 100.0, w) == (280.0, 'default')     # a session's own reel never takes the session's clock
# the check of a long take says what its rest needs, and stops at once where the task's clock cannot hold it
timing, p9 = dict(fixed_s=46.3, est_frame_s=78.0, first_render_s=288.0), dict(small=[2, 3, 4, 5, 6, 7], more=[])
rest = reel.check_rest(timing, p9)
assert abs(rest - (14 * 46.3 + 31.7 * 4.875)) < 1e-6, rest
lines = []
(w / 'DEADLINE').write_text('1600')
assert reel.check_clock(timing, p9, w, now=1000.0, say=lines.append) is True and lines[0].startswith('LOCK needs about 13.4 more minutes')
assert lines[1].startswith('LOCK CLOCK:') and '"lock_min"' in lines[1] and 'needs about 14 more minutes' in lines[1] and 'has 10.0' in lines[1], lines
lines = []
(w / 'DEADLINE').write_text('1700')
assert reel.check_clock(timing, p9, w, now=1000.0, say=lines.append) is False and len(lines) == 1
assert reel.check_clock(timing, p9, root / 'nowhere', say=lines.append) is False and reel.check_clock({}, p9, w, say=lines.append) is False
# a session clock that no node lasts for is refused where a run can hold a long take, by the keys that make it
take.session_clocks(dict(mode='solo', solo_min=234, time_scale=1.0), True)
take.session_clocks(dict(mode='solo', solo_min=330, time_scale=3.0), False)
raises(ValueError, lambda: take.session_clocks(dict(mode='solo', solo_min=330, time_scale=3.0), True), '"solo_min"', '"time_scale" 3', '234 minutes or less')
raises(ValueError, lambda: take.session_clocks(dict(mode='team', solo_min=110, shot_min=235, time_scale=1.0), True), '"shot_min"', '240')
take.session_clocks(dict(mode='team', solo_min=330, shot_min=200, time_scale=2.0), True)
take.session_clocks(dict(mode='solo', solo_min=110, time_scale=1.0, lock_min=113, reel_min=120), True)         # 234 minutes: the longest lock
take.session_clocks(dict(mode='solo', solo_min=110, time_scale=1.0, lock_min=120, reel_min=120), False)
raises(ValueError, lambda: take.session_clocks(dict(mode='solo', solo_min=110, time_scale=1.0, lock_min=120, reel_min=120), True), '"lock_min" (120)', '"reel_min" (120)', '233 at most')
# the clock a lock really gets is held against the node: its check with every still at the largest budget, then the reel,
# and 15 minutes more where a variant of a setting builds the lock again
import variant  # noqa: E402
assert variant.MORE_MIN == take.VARIANT_MORE
slow = dict(mode='solo', solo_min=110, time_scale=1.0, lock_min=60, reel_min=120, budget=dict(wide=80, medium=90, close=480))
assert take.lock_clock(slow, take.reel.MORE, 480) == 209 and take.lock_clock(slow, 0, 150) == 181
take.session_clocks(slow, True)
take.session_clocks(dict(slow, variants=['dry --set light=dim --frames 1:240']), True)                      # 224 minutes
take.session_clocks(dict(slow, budget=dict(close=600), variants=['lines --view mesh']), True)                # 229: such a variant builds no lock
raises(ValueError, lambda: take.session_clocks(dict(slow, budget=dict(close=600), variants=['dry --set light=dim']), True),
       '244 minutes', '"budget"', '600 seconds', 'a variant of a setting', '233 at most')
raises(ValueError, lambda: take.session_clocks(dict(slow, budget=dict(close=700)), True), '246 minutes', '"budget"', '233 at most')

# ---------------------------------------------------------------- 7. the redo
import redo  # noqa: E402

assert redo.ORDER.index('1-lead') < redo.ORDER.index('1-solo') < redo.ORDER.index('2-build') and 'farm_hold.json' in redo.FILES
assert take.HOLD == 'farm_hold.json'
print('take_plan ok')
