# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stand-ins for the joined scene (PLUG of _scene.py): one long take led by data with the packages switched on
together. Used by all_joined.py, all_joined_solo.py and all_ladder.py only.

The plugs of the packages are loaded as they are and each plays its own tasks. What none of them can know of the
others is here:

  lead      the driver cuts a lead's contract to shots of twelve frames: the one shot gets the frames the run asked
            for again (so that it is a long take), and the program is run again, so that the data is the data of the
            contract that is handed in. A lead or a solo session also plans one more moment for the quality check:
            the lamp flashes at frame 121 (a frame of the reel).
  renders   the driver's stand-in of a render task leaves the pictures of a shot of twelve frames (its middle frame
            is 6): the preview, the view and the strip record are named for the middle of the shot as it is
  lock_*    the plug of the long take first (the results of a long take's lock, with its reel), then the plug of the
            data (the three rules of a data-led scene)
  qc_*      the reports of the quality check for one shot of that length: a flash at the planned moment and one
            that nothing planned explains (frame 201), in the preview and in the farm's frames; the one more
            render gives another picture for that frame, and the second look no longer finds it
A key that is off plays nothing: the plugs look at the run's config themselves, and this file does for the rest.
"""
import hashlib
import json
import runpy
from pathlib import Path

import lib

HERE = Path(__file__).resolve().parent
DATA = runpy.run_path(str(HERE / '_data_scene.py'))
TAKE = runpy.run_path(str(HERE / '_take_plug.py'))
SOUND = runpy.run_path(str(HERE / '_sound_plug.py'))
CLOSURE = runpy.run_path(str(HERE / '_closure_scene.py'))
QC = runpy.run_path(str(HERE / '_qcact_plug.py'))        # (also: every frame of the stand-in farm is a picture of its own)
PROOF = runpy.run_path(str(HERE / '_proof_plug.py'))
PLANNED, UNPLANNED = 121, 201


def read(p):
    return json.loads(Path(p).read_text())


def write(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(obj))


def qc_on():
    return lib.cfg('qc_act') in ('report', 'act')


def length(sid='S1'):
    return next(s['frames'] for s in read(lib.C.RUN / 'hand/contracts.json')['shots'] if s['id'] == sid)


def long_pictures(out):
    """What the driver left for shots of twelve frames, under the names and numbers of the shots as the contract has them."""
    if not (out / 'preview/build_report.json').is_file():
        return
    con = out / 'contracts.json'
    for s in read(con if con.is_file() else lib.C.RUN / 'hand/contracts.json')['shots']:
        sid, n = s['id'], s['frames']
        mid = (1 + n) // 2
        old, new = out / 'preview' / (sid + '_f006.png'), out / 'preview' / ('%s_f%03d.png' % (sid, mid))
        if mid == 6 or not old.is_file():
            continue
        old.rename(new)
        rep = read(out / 'preview/build_report.json')
        rep['renders'] = [new.name if r == old.name else r for r in rep.get('renders') or []]
        write(out / 'preview/build_report.json', rep)
        if (out / 'views' / (sid + '.json')).is_file():
            write(out / 'views' / (sid + '.json'), dict(read(out / 'views' / (sid + '.json')), frame=mid))
        if (out / 'strips' / (sid + '.json')).is_file():
            write(out / 'strips' / (sid + '.json'), dict(read(out / 'strips' / (sid + '.json')), frames=[1, mid, n]))


def task_done(name, t, w, role):
    run, out = lib.C.RUN, w / 'out'
    if t.get('kind') == 'cmd':
        long_pictures(out)
    if role[0] in ('lead', 'solo') and (out / 'contracts.json').is_file():
        c = read(out / 'contracts.json')
        n = int(lib.cfg('frames_max'))
        c['shots'] = c['shots'][:1]
        again = c['shots'][0]['frames'] != n
        c['shots'][0]['frames'] = n
        if qc_on() and n >= PLANNED:
            c['shots'][0]['events'] = sorted((c['shots'][0].get('events') or []) + [dict(frame=PLANNED, what='the lamp flashes once as it is lit')],
                                             key=lambda e: e['frame'])
        write(out / 'contracts.json', c)
        if lib.cfg('data') and again:                # the data of the contract as it is handed in
            DATA['program'](w)
        return
    if role[0] == 'fix' and lib.cfg('data') and (out / 'FIXNOTES.md').is_file():     # a problem of the review about the motion, left (sched.motion_left)
        with (out / 'FIXNOTES.md').open('a') as f:
            f.write('DATA FIXED: 2. the weight hardly swings between frames 100 and 140\n')
    if name.startswith(('lock_', 'reel_look_')):         # reel_look_*: the reel of an elected finish of a long take
        TAKE['task_done'](name, t, w, role)
    DATA['task_done'](name, t, w, role)                  # simrun_*, lock_*, lk_*: nothing without `data`
    SOUND['task_done'](name, t, w, role)                 # sndgen_*, sndchk_*
    if lib.cfg('closure') in ('report', 'act') and (name.startswith(('pilot_probe_', 'close_', 'closef_')) or name == 'pilot_motion' or name.endswith('_card')):
        CLOSURE['task_done'](name, t, w, role)
    if name == 'proof_scene':
        PROOF['task_done'](name, t, w, role)
    if not qc_on():
        return
    finding, report = QC['finding'], QC['report']
    if name == 'qc_early':
        for sid, sp in read(w / 'spec.json').items():      # the report counts the pictures of the reel it was given, as the kit's does
            write(out / ('qc_' + sid) / 'qc.json', report([finding(1, 'flash', sid, PLANNED, PLANNED, ext='jpg'),
                                                           finding(2, 'flash', sid, UNPLANNED, UNPLANNED, ext='jpg')], sp['frames']))
    elif name in ('qc_scene', 'qc_scene2'):
        fs = [finding(1, 'flash', 'S1', PLANNED, PLANNED, 1000)] + ([finding(2, 'flash', 'S1', UNPLANNED, UNPLANNED, 1000)] if name == 'qc_scene' else [])
        write(out / 'qc' / 'qc.json', report(fs, length()))
    elif name == 'qc_again':
        spec = read(w / 'spec.json')
        for g in spec['groups']:
            for f in g['frames']:
                fid = (g['index'] + 1) * 1000 + f
                png = QC['picture'](900 + fid, spec['size']) if fid == 1000 + UNPLANNED else (run / 'farm' / 'out' / ('%04d.png' % fid)).read_bytes()
                write((out / 'frames' / ('%04d.json' % fid)), dict(frame=fid, shot=g['sid'], f=f, sha256=hashlib.sha256(png).hexdigest(), size=spec['size'],
                                                                 blend_sha256=g['sha256'], qc_again=True))
                (out / 'frames' / ('%04d.png' % fid)).write_bytes(png)
