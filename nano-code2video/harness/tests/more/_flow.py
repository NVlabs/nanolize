# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Run a queued lock locally, with a private attempt and the CPU adapter of the core tests."""
import subprocess
import time
from unittest.mock import patch

import fixture
import c2vtree  # noqa: E402
from fixture import lib, record, tree
import flow


def wait(names):
    """One device. The fixture makes the attempt, the node splits the command at the proof."""
    assert len(names) == 1
    name, = names
    task = lib.read_json(lib.C.RUN / 'tasks' / (name + '.json'))
    assert task['proof']
    d = lib.C.S / name
    claim = lib.C.Q / 'run' / ('g_' + name + '.json@node')
    (lib.C.Q / 'todo' / ('g_' + name + '.json')).rename(claim)
    farm = flow.prepare(lib.C.RUN, task, d / 'gen', claim)
    for script in ('fq.py', 'farmprice.py'):
        (farm / script).symlink_to(c2vtree.find(script, tree))      # under its bare name in the farm; the source is where the install has it
    real = subprocess.run

    def launch(args, **kw):
        assert args == ['bash', '-c', task['cmd']]
        (d / 'gen/DEADLINE').write_text(str(time.time() + 600))
        kw['env']['BOX_PROOF'] = str(farm)
        kw['timeout'] = 600
        return real(flow.command(['env'], task), cwd=d / 'gen', **kw)

    with patch.object(subprocess, 'run', launch):
        out = fixture.execute(d)
    flow.close(farm)
    claim.unlink()
    return {name: record(d, proof_files=lib.release.proof_files(out))}
