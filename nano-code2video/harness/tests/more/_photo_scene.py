# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Scripted ballots in the stand-in scene. The controls are recognised by image contents alone."""
import json
import os

import lib
from fileio import sha256_file


def task_done(name, task, w, role):
    if not name.startswith('photo_'):
        return
    truth = json.loads(os.environ['PHOTO_KEY']).get(sha256_file(w / 'picture.jpg'))
    assert bool(truth) == name.startswith('photo_c')
    if not truth:
        assert len(list((lib.C.RUN / 'q/done').glob('photo_c*'))) == 6
    if os.environ.get('PHOTO_ERROR'):
        truth = 'render'
    elif not truth:
        truth = 'photo' if name.startswith('photo_S2') else 'render'
    fault = dict(kind='structure', element='top box', where='left',
                 evidence='a gap below the base', outcome='the base rests on its support')
    (w / 'answer.json').write_text(json.dumps(dict(impression=truth, why='stand-in',
                                                  faults=[fault] if truth == 'render' else [])))
