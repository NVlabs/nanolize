# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Offer through the scheduler, impossible reaches, long holds and event boundaries."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(tree / 'tests/core'), str(tree / 'kit')]
from fixture import module, root, write
import kits
import operate
from operate import body as B

C, AX = (0, .50, .42), (0, -1, .35)
K = tree / 'kit'
tag = dict(part='BB_glove', risk='hand', what='gloved right hand')
contract = dict(shots=[dict(id='S1', frames=12, targets=[tag], events=[], hold=True)])
b = operate.Body()
rim = operate.rim('hoop', C, AX, .175, .016)
lever = operate.lever('lever', (.32, .36, .02), (0, .15, 1), .30, knob=.024)


class Cases(unittest.TestCase):
    def test_off(self):
        for role in ('LEAD.md', 'SHOT.md', 'BUILDER.md'):
            def note(cfg):
                return kits.note(role, K, contract, dict(ID='BB', SID='S1'), cfg)
            self.assertIn('~/kit/operate/', note(dict(operator_kit=True)))
            for v in (False, 0, 'off', 'false', '0'):
                self.assertEqual(note(dict(operator_kit=v)), note({}))

    def test_legacy_override(self):
        k = root / 'old' / 'local'
        k.mkdir(parents=True)
        (k / 'README.md').write_text('about this kit')
        write(k / 'kit.json', dict(gives=[{'for': ['hand'], 'line': 'local tip', 'says': ['coat']}],
                                    lead=dict(needs='assets', line='unused')))
        cfg = dict(kit=str(k.parent), assets=True)
        self.assertEqual(kits.note('LEAD.md', k.parent, contract, {}, cfg), '')
        self.assertIn('local tip', kits.note('SHOT.md', k.parent, contract, dict(SID='S1'), cfg))

    def test_what(self):
        c = dict(shots=[dict(id='S1', targets=[dict(part='BB_glove', risk='hand')])])
        self.assertNotIn('~/kit/operate/', kits.note('SHOT.md', K, c, dict(SID='S1'), dict(operator_kit=True)))

    def test_pilots_off(self):
        s = module('sched')
        s.CFG.update(pilots='off', operator_kit=True, min_shots=1)
        path = root / 'raw.json'
        write(path, contract)
        con = s.norm_contracts(path)
        self.assertNotIn('events', con['shots'][0])
        self.assertNotIn('hold', con['shots'][0])
        self.assertIn('~/kit/operate/', kits.note('SHOT.md', K, con, dict(SID='S1'), s.CFG))
        s.CFG['operator_kit'] = 'off'
        self.assertNotIn('targets', s.norm_contracts(path)['shots'][0])

    def test_folded(self):
        with self.assertRaisesRegex(operate.Unreachable, 'nearer than the folded'):
            operate.reach(b, 'R', b.J['shoulder.R'])

    def test_oriented(self):
        with self.assertRaisesRegex(operate.Unreachable, 'range'):
            operate.reach(b, 'R', (.2, .4, .45), rotation=np.eye(3))

    def test_return(self):
        rail = operate.Target('rail', operate.Bar(.014, .5), operate.mount((.25, .45, .40), (1, 0, 0)))
        p = operate.Plan(b, 60, seconds=3)
        a = p.hold('R', rail, along=.06)
        p.events([dict(kind='hand', t=.6, to='lever', grip='ball', until=1.5)], {'lever': lever})
        np.testing.assert_allclose(p.holds['R'][-1]['grip'].H, a.H, atol=1e-8)

    def test_future(self):
        p = operate.Plan(b, 60, seconds=1)
        p.hold('R', rim)
        p.events([dict(kind='hand', t=1.5, to='lever', grip='ball', until=2.5)], {'lever': lever})
        self.assertEqual(len(p.holds['R']), 1)

    def test_truncated(self):
        p = operate.Plan(b, 60, steps=10)
        p.hold('R', rim)
        p.hold('L', rim)
        p.events([dict(kind='hand', t=0, to='lever', grip='ball')], {'lever': lever})
        m = p.solve()
        self.assertTrue(np.isfinite(m.worst_excess))
        self.assertLess(m.drive['hold.R'][-1], 1)

    def test_nonfinite(self):
        p = operate.Plan(b, 60, steps=4)
        bad = np.zeros((4, 3))
        bad[2, 2] = np.nan
        with self.assertRaisesRegex(ValueError, 'finite'):
            p.accel(bad)

    def test_dense(self):
        g = b.grip('R', rim)
        u = np.linspace(0, 1, 2001)[:, None]
        least = min(float(rim.shape.sdf(x + (y - x) * u).min()) - r
                    for _, _, x, y, r in g.hand.segments(g.q, g.H))
        self.assertLessEqual(-least - g.press, g.inside + 1e-5)
        self.assertLess(g.inside, 5e-5)

    def test_low_knob(self):
        # A smooth 4 mm translation across the solver's pole switch.
        w = np.linspace(.145, .155, 101)
        xy = w / np.sqrt(2)
        path = b.J['shoulder.R'] + .4 * np.stack((xy, xy, -np.sqrt(1 - w*w)), axis=1)
        rot = B.quat_matrix(B.quat(np.array([
            [-.0469, -.16724297, .98479956],
            [.85187963, .50814026, .12686443],
            [-.52163349, .84488062, .1186391]])))
        shape = operate.Ball(.024)
        h = b.grip('R', operate.Target('knob', shape), 'ball', roll=0).H
        knob = operate.Target('knob', shape, B.frame(rot, path) @ B.inv(h))
        p = operate.Plan(b, 480, steps=len(w))
        p.hold('R', knob, 'ball', roll=0)
        p.hold('L', rim)
        arm = p.solve().arms['R']
        np.testing.assert_allclose(arm.W, path, atol=1e-8)
        self.assertLess(np.linalg.norm(np.diff(arm.E, axis=0), axis=1).max(), .005)

    def test_peak_speed(self):
        p = operate.Plan(b, 240, seconds=4)
        ring = operate.rim('rim', C, AX, .175, .016, angle=25 * B.DEG * np.sin(np.pi * p.t / 2))
        p.hold('R', ring)
        p.hold('L', ring)
        p.events([dict(t=1.2, kind='hand', to='lever', grip='ball', until=2.5)], {'lever': lever})
        m = p.solve()
        line = next(ln for ln in m.lines if ln.startswith('OPERATE travel right hand, lever to rim'))
        speed = np.linalg.norm(np.diff(m.hand_frame('R')[600:688, :3, 3], axis=0), axis=1) * p.rate
        self.assertIn('fastest %.1f m/s' % speed.max(), line)

    def test_in_between(self):
        p = operate.Plan(b, 240, seconds=1)
        p.hold('R', rim)
        p.hold('R', lever, 'ball', t=.2)
        F, Q, _, moves = p._hand('R')
        mv = moves[0]
        i = mv['i0'] + 2
        # A single bad sample just after departure. Put a fingertip on the axis
        # of the tube so that the clearance must be negative by at least 16 mm.
        segs = b.hand('R').segments({k: v[i] for k, v in Q.items()}, F[i])
        tip = next(y for name, k, x, y, r in segs if name == 'index' and k == 2)
        F[i, :3, 3] += B.at(rim.first(), [.175, 0, 0]) - tip
        self.assertLess(p._flight('R', F, Q, mv), -.016)

    def test_lift(self):
        # The velocity and acceleration of a hand lift must join its static
        # hold continuously at both ends, including when sliding along a rim.
        for on_rim in (True, False):
            with self.subTest(on_rim=on_rim):
                rate = 800
                p = operate.Plan(b, rate, seconds=1)
                start = p.hold('R', rim)
                p.hold('L', rim)
                if on_rim:
                    p.hold('R', rim, t=.2, seconds=.3, clock=2.5, roll=start.way[1] / B.DEG)
                else:
                    p.hold('R', lever, 'ball', t=.2, seconds=.3)
                path = p.solve().hand_frame('R')[:, :3, 3]
                a = np.diff(path, n=2, axis=0) * rate ** 2
                for t in (.23, .50):
                    i = round(t * rate)
                    self.assertLess(np.linalg.norm(a[i - 1]), 1.0)

    def test_repeat_shuffle(self):
        p = operate.Plan(b, 240, seconds=10)
        ring = operate.rim('rim', C, AX, .175, .016, angle=200 * B.DEG * np.sin(np.pi * p.t / 10)**2)
        for sd in 'RL':
            p.hold(sd, ring, beyond='shuffle')
        a = p.solve()
        counts = p.shuffles.copy()
        c = p.solve()
        self.assertGreater(sum(counts.values()), 0)
        self.assertEqual(counts, p.shuffles)
        self.assertEqual(a.lines, c.lines)
        held = len(c.holds['R'])
        p.hold('R', lever, 'ball', t=9.99)
        self.assertEqual(len(c.holds['R']), held)

    def test_rigid(self):
        with self.assertRaisesRegex(ValueError, 'rigid'):
            operate.Target('scaled', operate.Ball(.024), np.diag([1, 1, .5, 1]))

    def test_final_shuffle(self):
        p = operate.Plan(b, 60, seconds=2)
        ring = operate.rim('rim', C, AX, .175, .016, angle=np.linspace(0., 58.5 * B.DEG, p.n))
        p.hold('L', ring, beyond='shuffle')
        p.hold('R', rim)
        try:
            m = p.solve()
        except operate.Unreachable as e:
            self.assertIn('left hand', str(e))
        else:
            self.assertTrue(m.arms['L'].ok[-1])


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
