# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The farm stage on the stand-in scene (see _scene.py): no model, no Blender, no GPU.

1. No `handle` and no new config key: farm/plan.json and the chunks in farm/todo are, key for key and byte for byte,
   what the scheduler wrote before the price was kept beside the plan (the old rule is written out below), and no
   extra frame is asked for anywhere.
2. The forecast (RUN/farm_forecast.json) is written from the files that were chosen as soon as the shots are locked,
   again after the fix, after the finish and when the plan is written, and says which stage wrote it and what its
   price is made of; from the opening on RUN/farm_need.json carries the price of now.
3. `handle: 2` in the config: the plan carries it, the extra frames wait in farm/late and nowhere else, and a scene
   whose extra frames never come ends as well as any other: nothing waits for them, the film stage says what is
   there. A shot's own `handle` wins over the config.
"""
import ast
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import farmprice as fp  # noqa: E402
import fq  # noqa: E402
import lib  # noqa: E402
import release  # noqa: E402

root = Path(tempfile.mkdtemp(prefix='farm_same-'))
N, MID = 12, 6


def scene(run, kill=None):
    env = dict(os.environ, CASE='healthy')
    env.pop('KILL', None)
    if kill:
        env['KILL'] = kill
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=600)
    return p.returncode, p.stdout


def read(p):
    return json.loads(Path(p).read_text())


def old_rule(run, cfg):
    """farm/plan.json's groups and the chunks {name: text} as stage_farm made them before this change."""
    fx = read(run / 'stage/5b-look.json')
    groups, chunks, ci = [], {}, 0
    for s in read(run / 'hand/contracts.json')['shots']:
        f = fx['shots'][s['id']]
        est = float((f.get('timing') or {}).get('est_frame_s') or cfg['budget'][s['size']])
        pick = sorted({int(x) for x in (cfg.get('farm_frames') or []) if 1 <= int(x) <= s['frames']})
        groups.append(dict(sid=s['id'], blend=f['blend'], expect_s=est, frames=len(pick) or s['frames'], length=s['frames'],
                           pick=pick or None, version=f['version'], sha256=hashlib.sha256(Path(f['blend']).read_bytes()).hexdigest()))
    for gi, g in enumerate(groups):
        per = int(max(2, min(8, round(200 / max(g['expect_s'], 1)))))
        ids = [(gi + 1) * 1000 + f for f in (g.get('pick') or range(1, g['frames'] + 1))]
        for k in range(0, len(ids), per):
            part = ids[k:k + per]
            chunks['g%02d_c%04d_e%05d.json' % (gi, ci, int(round(g['expect_s'] * len(part))))] = json.dumps(dict(frames=part, group=[gi, g['sid']]))
            ci += 1
    return groups, chunks


def same_as_before(run, cfg, handle=None):
    plan = read(run / 'farm/plan.json')
    groups, chunks = old_rule(run, cfg)
    if handle:
        for g in groups:
            g['handle'] = handle
    assert list(plan) == ['groups', 'created', 'chunks', 'lost'] and plan['chunks'] == len(chunks) and plan['lost'] == [], plan
    assert plan['groups'] == groups and [list(g) for g in plan['groups']] == [list(g) for g in groups], (plan['groups'], groups)
    todo = {n: (run / 'farm/todo' / n).read_text() for n in os.listdir(run / 'farm/todo')}
    assert todo == chunks, (todo, chunks)             # (the stand-in farm leaves the chunks where they are)
    return plan, chunks


# ---------------------------------------------------------------- 1 and 2: the scene as it always was
run = root / 'plain'
t0 = time.time()
rc, out = scene(run, 'before_5-fix')                  # the shots are locked and chosen, the fix stage has run but not ended
assert rc == -signal.SIGKILL and 'KILL before 5-fix.json' in out, out[-3000:]
cfg = read(run / 'config.json')
assert 'handle' not in cfg and 'farm_order' not in cfg and cfg['farm_frames'] == [1, MID, N]
fc = read(run / 'farm_forecast.json')
sh = read(run / 'stage/4-shots.json')
# the stand-in lock check carries an estimate and no measured frame: 2 shots x 3 chosen frames at 1 s
assert fc['stage'] == '4-shots' and fc['frames'] == 6 and fc['source'] == dict(estimate=6, at='measured') and fc['measured'] is True, fc
assert abs(fc['gpu_hours'] - 6 / 3600) < 1e-9 and fc['handle_gpu_hours'] == 0 and set(fc['by_shot']) == {'S1', 'S2'}, fc
assert fc['by_shot']['S1'] == dict(frames=3, frame_s=1.0, source='estimate'), fc
# when the farm opens: from this run's own six lock checks and six authors, not from the stages' limits. The
# stand-in sessions end at once, and a session counts for at least half its limit: half of fix_min (10) and no more
assert fc['at_from']['locks'] == 6 and fc['at_from']['sessions'] == 6 and fc['at_from']['fix_min'] == 10 and fc['at_from']['finish'] is True, fc
assert sh['_end'] + 299 < fc['at'] < sh['_end'] + 330, (fc['at'] - sh['_end'], fc)
assert t0 <= fc['written'] <= time.time() and not (run / 'farm/open').exists() and not (run / 'farm_need.json').exists()
rc, out = scene(run, 'before_5b-look')
assert rc == -signal.SIGKILL and 'KILL before 5b-look.json' in out, out[-3000:]
fc = read(run / 'farm_forecast.json')
assert fc['stage'] == '5-fix' and fc['frames'] == 6 and fc['source'] == dict(estimate=6, at='measured'), fc
assert fc['written'] <= fc['at'] < fc['written'] + 30, fc      # the finish: as long as a lock check of this run took
rc, out = scene(run)
assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), out[-3000:]
plan, chunks = same_as_before(run, cfg)
assert len(chunks) == 2 and all('handle' not in g for g in plan['groups'])
assert os.listdir(run / 'farm/late') == [] and not (run / 'farm/handles').exists()
assert sorted(p.name for p in (run / 'farm/out').glob('*.png')) == ['1001.png', '1006.png', '1012.png', '2001.png', '2006.png', '2012.png']
fc = read(run / 'farm_forecast.json')                 # the last one: written with the plan
opened = read(run / 'farm/open')
assert fc['stage'] == '6-farm' and fc['measured'] is True and fc['frames'] == 6 and fc['at'] <= opened, fc
# a shot whose finish won is priced by the finish's own middle frame (the stand-in finish measures one, the stand-in
# lock check does not), the others by the lock check's estimate
won = [sid for sid, f in read(run / 'stage/5b-look.json')['shots'].items() if f.get('look')]
want = dict({k: v for k, v in dict(measured=3 * len(won), estimate=3 * (2 - len(won))).items() if v}, at='now')
assert fc['source'] == want and {sid: v['source'] for sid, v in fc['by_shot'].items()} == {
    sid: 'measured' if sid in won else 'estimate' for sid in ('S1', 'S2')}, (fc, won)
need = read(run / 'farm_need.json')
for key in ('frames', 'gpu_hours', 'opened', 'plan_gpu_hours', 'now_gpu_hours', 'remaining_gpu_hours', 'remaining_frames', 'handle_frames',
            'handle_gpu_hours', 'handle_remaining_gpu_hours', 'source', 'ratio', 'updated', 'by_shot'):
    assert key in need, key
assert need['frames'] == 6 and need['opened'] == opened and abs(need['gpu_hours'] - 6 / 3600) < 1e-9 and need['handle_frames'] == 0, need
assert need['remaining_frames'] == 0 and need['remaining_gpu_hours'] == 0 and need['updated'] >= opened, need
price = read(run / 'farm/price.json')
assert price['order'] == 'spread' and [g['sid'] for g in price['groups']] == ['S1', 'S2'] and price['groups'][0]['chunks'] == [0, 1], price
assert all(g['plan_s'] == 1 and g['frame_s'] == 1 and g['published'] == 3 and 'handle' not in g for g in price['groups']), price
ev = [json.loads(x) for x in (run / 'events.jsonl').read_text().splitlines()]
told = [(e['stage'], e['frames']) for e in ev if e['ev'] == 'forecast']
assert [x for x in told if x[0] != 'start'][:1] == [('4-shots', 6)] and told[-1] == ('6-farm', 6) and ('5-fix', 6) in told and ('5b-look', 6) in told, told
assert told[0][0] == 'start' and [(e['what'], e['frames']) for e in ev if e['ev'] == 'price'] == [('open', 6)], told
farm = read(run / 'stage/6-farm.json')
assert farm['frames'] == 6 and farm['chunks'] == 2 and 'handle' not in farm and abs(farm['price']['open_gpu_h'] - 6 / 3600) < 1e-9, farm
assert 'handles' not in read(run / 'stage/7-film.json')
print('no handle, no new key: plan and chunks as before (%s); forecast at 4-shots, 5-fix and with the plan; need and price written' % sorted(chunks),
      flush=True)

# ---------------------------------------------------------------- 3: extra frames that never come
run = root / 'handle'
for pool, n in (('hi', 45), ('med', 280)):
    for i in range(n):
        (run / 'homes' / pool / str(i)).mkdir(parents=True)
cfg = dict(cfg, handle=2)
del cfg['farm_frames']                                # whole shots: only they can be lengthened
(run / 'config.json').write_text(json.dumps(cfg))
(run / 'sched.json').write_text(json.dumps(dict(script='sched.py')))
release.pin(run, cfg, 'sched.py')
rc, out = scene(run)
assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), out[-3000:]
plan, chunks = same_as_before(run, cfg, handle=2)     # the same chunks of the shots' own frames, `handle` the only new key
assert len(chunks) == 4 and all(not fq.is_late(n) for n in chunks)
late = {n: read(run / 'farm/late' / n) for n in os.listdir(run / 'farm/late')}
assert late == {'h00_c0004_e00004.json': dict(frames=[1000, 1013, 999, 1014], group=[0, 'S1'], handle=2),
                'h01_c0005_e00004.json': dict(frames=[2000, 2013, 1999, 2014], group=[1, 'S2'], handle=2)}, late
assert len(list((run / 'farm/out').glob('*.png'))) == 2 * N and not (run / 'farm/handles').exists()
need = read(run / 'farm_need.json')
assert need['frames'] == 2 * N and need['handle_frames'] == 8 and abs(need['handle_gpu_hours'] - 8 / 3600) < 1e-9, need
assert abs(need['handle_remaining_gpu_hours'] - 8 / 3600) < 1e-9 and need['remaining_frames'] == 0 and need['remaining_gpu_hours'] == 0, need
assert abs(read(run / 'farm_forecast.json')['handle_gpu_hours'] - 8 / 3600) < 1e-9
farm, film = read(run / 'stage/6-farm.json'), read(run / 'stage/7-film.json')
assert farm['frames'] == 2 * N and farm['handle'] == dict(S1=2, S2=2) and 'handle_short' not in farm, farm
assert film['handles'] == dict(S1=dict(asked=2, have=0, frames=0), S2=dict(asked=2, have=0, frames=0)), film['handles']
assert [g.get('handle') for g in read(run / 'farm/price.json')['groups']] == [2, 2]
print('handle 2: in the plan and in farm/late only; none came, the scene ended, the film stage says so', flush=True)

# the authors of a shot with extra frames are told so in one sentence; without a handle no prompt knows of it, and
# the two runs' prompts differ by that sentence alone
SAID = re.compile(r"The cut may lengthen this shot, so its motion, the camera's too, must (continue 2 frames beyond both ends:\n"
                  r"before frame 1 and after frame %d\.|still continue 2 frames beyond both ends\.)\n" % N)
texts = {name: {str(p.relative_to(root / name)): p.read_text() for p in (root / name).rglob('PROMPT.md')} for name in ('plain', 'handle')}
told = sorted(k for k, t in texts['handle'].items() if 'beyond both ends' in t)
assert told and len(told) < len(texts['handle']) and not any('beyond both ends' in t or 'HANDLE' in t for t in texts['plain'].values()), told
both = [k for k in told if k in texts['plain']]       # (the same sessions of the two runs)
assert both, (told, sorted(texts['plain']))
for k in both:
    assert len(SAID.findall(texts['handle'][k])) == 1 and SAID.sub('', texts['handle'][k]) == texts['plain'][k], k
# cut out, the sentence leaves nothing behind: the role texts are what they were before, line for line
for name in ('SHOT.md', 'FIX.md', 'SOLO.md'):
    raw = (tree / 'roles' / name).read_text()
    lines, keep, inside = raw.splitlines(keepends=True), [], False
    for ln in lines:
        if ln == '<!--HANDLE-->\n':
            inside = True
        elif ln == '<!--/HANDLE-->\n':
            inside = False
        elif not inside:
            keep.append(ln)
    assert raw.count('<!--HANDLE-->\n') == 1 and lib.cut(raw, 'HANDLE', keep=False) == ''.join(keep) and 'HANDLE' not in ''.join(keep), name
    assert '@HANDLE@ frames beyond both' in lib.cut(raw, 'HANDLE', keep=True) and '<!--' not in lib.cut(raw, 'HANDLE', keep=True).split('beyond both')[0][-200:], name
print('handle 2: %d prompts say that the motion must go on beyond both ends; with no handle none does' % len(told), flush=True)

# a shot's own `handle` wins over the config; chosen frames have none (the function, taken out of the scheduler)
src = (tree / 'sched.py').read_text()
defs = {n.name: ast.get_source_segment(src, n) for n in ast.parse(src).body if isinstance(n, ast.FunctionDef)}


def taken_out(ns, *names):
    """The scheduler's functions of these names, run in `ns`: by name, wherever they stand in the file."""
    for name in names:
        exec(defs[name], ns)
    return [ns[name] for name in names]


of, = taken_out(dict(farmprice=fp, CFG=dict(handle=3), picks=lambda shot: shot.get('_pick') or []), 'handle_of')
assert of({}) == 3 and of(dict(handle=0)) == 0 and of(dict(handle=5)) == 5 and of(dict(handle=500)) == fp.MAX_HANDLE
assert of(dict(handle=5, _pick=[1, 6])) == 0 and of(dict(handle='x')) == 0
of.__globals__['CFG'] = {}
assert of({}) == 0 and of(dict(handle=1)) == 1

# where the price of a shot is read from (the function, taken out of the scheduler): the finish that won, the lock
# check's measured middle frame, its estimate, the budget
d = root / 'price'
for name, rec in (('a/out/scene_s1.blend.json', dict(mid_frame_s=7.5)), ('a/out/check/check.json', dict(mid_frame_s=5.0)),
                  ('b/out/scene_s1.blend.json', dict(errors=[])), ('b/out/check/check.json', dict(mid_frame_s=5.0)),
                  ('c/out/check/check.json', dict(timing=dict(est_frame_s=30))),
                  ('e/out/check/check.json', dict(mid_frame_s=5.0, shutter=dict(proofs='off'))),       # sharp stills of a file with blur
                  ('f/out/check/check.json', dict(mid_frame_s=5.0, shutter=dict(proofs='as_file'), farm_frame=dict(seconds=5.0, by='still'))),
                  ('g/out/check/check.json', dict(mid_frame_s=5.0, shutter=dict(proofs='off'), farm_frame=dict(seconds=6.2, by='frame'))),
                  ('h/out/check/check.json', dict(mid_frame_s=5.0, shutter=dict(proofs='off'), farm_frame=dict(seconds=None, by='no time')))):
    (d / name).parent.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(json.dumps(rec))


def read_json(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return default


_, price, asis_s = taken_out(dict(farmprice=fp, CFG=dict(budget=dict(wide=300, medium=200, close=100)), read_json=read_json, Path=Path),
                             'stills_sharp', 'price_of', 'asis_s')
shot = dict(id='S1', size='close')
blend = lambda k: str(d / k / 'out' / 'scene_s1.blend')
assert price(shot, dict(look='dim', blend=blend('a'), dir=str(d / 'a/out'), timing=dict(est_frame_s=100))) == (7.5, 'measured')    # the finish
assert price(shot, dict(blend=blend('a'), dir=str(d / 'a/out'), timing=dict(est_frame_s=100))) == (5.0, 'measured')                # no finish won
assert price(shot, dict(look='dim', blend=blend('b'), dir=str(d / 'b/out'))) == (5.0, 'measured')        # a finish report without a time
assert price(shot, dict(dir=str(d / 'c/out'), timing=dict(est_frame_s=30))) == (30.0, 'estimate')
assert price(shot, dict(dir=str(d / 'none'))) == (100.0, 'budget') and price(dict(id='S2'), {}) == (200.0, 'budget')
# the lock's stills without the motion blur of its file: its time is a floor, and a frame rendered like the farm's goes first
assert price(shot, dict(dir=str(d / 'e/out'), timing=dict(est_frame_s=100))) == (5.0, 'still')
assert price(shot, dict(dir=str(d / 'f/out'), timing=dict(est_frame_s=100))) == (5.0, 'measured')
assert price(shot, dict(dir=str(d / 'e/out'), timing=dict(est_frame_s=100)), 6.5) == (6.5, 'measured')            # the file as it is, at the finish stage
assert price(shot, dict(look='dim', blend=blend('a'), dir=str(d / 'e/out')), 6.5) == (7.5, 'measured')            # the finish that won
assert price(shot, dict(dir=str(d / 'e/out')), 0) == (5.0, 'still')
# the lock timed the frame once more with its blur: that is the price; a lock that had no time for it gives the floor
assert price(shot, dict(dir=str(d / 'g/out'), timing=dict(est_frame_s=100))) == (6.2, 'timed')
assert price(shot, dict(dir=str(d / 'h/out'), timing=dict(est_frame_s=100))) == (5.0, 'still')
assert price(shot, dict(dir=str(d / 'g/out')), 6.5) == (6.5, 'measured') and price(shot, dict(look='dim', blend=blend('a'), dir=str(d / 'g/out'))) == (7.5, 'measured')
look = dict(look=dict(S1=dict(winner='asis', asis=dict(task='lk_S1_asis', ok=True, mid_frame_s=6.5)), S2=dict(winner='asis'),
                      S3=dict(winner='asis', asis=dict(ok=False, mid_frame_s=None))))
assert [asis_s(look, x) for x in ('S1', 'S2', 'S3', 'S4')] == [6.5, None, None, None] and asis_s(None, 'S1') is None and asis_s({}, 'S1') is None
print('farm_same PASS')
