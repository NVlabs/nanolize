#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A look pass on a finished scene run: the same locked shot files with a different balance of light and with the
lens layer, rendered by the pool's farm at a few chosen frames, laid out so that compare.py can judge each
variant against the original as one more arm.

    python3 drivers/relook.py RUN [--term N]

RUN/config.json: src (the finished run), arms {name: {"ambient": 0.35, "exposure": 0.4, "lens": true}}, pick
(frame numbers, default 1 40 60 80 120), kit. Stages: 1-blends (one CPU task: every variant of every shot is saved
as its own file), 2-farm (the chosen frames of every variant), 3-arms (RUN/arms/NAME looks like a run with a farm).
Make RUN/farm/open before the run is registered: a run without it makes the nodes keep GPUs back for sessions."""
import json
import shlex
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import evidence
import lib  # noqa: E402
from lib import C, KIT, log, read_json, write_json, code_task, wait, stage, guard  # noqa: E402
from fq import chunk_name  # noqa: E402
import farmprice  # noqa: E402

RUN = Path(sys.argv[1]).resolve()
TERM = int(sys.argv[sys.argv.index('--term') + 1]) if '--term' in sys.argv else None
CFG = dict(src=None, arms={}, pick=[1, 40, 60, 80, 120], kit=None, blend_min=30)
if (RUN / 'config.json').exists():
    CFG.update(json.loads((RUN / 'config.json').read_text()))
SRC, FARM, S = Path(CFG['src']), RUN / 'farm', RUN / 's'


def stage_blends():
    plan = read_json(SRC / 'farm' / 'plan.json')
    ro, lines = [], ['cd ~/work && mkdir -p out']
    if (read_json(SRC / 'config.json', {}) or {}).get('medium'):
        ro.append('%s:medium' % (SRC / 'medium'))
    for g in plan['groups']:
        b = Path(g['blend'])
        ro.append('%s:src_%s' % (b.parent, g['sid'].lower()))
        for arm, spec in CFG['arms'].items():
            lines.append("blender -b --disable-autoexec %s -t 8 --python-exit-code 1 -P relook_job.py -- %s %s >> out/log.txt 2>&1"
                         % (shlex.quote('src_' + g['sid'].lower() + '/' + b.name), shlex.quote(json.dumps(spec)),
                            shlex.quote('out/%s_%s.blend' % (arm, g['sid'].lower()))))
    code_task('mk', [(c2vtree.find('relook_job.py'), 'relook_job.py')], ' && '.join(lines), ngpu=0, minutes=CFG['blend_min'], ro=ro,
              kit=Path(CFG.get('kit') or KIT))
    rec = wait(['mk'])['mk']
    out = S / 'mk' / 'work' / 'out'
    res = dict(rc=rec.get('rc'), files={})
    for g in plan['groups']:
        for arm in CFG['arms']:
            p = out / ('%s_%s.blend' % (arm, g['sid'].lower()))
            def verify(folder):
                report = evidence.read(folder / (p.name + '.json'))
                evidence.require(report['spec'] == CFG['arms'][arm], 'wrong variant')
                evidence.saved(folder / p.name, report)
                return report
            report = evidence.admit(S / 'mk', verify)
            res['files']['%s/%s' % (arm, g['sid'])] = dict(blend=str(p), ok=bool(report), report=report)
    log('look variants saved:', {k: v['ok'] for k, v in res['files'].items()}, 'rc', res['rc'])
    if not all(v['ok'] for v in res['files'].values()):
        raise RuntimeError('some variants were not saved')
    return res


def stage_farm(bl):
    plan = read_json(SRC / 'farm' / 'plan.json')
    for d in ('todo', 'claimed', 'done', 'dups', 'workers', 'slots', 'out', 'records', 'bad', 'logs', 'stale'):
        (FARM / d).mkdir(parents=True, exist_ok=True)
    pick = [int(x) for x in CFG['pick']]
    if (FARM / 'ready').exists():
        groups = read_json(FARM / 'plan.json')['groups']
        expected = [(arm, g['sid'], pick, bl['files'][arm + '/' + g['sid']]['blend'],
                     bl['files'][arm + '/' + g['sid']]['report']['blend_sha256'])
                    for arm in CFG['arms'] for g in plan['groups']]
        if [(g['arm'],g['sid'],g.get('pick'),g['blend'],g['sha256']) for g in groups] != expected:
            raise RuntimeError('relook farm inputs changed')
        log('farm: picking up the queue that is already there')
    else:
        groups, ci = [], 0
        for arm in CFG['arms']:
            for g in plan['groups']:
                variant = bl['files']['%s/%s' % (arm, g['sid'])]
                groups.append(dict(sid=g['sid'], arm=arm, blend=variant['blend'], sha256=variant['report']['blend_sha256'], expect_s=g['expect_s'],
                                   frames=len(pick), length=g.get('length', 120), pick=pick, version=arm))
        write_json(FARM / 'plan.json', dict(groups=groups, created=time.time()))
        for gi, g in enumerate(groups):
            per = farmprice.chunk_frames(g['expect_s'])
            ids = [(gi + 1) * 1000 + f for f in pick]
            for k in range(0, len(ids), per):
                part = ids[k:k + per]
                (FARM / 'todo' / chunk_name(gi, ci, g['expect_s'] * len(part))).write_text(json.dumps(dict(frames=part, group=[gi, g['sid']])))
                ci += 1
        (FARM / 'open').write_text(str(time.time()))
        (FARM / 'ready').write_text(str(time.time()))
    total = sum(g['frames'] for g in groups)
    log('farm: %d frames of %d variants' % (total, len(CFG['arms'])))
    last = 0.0
    while True:
        guard()
        n = sum(1 for x in os.listdir(FARM / 'out') if x.endswith('.json') and not x.startswith('.'))
        now = time.time()
        if now - last > 60 or n >= total:
            last = now
            alive = sum(1 for p in (FARM / 'workers').glob('*.hb') if lib.fresh(p, now))
            log('farm: %d/%d frames, %d workers' % (n, total, alive))
        if n >= total:
            break
        time.sleep(5)
    resolution = read_json(SRC / 'hand/contracts.json', {}).get('resolution', [3840,2160])
    evidence.farm(FARM / 'out', groups, resolution)
    (FARM / 'closed').write_text(str(time.time()))
    return dict(frames=total, groups=groups)


def stage_arms(fm):
    plan = read_json(SRC / 'farm' / 'plan.json')
    current = [(arm, g['sid'], list(map(int, CFG['pick']))) for arm in CFG['arms'] for g in plan['groups']]
    if [(g['arm'], g['sid'], g.get('pick')) for g in fm['groups']] != current:
        raise RuntimeError('relook frame selection changed')
    evidence.farm(FARM / 'out', fm['groups'], read_json(SRC / 'hand/contracts.json', {}).get('resolution', [3840,2160]))
    res = {}
    for ai, arm in enumerate(CFG['arms']):
        d = RUN / 'arms' / arm / 'farm'
        (d / 'out').mkdir(parents=True, exist_ok=True)
        write_json(d / 'plan.json', dict(groups=[dict(sid=g['sid'], frames=g['frames']) for g in plan['groups']], look=CFG['arms'][arm]))
        n = 0
        for si, g in enumerate(plan['groups']):
            gi = ai * len(plan['groups']) + si
            for f in CFG['pick']:
                src, dst = FARM / 'out' / ('%04d.png' % ((gi + 1) * 1000 + int(f))), d / 'out' / ('%04d.png' % ((si + 1) * 1000 + int(f)))
                if dst.is_symlink() or (dst.exists() and not dst.samefile(src)):
                    raise RuntimeError('stale relook link ' + str(dst))
                if not dst.exists():
                    os.link(src, dst)
                n += 1
        res[arm] = dict(dir=str(d.parent), frames=n)
    log('arms:', {k: v['frames'] for k, v in res.items()})
    return res


def main():
    lib.init(RUN, TERM)
    log('look pass starts; source', SRC.name, 'variants', CFG['arms'])
    try:
        bl = stage('1-blends', stage_blends)
        fm = stage('2-farm', lambda: stage_farm(bl))
        stage('3-arms', lambda: stage_arms(fm))
        rc = 0
    except Exception as e:
        rc = lib.failed(RUN, e)
    return lib.finish(rc)


if __name__ == '__main__':
    sys.exit(main())
