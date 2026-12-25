# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stand-ins for the lock of a long take in the fake scene (PLUG of _scene.py). Used by take_gate.py only.

task_done() is called when a task of the fake scene has been carried out, before its result is published. The fake
scene leaves the results of a short shot's lock. Where the contract of the lock makes the shot a long take (`take`
in contracts.json), this turns them into the results of a long take's lock, as kit/shotcheck.py and kit/reel.py
leave them: small stills at the places of the grid, the strip of all of them, the `take` record with three timed
frames (2, 4 and 6 seconds: the price is their mean), the camera path, and a reel (frames, sheets, a film, and
reel.json with the digest of every file). The pictures are test cards of the right sizes, in a tone of the task's
own, so that two versions never show the same picture. Nothing is rendered.
"""
import functools
import hashlib
import json
import re
import subprocess
from pathlib import Path

import lib
import take

reel = take.reel
TIMED = (2.0, 4.0, 6.0)


@functools.lru_cache(None)
def card(w, h, fmt, tone):
    return subprocess.check_output([lib.FF, '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=s=%dx%d,hue=h=%d:b=%.1f' % (w, h, 5 * tone, .3 * (tone % 5 + 1)),
                                    '-frames:v', '1', '-threads', '1', '-c:v', fmt, '-f', 'image2pipe', '-'])


def task_done(name, t, w, role):
    if name.startswith('reel_look_'):
        sid = name.split('_')[-1]
        con = take.contract()
        finished = Path(t['ro'][0].split(':')[0])
        # The final length of a retimed revision is not in hand/ until the stage commits.
        n = lib.read_json(finished / ('scene_%s.blend.json' % sid.lower()))['optics_frames']
        ck = w / 'out/check'
        ck.mkdir()
        make_reel(name, ck, sid, n, *con['resolution'], 45, pair=False)
        return
    if not name.startswith('lock_'):
        return
    out = w / 'out'
    con = json.loads((out / 'contracts.json').read_text())
    sid = re.search('S[1-9]', name)[0]
    n = next(s['frames'] for s in con['shots'] if s['id'] == sid)
    p = reel.plan(n, con)
    if not p:
        return
    rx, ry = con['resolution']
    ck = out / 'check'
    chk = json.loads((ck / 'check.json').read_text())
    tone = int(hashlib.sha256(name.encode()).hexdigest(), 16) % 71 + 1
    for k in [k for k in chk['proofs'] if k.startswith('small_')]:      # the two stills between the ends give way to those of the grid
        (ck / k).unlink()
        del chk['proofs'][k]
    for f in p['small']:
        k = 'small_f%03d.png' % f
        (ck / k).write_bytes(card(rx // 4, ry // 4, 'png', tone))
        chk['proofs'][k] = dict(size=[rx // 4, ry // 4])
    (ck / 'strip.png').write_bytes(card(*reel.strip_size(p, rx, ry), 'png', tone))
    chk['proofs']['strip.png'] = dict(frames=p['grid'])
    chk['take'] = dict(frames=n, grid=p['grid'], timed=[dict(frame=f, seconds=s, by='frame') for f, s in zip(p['timed'], TIMED)],
                       mean_s=round(sum(TIMED) / 3, 2), min_s=min(TIMED), max_s=max(TIMED))
    chk['camera_path'] = [dict(frame=f, location=[0.0, -14.0, 2.0], lens=28.0) for f in p['grid']]
    (ck / 'check.json').write_text(json.dumps(chk))
    make_reel(name, ck, sid, n, rx, ry, tone, pair=True)


def make_reel(name, ck, sid, n, rx, ry, tone, pair):
    every = min(4, reel.max_every(n))
    frames, size = reel.reel_frames(n, every), reel.frame_size(rx, ry)
    (ck / 'reel').mkdir()
    for f in frames:
        (ck / 'reel' / ('f%04d.jpg' % f)).write_bytes(card(size[0], size[1], 'mjpeg', tone))
    sheets = reel.sheets_of(frames, rx, ry, size[0], pair)
    for k, s in sheets.items():
        (ck / 'reel' / k).write_bytes(card(s['size'][0], s['size'][1], 'mjpeg', tone))
    (ck / 'reel.mp4').write_bytes(b'the film of ' + name.encode())
    names = ['reel/f%04d.jpg' % f for f in frames] + ['reel/' + k for k in sheets] + ['reel.mp4']
    man = dict(shot=sid, length=n, fps=24.0, resolution=[rx, ry], frames=frames, every=every, size=size, samples=16, seconds_per_frame=0.5,
               shutter=0.5, shutter_why='default', sheets=sheets, film=dict(file='reel.mp4', frames=n, fps=24, seconds=round(n / 24.0, 3)),
               sha256={k: hashlib.sha256((ck / k).read_bytes()).hexdigest() for k in names},
               asked=dict(minutes=12.0, every=None, width=480, samples=None), chose='a stand-in', cut_short=[], wall_s=1.0)
    assert not reel.problems(man, n, rx, ry, pair), reel.problems(man, n, rx, ry, pair)
    (ck / 'reel.json').write_text(json.dumps(man))
