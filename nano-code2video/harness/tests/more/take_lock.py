# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A long take through the real lock, its reel and its evidence. Real Blender on a CPU (the fixture of tests/core),
no model, no GPU. The scene is the stand-in scene of kit/fake.py, written by the stand-in solo session from the
prompt of a run whose one shot has 48 frames and is a long take from 24 frames on; frames of 256 x 144.

1. The lock. The task's command renders the reel behind the lock's check, with the config's `reel_min`. The lock's
   report has the plan (`take`: the grid 1, 12, 24, 36, 48, the first, middle and last frame timed, their mean), the
   camera was checked at every place of the grid, the stills and the strip are those of the grid. A target of
   the contract whose window of frames holds none of the three proofs has a full-size still inside its window
   (check/proof_f035.png), and the probe of the close look is told of that frame. The reel
   (interface 4): check/reel/fNNNN.jpg for every 4th frame and the last, check/reel.mp4 with exactly 48 pictures
   whose last is the shot's last frame, check/reel.json written with what it chose, the sheets, the judges' pair
   picture and the SHA-256 of every file. The evidence check admits it, the record of the lock carries the reel in
   short, the farm is priced from the three timed frames, the reel reaches RUN/dailies and the fix session's proofs.
   The pictures are copied to ./take_lock.pics for a person to look at.
2. No reel, no lock. The same evidence is refused when a reel frame is another picture, the film is changed, a
   file is added to or missing from the reel, a frame is a link, the manifest is gone or says another stride, the
   hand-over names another threshold or none, the file was authored for another frame range, a timed frame or a
   place of the camera check is missing.
3. A session's own reel on the saved file: `--every 1 --width 128` renders all 48 frames 128 wide, without the
   pair picture, and says what it was asked and what it chose.
4. No partial reel: a reel that does not fit its time ends with an error and leaves no reel.json (nor the earlier
   reel); a file whose timeline binds another camera for one frame inside the shot (a frame no reel of every 4th
   frame has) is refused with the frame and the camera.
5. The whole length without a render: kit/track.py follows the shot through all 960 frames of the same scene
   stretched to forty seconds, in seconds (the time is printed), and says what it found; kit/motionview.whole holds
   for 960 frames; a wobble of four turns a second is regular over the whole shot and does not exist at every
   24th frame, which is why no text claims smooth motion from a reel.
"""
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403

import evidence  # noqa: E402
import take  # noqa: E402

reel = take.reel
N, RX, RY = 48, 256, 144
_run = subprocess.run


def patient(*a, **kw):
    """The fixture gives a command two minutes; the lock of a long take with its reel on a CPU may take longer."""
    if kw.get('timeout'):
        kw['timeout'] = max(kw['timeout'], 700)
    return _run(*a, **kw)


subprocess.run = patient


def raises(fn, *words):
    try:
        fn()
    except ValueError as e:
        assert all(w in str(e) for w in words), (str(e), words)
        return str(e)
    raise AssertionError('admitted; expected a refusal with %r' % (words,))


def pixels(p, pick=None):
    vf = ['-vf', 'select=eq(n\\,%d)' % pick] if pick is not None else []
    return subprocess.check_output([ff, '-v', 'error', '-i', str(p)] + vf + ['-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'gray', '-threads', '1', '-'])


def differ(x, y):
    """Mean difference of two pictures of the same size, in levels of 255."""
    assert len(x) == len(y) and x, (len(x), len(y))
    return sum(abs(p - q) for p, q in zip(x, y)) / len(x)


# ---------------------------------------------------------------- the stand-in scene, from the prompt of such a run
prompt_run = root / 'prompt'
prompt_run.mkdir()
write(prompt_run / 'config.json', dict(res=[RX, RY], max_shots=1, min_shots=1, frames_min=N, frames_max=N, frames_total=N, take_from=24))
m = module(path=prompt_run)
assert m.LONG is True
prompt = m.scene(False) + m.role(take.solo_role('SOLO.md', m.LONG), SOLO_MIN=110, BUDGETS=m.budgets_text(), HANDLE=0)
home = root / 'standin'
(home / 'work').mkdir(parents=True)
(home / 'work/ROLE').write_text('solo')
p = subprocess.run([sys.executable, str(tree / 'kit/fake.py')], input=prompt, capture_output=True, text=True, timeout=120, env=dict(os.environ, HOME=str(home)))
assert p.returncode == 0, p.stdout + p.stderr
made = home / 'work/out'
note = {}
assert take.said(m.hand_over, made, note) is None, note
con = lib.read_json(m.HAND / 'contracts.json')
assert con['take'] == {'from': 24} and [(x['id'], x['frames'], x['size']) for x in con['shots']] == [('S1', N, 'wide')] and con['resolution'] == [RX, RY], con
assert [e['frame'] for e in con['shots'][0]['events']] == [1, 24, 48]
# what the plan wants looked at closely, and when (the pilots' optional field `targets`): the first at a time of the
# shot that none of the three proofs shows, the second around the middle frame, the third at any time
con['shots'][0]['targets'] = [dict(part='BOX_', risk='surface', what='a box of the pile', window=[30, 40]),
                              dict(part='BOX_', mode='visible', window=[20, 30]), dict(part='BOX_', risk='surface', what='the pile')]
write(m.HAND / 'contracts.json', con)

s = module()
s.CFG.update(reel_min=3, budget=dict(wide=5, medium=5, close=5))
for name in ('contracts.json', 'regions.json'):
    shutil.copyfile(m.HAND / name, s.HAND / name)
for src in [m.HAND / 'contracts.json', m.HAND / 'regions.json', m.HAND / 'base.py', kit() / 'build.py', made / 'look.py'] + sorted(made.glob('region_*.py')):
    shutil.copyfile(src, s.SET / src.name)
shot = con['shots'][0]
plan = take.plan(N)
assert plan and plan['grid'] == [1, 12, 24, 36, 48] and plan['timed'] == [1, 24, 48] and plan['small'] == [12, 36]
assert take.plan(N, 'S1')['more'] == [35] and take.plan(N, 'S1')['left'] == [] and plan['more'] == []

# ---------------------------------------------------------------- 1. the lock
mod = deliver(s, 'S1a')
mod.write_text((made / 'shot_s1.py').read_text())
record(s.S / 'S1a', kind='codex')
t0 = time.time()
d = capped_lock(s, [mod], 'S1a')
print('the lock with its reel took %.0f s on this CPU' % (time.time() - t0), flush=True)
cmd = lib.read_json(run / 'tasks/lock_S1a.json')['cmd']
assert cmd.count('-P ~/kit/shotcheck.py') == 1 and cmd.endswith('-P ~/kit/reel.py -- --shot S1 --task >> out/build.log 2>&1'), cmd
out = d / 'work/out'
ck = out / 'check'
log = (out / 'build.log').read_text(errors='replace')
v = s.locked('S1a', 'S1')
assert v['valid'], log[-3000:] + '\n' + (run / 'sched.log').read_text()[-1500:] if (run / 'sched.log').exists() else log[-3000:]
chk = lib.read_json(ck / 'check.json')
t = chk['take']
assert t['frames'] == N and t['grid'] == plan['grid'] and [x['frame'] for x in t['timed']] == [1, 24, 48], t
assert all(x['seconds'] > 0 and x['by'] in ('frame', 'still') for x in t['timed']) and t['min_s'] <= t['mean_s'] <= t['max_s'], t
assert abs(t['mean_s'] - sum(x['seconds'] for x in t['timed']) / 3) < 0.02 and not chk['errors'], (t, chk['errors'])
assert [e['frame'] for e in chk['camera_path']] == plan['grid'] and chk['rules']['frames_ok'] is True, chk['camera_path']
assert chk['proofs']['strip.png'] == dict(frames=plan['grid']), chk['proofs']['strip.png']
assert sorted(k for k in chk['proofs'] if k.startswith(('proof_', 'small_'))) == ['proof_f001.png', 'proof_f024.png', 'proof_f035.png', 'proof_f048.png',
                                                                                   'small_f012.png', 'small_f036.png'], sorted(chk['proofs'])
# the target with a window that holds none of the three proofs has a full-size still inside it
assert t['more'] == [35] and t['left'] == [] and chk['proofs']['proof_f035.png']['size'] == [RX, RY] and chk['rules']['not_black'] is True, t
evidence.picture(ck / 'proof_f035.png', (RX, RY))
assert take.strip_size(plan, RX, RY) == (192, 72)
evidence.picture(ck / 'strip.png', (192, 72))
man = lib.read_json(ck / 'reel.json')
frames = reel.reel_frames(N, 4)
assert man['frames'] == frames == [1, 5, 9, 13, 17, 21, 25, 29, 33, 37, 41, 45, 48] and man['every'] == 4 and man['size'] == [RX, RY], man
assert man['samples'] in reel.SAMPLES and man['seconds_per_frame'] > 0 and man['length'] == N and man['shot'] == 'S1' and man['resolution'] == [RX, RY], man
assert man['shutter'] == 0.5 and man['shutter_why'] == 'default' and chk['shutter']['now']['on'] is True, (man['shutter'], man['shutter_why'], chk['shutter'])
assert man['clock'] == 'default' and man['minutes'] == 3.0 and man['needs'][str(man['every'])] >= 1 and man['test']['fixed_s'] >= 0, man
assert 'LOCK needs about' in log and 'REEL needs, in minutes at 16 samples:' in log and 'LOCK CLOCK' not in log, log[-3000:]
assert man['asked'] == dict(minutes=None, every=None, width=480, samples=None) and 'every 4th frame' in man['chose'] and man['cut_short'] == [], man['asked']
assert sorted(man['sheets']) == ['pair.jpg', 'part1.jpg', 'part2.jpg', 'sheet.jpg'] and man['film'] == dict(file='reel.mp4', frames=N, fps=24, seconds=2.0), man['film']
assert man['sheets']['pair.jpg']['top'] == [RX, RY] and man['sheets']['pair.jpg']['size'] == [RX, RY + 3 * 36] and man['sheets']['sheet.jpg']['size'] == [RX, 3 * 36], man['sheets']
assert reel.problems(man, N, RX, RY, True) == [] and man['wall_s'] < 180
assert sorted(p.name for p in (ck / 'reel').iterdir()) == sorted(['f%04d.jpg' % f for f in frames] + list(man['sheets'])), sorted(p.name for p in (ck / 'reel').iterdir())
assert all(evidence.digest(ck / name) == d for name, d in man['sha256'].items()) and len(man['sha256']) == len(frames) + 4 + 1
assert reel.film_frames(ck / 'reel.mp4', ff) == N
first, last = pixels(ck / 'reel/f0001.jpg'), pixels(ck / 'reel/f0048.jpg')
end = pixels(ck / 'reel.mp4', N - 1)
print('reel: first against last frame %.2f levels; the film\'s last picture against them %.2f and %.2f' % (differ(first, last), differ(end, first), differ(end, last)), flush=True)
assert differ(first, last) > 0.3, 'the reel shows no change from the first frame of the shot to the last: %.2f' % differ(first, last)
assert differ(end, last) < differ(end, first) and differ(pixels(ck / 'reel.mp4', 0), first) < differ(pixels(ck / 'reel.mp4', 0), last), 'the film does not run from the first frame to the last'
assert 'REEL chose ' in log and 'REEL S1: every 4th frame of 48 (13 frames), 256 x 144' in log and 'REEL ERROR' not in log, log[-1500:]
# the record of the lock, the price, the dailies, the fix session's proofs
assert v['reel'] == dict(every=4, frames=13, size=[RX, RY], samples=man['samples'], shutter=0.5, sheet=man['sheets']['sheet.jpg'], pair=man['sheets']['pair.jpg']), v['reel']
assert v['frames'] == N and take.view_key('mj', 'strip', v, v) == 'take' and s.view_file(v['dir'], 'take', N).samefile(ck / 'reel/sheet.jpg')
assert s.view_file(v['dir'], 'takemid', N).samefile(ck / 'reel/pair.jpg')
text = s.lock_view(N, 'take', v, dict(v))
assert 'The shot runs for 48 frames at 24 fps (2 seconds).' in text and 'Both show frames %s of 48 (every 4th frame was rendered, at %d samples, with the motion blur of the film)' % (
    ', '.join(map(str, man['sheets']['sheet.jpg']['frames'])), man['samples']) in text, text
# the price: the mean of the three timed frames, and the first render of each farm worker (no more workers than chunks)
per = int(max(2, min(8, round(200 / max(t['mean_s'], 1)))))
want = t['mean_s'] + chk['timing']['first_render_s'] * min(64, -(-N // per)) / N
got = s.price_of(shot, dict(dir=str(out)))
assert abs(got[0] - want) < 1e-9 and got[1] == 'timed' and got[0] > t['mean_s'], (got, want, t, chk['timing'])
take.daily(run, 'S1', out)
assert evidence.digest(run / 'dailies/reel_S1.mp4') == man['sha256']['reel.mp4']
assert [name for _, name in take.proof_files(out)] == ['proof/reel_part1.jpg', 'proof/reel_part2.jpg', 'proof/reel_sheet.jpg']
pics = Path.cwd() / 'take_lock.pics'
pics.mkdir(exist_ok=True)
for name in ('reel/sheet.jpg', 'reel/pair.jpg', 'reel/part1.jpg', 'reel/part2.jpg', 'reel/f0001.jpg', 'reel/f0048.jpg', 'strip.png', 'mid_small.jpg', 'reel.mp4', 'reel.json',
             'check.json'):
    shutil.copyfile(ck / name, pics / name.replace('/', '_'))
(pics / 'build.log').write_text(log)
shutil.copyfile(ck / 'proof_f035.png', pics / 'proof_f035.png')
# the close look (pilots.py) is told of that still: its probe looks for the element on it, and the crop a judge
# gets is cut from it at full size
import pilots  # noqa: E402
st = pilots.close_begin(run, 'S1', out, con['shots'][0], lib.read_json(s.HAND / 'regions.json'), dict(pilot_close_auto=False),
                        task=lambda *a, **k: None, chosen_version=False)
spec = lib.read_json(pilots.state_file(run, 'S1', 'S1a').with_name('spec.json'))
assert st and st['probe'] == 'pilot_probe_S1a' and spec['proofs'] == [1, 24, 35, 48], (st, spec)
assert [(e['k'], e['frames']) for e in spec['elements']] == [('t0', [30, 40]), ('t2', None)] and [x['window'] for x in spec['targets']] == [[20, 30]], spec

# ---------------------------------------------------------------- 2. no reel, no lock
admit = lambda: evidence.lock(out, 'S1', N, RX, RY, True)
admit()
keep = root / 'keep'
shutil.copytree(ck, keep)
hand = (s.HAND / 'contracts.json').read_text()
pid, pset = s.proof_id(out), lib.release.proof_files(out)       # the manifest is part of the lock's proof set, and binds the reel's files
write(ck / 'reel.json', dict(man, wall_s=0))
assert s.proof_id(out) != pid and lib.release.proof_files(out) != pset, 'reel.json is not part of the proof of the lock'
shutil.copyfile(keep / 'reel.json', ck / 'reel.json')
assert s.proof_id(out) == pid and lib.release.proof_files(out) == pset


def changed(what, change, *words):
    """The evidence with this change is refused with these words; put back, it is admitted again."""
    change()
    try:
        raises(admit, *words)
    finally:
        shutil.rmtree(ck)
        shutil.copytree(keep, ck, symlinks=True)
        (s.HAND / 'contracts.json').write_text(hand)
    admit()


def edit(name, fn):
    rec = lib.read_json(ck / name)
    fn(rec)
    write(ck / name, rec)


def link(name):
    (root / 'elsewhere.jpg').write_bytes((ck / name).read_bytes())
    (ck / name).unlink()
    (ck / name).symlink_to(root / 'elsewhere.jpg')


def no_frames_ok(c):
    c['rules']['frames_ok'] = False
    c['rules_failed'] = sorted(k for k, ok in c['rules'].items() if ok is not True)


changed('another picture', lambda: shutil.copyfile(ck / 'reel/f0001.jpg', ck / 'reel/f0005.jpg'), 'changed reel file reel/f0005.jpg')
changed('a changed film', lambda: (ck / 'reel.mp4').write_bytes((ck / 'reel.mp4').read_bytes() + b'x'), 'changed reel file reel.mp4')
changed('a changed sheet', lambda: shutil.copyfile(ck / 'reel/part1.jpg', ck / 'reel/sheet.jpg'), 'changed reel file reel/sheet.jpg')
changed('one file more', lambda: shutil.copyfile(ck / 'reel/f0001.jpg', ck / 'reel/f0002.jpg'), 'unexpected or missing files')
changed('one frame less', lambda: (ck / 'reel/f0009.jpg').unlink(), 'unexpected or missing files')
changed('a link', lambda: link('reel/f0009.jpg'), 'changed reel file reel/f0009.jpg')
changed('no manifest', lambda: (ck / 'reel.json').unlink(), 'unexpected or missing files')
changed('no film', lambda: (ck / 'reel.mp4').unlink(), 'unexpected or missing files')
changed('another stride', lambda: edit('reel.json', lambda r: r.update(every=2)), 'reel: ', 'every 2')
changed('another shot', lambda: edit('reel.json', lambda r: r.update(shot='S2')), 'reel: wrong shot')
changed('another rate', lambda: edit('reel.json', lambda r: r.update(fps=30)), 'reel: wrong playback')
changed('another length', lambda: edit('reel.json', lambda r: r['film'].update(seconds=10)), 'reel: wrong playback')
changed('another shutter', lambda: edit('reel.json', lambda r: r.update(shutter=1.99)), 'reel: wrong shutter')
changed('a partial reel', lambda: edit('reel.json', lambda r: r.update(frames=r['frames'][:7])), 'reel: ')
changed('another threshold', lambda: (s.HAND / 'contracts.json').write_text(json.dumps(dict(con, take={'from': 36}))), 'another long-take threshold')
changed('no threshold', lambda: (s.HAND / 'contracts.json').write_text(json.dumps({k: x for k, x in con.items() if k != 'take'})), 'strip frames')
changed('another frame range', lambda: edit('check.json', no_frames_ok), 'authored for another frame range')
changed('two timed frames', lambda: edit('check.json', lambda c: c['take']['timed'].pop()), 'three timed frames')
changed('no plan', lambda: edit('check.json', lambda c: c.pop('take')), 'no plan of the long take')
changed('camera not checked', lambda: edit('check.json', lambda c: c['camera_path'].pop(1)), 'camera was not checked along the take')
changed('no still inside the window of a target', lambda: (ck / 'proof_f035.png').unlink(), 'proof_f035.png')
changed('a hand-over without that target', lambda: (s.HAND / 'contracts.json').write_text(json.dumps(dict(con, shots=[{k: x for k, x in con['shots'][0].items() if k != 'targets'}]))),
        'proof manifest')
changed('a record without that still', lambda: edit('check.json', lambda c: c['take'].pop('more')), 'other stills for the targets')
assert s.locked('S1a', 'S1')['valid']

# A selected finish is read through a read-only mount. Its own output goes to a separate folder.
finish = root / 'finish'
blend(kit() / 'reel.py', '--shot', 'S1', '--out', finish, '--width', '96', '--samples', '16', '--minutes', '3',
      src=out / 'scene_s1.blend')
movie = take.admit_movie(finish / 'check', 'S1', N, RX, RY, False)
assert movie == evidence.digest(finish / 'check/reel.mp4') and s.proof_id(out) == pid
assert reel.film_frames(finish / 'check/reel.mp4', ff) == N

# ---------------------------------------------------------------- 3. a session's own reel
own = root / 'own/out'
own.mkdir(parents=True)
for name in ('scene_s1.blend', 'contracts.json'):
    shutil.copyfile(out / name, own / name)
t0 = time.time()
said = blend(kit() / 'reel.py', '--shot', 'S1', '--every', '1', '--width', '128', '--samples', '16', '--minutes', '4', src=own / 'scene_s1.blend')
print('a reel of all 48 frames, 128 wide, 16 samples, took %.0f s on this CPU' % (time.time() - t0), flush=True)
mine = lib.read_json(own / 'check/reel.json')
assert mine['every'] == 1 and mine['frames'] == list(range(1, N + 1)) and mine['size'] == [128, 72] and mine['samples'] == 16, said[-1500:]
assert mine['asked'] == dict(minutes=4.0, every=1, width=128, samples=16) and sorted(mine['sheets']) == ['part1.jpg', 'part2.jpg', 'part3.jpg', 'sheet.jpg'], mine['asked']
assert reel.problems(mine, N, RX, RY, False) == [] and reel.film_frames(own / 'check/reel.mp4', ff) == N and mine['shutter'] == 0.5
assert 'REEL S1: every frame of 48 (48 frames), 128 x 72, 16 samples' in said and 'REEL sheet ' in said and 'REEL film ' in said, said[-1500:]
shutil.copyfile(own / 'check/reel/sheet.jpg', pics / 'own_sheet.jpg')

# ---------------------------------------------------------------- 1b. a lock that ended on a machine clock
# The version S1b: its lock is in the journal and has ended, and what it left behind is the reel's refusal. The scene
# waits with a sentence that names the clock; the step `take.py RUN --locks` puts that lock aside and nothing else;
# with more time in the config the same lock is handed out again, and no question has changed.
assert take.ran_out(run, 'S1a') is None, 'a lock that has its reel did not run out of a clock'
modb = deliver(s, 'S1b')
modb.write_text((made / 'shot_s1.py').read_text())
record(s.S / 'S1b', kind='codex')
db = s.lock('S1b', 'S1', [modb], 'wide')
was = lib.read_json(run / 'tasks/lock_S1b.json')
assert '--minutes' not in was['cmd'] and was['minutes'] == lib.read_json(run / 'tasks/lock_S1a.json')['minutes']
# As the node leaves a task that failed (agent.py): it ran in a copy of its inputs, the attempt, which is named in the
# task's list of its passes; `work` is pointed at an attempt only when the task ended well, so it still shows the inputs.
lost = db / 'attempt-0001' / 'out'
shutil.copytree(db / 'inputs', lost.parent)
(db / 'log').mkdir(exist_ok=True)
(db / 'log/passes.jsonl').write_text(json.dumps(dict(work=lost.parent.name)) + '\n')
assert os.readlink(db / 'work') == 'inputs' and not (db / 'work/out/build.log').exists()
LINE = ('REEL ERROR: the reel does not fit its time: even the coarsest reel (every 4th frame, 13 pictures at 16 samples) needs about 9 '
        'minutes and had 3. Set "reel_min" in the run\'s config to 9 or more (every 4th frame 9), then repeat the lock; by hand: --minutes. '
        'There is no reel')
(lost / 'build.log').write_text('BUILD saved\n' + LINE + '\n')
record(db, 3)
assert take.ran_out(run, 'S1b') == LINE
late = dict(name='S1b', valid=False, frames=N)
try:
    s.require_authors('S1', [late])
    raise AssertionError('a shot without a locked version went on')
except s.Refused as e:
    assert type(e).__name__ == 'LockClock' and 'S1b' in str(e) and 'needs about 9 minutes' in str(e) and '"reel_min" (3' in str(e) and '"lock_min"' in str(e), str(e)
    assert len(e.resume) == 1 and 'take.py' in e.resume[0] and '--locks' in e.resume[0] and '--resume' in e.resume[0], e.resume
    assert 'min_shot_authors' not in ' '.join(s.ways_on(e)) and s.ways_on(e) == e.resume, s.ways_on(e)
    print('the scene waits:', str(e)[:400], '|', e.resume[0][:300], flush=True)
(lost / 'build.log').write_text('BUILD saved\nError: the shot has no camera\n')      # a failure of the work is no clock
assert take.ran_out(run, 'S1b') is None
try:
    s.require_authors('S1', [late])
    raise AssertionError('a shot without a locked version went on')
except s.Refused as e:
    assert type(e).__name__ == 'Refused' and 'needs' in str(e) and 'successful authors' in str(e), (type(e).__name__, str(e))
record(db, 124)                                         # the task was ended by its clock before anything was said
assert 'stopped at the end of its clock of %g minutes, before its check had ended' % was['minutes'] in take.ran_out(run, 'S1b')
(lost / 'build.log').write_text('LOCK needs about 30.0 more minutes\nLOCK CLOCK: the check of this long take does not fit its clock: it needs about 30 more '
                                       'minutes and the task has 9.0. Raise "lock_min" in the run\'s config by 22 or more, then repeat the lock. The check stops here\n')
record(db, 3)
assert take.ran_out(run, 'S1b').startswith('LOCK CLOCK:') and '"lock_min"' in take.ran_out(run, 'S1b')
(run / 'stage').mkdir(exist_ok=True)
tasks_before = sorted(p.name for p in (run / 'tasks').glob('*.json'))
assert take.relock(run, dry=True) == ['S1b'] and sorted(p.name for p in (run / 'tasks').glob('*.json')) == tasks_before
assert take.relock(run) == ['S1b']
aside = sorted(run.glob('relock-*'))
assert len(aside) == 1 and (aside[0] / 'tasks/lock_S1b.json').exists() and (aside[0] / 'done/lock_S1b.json').exists(), aside
assert (aside[0] / 's/lock_S1b/attempt-0001/out/build.log').exists() and not (run / 's/lock_S1b').exists() and not (run / 'q/done/lock_S1b.json').exists()
assert sorted(p.name for p in (run / 'tasks').glob('*.json')) == [n for n in tasks_before if n != 'lock_S1b.json'], 'only the lock that ran out is put aside'
assert (run / 'q/done/S1b.json').exists() and (run / 's/S1b').is_dir() and (run / 'q/done/lock_S1a.json').exists(), 'the author and the good lock stay'
assert take.relock(run) == [] and len(sorted(run.glob('relock-*'))) == 1
s.CFG.update(reel_min=9, lock_min=s.CFG['lock_min'] + 5)
db2 = s.lock('S1b', 'S1', [modb], 'wide')               # more time, the same question: handed out again, nobody is asked again
again = lib.read_json(run / 'tasks/lock_S1b.json')
assert again['cmd'] == was['cmd'] and again['question'] == was['question'] and again['minutes'] == was['minutes'] + 6 + 5, (again['minutes'], was['minutes'])
s.CFG.update(reel_min=3, lock_min=s.CFG['lock_min'] - 5)
assert s.lock('S1b', 'S1', [modb], 'wide') == db2       # a lock in the journal under other clocks: the same question, it keeps its deadline
assert lib.read_json(run / 'tasks/lock_S1b.json') == again
print('a lock that ran out of its clock: put aside alone, handed out again with %g minutes (it had %g)' % (again['minutes'], was['minutes']), flush=True)

# ---------------------------------------------------------------- 3b. the lock's way of calling it: --task
# The node writes the task's deadline into the work folder (DEADLINE). With --task the reel takes its time from
# there (what the lock's check left), fifteen seconds short of it, and says so; without --task the file is not read.
(own.parent / 'DEADLINE').write_text(str(int(time.time()) + 150))
said = blend(kit() / 'reel.py', '--shot', 'S1', '--task', '--width', '128', '--samples', '16', src=own / 'scene_s1.blend')
by_task = lib.read_json(own / 'check/reel.json')
assert by_task['clock'] == 'task' and 1.9 <= by_task['minutes'] <= 2.3 and by_task['asked']['minutes'] is None, (by_task['clock'], by_task['minutes'], by_task['asked'])
assert reel.problems(by_task, N, RX, RY, False) == [] and by_task['every'] == 4 and by_task['wall_s'] < 135, by_task
said = blend(kit() / 'reel.py', '--shot', 'S1', '--width', '128', '--samples', '16', src=own / 'scene_s1.blend')
assert lib.read_json(own / 'check/reel.json')['clock'] == 'default' and lib.read_json(own / 'check/reel.json')['minutes'] == 3.0
(own.parent / 'DEADLINE').unlink()
print('a reel called with --task: %.1f minutes from the task\'s clock, done in %.0f s' % (by_task['minutes'], by_task['wall_s']), flush=True)

# ---------------------------------------------------------------- 4. no partial reel
said = blend(kit() / 'reel.py', '--shot', 'S1', '--minutes', '0.5', src=own / 'scene_s1.blend', ok=False)
assert 'REEL ERROR' in said and not (own / 'check/reel.json').exists() and not (own / 'check/reel.mp4').exists(), said[-1500:]
assert 'the time of the reel is over' in said or ('"reel_min"' in said and 'needs about' in said and 'and had 0.5' in said), said[-1500:]
assert not list((own / 'check/reel').glob('f*.jpg')) or 'the time of the reel is over' in said, 'frames of a reel that was given up were left behind'
CUT = root / 'cut.py'
CUT.write_text("""
import bpy, sys
sc = bpy.context.scene
other = bpy.data.objects.new('CAM_other', bpy.data.cameras.new('CAM_other'))
sc.collection.objects.link(other)
other.location = (0, -30, 2)
for name, frame, cam in (('begin', 1, sc.camera), ('cut', 30, other), ('back', 31, sc.camera)):      # another camera for one frame
    mark = sc.timeline_markers.new(name, frame=frame)
    mark.camera = cam
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1], compress=True)
""")
cutdir = root / 'cut/out'
cutdir.mkdir(parents=True)
shutil.copyfile(out / 'contracts.json', cutdir / 'contracts.json')
blend(CUT, cutdir / 'scene_s1.blend', src=out / 'scene_s1.blend')
said = blend(kit() / 'reel.py', '--shot', 'S1', '--minutes', '3', src=cutdir / 'scene_s1.blend', ok=False)
assert 'REEL ERROR: the camera changes inside the shot: a marker at frame 30 binds CAM_other, the shot begins on CAM_S1' in said, said[-1500:]
assert not (cutdir / 'check/reel.json').exists()

# ---------------------------------------------------------------- 5. the whole length without a render
LONG = root / 'long.py'
LONG.write_text("""
import bpy, sys
sc = bpy.context.scene
for ob in bpy.data.objects:                         # every key of the shot from 1..48 to 1..960
    ad = ob.animation_data
    for fc in (ad.action.fcurves if ad and ad.action else []):
        for kp in fc.keyframe_points:
            for h in (kp.co, kp.handle_left, kp.handle_right):
                h[0] = 1 + (h[0] - 1) * 959.0 / 47.0
        fc.update()
sc.frame_start, sc.frame_end = 1, 960
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1], compress=True)
""")
blend(LONG, root / 'long.blend', src=out / 'scene_s1.blend')
# A one-minute clock used to reserve 67 seconds for a 960-frame film, leaving no time for a pass.
tiny = root / 'tiny'
tiny.mkdir()
shutil.copyfile(root / 'long.blend', tiny / 'scene_s1.blend')
blend(kit() / 'reel.py', '--shot', 'S1', '--minutes', '1', '--width', '32', '--samples', '16', '--every', '24',
      src=tiny / 'scene_s1.blend')
minute = lib.read_json(tiny / 'check/reel.json')
assert minute['frames'] == list(range(1, 961, 24)) + [960]
assert reel.film_frames(tiny / 'check/reel.mp4', ff) == 960
t0 = time.time()
said = blend(kit() / 'track.py', 'S1', root / 'track.json', src=root / 'long.blend')
whole_s = time.time() - t0
trk = lib.read_json(root / 'track.json')
cells = [c for c in trk['cells'] if c.get('path') and all(q is not None for q in c['path'])]
assert trk['frames'] == 960 and len(cells) >= 6 and all(len(c['path']) == 960 for c in cells), (trk['frames'], len(trk['cells']), len(cells))
line = [x for x in said.splitlines() if x.startswith('TRACK SAYS S1:')]
assert line, said[-1500:]
print('kit/track.py over 960 frames of the stand-in scene (%d things): %.1f s with the start of Blender; %d of %d points followed through every frame'
      % (len(trk['cells']), whole_s, len(cells), len(trk['cells'])), flush=True)
print(line[-1], flush=True)

import numpy as np  # noqa: E402

sys.path.insert(0, str(tree / 'kit'))
import motionview as mv  # noqa: E402

t0 = time.time()
w = mv.whole(trk)
assert w and w['frames'] == 960, w and w['frames']
print('kit/motionview.whole over those 960 frames: %.3f s; kind %s' % (time.time() - t0, w['kind']), flush=True)
FPS, W, H = 24.0, 3840, 2160
ts = np.arange(960) / FPS
wobble = 6.0 * np.sin(2 * np.pi * 4.0 * ts)         # four turns a second, six pixels of the full frame
cells = []
for i in range(3):
    for j in range(4):
        dist = 5.0 + j if i == 2 else 1e5 if i == 0 else 300.0 + j
        x0, y0 = (j + .5) * W / 4, (i + .5) * H / 3
        cells.append(dict(cell='abc'[i] + str(j + 1), thing='x', distance=dist,
                          path=[[x0 + 48.0 * tt, y0 + (b if i == 2 else 0.0)] for tt, b in zip(ts, wobble)]))
w = mv.whole(dict(frames=960, first=1, size=[W, H], fps=FPS, cells=cells))
assert w['frames'] == 960 and w['kind'] == 'regular' and w['near']['rms'] > 2.0, (w['kind'], w['near'])
sampled = wobble[::24]                              # what a reel of every 24th frame has of it
assert float(np.abs(wobble).max()) > 5.0 and float(np.abs(sampled - sampled[0]).max()) < 1e-6, 'a 4 Hz wobble should vanish at every 24th frame'
print('take_lock ok')
