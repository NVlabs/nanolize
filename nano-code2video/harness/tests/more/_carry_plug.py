# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The stand-in for a solo author who keeps what its modules read in folders beside them (PLUG of _scene.py). Used
by solo_carry.py only: a title card whose words, masks and typeface lie in out/design, out/masks and out/fonts."""
import json
import os

BIG = int(os.environ.get('CARRY_BIG') or 0)        # bytes of a folder that is too large to travel (0: none)


def task_done(name, t, w, role):
    if name != 'solo' or os.environ.get('CARRY') == 'none':
        return
    out = w / 'out'
    for rel, data in (('design/design.json', json.dumps(dict(title='The mill at dusk', lines=['weaving', 'dyeing'])).encode()),
                      ('design/type/sizes.json', b'{"title": 96}'), ('masks/title.png', b'\x89PNG mask'), ('fonts/Face.ttf', b'\0\1\0\0 face'),
                      ('preview/extra.png', b'a picture of a build'), ('check/extra.json', b'{}'), ('__pycache__/base.cpython-311.pyc', b'pyc'),
                      ('.cache/x.bin', b'hidden'), ('notes.txt', b'a file in out/ itself')):
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        (out / rel).write_bytes(data)
    if BIG:
        (out / 'bake').mkdir()
        (out / 'bake' / 'cache.bin').write_bytes(b'\0' * BIG)
    (out / 'linked').mkdir()
    (out / 'linked' / 'table.json').symlink_to(out / 'design' / 'design.json')
