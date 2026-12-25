# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stand-ins for the plan review and the pilots in the fake scene (PLUG of _scene.py). Used by core_hooks.py only.

task_done() is called when a task of the fake scene has been carried out, before its result is published:
  lead            the contract gets the optional fields the pilots read (a facts card, a hold, a tagged element, a
                  named target) and one `protect` entry the scheduler must refuse
  pilot_probe_*   the result of kit/pilots/probe.py for the named target (seen in S1, not seen in S2)
  pilot_motion    kit/pilots/motion.py, run for real on the stand-in frames
  plan_read_*     a reading in the form of judge/coldread_schema.json
  close_*         a close-look answer for the card `contact`: two of three judges reject the element
  *_card          a shadow judge that finds the second version the better frame, whoever sits left
"""
import json
import subprocess
import sys
from pathlib import Path

import c2vtree  # noqa: E402  (the install root is c2vtree.ROOT; lib.py is in one of its folders)
import lib

TREE = c2vtree.ROOT
KEYS = ['f1', 'f2', 'f3', 'cc', 'cs']               # the views of a pair among three candidates (sched.review)
MID = 6


def write(p, obj):
    Path(p).write_text(json.dumps(obj))


def task_done(name, t, w, role):
    run, out = lib.C.RUN, w / 'out'
    if role[0] == 'lead':
        c = json.loads((out / 'contracts.json').read_text())
        c['card'] = dict(light='dusk, one lamp on the left', time='evening')
        for s in c['shots']:
            s['card'] = dict(subject='three piles of boxes', keep=['the lamp stays on'], numbers=[dict(name='lamp height', value=1.2, unit='m')])
            s['targets'] = [dict(box=[.4, .4, .6, .6], risk='contact', what='the cube that lies on its side'), dict(part='BB_cube', mode='direct')]
        c['shots'][0]['protect'] = ['aperture', 'no such control']
        c['shots'][1]['hold'] = True
        write(out / 'contracts.json', c)
    elif name.startswith('pilot_probe_'):
        spec = json.loads((w / 'spec.json').read_text())
        seen = 'S1' in name
        (out / 'probe').mkdir(parents=True, exist_ok=True)
        write(out / 'probe/probe.json', dict(elements={}, errors=[], frames=[1, 12], targets={
            str(x['i']): dict(part=x['part'], mode=x['mode'], status='measured', seen=seen, threshold=dict(share=.001),
                              samples=[dict(frame=f, share=.02 if seen else 0.0, seen=seen) for f in (1, MID, 12)]) for x in spec['targets']}))
    elif name == 'pilot_motion':
        subprocess.run([sys.executable, '-B', str(TREE / 'kit/pilots/motion.py'), str(run / 'farm/out'), str(w / 'plan.json'), str(w / 'contracts.json'),
                        str(out / 'motion.json'), '--ffmpeg', lib.FF], check=True, stdout=subprocess.DEVNULL)
    elif name.startswith('plan_read_'):
        write(w / 'answer.json', dict(
            retelling='A place with three piles of boxes; the camera moves past them twice.', about='Boxes at dusk.',
            untold=[dict(shot='S1', kind='where we are', what='which room this is')], causes=[], unprepared=[], unpaid=[],
            cuts=[dict(**{'from': 'S1', 'to': 'S2'}, verdict='too alike', why='the same piles at nearly the same size')],
            static=[dict(shots='S2', why='nothing changes for its whole length')],
            shots=[dict(shot='S1', sees='three boxes', does='the camera slides right', change='none'),
                   dict(shot='S2', sees='the same boxes, nearer', does='it holds', change='let one cube fall')],
            changes=[dict(what='start S2 on the lamp', why='the cut joins two framings that are close')]))
    elif name.startswith('close_'):
        ids = [i['id'] for i in json.loads((TREE / 'judge/close/contact.json').read_text())['items']]
        fail = name[-1] in '01'
        write(w / 'answer.json', dict(accept='fail' if fail else 'pass', reason='the cube sinks into the floor' if fail else 'none',
                                      checks=[dict(id=i, verdict='fail' if fail and i == ids[0] else 'pass',
                                                   note='it passes through the floor' if fail and i == ids[0] else 'none') for i in ids]))
    elif name.endswith('_card'):
        key, j = name[:-5].split('_')[-2:]
        a = json.loads((w / 'answer.json').read_text())
        a['better_frame'] = 'L' if (KEYS.index(key) + int(j)) % 2 else 'R'      # the second version, whichever side it is on
        write(w / 'answer.json', a)
