# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""An interrupted neutral look pass can leave only the old receipt in farm/out."""
from _film import *
import lookfarm
import unittest


class Swap(unittest.TestCase):
    def prepare(self, name):
        d = root / name
        farm, src = d / 'farm', d / 's/look_passr/work/out/frames'
        write(d / 'config.json', dict(res=[256, 144], film_look='none', fable=False))
        groups = [dict(sid='S1', frames=1, sha256='blend')]
        write(farm / 'plan.json', dict(groups=groups))
        plain, finished = pictures(2)
        row = dict(frame=1001, shot='S1', f=1, size=[256, 144], blend_sha256='blend')
        write(farm / 'out/1001.json', dict(row, sha256=hashlib.sha256(plain).hexdigest()))
        (farm / 'plain').mkdir()
        (farm / 'plain/1001.png').write_bytes(plain)
        write(src / '1001.json', dict(row, sha256=hashlib.sha256(finished).hexdigest(), look_id='finished'))
        (src / '1001.png').write_bytes(finished)
        write(farm / 'look.json', dict(state='swapping', pass_key=lookfarm._key(None, dict(groups=groups)),
                                      src=str(src), stems=['1001'], look_id='finished'))
        return module('sched', d), farm, groups, plain, finished

    def test_resume(self):
        s, farm, groups, plain, finished = self.prepare('resume')
        for i in range(2):
            s.farm_evidence(groups)
            self.assertEqual((farm / 'out/1001.png').read_bytes(), finished)
            self.assertEqual((farm / 'plain/1001.png').read_bytes(), plain)
        rec = lookfarm.apply(farm.parent, farm, s.CFG, [256, 144], task=lambda *a, **kw: self.fail('duplicate task'))
        self.assertEqual(rec['state'], 'applied')

    def test_changed(self):
        s, farm, groups, plain, finished = self.prepare('changed')
        s.CFG['film_look'] = dict(grain=.2)
        with self.assertRaises(lib.QuestionChanged):
            s.farm_evidence(groups)
        self.assertFalse((farm / 'out/1001.png').exists())


unittest.main(argv=['deliver_swap'], verbosity=2)
