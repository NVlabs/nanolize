# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stand-ins for the proof run in the fake scene (PLUG of _scene.py). Used by proof_hooks.py only.

PROOF_DATA=1    the contract the scheduler hands on gets a block `data`, as the contract of a scene led by data
                has it (a tree without the data package keeps no such block by itself): proofrun.contract, the
                hook of the scheduler's norm_contracts, is wrapped
PROOF_FIELD=1   the stand-in lead writes the optional field `proof` into its contract, with keys that are known
                and keys that are not
PROOF_LANE=file the stand-ins of another package's scene (its PLUG file), carried out before these: a scene of the
                data lane itself, where that lane is in the tree
task_done()     the task `proof_scene` leaves what kit/proofs.py `all` leaves: done.json, PROOF.md, proof.json,
                proof.log and one plot
"""
import json
import os
import runpy

import proofrun

if os.environ.get('PROOF_DATA'):
    _real = proofrun.contract

    def _with_data(raw, con):
        con = _real(raw, con)
        con['data'] = dict(program='simulate.py', rate=480.0, what='a weight on a spring', channels=[dict(name='x', kind='free', what='where the weight is')])
        return con
    proofrun.contract = _with_data


_lane = runpy.run_path(os.environ['PROOF_LANE']) if os.environ.get('PROOF_LANE') else {}


def task_done(name, t, w, role):
    if 'task_done' in _lane:
        _lane['task_done'](name, t, w, role)
    out = w / 'out'
    if role[0] == 'lead' and os.environ.get('PROOF_FIELD'):
        c = json.loads((out / 'contracts.json').read_text())
        c['proof'] = dict(ranges=[dict(channel='x', measure='absmax', between=[0, 1], unit='m', colour='red'), 'not a row', dict(measure='rms')],
                          telemetry=dict(channels=['x'], gauges=[], window=4, colour='red'), other=1)
        (out / 'contracts.json').write_text(json.dumps(c))
    if name == 'proof_scene':
        spec = json.loads((w / 'SPEC.json').read_text())
        (out / 'proof').mkdir(parents=True, exist_ok=True)
        (out / 'proof' / '01_stand_in.png').write_bytes(b'\x89PNG\r\n\x1a\n')
        (out / 'PROOF.md').write_text('# Proof of %s (a stand-in)\n' % spec.get('run'))
        (out / 'proof.json').write_text(json.dumps(dict(ok=True, tests=2, failed=[], results=[])))
        (out / 'proof.log').write_text('proof: a stand-in\n')
        used = {}
        if spec.get('data'):                               # as kit/proofs.py `all` does: the bytes it read, by the names the run pins them under
            roots = {n: q for q, n in spec.get('mounts') or []}
            src = lambda key: os.path.join(roots[spec[key].split('/', 1)[0]], spec[key].split('/', 1)[1]) if spec.get(key) else None
            used = proofrun._proofs(None).bytes_used(src('data'), src('program'), tuple((spec.get('pinned') or {}).get('map') or ()))
        (out / 'done.json').write_text(json.dumps(dict(ok=True, tests=2, failed=[], seconds=1.0, run=spec.get('run'), shots=[s['id'] for s in spec['shots']], bytes=used)))
