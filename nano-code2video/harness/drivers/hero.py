#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Driver of the close-shot experiment: the same shot (a bowl of wonton soup, close) made by single sessions that
differ in model, reasoning effort and in whether they get the craft cards and library; then blind judging.

    python3 drivers/hero.py RUN [--term N]

RUN/config.json: arms (name, model codex|claude, pool hi|ult for Codex, cards true|false), reps, minutes, budget,
compare (pairs of arm names). Stages: 1-build (all sessions at once), 2-lock (build, save, 4K frame within the
budget, crops), 3-judge (pairs of 1:1 crops, blind, sides swapped; and each picture alone: photo or render)."""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import evidence
import lib  # noqa: E402
from lib import C, KIT, JUDGE, log, read_json, compiles, fill, cut, new_session, submit, wait, code_task, judge, judged, stage, daily, votes_for  # noqa: E402

RUN = Path(sys.argv[1]).resolve()
TERM = int(sys.argv[sys.argv.index('--term') + 1]) if '--term' in sys.argv else None
S = RUN / 's'
CFG = dict(arms=[dict(name='c_high_bare', model='codex', pool='hi', cards=False), dict(name='c_high_cards', model='codex', pool='hi', cards=True),
                 dict(name='c_ultra_cards', model='codex', pool='ult', cards=True), dict(name='f_bare', model='claude', cards=False),
                 dict(name='f_cards', model='claude', cards=True)],
           compare=[['c_high_cards', 'c_high_bare'], ['f_cards', 'f_bare'], ['c_ultra_cards', 'c_high_cards'], ['f_cards', 'c_high_cards'],
                    ['f_cards', 'c_ultra_cards']],
           reps=2, minutes=25, budget=150, judge_min=6, lock_min=12, fable_judges=True, kit_bare=str(HERE / 'kit_bare'), claude_effort=None)
if (RUN / 'config.json').exists():
    CFG.update(json.loads((RUN / 'config.json').read_text()))
LINE = '"A bowl of wonton soup on the counter of a street food stall, at dusk, just after rain."'
SUBJECT = 'a bowl of wonton soup.'
ARMS = {a['name']: a for a in CFG['arms']}


def sessions():
    return [('%s_%d' % (a['name'], r), a) for a in CFG['arms'] for r in range(1, CFG['reps'] + 1)]


def craft_calls(text):
    """How often the code calls the craft libraries, whatever name it imported them under."""
    import re
    n = 0
    for lib_name in ('craft', 'filmlook'):
        names = set(re.findall(r'import %s as (\w+)' % lib_name, text)) | set(re.findall(r'\b%s\b, *\w+ as (\w+)' % lib_name, text))
        if re.search(r'import [\w, ]*\b%s\b(?! as)' % lib_name, text):
            names.add(lib_name)
        n += sum(len(re.findall(r'(?<![\w.])%s\.\w+\(' % re.escape(a), text)) for a in names)
        for m in re.findall(r'from %s import ([\w, ]+)' % lib_name, text):
            n += sum(len(re.findall(r'(?<![\w.])%s\(' % re.escape(f.strip().split(' as ')[-1]), text)) for f in m.split(',') if f.strip())
    return n


def stage_build():
    task = (HERE / 'hero' / 'HEROTASK.md').read_text()
    for nm, a in sessions():
        kit = Path(CFG.get('kit') or KIT) if a['cards'] else Path(CFG['kit_bare'])
        text = fill(cut(task, 'CARDS', keep=a['cards']), MIN=CFG['minutes'], BUDGET=CFG['budget'])
        d = new_session(nm, text, 'hero ' + a['name'], files=[(HERE / 'hero' / 'herobuild.py', 'out/herobuild.py')],
                        pool=None if a['model'] == 'claude' else a.get('pool', 'hi'), kit=kit)
        kw = dict(kit=str(kit))
        if a['model'] == 'claude' and CFG.get('claude_effort'):
            kw['effort'] = CFG['claude_effort']
        if a['model'] == 'claude' and CFG.get('claude_topup'):
            kw['topup'] = int(CFG['claude_topup'])
        submit(nm, d, kind='claude' if a['model'] == 'claude' else 'codex', minutes=CFG['minutes'], **kw)
    recs = wait([nm for nm, _ in sessions()])
    res = dict(sessions={})
    for nm, a in sessions():
        out = S / nm / 'work' / 'out'
        ok = bool(evidence.admit(S / nm) and compiles(out / 'hero.py'))
        uses = craft_calls(''.join(p.read_text() for p in out.glob('*.py') if p.name != 'herobuild.py')) if ok else 0
        res['sessions'][nm] = dict(arm=a['name'], rc=recs[nm].get('rc'), tries=recs[nm].get('tries'), delivered=ok, craft_calls=uses,
                                   minutes=round((recs[nm]['end'] - recs[nm]['start']) / 60, 1) if recs[nm].get('start') else None,
                                   usage=recs[nm].get('usage'), limit_lines=recs[nm].get('limit_lines'))
    log('sessions ended:', {k: (v['rc'], v['delivered'], v['craft_calls']) for k, v in res['sessions'].items()})
    return res


def stage_lock(bd):
    todo = []
    for nm, e in bd['sessions'].items():
        if not e['delivered']:
            continue
        out = S / nm / 'work' / 'out'
        files = [(p, 'out/' + p.name) for p in out.glob('*.py') if p.name != 'herobuild.py'] + [(HERE / 'hero' / 'herobuild.py', 'out/herobuild.py')]
        code_task('lock_' + nm, files, 'cd ~/work && blender -b --factory-startup -t 8 --python-exit-code 1 -P out/herobuild.py -- --save > out/build.log 2>&1 && '
                  'blender -b --disable-autoexec out/hero.blend -t 8 --python-exit-code 1 -P ~/kit/herocheck.py -- %d >> out/build.log 2>&1' % CFG['budget'],
                  minutes=CFG['lock_min'], excl=True)
        todo.append(nm)
    wait(['lock_' + n for n in todo])
    res = dict(locked={})
    for nm in todo:
        ck = S / ('lock_' + nm) / 'work' / 'out' / 'check'
        chk = read_json(ck / 'check.json')
        def verify(out):
            evidence.require(chk['not_black'] is True and not chk['errors'], 'hero check')
            for file, size in [('hero_f060.png',(3840,2160)), ('frame.jpg',(1920,1080)), ('strip.png',(2880,540)),
                               ('crop_c.png',(960,960)), ('crop_s.png',(960,960))]:
                evidence.picture(out / 'check' / file, size)
            for frame in (1,60,120):
                evidence.picture(out / 'check' / ('small_f%03d.png' % frame), (960,540))
            return True
        ok = bool(evidence.admit(S / ('lock_' + nm), verify))
        res['locked'][nm] = dict(valid=ok, dir=str(ck), check=chk)
        if ok:
            res['locked'][nm]['crops'] = {n: evidence.digest(ck / n) for n in ('crop_c.png', 'crop_s.png')}
            daily(nm, ck, 'frame.jpg')
            daily(nm, ck, 'crop_*.png')
            daily(nm, ck, 'strip.png')
    log('locked:', {k: (v['valid'], (v['check'] or {}).get('mid_frame_s')) for k, v in res['locked'].items()})
    return res


def stage_judge(lk):
    ok = {nm: v for nm, v in lk['locked'].items() if v['valid']}
    for row in ok.values():
        for name in ('crop_c.png', 'crop_s.png'):
            path = Path(row['dir']) / name
            if path.is_symlink() or evidence.digest(path) != row['crops'][name]:
                raise RuntimeError('changed hero crop ' + str(path))
    models = ['codex', 'codex'] + (['claude'] if CFG['fable_judges'] else [])
    ask, n = [], 0
    real, photo = fill((JUDGE / 'REAL.md').read_text(), SCENE_LINE=LINE, SUBJECT=SUBJECT, VIEW='Both pictures are 960 x 960 crops at 1:1 from frame 60 of a 3840 x 2160 render.'), fill((JUDGE / 'PHOTO.md').read_text(), SUBJECT=SUBJECT.rstrip('.'))
    for a, b in CFG['compare']:
        for ra in range(1, CFG['reps'] + 1):
            for rb in range(1, CFG['reps'] + 1):
                na, nb = '%s_%d' % (a, ra), '%s_%d' % (b, rb)
                if na not in ok or nb not in ok:
                    continue
                for view in ('crop_c', 'crop_s'):
                    for j, model in enumerate(models):
                        n += 1
                        flip = (n + j) % 2 == 1
                        pa, pb = Path(ok[na]['dir']) / (view + '.png'), Path(ok[nb]['dir']) / (view + '.png')
                        left, right = (pb, pa) if flip else (pa, pb)
                        pics = [(left, 'LEFT.png'), (right, 'RIGHT.png')]
                        nm = 'rj_%03d_%d' % (n, j)
                        judge(nm, real, pics, 'real_schema.json', minutes=CFG['judge_min'], model=model)
                        ask.append((nm, real, pics, 'real_schema.json', model, flip, (a, b, na, nb, view)))
    for nm_ in sorted(ok):
        for j, model in enumerate(models):
            pics = [(Path(ok[nm_]['dir']) / 'crop_c.png', 'PICTURE.png')]
            nm = 'ph_%s_%d' % (nm_, j)
            judge(nm, photo, pics, 'photo_schema.json', minutes=CFG['judge_min'], model=model)
            ask.append((nm, photo, pics, 'photo_schema.json', model, False, ('photo', nm_)))
    got = judged([x[:5] for x in ask], minutes=CFG['judge_min'])
    res = dict(pairs={}, photo={}, items=[])
    for nm, _, _, _, model, flip, info in ask:
        ans = got.get(nm) or {}
        res['items'].append(dict(judge=nm, model=model, flip=flip, info=info, answer=ans))
    for a, b in CFG['compare']:
        e = {}
        for who in ('all', 'codex', 'claude'):
            its = [x for x in res['items'] if x['info'][:2] == (a, b) and (who == 'all' or x['model'] == who)]
            for q in ('more_real', 'finer_detail'):
                v = votes_for([(x['answer'].get(q), x['flip']) for x in its if x['answer'].get(q)])
                e['%s_%s' % (q, who)] = {a: v[0], b: v[1], 'tie': v[2]}
        res['pairs']['%s vs %s' % (a, b)] = e
    for arm in ARMS:
        its = [x for x in res['items'] if x['info'][0] == 'photo' and x['info'][1].rsplit('_', 1)[0] == arm and x['answer']]
        res['photo'][arm] = dict(pictures=len({x['info'][1] for x in its}), votes=len(its), photo=sum(1 for x in its if x['answer'].get('photo_or_render') == 'photo'),
                                 mean_score=round(sum(x['answer'].get('real_score', 0) for x in its) / max(1, len(its)), 2),
                                 by_model={m: '%d/%d' % (sum(1 for x in its if x['model'] == m and x['answer'].get('photo_or_render') == 'photo'),
                                                         sum(1 for x in its if x['model'] == m)) for m in ('codex', 'claude')})
    for k, v in res['pairs'].items():
        log(k, 'more real:', v['more_real_all'], 'finer:', v['finer_detail_all'])
    log('photo or render:', res['photo'])
    return res


def main():
    lib.init(RUN, TERM)
    log('close-shot experiment starts; arms', list(ARMS), 'reps', CFG['reps'])
    try:
        bd = stage('1-build', stage_build)
        lk = stage('2-lock', lambda: stage_lock(bd))
        stage('3-judge', lambda: stage_judge(lk))
        rc = 0
    except Exception as e:
        rc = lib.failed(RUN, e)
    return lib.finish(rc)


if __name__ == '__main__':
    sys.exit(main())
