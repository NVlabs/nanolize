# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stand-ins for the quality check in the fake scene (PLUG of _scene.py). Used by qcact_run.py and qcact_off.py only.

The scene is a lighthouse keeper's room in two shots of twelve frames. What this file plays:

  the farm     every frame of the stand-in farm is a picture of its own (the scene's stand-in gives them all the same
               one, and three equal pictures are no question for a seat): lib.write_json is wrapped before _scene.py
               takes it, and each receipt of the farm is written beside its own picture
  lead         the contract gets planned moments: in S1 the lamp flashes at frame 6; in S2 the shutter bangs at
               frame 2, and the shot's intent says that the keeper steps back
  lock_*       the lock gets a reel as kit/reel.py leaves one for a long take (interface 4: check/reel.json and
               check/reel/f0001.jpg ..., here every frame). In a tree with the long take (take.py) the stand-in of
               that package makes it (_take_plug.py; the test gives the scene `take_from: 12`, so that its shots
               of twelve frames are long takes). In a tree without it no lock may hold a reel: the evidence check
               refuses a `reel.json` it does not know. There this file writes a small reel and lets that one name
               through the check, as the tree with take.py lets it through.
  qc_early     the kit's report on each reel: S1 flashes at frame 6 (planned) and at frame 9 (nothing is planned)
  qc_scene     the kit's report on the farm's frames (the stand-in farm renders frames 1, 6 and 12 of a shot): S1
               flashes at frame 6 (planned) and at frame 12 (nothing is planned); S2 flashes at frame 6 (nothing is
               planned, and its plan has no such word: the stand-in seat calls it a fault) and steps between frames
               6 and 12 (no rule explains it; the plan has the word, so the stand-in seat reads it as planned)
  qc_again     the one more render: frame 1012 comes back as another picture, frame 2006 as the same picture
  qc_scene2    the second look: as the first report, without the flash at frame 1012

QCACT_LATE=<task>[,<task>]: these tasks end and leave no report (a check that broke); the scene must go on.
QCACT_HELD=<task>[,<task>]: these tasks are taken by a node that does not come back with them (a check that is late):
lib.submit is wrapped before _scene.py takes it, and the task's file goes from q/todo to q/run under another node's
name, so that the stand-in node of the scene never carries it out.
"""
import hashlib
import json
import os
import runpy
import subprocess
from pathlib import Path

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import evidence
import lib

LATE = {n for n in (os.environ.get('QCACT_LATE') or '').split(',') if n}
HELD = {n for n in (os.environ.get('QCACT_HELD') or '').split(',') if n}
TREE, HERE = c2vtree.ROOT, Path(__file__).resolve().parent
TAKE = runpy.run_path(str(HERE / '_take_plug.py')) if c2vtree.has('take.py', TREE) and (HERE / '_take_plug.py').exists() else None
_cache = {}

if TAKE is None:
    _exact = evidence.exact

    def exact(folder, names):
        return _exact(folder, list(names) + (['reel.json'] if folder.name == 'check' and (folder / 'reel.json').exists() else []))

    evidence.exact = exact


def write(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(obj))


def picture(k, size, fmt='png'):
    """A small test picture; another one for every k."""
    key = (k, tuple(size), fmt)
    if key not in _cache:
        _cache[key] = subprocess.check_output(
            [lib.FF, '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=s=%dx%d,hue=h=%d:b=%.2f' % (size[0], size[1], 7 * (k % 50), .1 * (k % 7)),
             '-frames:v', '1', '-threads', '1', '-c:v', fmt, '-f', 'image2pipe', '-'])
    return _cache[key]


_real = lib.write_json


def _farm_frame(p, obj):
    p = Path(p)
    if p.suffix == '.json' and p.parent.name == 'out' and p.parent.parent.name == 'farm' and isinstance(obj, dict) and 'blend_sha256' in obj and 'frame' in obj:
        png = picture(obj['frame'], obj['size'])
        p.with_suffix('.png').write_bytes(png)
        obj = dict(obj, sha256=hashlib.sha256(png).hexdigest())
    return _real(p, obj)


lib.write_json = _farm_frame

if HELD:
    _submit = lib.submit

    def submit(*a, **kw):
        t = _submit(*a, **kw)
        for pre in ('g_', 'c_'):
            q = lib.C.Q / 'todo' / (pre + t['name'] + '.json')
            if t['name'] in HELD and q.exists():
                q.rename(lib.C.Q / 'run' / (q.name + '@n9'))
        return t

    lib.submit = submit


def finding(i, kind, sid, a, b, base=None, ext='png', why='the picture leaves its course here'):
    name = (lambda f: '%04d.%s' % (base + f, ext)) if base is not None else (lambda f: 'f%04d.%s' % (f, ext))
    return dict(id='Q%03d' % i, kind=kind, severity='review', shot=sid, shot_frames=[a, b], frames=[a, b], where=[.25, .25, .5, .75],
                measure=dict(z=10.0 + i), why=why, files=[name(a), name(b)])


def report(findings, frames):
    return dict(frames=frames, shots=2, review=len(findings), information=0, seconds=0.1, advice_only=True, sheet=None,
                counts={k: dict(review=sum(1 for f in findings if f['kind'] == k)) for k in sorted({f['kind'] for f in findings})}, findings=findings)


def task_done(name, t, w, role):
    run, out = lib.C.RUN, w / 'out'
    if role[0] == 'lead':
        c = json.loads((out / 'contracts.json').read_text())
        c['shots'][0]['events'] = [dict(frame=6, what='the lamp flashes once as it is lit')]
        c['shots'][1]['events'] = [dict(frame=2, what='the shutter bangs in the storm')]
        c['shots'][1]['intent'] = 'the keeper steps back as the storm takes the door'
        write(out / 'contracts.json', c)
    elif name.startswith(('lock_', 'reel_look_')) and TAKE is not None:      # reel_look_*: the reel of an elected finish of a long take
        TAKE['task_done'](name, t, w, role)
    elif name.startswith('lock_') and (out / 'check' / 'check.json').is_file():
        n = json.loads((out / 'check' / 'check.json').read_text())['as_delivered']['frames'][1]
        size = lib.read_json(run / 'config.json')['res']
        for f in range(1, n + 1):
            p = out / 'check' / 'reel' / ('f%04d.jpg' % f)
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(picture(f, size, 'mjpeg'))
        write(out / 'check' / 'reel.json', dict(frames=list(range(1, n + 1)), every=1, size=size, samples=16, seconds_per_frame=.5, cut_short=[]))
    elif name in LATE:
        return
    elif name == 'qc_early':
        for sid in json.loads((w / 'spec.json').read_text()):
            fs = [finding(1, 'flash', sid, 6, 6, ext='jpg'), finding(2, 'flash', sid, 9, 9, ext='jpg')] if sid == 'S1' else []
            write(out / ('qc_' + sid) / 'qc.json', report(fs, 12))
    elif name in ('qc_scene', 'qc_scene2'):
        fs = [finding(1, 'flash', 'S1', 6, 6, 1000), finding(2, 'flash', 'S1', 12, 12, 1000), finding(3, 'flash', 'S2', 6, 6, 2000), finding(4, 'step', 'S2', 6, 12, 2000)]
        if name == 'qc_scene2':
            del fs[1]
        groups = json.loads((w / 'plan.json').read_text())['groups']
        write(out / 'qc' / 'qc.json', report(fs, sum(g['frames'] for g in groups)))
    elif name == 'qc_again':
        spec = json.loads((w / 'spec.json').read_text())
        for g in spec['groups']:
            for f in g['frames']:
                fid = (g['index'] + 1) * 1000 + f
                png = picture(900 + fid, spec['size']) if fid == 1012 else (run / 'farm' / 'out' / ('%04d.png' % fid)).read_bytes()
                dst = out / 'frames' / ('%04d.png' % fid)
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(png)
                write(dst.with_suffix('.json'), dict(frame=fid, shot=g['sid'], f=f, sha256=hashlib.sha256(png).hexdigest(), size=spec['size'],
                                                     blend_sha256=g['sha256'], qc_again=True))
