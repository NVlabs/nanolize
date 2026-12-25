# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""An unplaced request, the last attempt of a command, and changes to a voted print."""
import unittest
from unittest.mock import patch
from _film import *
import deliver
import lanes
import lanerun
import revfilm


def quiet(*a):
    pass


class Sources(unittest.TestCase):
    def test_last_pass(self):
        d = run / 's/gfxp_S7'
        (d / 'log').mkdir(parents=True)
        passes = []
        for i in range(2):
            work = 'attempt-%d' % i
            (d / work / 'out').mkdir(parents=True)
            passes.append(dict(work=work, suffix='.%d' % i))
        (d / 'log/passes.jsonl').write_text(''.join(json.dumps(x) + '\n' for x in passes))
        (d / 'attempt-0/out/print.log').write_text('old camera')
        (d / 'log/out.1.txt').write_text('new read error')
        self.assertEqual(deliver.reason(d.name, dict(rc=1))['said'], 'new read error')
        (d / 'log/out.1.txt').write_text('')
        self.assertNotIn('said', deliver.reason(d.name, dict(rc=1)))

    def test_unplaced(self):
        r = root / 'unplaced'
        cfg = lanes.scene_updates(dict(design='onpicture'), dict(info=dict(form='onpicture', says='the load is two tonnes', shot='S1')))
        l = lanerun.Lanes(dict(CFG=cfg, RUN=r, HAND=r / 'hand', REF=r / 'ref', log=quiet))
        con = dict(shots=[dict(id='S1', frames=2)])
        write(r / 'hand/contracts.json', con)
        note = {}
        with patch.object(lib.C, 'RUN', r):
            l.contract(r / 'hand/contracts.json', con, note)
            self.assertIn('info_unplaced', note)
            l.begin(dict(shots={}))
            l.printed(dict(groups=[dict(sid='S1', frames=2)]))
        self.assertIn('the load is two tonnes', str(deliver.lines(run / 'film', [r])[1]))

    def test_changed_print(self):
        f, show, sc = film_run([[2]], cfg=dict(qc=False))
        r = root / 'A'
        l = lanerun.Lanes(dict(CFG=dict(design='onpicture'), RUN=r, HAND=r / 'hand', REF=r / 'ref', log=quiet))
        frames = r / 's/gfxp_S1r/work/out/frames'
        e = dict(state='kept', trigger=dict(source='brief', says='weight of the load'), print=dict(task='gfxp_S1r', dir=str(frames)))
        write(l.file(), dict(design=dict(done=1, shots=dict(S1=e))))
        write(r / 'lanes/kept.json', dict(S1=dict(dir=str(frames), source='brief', says='weight of the load')))
        for k, b in enumerate(pictures(3)[1:], 1001):
            p = frames / ('%04d.png' % k)
            plate = r / 'farm/out' / p.name
            write(p.with_suffix('.json'), dict(sha256=hashlib.sha256(b).hexdigest(), plate_sha256=hashlib.sha256(plate.read_bytes()).hexdigest()))
            p.write_bytes(b)
        plan = lib.read_json(r / 'farm/plan.json')
        g = dict(plan['groups'][0], base=1000)
        self.assertTrue(f.clips_of(show, sc)[0]['graphics'] and revfilm.printed(r, g))
        (frames / '1001.png').write_bytes((r / 'farm/out/1001.png').read_bytes())
        for reader in (lambda: l.printed(plan), lambda: f.clips_of(show, sc), lambda: revfilm.printed(r, g)):
            with self.subTest(reader=reader), self.assertRaises(lib.QuestionChanged):
                reader()


unittest.main(argv=['deliver_sources'], verbosity=2)
