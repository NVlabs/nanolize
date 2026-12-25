# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A switch in a planned lamp sequence cannot account for an entire passage of flicker."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import qcact
import qcsort

on = qcact.Scene(dict(CFG=dict(time_preview_min=1)))
off = qcact.Scene(dict(CFG={}))


def explained(scene, kind, span, plan=None, at=()):
    event = dict(what='the lamp pulses', frame=24, shows='flicker')
    if plan:
        event['span'] = plan
    moments = qcsort.planned(dict(shots=[dict(id='S1', frames=72, events=[event])]))
    f = dict(kind=kind, shot='S1', frames=span, shot_frames=span, at=at)
    return scene.sort([f], moments, 2)[0]['verdict'] == 'explained'


for k in ('flicker', 'periodic_step'):
    assert not explained(off, k, [10, 54])     # the line (238b8ba) no longer lets one cue explain a long passage, with or without the key
    assert not explained(on, k, [10, 54])
    assert not explained(on, k, [10, 54], [8, 42])
    assert explained(on, k, [10, 54], [10, 52])
    assert explained(on, k, [23, 25])
    assert not explained(on, k, [24, 24], at=[10, 24, 54])
assert explained(on, 'flash', [24, 24])
print('one cue no longer explains an extended passage or scattered peaks')
