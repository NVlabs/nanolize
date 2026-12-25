# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Give the two stand-in locks distinct files and the revision one limit in its added frames."""
import shlex

import _compose_plug
import _revise_plug
import evidence
import lib


def task_done(name, task, work, role):
    _revise_plug.task_done(name, task, work, role)
    if name.startswith(('compose_', 'lock_')):
        _compose_plug.task_done(name, task, work, role)
    if name.startswith('compose_lock_S2rva_'):
        # As in compose_scan, a comparison has no baseline beyond the delivered length.
        _, _, _, _, _, length = shlex.split(task['cmd'].split(' -- ')[-1].split(' > ')[0])
        path = work / 'out/check/compose.json'
        shard = lib.read_json(path)
        for row in shard['rows']:
            if row['frame'] > int(length):
                row.update(before_objects=0, measured=0, changed=0, unobserved=[dict(pair=[], why='The previous version has ended.')])
        lib.write_json(path, shard)
    if role[0] == 'revise':
        (work / 'out/LIMITS.md').write_text('LIMIT glare S2 25-27 The rim is still too bright.\n')
    if name == 'lock_S2rva':
        blend = work / 'out/scene_s2.blend'
        blend.write_bytes(b'R' * 1200)
        check = work / 'out/check/check.json'
        lib.write_json(check, dict(lib.read_json(check), blend_sha256=evidence.digest(blend)))
