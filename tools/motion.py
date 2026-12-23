"""Prepare the seven motion candidates in source order before building H.S2."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'kit'), str(ROOT / 'kit/people')]
import json
import os

import numpy as np

import archive  # noqa: E402
import mocap  # noqa: E402


def _edit(pose):
    if not pose:
        return None

    def run(W):
        for step in pose:
            dirs = {b: tuple(mocap._unit(np.array(d, float))) for b, d in step['bones'].items()}
            W = mocap.override(W, dirs, float(step.get('amount', 0.85)), step.get('relative_to', 'chest'))
        return W
    return run


def bake(lib, only=None):
    """Bake the recipes. Returns the index rows written. Raises when a clip has no licence record."""
    man = os.path.join(lib, 'MANIFEST.json')
    have = archive.admitted(man)
    rec = json.load(open(os.path.join(lib, 'recipes.json')))
    os.makedirs(os.path.join(lib, 'actions'), exist_ok=True)
    idx_path = os.path.join(lib, 'actions.json')
    index = json.load(open(idx_path))['actions'] if os.path.isfile(idx_path) else {}
    for name, r in rec['actions'].items():
        if only and name not in only:
            continue
        clip = os.path.join(lib, r['clip'])
        item = have.get(archive.digest(clip)) if os.path.isfile(clip) else None
        if item is None:
            raise ValueError('%s: the clip %s is not an admitted item of %s' % (name, r['clip'], man))
        kw = dict(flip=bool(r.get('flip')), edit=_edit(r.get('pose')), joints=rec.get('joints'), unit=rec.get('unit'))
        if r['kind'] == 'walk':
            a = mocap.walk_action(clip, **kw)
        else:
            a = mocap.clip_action(clip, t_start=float(r.get('t_start', 0)), seconds=float(r.get('seconds', 6)), **kw)
        mocap.save(a, os.path.join(lib, 'actions', name + '.npz'))
        m = json.loads(a['meta'])
        index[name] = dict(kind=r['kind'], tags=sorted(r.get('tags') or []), clip=r['clip'], source=item['id'], licence=item.get('licence'),
                           recheck=bool(item.get('recheck')), keys=int(a['quat'].shape[0]), fps=round(float(a['fps']), 3),
                           speed=round(float(m.get('speed', 0.0)), 3), seconds=round(float(m.get('seconds', 0.0)), 3),
                           slide_before_mm=[round(m.get('slide_before_mm_L', 0), 1), round(m.get('slide_before_mm_R', 0), 1)],
                           slide_after_mm=[round(m.get('slide_after_mm_L', 0), 1), round(m.get('slide_after_mm_R', 0), 1)],
                           sha256=archive.digest(os.path.join(lib, 'actions', name + '.npz')))
        print('%-18s %-5s %-22s keys %3d  %s  slide before %s after %s mm' % (
            name, r['kind'], r['clip'], index[name]['keys'], ('%.2f m/s' % index[name]['speed']) if r['kind'] == 'walk' else ('%.1f s' % index[name]['seconds']),
            index[name]['slide_before_mm'], index[name]['slide_after_mm']), flush=True)
    with open(idx_path, 'w') as f:
        json.dump(dict(actions=index), f, indent=1)
    return index


bake(str(ROOT / 'assets/mocap'))
