# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stand-ins for tests of closure.py in the fake scene (PLUG of _scene.py). Used by closure_scene.py and
closure_restart.py. The scene runs with `inject: ["tagged"]`: the stand-in lead (kit/fake.py) names an element and
targets, its judges and its triage seat play by the words "stand-in: ..." in what they are asked, and its fix
session hides a target that says "stand-in: hide". What a GPU would do is played here:

  pilot_probe_*   the result of kit/pilots/probe.py: every element in the middle frame; every target seen, except
                  one that asks for more pixels than a frame has (min_px), and one that says "stand-in: hide" in a
                  version made by a fix session (the stand-in fix hid it)
  pilot_motion    kit/pilots/motion.py, run for real on the stand-in frames (three frames of a shot: nothing to flag)

and a test steers the rest with the environment variable PLAY (JSON):

  targets  {shot: [target, ...]}             the lead's contract gets these targets for the shot
  card     {shot: "subject"}                 ... and a facts card, so that the shadow judges run; every shadow then
                                             finds the other picture the better frame than the judge it shadows
  motion   {shot: share}                     the motion measure says that this share of the picture changes from
                                             frame to frame in the shot, and flags it
  seen     {version or shot: {index: bool}}  what the probe says of a target, where it is not the default
  close    {version: {element: [a, b]}}      of the three judges of each family that look at the element in that
                                             version, the first a (Codex) and b (Claude) reject it
  finish   {shot: {element: [a, b]}}         the same for the look at the finish of the shot (closef_...)
  asis     {shot: {element: [a, b]}}         the same for the file as it was, rendered like the finish (closea_...)
  round    "new" | "old"                     which side wins the vote of a later round of fixing (fj2_...)
  silent   [seat, ...]                       these seats end without an answer
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import c2vtree  # noqa: E402  (the install root is c2vtree.ROOT; lib.py is in one of its folders)
import ask
import lib

ask.delivered = lambda d, rec, files, ans: True     # the stand-in sessions leave no message log: a Claude judge's pictures are taken as delivered
TREE = c2vtree.ROOT
PLAY = json.loads(os.environ.get('PLAY') or '{}')
MID = 6


def write(p, obj):
    Path(p).write_text(json.dumps(obj))


def is_seen(tag, sid, t, what):
    for key in (tag, sid):
        v = ((PLAY.get('seen') or {}).get(key) or {}).get(str(t['i']))
        if v is not None:
            return v
    if (t.get('min_px') or 0) >= 1000000:
        return False
    return not ('stand-in: hide' in what and 'fix' in tag)


def task_done(name, t, w, role):
    run, out = lib.C.RUN, w / 'out'
    if role[0] == 'lead':
        c = json.loads((out / 'contracts.json').read_text())
        for s in c['shots']:
            if s['id'] in (PLAY.get('targets') or {}):
                s['targets'] = PLAY['targets'][s['id']]
            if s['id'] in (PLAY.get('card') or {}):
                c['card'] = dict(light='dusk, one lamp on the left', time='evening')
                s['card'] = dict(subject=PLAY['card'][s['id']], keep=['the lamp stays on'])
        write(out / 'contracts.json', c)
    elif name.startswith('pilot_probe_'):
        spec = json.loads((w / 'spec.json').read_text())
        tag = name[len('pilot_probe_'):]
        sid = re.match(r'S\d+', tag)[0]
        shot = next(s for s in json.loads((run / 'hand/contracts.json').read_text())['shots'] if s['id'] == sid)
        (out / 'probe').mkdir(parents=True, exist_ok=True)
        targets = {}
        for x in spec['targets']:
            seen = is_seen(tag, sid, x, str(shot['targets'][x['i']].get('what')))
            targets[str(x['i'])] = dict(part=x['part'], mode=x['mode'], status='measured', seen=seen, threshold=dict(share=.001),
                                        samples=[dict(frame=f, share=.02 if seen else 0.0, seen=seen) for f in (1, MID, 12)])
        write(out / 'probe/probe.json', dict(errors=[], frames=[1, 12], targets=targets, elements={
            e['k']: dict(status='measured', frame=MID, share=.03, box=[.4, .4, .6, .6]) for e in spec['elements']}))
    elif name == 'pilot_motion':
        subprocess.run([sys.executable, '-B', str(TREE / 'kit/pilots/motion.py'), str(run / 'farm/out'), str(w / 'plan.json'), str(w / 'contracts.json'),
                        str(out / 'motion.json'), '--ffmpeg', lib.FF], check=True, stdout=subprocess.DEVNULL)
        m = json.loads((out / 'motion.json').read_text())
        for sid, share in (PLAY.get('motion') or {}).items():
            m['shots'][sid] = dict(m['shots'].get(sid) or {}, status='measured', median=share, low=True, flag=True)
        write(out / 'motion.json', m)
    elif name.startswith('closer_'):                # kit/closure_frames.py: the frames of the file as it was and of the finish, at the film's size
        fin = Path(t['ro'][1].split(':')[0])
        for side in ('asis', 'finish'):
            (out / side).mkdir(parents=True, exist_ok=True)
            for fr in t['cmd'].split(' -- out/asis ')[1].split()[2].split(','):
                (out / side / ('f%04d.png' % int(fr))).write_bytes((fin / 'check/mid.png').read_bytes())
    elif name.startswith(('close_', 'closef_', 'closea_')):
        if name.startswith(('closef_', 'closea_')):     # closef_<version>_<finish>_<element>_<seat>: the finish; closea_...: the file as it was
            tag, k, seat = name.split('_')[1], name.split('_')[-2], name.split('_')[-1]
            n = ((PLAY.get('finish' if name.startswith('closef_') else 'asis') or {}).get(re.match(r'S\d+', tag)[0]) or {}).get(k)
        else:
            _, tag, k, seat = name.split('_')
            n = ((PLAY.get('close') or {}).get(tag) or {}).get(k)
        if n is not None:
            ids = [i['id'] for i in json.loads((TREE / 'judge/close/contact.json').read_text())['items']]
            fail = int(seat[-1]) < n[0 if seat.startswith('codex') else 1]
            write(w / 'answer.json', dict(accept='fail' if fail else 'pass', reason='it does not rest on the pile' if fail else 'none',
                                          checks=[dict(id=i, verdict='fail' if fail and i == ids[0] else 'pass',
                                                       note='there is a gap under it' if fail and i == ids[0] else 'none') for i in ids]))
    elif name.endswith('_card'):
        told = [json.loads(f.read_text()) for f in sorted((run / 's' / name[:-5]).glob('work*/answer.json'))]      # the judge it shadows
        a = json.loads((w / 'answer.json').read_text())
        a['better_frame'] = 'R' if told and told[-1].get('better_frame') == 'L' else 'L'
        write(w / 'answer.json', a)
    elif re.match(r'fj\d+_', name) and (w / 'answer.json').is_file():
        vi, j = name.removesuffix('k').removesuffix('r').split('_')[-2:]
        flip = (int(vi[1:]) - 1 + int(j)) % 2 == 1
        a = json.loads((w / 'answer.json').read_text())
        a['better'] = ('L' if flip else 'R') if PLAY.get('round', 'new') == 'new' else ('R' if flip else 'L')
        write(w / 'answer.json', a)
    if name in (PLAY.get('silent') or []) and (w / 'answer.json').is_file():
        (w / 'answer.json').unlink()
