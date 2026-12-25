# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A stand-in lead that declares settings (PLUG of _scene.py). Used by variant_scene.py only.

task_done() is called when a task of the fake scene has been carried out, before its result is published: the lead's
contract gets a `settings` block written the short ways a lead may write it, and one entry that cannot be used."""
import json


def task_done(name, t, w, role):
    if role[0] == 'lead':
        p = w / 'out' / 'contracts.json'
        c = json.loads(p.read_text())
        c['settings'] = {'hour': ['noon', 'dusk'], 'crowd': dict(default=True, what='people on the quay', data=True), 'tide': 0.4,
                         'no name': ['a', 'b']}
        p.write_text(json.dumps(c))
