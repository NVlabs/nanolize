#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Blind comparison of finished runs of the same scene (arms of an experiment), on their final rendered frames.

    python3 drivers/compare.py RUN [--term N]

RUN/config.json: arms {name: run folder}, pairs [[a, b], ...], scene_line, shots (ids in film order with their
sizes), fable. Every arm is treated the same way, from the 4K frames its farm rendered: the middle frame of each
shot reduced to 1920 wide, five 960 x 960 crops at 1:1 at fixed places, and a strip of four frames. Stages:
1-views (made on the scheduler's node with ffmpeg), 2-judge (pairs: things, detail, realism, frame, motion; and
each picture alone: photo or render)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import evidence
import lib  # noqa: E402
from lib import C, JUDGE, FF, log, read_json, fill, judge, judged, stage, votes_for  # noqa: E402

RUN = Path(sys.argv[1]).resolve()
TERM = int(sys.argv[sys.argv.index('--term') + 1]) if '--term' in sys.argv else None
CFG = dict(arms={}, pairs=[], scene_line='', shots=[['S1', 'wide'], ['S2', 'medium'], ['S3', 'close']], frames=120, fable=True, judge_min=6,
           codex=2, fable_views=['frame', 'crop_c', 'strip'], photo=True, res=[3840, 2160])
if (RUN / 'config.json').exists():
    CFG.update(json.loads((RUN / 'config.json').read_text()))
K = CFG['res'][0] / 3840                               # the crop places are given for 3840 x 2160
CROPS = {k: (int(x * K), int(y * K)) for k, (x, y) in dict(crop_c=(1440, 600), crop_l=(420, 700), crop_r=(2460, 700), crop_b=(1440, 1180), crop_t=(1440, 60)).items()}
CW = int(960 * K)
V = RUN / 'views'


def ff(args):
    name = Path(args[-1]).stem
    w, h = CFG['res']
    if name == 'strip':
        size = tuple(2*x for x in evidence.thumbnail(w, h, min(960, w)))
    elif name == 'frame':
        size = evidence.thumbnail(w, h, min(1920, w))
    else:
        size = (CW, CW)
    return evidence.derive([FF, '-y', '-loglevel', 'error', '-xerror'] + args, size)


def samples(n):
    return [1, 1 + (n - 1) // 3, 1 + 2 * (n - 1) // 3, n]


def stage_views():
    res, lengths = {}, {}
    for arm, folder in CFG['arms'].items():
        run = Path(folder)
        plan = read_json(run / 'farm' / 'plan.json', {})
        gi = {g['sid']: i for i, g in enumerate(plan.get('groups', []))}
        res[arm] = {}
        lengths[arm] = {g['sid']: g.get('length',g['frames']) for g in plan.get('groups', [])}
        for sid, size in CFG['shots']:
            d = V / arm / sid
            d.mkdir(parents=True, exist_ok=True)
            if sid not in gi:
                res[arm][sid] = False
                continue
            fr = lambda f: str(run / 'farm' / 'out' / ('%04d.png' % ((gi[sid] + 1) * 1000 + f)))   # noqa: E731
            n = lengths[arm][sid]
            picked = plan['groups'][gi[sid]].get('pick')
            if picked and not set(samples(n) + [(1 + n) // 2]) <= set(picked):
                res[arm][sid] = False
                continue
            mid = fr((1 + n) // 2)
            ok = Path(mid).exists() and ff(['-i', mid, '-vf', 'scale=%d:-2:flags=lanczos' % min(1920, CFG['res'][0]), str(d / 'frame.png')])
            for k, (x, y) in CROPS.items():
                ok = ok and ff(['-i', mid, '-vf', 'crop=%d:%d:%d:%d' % (CW, CW, x, y), str(d / (k + '.png'))])
            four = [fr(f) for f in samples(n)]
            ins = sum((['-i', p] for p in four), [])
            ok = ok and all(Path(p).exists() for p in four) and ff(ins + ['-filter_complex',
                                                                         ''.join('[%d:v]scale=%d:-2[s%d];' % (i, min(960, CFG['res'][0]), i) for i in range(4)) +
                                                                         '[s0][s1]hstack[a];[s2][s3]hstack[b];[a][b]vstack', '-frames:v', '1', str(d / 'strip.png')])
            res[arm][sid] = bool(ok)
    log('views:', res)
    return dict(ok=res, lengths=lengths,
                samples={arm: {sid: samples(n) for sid, n in shots.items()} for arm, shots in lengths.items()},
                middle={arm: {sid: (1+n)//2 for sid, n in shots.items()} for arm, shots in lengths.items()})


def stage_judge(vw):
    ask, n = [], 0
    xp, mo, ph = (JUDGE / 'XPAIR.md').read_text(), (JUDGE / 'MOTION.md').read_text(), (JUDGE / 'PHOTO.md').read_text()
    for a, b in CFG['pairs']:
        for sid, size in CFG['shots']:
            if not (vw['ok'].get(a, {}).get(sid) and vw['ok'].get(b, {}).get(sid)):
                continue
            for view in ['frame'] + list(CROPS) + ['strip']:
                models = ['codex'] * CFG['codex'] + (['claude'] if CFG['fable'] and view in CFG['fable_views'] else [])
                for j, model in enumerate(models):
                    n += 1
                    flip = (n + j) % 2 == 1
                    pa, pb = V / a / sid / (view + '.png'), V / b / sid / (view + '.png')
                    left, right = (pb, pa) if flip else (pa, pb)
                    pics = [(left, 'LEFT.png'), (right, 'RIGHT.png')]
                    nm = 'x_%04d_%d' % (n, j)
                    x,y = (b,a) if flip else (a,b)
                    l,r = (vw['lengths'][k][sid] for k in (x,y))
                    timing = 'At 24 fps, LEFT runs for %d frames (%g seconds) and RIGHT for %d frames (%g seconds).' % (l,l/24,r,r/24)
                    def pair(key, arm):
                        field = vw[key]
                        return field[arm][sid] if isinstance(field, dict) else field
                    if view == 'strip':
                        sequence = ' '.join('%s shows frames %s in row order.' % (
                            side, ', '.join(map(str, pair('samples', arm)))) for side, arm in [('LEFT', x), ('RIGHT', y)])
                        prompt, schema = fill(mo, SCENE_LINE=CFG['scene_line'],
                            VIEW=timing + ' ' + sequence), 'better_schema.json'
                    else:
                        desc = ('the whole frame supplied %d pixels wide' % min(1920,CFG['res'][0]) if view == 'frame'
                                else 'a %d x %d crop at 1:1 starting at (%d, %d)' % (CW,CW,*CROPS[view]))
                        prompt, schema = fill(xp, SCENE_LINE=CFG['scene_line'], SHOT='the %s shot' % size,
                                              VIEW='Both show %s. LEFT is frame %d, RIGHT is frame %d. %s' %
                                              (desc, pair('middle', x), pair('middle', y), timing)), 'xpair_schema.json'
                    judge(nm, prompt, pics, schema, minutes=CFG['judge_min'], model=model)
                    ask.append((nm, prompt, pics, schema, model, flip, (a, b, sid, view)))
    if CFG['photo']:
        for arm in CFG['arms']:
            for sid, size in CFG['shots']:
                if not vw['ok'].get(arm, {}).get(sid):
                    continue
                for view in ('frame', 'crop_c'):
                    for j, model in enumerate(['codex'] * CFG['codex'] + (['claude'] if CFG['fable'] else [])):
                        nm = 'p_%s_%s_%s_%d' % (arm, sid, view, j)
                        pics = [(V / arm / sid / (view + '.png'), 'PICTURE.png')]
                        line = (CFG.get('subjects') or {}).get(arm) or CFG['scene_line']
                        prompt = fill(ph, SUBJECT='a place: ' + line.strip('"').rstrip('.'))
                        judge(nm, prompt, pics, 'photo_schema.json', minutes=CFG['judge_min'], model=model)
                        ask.append((nm, prompt, pics, 'photo_schema.json', model, False, ('photo', arm, sid, view)))
    got = judged([x[:5] for x in ask], minutes=CFG['judge_min'])
    items = [dict(judge=x[0], model=x[4], flip=x[5], info=list(x[6]), answer=got.get(x[0]) or {}) for x in ask]
    res = dict(items=items, pairs={}, photo={}, no_answer=sum(1 for i in items if not i['answer']))
    for a, b in CFG['pairs']:
        e = {}
        mine = [i for i in items if i['info'][:2] == [a, b]]
        for q in ('more_things', 'finer_detail', 'more_real', 'better_frame', 'better'):
            for who in ('all', 'codex', 'claude') + tuple(s for s, _ in CFG['shots']):
                its = [i for i in mine if i['answer'].get(q) and (who == 'all' or i['model'] == who or i['info'][2] == who)]
                v = votes_for([(i['answer'][q], i['flip']) for i in its])
                e['%s/%s' % ('more_alive' if q == 'better' else q, who)] = [v[0], v[1], v[2]]
        res['pairs']['%s vs %s' % (a, b)] = e
        log('%s vs %s:' % (a, b), {k.split('/')[0]: v for k, v in e.items() if k.endswith('/all')})
    for arm in CFG['arms']:
        its = [i for i in items if i['info'][0] == 'photo' and i['info'][1] == arm and i['answer']]
        res['photo'][arm] = dict(votes=len(its), photo=sum(1 for i in its if i['answer'].get('photo_or_render') == 'photo'),
                                 mean_score=round(sum(i['answer'].get('real_score', 0) for i in its) / max(1, len(its)), 2),
                                 by_shot={s: '%d/%d' % (sum(1 for i in its if i['info'][2] == s and i['answer'].get('photo_or_render') == 'photo'),
                                                        sum(1 for i in its if i['info'][2] == s)) for s, _ in CFG['shots']})
    log('photo or render:', res['photo'])
    return res


def main():
    lib.init(RUN, TERM)
    log('comparison starts; arms', list(CFG['arms']), 'pairs', CFG['pairs'])
    try:
        vw = stage('1-views', stage_views)
        stage('2-judge', lambda: stage_judge(vw))
        rc = 0
    except Exception as e:
        rc = lib.failed(RUN, e)
    return lib.finish(rc)


if __name__ == '__main__':
    sys.exit(main())
