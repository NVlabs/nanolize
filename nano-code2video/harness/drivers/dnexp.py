#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Sampling and denoise check on finished shots: is the painted look of close views made by the denoiser working
on too few samples? One frame of each chosen shot is rendered again from its locked file with other settings, and
judges who see only two pictures choose between the frame as it was shipped and each variant.

    python3 drivers/dnexp.py RUN [--term N]

RUN/config.json: shots [[run folder, shot id], ...], variants {name: spec of dnexp_job.py}, base (the variant that
is what the farm rendered), codex (judges per picture, default 2), fable (one more judge, default true), kit;
from (a finished run of this check: its renders are judged again) and invert (true: with the sides swapped).
Stages: 1-render (one GPU task per shot and variant), 2-vote, result.json."""
import json
import shlex
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import evidence
import lib  # noqa: E402
from lib import C, KIT, log, read_json, write_json, code_task, wait, stage, judge, judged, votes_for  # noqa: E402

RUN = Path(sys.argv[1]).resolve()
TERM = int(sys.argv[sys.argv.index('--term') + 1]) if '--term' in sys.argv else None
CFG = dict(shots=[], variants={}, base='ship', codex=2, fable=True, kit=None, judge_min=8, render_min=20, long_min=45,
           crops=['crop_c.png', 'crop_s.png'])
if (RUN / 'config.json').exists():
    CFG.update(json.loads((RUN / 'config.json').read_text()))
S = RUN / 's'

PROMPT = """You are comparing two pictures, LEFT (the first picture) and RIGHT (the second picture).

Both are from a 3D-rendered shot. @VIEW@
The only difference is how the renderer finished the frame: how many light samples it took per pixel, and whether
a denoiser smoothed the remaining noise. Too few samples with a denoiser can leave surfaces smeared, blotchy or
painted-looking and can eat fine texture; no denoiser can leave coloured speckle.

Answer two questions, each with "L", "R" or "tie" (use "tie" only when you really cannot separate them):

1. better: which one would you put in the film? Think of fine texture that is kept, of clean edges, of surfaces
   without blotches, and of noise that does not distract.
2. more_real: which one looks more like a frame from a real camera in a real place, and less like a painting or a
   computer render?

Also give reason: one short sentence on the main difference you see. Reply with JSON only, in this form:
{"better": "L", "more_real": "R", "reason": "..."}
"""


def boxes_of(run, sid, blend):
    for ck in (blend.parent / 'check' / 'check.json', run / 's' / ('lock_%sfix' % sid) / 'work' / 'out' / 'check' / 'check.json',
               run / 's' / ('lock_%s' % sid) / 'work' / 'out' / 'check' / 'check.json'):
        c = read_json(ck)
        if isinstance(c, dict):
            pr = c.get('proofs') or {}
            got = {n: pr[n]['box'] for n in CFG['crops'] if isinstance(pr.get(n), dict) and pr[n].get('box')}
            if got:
                return got, c.get('timing') or {}
    return {'crop_c.png': [1440, 600, 2400, 1560]}, {}


def last_sample(logfile):
    """The last 'Sample N/M' that Cycles printed: how far the frame got."""
    try:
        m = re.findall(r'Sample (\d+)/(\d+)', Path(logfile).read_text(errors='replace'))
        return [int(m[-1][0]), int(m[-1][1])] if m else None
    except OSError:
        return None


def stage_render():
    kit = Path(CFG.get('kit') or KIT)
    tasks, res = {}, {}
    for run, sid in CFG['shots']:
        run = Path(run)
        g = [g for g in read_json(run / 'farm' / 'plan.json')['groups'] if g['sid'] == sid][0]
        blend = Path(g['blend'])
        boxes, timing = boxes_of(run, sid, blend)
        ro = ['%s:src' % blend.parent]
        if (read_json(run / 'config.json', {}) or {}).get('medium'):
            ro.append('%s:medium' % (run / 'medium'))
        key = '%s_%s' % (run.name, sid.lower())
        res[key] = dict(run=run.name, sid=sid, blend=str(blend), boxes=boxes, timing=timing, variants={})
        for v, spec in CFG['variants'].items():
            name = 'r_%s_%s' % (key, v)
            cmd = ("cd ~/work && mkdir -p out && blender -b --disable-autoexec %s -t 8 --python-exit-code 1 -P dnexp_job.py -- %s out %s %s > %s 2>&1"
                   % (shlex.quote('src/' + blend.name), shlex.quote(json.dumps(spec)), shlex.quote(v),
                      shlex.quote(json.dumps(boxes)), shlex.quote('out/' + v + '.log')))
            long = float(spec.get('time_x', 1)) != 1
            code_task(name, [(c2vtree.find('dnexp_job.py'), 'dnexp_job.py')], cmd, ngpu=1, minutes=CFG['long_min' if long else 'render_min'],
                      ro=ro, kit=kit)
            tasks[name] = (key, v)
    recs = wait(list(tasks))
    for name, (key, v) in tasks.items():
        out = S / name / 'work' / 'out'
        rep = read_json(out / (v + '.json')) or {}
        if not isinstance(rep, dict):
            rep = {}
        pics = {n: str(out / n) for n in [v + '_small.jpg'] + ['%s_%s' % (v, c) for c in res[key]['boxes']] if (out / n).is_file()}
        def verify(folder):
            evidence.require(type(rep.get('frame')) is int, 'missing denoise frame')
            w,h = rep['resolution']
            evidence.require(not rep['errors'], 'denoise render')
            evidence.picture(folder / (v + '.png'), (w,h))
            evidence.picture(folder / (v + '_small.jpg'), evidence.thumbnail(w,h,min(w,1600)))
            for n, (x,y,r,b) in res[key]['boxes'].items():
                evidence.picture(folder / (v+'_'+n), (r-x,b-y))
            return True
        res[key]['variants'][v] = dict(rc=recs[name].get('rc'), render_s=rep.get('render_s'), sample=last_sample(out / (v + '.log')),
                                       before=rep.get('before'), after=rep.get('after'), errors=rep.get('errors'), frame=rep.get('frame'), resolution=rep.get('resolution'),
                                       pictures=pics, png=str(out / (v + '.png')), ok=bool(evidence.admit(S / name, verify)))
        log('rendered', key, v, 'rc', recs[name].get('rc'), 'in', rep.get('render_s'), 's, sample', res[key]['variants'][v]['sample'],
            'pictures', len(pics))
    return res


def stage_vote(rn):
    models = ['codex'] * int(CFG['codex']) + (['claude'] if CFG['fable'] else [])
    ask, base = [], CFG['base']
    for key, shot in rn.items():
        if key.startswith('_'):
            continue
        b = shot['variants'].get(base) or {}
        if not b.get('ok'):
            log('shot', key, 'has no complete', base, 'render: not judged')
            continue
        for v, e in shot['variants'].items():
            if v == base or not e.get('ok'):
                continue
            for pi, pic in enumerate(sorted(b['pictures'])):
                other = pic.replace(base + '_', v + '_', 1)
                pa, pb = Path(b['pictures'][pic]), Path(e['pictures'][other])
                for m, model in enumerate(models):
                    # Sides alternate over pictures and judges. (Until 2026-12-19 the count of earlier questions was
                    # added here, which made all nine judges of one comparison see the same order.)
                    flip = ((pi + m) % 2 == 1) != bool(CFG.get('invert'))      # invert: the same pairs, sides swapped
                    left, right = (pb, pa) if flip else (pa, pb)
                    nm = 'j_%s_%s_%d_%d' % (key, v, pi, m)
                    pics = [(left, 'LEFT' + left.suffix), (right, 'RIGHT' + right.suffix)]
                    first, second = (e,b) if flip else (b,e)
                    frames = 'LEFT is frame %d and RIGHT is frame %d.' % (first['frame'], second['frame'])
                    if pic.endswith('_small.jpg'):
                        widths = [min(1600, a['resolution'][0]) for a in (first, second) if a.get('resolution')]
                        desc = 'Both are whole frames.'
                        if len(widths) == 2:
                            desc += ' LEFT is supplied %d pixels wide and RIGHT is supplied %d pixels wide.' % tuple(widths)
                    else:
                        box = shot['boxes'][pic[len(base)+1:]]
                        desc = 'Both are 1:1 crops from (%d, %d) to (%d, %d).' % tuple(box)
                    prompt = PROMPT.replace('@VIEW@',frames + ' ' + desc)
                    judge(nm, prompt, pics, 'lookv_schema.json', minutes=CFG['judge_min'], model=model)
                    ask.append((nm, prompt, pics, 'lookv_schema.json', model, flip, key, v, pic.replace(base + '_', '', 1)))
    got = judged([x[:5] for x in ask], minutes=CFG['judge_min'])
    res = {}
    for key in sorted({x[6] for x in ask}):
        res[key] = {}
        for v in sorted({x[7] for x in ask if x[6] == key}):
            items = [x for x in ask if x[6] == key and x[7] == v]
            rec = dict(asked=len(items), answered=sum(1 for x in items if got.get(x[0])), by_picture={}, by_model={}, reasons=[])
            for q in ('better', 'more_real'):
                vb = votes_for([((got.get(x[0]) or {}).get(q), x[5]) for x in items if (got.get(x[0]) or {}).get(q)])
                rec[q] = dict(base=vb[0], variant=vb[1], tie=vb[2])
                for field, idx in (('by_picture', 8), ('by_model', 4)):
                    for val in sorted({x[idx] for x in items}):
                        w = votes_for([((got.get(x[0]) or {}).get(q), x[5]) for x in items if x[idx] == val and (got.get(x[0]) or {}).get(q)])
                        rec[field].setdefault(val, {})[q] = dict(base=w[0], variant=w[1], tie=w[2])
            rec['reasons'] = [dict(picture=x[8], model=x[4], flip=x[5], answer=got.get(x[0])) for x in items]
            res[key][v] = rec
            log('vote', key, base, 'against', v, 'better', rec['better'], 'more real', rec['more_real'])
    return res


def main():
    lib.init(RUN, TERM)
    log('sampling and denoise check starts; shots', CFG['shots'], 'variants', list(CFG['variants']))
    try:
        if CFG.get('from'):                         # the renders of an earlier run of this check
            rn = read_json(Path(CFG['from']) / 'stage' / '1-render.json')
            log('renders taken from', CFG['from'])
        else:
            rn = stage('1-render', stage_render)
        vt = stage('2-vote', lambda: stage_vote(rn))
        write_json(RUN / 'result.json', dict(render={k: v for k, v in rn.items() if not k.startswith('_')},
                                             vote={k: v for k, v in vt.items() if not k.startswith('_')}))
        rc = 0
    except Exception as e:
        rc = lib.failed(RUN, e)
    return lib.finish(rc)


if __name__ == '__main__':
    sys.exit(main())
