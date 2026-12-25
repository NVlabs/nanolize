# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""CPU regressions for the farm question, contract, and prompts. Argument is the tree to exercise."""
import os
import signal
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'tests/core'))
from fixture import lib, module, run, write
import c2vtree  # noqa: E402
import adopt
import gate
import take


class Refused(RuntimeError):
    def __init__(self, reason, resume):
        super().__init__(reason)
        self.resume = resume


class Question(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        out = self.root / 'lock'
        (out / 'check').mkdir(parents=True)
        write(out / 'check/reel.json', dict(shot='S1'))
        (out / 'check/reel.mp4').write_bytes(b'correct movie')
        self.movie = self.root / 'dailies/reel_S1.mp4'
        self.choice = dict(shots=dict(S1=dict(dir=str(out), version='S1a')))
        self.cfg = dict(mode='team', farm_hold=True, farm_frames=[1])

    def ask(self):
        count = len(self.cfg.get('farm_frames') or []) or 960
        rows = [('S1', count, 60.0, 'timed', self.cfg.get('handle', 0))]
        try:
            take.hold(self.root, [dict(id='S1', frames=960)], self.choice, self.cfg, Refused, {},
                      lambda: dict(S1='file'), lambda: rows, lambda *msg: None, tree)
        except Refused as e:
            gate.block(self.root, '6-farm', e, e.resume, kind=type(e).__name__, **e.marker)
            return gate.waiting(self.root)

    def test_replaced_movie_kill(self):
        self.assertTrue(self.ask())
        self.movie.write_bytes(b'wrong movie')
        gate.resume(self.root)
        child = os.fork()
        if not child:
            copy = take.daily
            def stop(*args):
                copy(*args)
                os.kill(os.getpid(), signal.SIGKILL)
            with patch.object(take, 'daily', stop):
                self.ask()
            os._exit(1)
        self.assertEqual(os.waitstatus_to_exitcode(os.waitpid(child, 0)[1]), -signal.SIGKILL)
        self.assertEqual(self.movie.read_bytes(), b'correct movie')
        self.assertTrue(self.ask(), 'accepted the earlier answer after restoring the daily')
        gate.resume(self.root)
        self.assertIsNone(self.ask())
        self.assertIsNone(self.ask())

    def test_full_farm(self):
        self.assertTrue(self.ask())
        gate.resume(self.root)
        self.cfg['farm_frames'] = None
        self.assertTrue(self.ask(), 'one frame authorized 960')

    def test_same_count_other_frame(self):
        self.assertTrue(self.ask())
        gate.resume(self.root)
        self.cfg['farm_frames'] = [960]
        self.assertTrue(self.ask(), 'first frame authorized last frame')

    def test_handles(self):
        self.cfg.update(farm_frames=None, handle=3)
        self.assertTrue(self.ask())
        self.assertEqual(lib.read_json(self.root / take.HOLD)['gpu_hours'], 16.1)
        gate.resume(self.root)
        self.cfg['handle'] = 4
        self.assertTrue(self.ask())

    def test_cached_stride(self):
        self.cfg.update(take_from=240, reel_min=12, reel_every=0)
        write(self.root / 'hand/contracts.json', dict(take={'from': 240}, shots=[dict(id='S1', frames=960)]))
        write(self.root / 'tasks/lock_S1a.json', dict(cmd='blender -P ~/kit/reel.py -- --shot S1 --task >> out/build.log'))
        self.assertTrue(self.ask())
        gate.resume(self.root)
        self.cfg.update(reel_min=60, lock_min=45)       # machine clocks are no part of the question: the go-ahead stands
        self.assertIsNone(self.ask())
        self.cfg['reel_every'] = 1
        with self.assertRaises(lib.QuestionChanged):
            self.ask()

    def test_adopt_after_gate(self):
        write(self.root / 'config.json', self.cfg)
        cfg, dropped = adopt.config_for(self.root)
        self.assertFalse(cfg.get('farm_hold'), cfg)
        self.assertIn('farm_hold', dropped)


class Contract(unittest.TestCase):
    def test_only_short_possible(self):
        cfg = dict(min_shots=2, max_shots=2, frames_min=120, frames_max=240, frames_total=240)
        write(run / 'config.json', cfg)
        s = module()
        self.assertFalse(s.LONG)
        self.assertNotIn('is a **long take**', s.scene() + s.role('LEAD.md', LEAD_MIN=17))
        write(run / 'config.json', dict(cfg, frames_total=360))
        self.assertTrue(module().LONG)

    def test_literal(self):
        text = 'A message reading @LIMIT@ painted on the bridge.'
        (run / 'scene.md').write_text(text)
        write(run / 'config.json', dict(scene=str(run / 'scene.md')))
        self.assertTrue(text in module().scene(), 'changed the requested lettering')

    def test_numeric_strings(self):
        for cfg in [dict(frames='1000'), dict(frames_min='1001', max_shots=1, min_shots=1)]:
            with self.subTest(cfg=cfg):
                write(run / 'config.json', cfg)
                with self.assertRaisesRegex(ValueError, '999'):
                    module()


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
