# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""library.py: the motion-capture library that figures.py reads. numpy only, no bpy, no network.

    python3.11 library.py bake LIB [NAME ...]     # LIB/recipes.json + clips -> LIB/actions/NAME.npz and LIB/actions.json
    python3.11 library.py check LIB [--release]   # manifest, recipes and baked actions agree; exit 1 if not
    python3.11 library.py describe CLIP.bvh       # what a clip does second by second, for choosing clips

A library is a folder OUTSIDE the tree (proposed place: the asset library's folder mocap, shown to sessions as
~/assets/mocap):
  MANIFEST.json   the licence record of every clip, in the format of kit/archive/archive.py (kind "mocap")
  bvh/            the clips
  recipes.json    {"unit": null, "joints": null, "actions": {NAME: RECIPE, ...}}
  actions/        baked actions (made here), actions.json their index (made here)
RECIPE: {"kind": "walk" | "clip", "clip": "bvh/35_01.bvh", "tags": ["walk", "brisk"],
         "flip": false, "t_start": 1.5, "seconds": 6.0,                      (clip: which part)
         "pose": [{"bones": {"upper_arm.L": [0.16, 0.03, -1]}, "amount": 0.9, "relative_to": "chest"}]}
  walk  a closed gait cycle found in the clip, in place; runs for ever at the clip's own speed
  clip  a one-shot action (wait, wave, kneel), root motion kept
  tags  what a scene's contract asks for: free words ("walk", "stand", "wait", "carry", "slow", ...)
  pose  authored bone directions blended over the clip (figure's frame: -Y front, +X its left, +Z up)
"unit" (metres per file unit) and "joints" ({our bone: joint name}) describe a source other than the CMU
database's BVH conversion. A clip that is not an admitted item of MANIFEST.json is not baked: motion capture
enters a film the same way a photograph does, with its licence text on record.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'archive'))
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


def check(lib, release=False):
    """Problems of a library, as sentences."""
    man = os.path.join(lib, 'MANIFEST.json')
    if not os.path.isfile(man):
        return ['%s has no MANIFEST.json: motion capture needs its licence record' % lib]
    err, warn = archive.problems(man, release=release)
    bad = list(err)
    for w in warn:
        print('WARNING', w)
    try:
        rec = json.load(open(os.path.join(lib, 'recipes.json')))['actions']
        index = json.load(open(os.path.join(lib, 'actions.json')))['actions']
    except (OSError, ValueError, KeyError) as exc:
        return bad + ['recipes.json or actions.json is missing or not valid: %s' % exc]
    have = {} if err else archive.admitted(man)
    for name, r in rec.items():
        clip = os.path.join(lib, r['clip'])
        if not os.path.isfile(clip) or archive.digest(clip) not in have:
            bad.append('%s: the clip %s is not an admitted item of the manifest' % (name, r['clip']))
        npz = os.path.join(lib, 'actions', name + '.npz')
        if name not in index or not os.path.isfile(npz) or index[name].get('sha256') != archive.digest(npz):
            bad.append('%s: not baked, or the baked file differs from the index: run `library.py bake`' % name)
        if not r.get('tags'):
            bad.append('%s: no tags: a contract could never ask for it' % name)
    for name in index:
        if name not in rec:
            bad.append('%s: in the index but without a recipe' % name)
    return bad


if __name__ == '__main__':
    av = sys.argv[1:]
    if len(av) >= 2 and av[0] == 'bake':
        bake(av[1], av[2:] or None)
    elif len(av) >= 2 and av[0] == 'check':
        problems = check(av[1], '--release' in av)
        for b in problems:
            print('PROBLEM', b)
        print('library %s: %d problems' % ('FAIL' if problems else 'OK', len(problems)))
        sys.exit(1 if problems else 0)
    elif len(av) >= 2 and av[0] == 'describe':
        for p in av[1:]:
            mocap.describe(p)
    else:
        print(__doc__)
        sys.exit(2)
