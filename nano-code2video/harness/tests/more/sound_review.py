# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Sound regressions. Run with Blender's Python and the tree under test as argument."""
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

tree = Path(sys.argv.pop(1)).resolve()
sys.path[:0] = [str(tree), str(tree / 'kit')]
import c2vtree  # noqa: E402,F401
import lib
import pilots
import soundcheck as sc
import soundlane


class SoundChecks(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.work = Path(d.name)
        self.out = self.work / 'out'
        self.out.mkdir()
        self.inp = self.work / 'in'
        self.inp.mkdir()
        self.events = self.inp / 'events.jsonl'
        self.x = np.zeros(50000)
        self.x[0] = .4

    def make(self, gain=1):
        return sc.deliver(self.out, [dict(name='hit', what='tap', kind='events', gain=gain,
                                         samples=self.x, **{'from': ['tap']})],
                          picture=self.inp / 'picture.json', inputs=self.inp / 'inputs.json')

    def measure(self, *indices, **kw):
        self.events.write_text(''.join(json.dumps(dict(t=i / 48000, kind='tap', strength=.5)) + '\n' for i in indices))
        return sc.check(self.out, frames=25, events=self.events, **kw)

    def test_cache_does_not_cross_runs(self):
        # Deterministic stand-in for an unseeded cache, different under the two hash seeds.
        (self.out / 'sound.py').write_text("""
import os
from pathlib import Path
p = Path('out/noise.bin')
if not p.exists():
    p.write_bytes(os.environ['PYTHONHASHSEED'].encode())
Path('out/ambience.wav').write_bytes(p.read_bytes())
""")
        subprocess.run([sys.executable, tree / 'kit/soundcheck.py', 'twice', 'out/sound.py'], cwd=self.work, check=True)
        receipt = json.loads((self.out / 'check/receipt.json').read_text())
        self.assertTrue(receipt['ran'])
        self.assertFalse(receipt['repeatable'])
        self.assertIn('ambience.wav', receipt['differ'])

    def test_home_work_cache(self):
        # A stand-in program that follows the role's ~/work paths literally.
        d = self.work / 'private'
        d.mkdir()
        (d / 'work').symlink_to(self.work)
        (self.out / 'sound.py').write_text("""
import os
from pathlib import Path
p = Path.home() / 'work/noise.bin'
if not p.exists():
    p.write_bytes(os.environ['PYTHONHASHSEED'].encode())
Path('out/ambience.wav').write_bytes(p.read_bytes())
""")
        subprocess.run([sys.executable, tree / 'kit/soundcheck.py', 'twice', 'out/sound.py'], cwd=self.work,
                       env=dict(os.environ, HOME=str(d)), check=True)
        receipt = json.loads((self.out / 'check/receipt.json').read_text())
        self.assertTrue(receipt['ran'])
        self.assertFalse(receipt['repeatable'])

    def test_mix_cannot_be_its_own_stem(self):
        m = self.make()
        for rel in ('ambience.wav', 'other.wav'):
            with self.subTest(rel=rel):
                (self.out / 'other.wav').write_bytes((self.out / 'ambience.wav').read_bytes())
                m['tracks'][0]['file'] = rel
                (self.out / 'SOUND.json').write_text(json.dumps(m))
                self.assertFalse(self.measure()['ok'])

    def test_recipe_identity(self):
        m = self.make()
        for key, wrong in [('version', 7), ('program', 'other.py'), ('mix', 'elsewhere.wav'),
                           ('rate', 44100), ('samples', 4000)]:
            with self.subTest(key=key):
                (self.out / 'SOUND.json').write_text(json.dumps(dict(m, **{key: wrong})))
                self.assertFalse(self.measure()['ok'])

    def test_false_input_map(self):
        (self.inp / 'inputs.json').write_text('{}')
        m = self.make()
        m['inputs'] = {'events.jsonl': 'wrong'}
        (self.out / 'SOUND.json').write_text(json.dumps(m))
        (self.work / 'gen.json').write_text(json.dumps(dict(files=sc.payload(self.out))))
        subprocess.run([sys.executable, tree / 'kit/soundcheck.py', 'out', '--receipt', 'gen.json'],
                       cwd=self.work, check=True, stdout=subprocess.PIPE)
        self.assertFalse(json.loads((self.out / 'check.json').read_text())['ok'])

    def test_endpoints(self):
        self.x[-1] = .4
        self.make()
        t = self.measure(0, 49999)['events']['tracks']['hit']
        self.assertEqual(t['kinds']['tap']['matched'], 2)
        self.assertEqual(self.measure(0)['events']['tracks']['hit']['extra_outside'], 1)

    def test_silent_track_table(self):
        self.x[:] = 0
        self.make()
        table = self.measure(0, 2000)['events']['tracks']['hit']['kinds']['tap']
        self.assertEqual((table['events'], table['matched']), (2, 0))

    def test_ties(self):
        self.x[[4800, 9600]] = [.2, .4]
        self.make()
        k = self.measure(0, 4800, 9600)['events']['tracks']['hit']['kinds']['tap']
        self.assertIsNone(k['level_goes_with_strength'])

    def test_signed_minimum(self):
        self.x[0] = -1.
        self.make(32768 / 32767)
        self.assertEqual(sc.mix_again(self.out).min(), -32768)
        self.assertTrue(self.measure()['sum']['ok'])

    def test_nonfinite(self):
        self.x[:2] = [np.nan, 1.5]
        with self.assertRaises(ValueError):
            self.make()

    def test_audible_after_gain(self):
        self.x[:] = np.where(np.arange(len(self.x)) % 48 < 24, 1., -1.) / 32767.
        self.make(gain=8192)
        rep = self.measure(targets={'tracks_min': 1})
        self.assertTrue(rep['targets']['tracks_min']['ok'], rep['tracks'][0])

    def test_three_channels_cannot_be_remixed(self):
        m = self.make()
        sc.write_ints(self.out / m['tracks'][0]['file'], np.ones((len(self.x), 3), dtype='<i2'))
        with self.assertRaises(ValueError):
            sc.mix_again(self.out)

    def test_negative_track_count(self):
        self.assertTrue(soundlane.bad_config(dict(sound_min=20, sound_targets={'tracks_min': -1})))

    def test_peak_ceiling(self):
        self.x[0] = 10 ** (-2.96 / 20)
        self.make()
        self.assertFalse(self.measure(targets={'peak_db': -3})['targets']['peak_db']['ok'])

    def test_limiter_on_contributions(self):
        t = np.arange(len(self.x))
        sc.deliver(self.out, [dict(name='main', what='tone', samples=.25 * np.sin(t * np.pi / 10), gain=50),
                              dict(name='soft', what='tone', samples=.03 * np.cos(t * np.pi / 4))],
                   limiter={'ceiling_db': -6}, picture=self.inp / 'picture.json', inputs=self.inp / 'inputs.json')
        rep = self.measure(targets={'tracks_min': 2})
        self.assertEqual(rep['targets']['tracks_min']['got'], 1)
        self.assertGreater(rep['tracks'][1]['loudest']['under_mix_db'], 45)

    def test_duplicate_among_sixty(self):
        rng = np.random.default_rng(5)
        grains = rng.normal(size=(60, 1920))
        grains[4] = grains[5]
        r = sc.same_grains(grains.ravel(), np.arange(60) * 1920)
        self.assertEqual(r['pairs_alike'], 1)

    def test_duplicate_display_names(self):
        tracks = [dict(name='impact', kind='events', what=kind, samples=np.roll(self.x, loc),
                       **{'from': [kind]}) for loc, kind in [(6000, 'tap'), (18000, 'snap')]]
        sc.deliver(self.out, tracks)
        self.events.write_text('{"kind":"tap","t":0.125}\n{"kind":"snap","t":0.375}\n')
        table = sc.check(self.out, events=self.events)['events']
        self.assertEqual(len(table['tracks']), 2)
        for k in ('tap', 'snap'):
            key, = table['kinds'][k]['tracks']
            self.assertEqual(table['tracks'][key]['kinds'][k]['matched'], 1)

    def test_exact_copy_erased_by_reduction(self):
        tone = .1 * np.sin(2 * np.pi * np.arange(48000) / 8)
        sc.deliver(self.out, [dict(name=k, what=k, samples=tone) for k in ('one', 'two')])
        self.assertEqual(len(sc.check(self.out)['copies']), 1)

    def test_cancelled_mix(self):
        sc.deliver(self.out, [dict(name=k, what=k, samples=x) for k, x in [('one', self.x), ('two', -self.x)]])
        r = sc.check(self.out, targets=dict(tracks_min=2))
        self.assertEqual(r['counts']['heard'], 0)
        self.assertFalse(r['targets']['tracks_min']['ok'])

    def test_unmeasured_inputs_are_reported(self):
        self.make()
        self.events.write_text('{"kind":"tap","t":0}\n{"kind":"tap","time":0.375}\n')
        data = self.inp / 'data'
        data.mkdir()
        (data / 'channels.npz').write_bytes(b'incomplete')
        report = sc.check(self.out, events=self.events, data=data)
        for file in ['events.jsonl', 'channels.npz']:
            with self.subTest(file=file):
                self.assertTrue(any(file in f for f in report['findings']))

    def test_channel_named_with_prefix(self):
        t = np.arange(481) / 480
        np.savez(self.inp / 'channels.npz', rate=480, t0=0, c_c_speed=t, c_speed=1-t)
        data = sc.read_data(self.inp)
        env = np.repeat(np.arange(1000)[:, None] ** 2, 2, axis=1)
        row, = sc.follow_rows(env, ['c_speed'], data)
        self.assertEqual(row['with_value'], 1.)

    def test_pilot_metadata(self):
        raw = [dict(id='S', events=[dict(frame=1, what='same', id='L', side=-1),
                                    dict(frame=1, what='same', id='R', side=1),
                                    dict(frame=2, what='two  words', kind='stop', side=.2)])]
        con = dict(shots=[dict(id='S', frames=2)])
        pilots.extend(dict(shots=raw), con)
        soundlane.Sound(dict(CFG=dict(sound='follow'))).keep_events(raw, con)
        self.assertEqual([r.get('side') for r in con['shots'][0]['events']], [-1, 1, .2])

    def test_sheet_needs_digest(self):
        folder = self.work / 'check/reel'
        folder.mkdir(parents=True)
        (folder / 'part1.jpg').write_bytes(b'unverified')
        (folder.parent / 'reel.json').write_text(json.dumps({'sheets': {'part1.jpg': {'frames': [1]}}}))
        self.assertEqual(soundlane.Sound({}).stills(self.inp, dict(id='S', dir=self.work, frames_before=0, frames=1)), [])

    def test_interrupted_seed(self):
        original = Path.write_text
        def interrupted(p, *a, **kw):
            if p.name.startswith('.made'):
                p.touch()
                raise InterruptedError()
            return original(p, *a, **kw)
        with patch.object(lib.C, 'S', self.work, create=True), patch.object(lib, 'guard', lambda: None):
            def make():
                return lib.new_session('sndf_a', 'test', 'soundfollow a', pool=None, warm=False)
            with patch.object(Path, 'write_text', interrupted), self.assertRaises(InterruptedError):
                make()
            self.assertTrue((make() / '.made').read_text())
            with self.assertRaises(lib.QuestionChanged):
                lib.new_session('sndf_a', 'changed', 'soundfollow a', pool=None, warm=False)

    def test_recover_first_close_after_decision(self):
        # The farm committed its close stamp. SIGKILL prevented the lane from recording it.
        farm = self.work / 'farm'
        farm.mkdir()
        (farm / 'closed').write_text('10000')
        lane = soundlane.Sound(dict(RUN=self.work, FARM=farm, CFG=dict(sound='follow', sound_wait_min=1),
                                   log=print, Refused=ValueError))
        lane.home().mkdir()
        soundlane.write(lane.home() / 'decision.json', dict(take=None, reason='no sound', inputs=None))
        lane.begin({})
        (farm / 'closed').write_text('14000')  # the restarted stage finishes
        self.assertEqual(lane.closed(), 10000.)
        self.assertEqual(lane.cutoff(), 10060.)

    def test_solo_sound_assignment(self):
        for mode in ('ambience', 'follow'):
            cfg = dict(mode='solo', sound=mode)
            (self.work / 'config.json').write_text(json.dumps(cfg))
            with self.subTest(mode=mode), patch.object(sys, 'argv', ['sched.py', str(self.work)]):
                ns = runpy.run_path(str(tree / 'sched.py'))
                text = ns['role']('SOLO.md', SOLO_MIN=60, BUDGETS='90 s', HANDLE=2)
                self.assertIn('continue 2 frames beyond both', text)
                self.assertNotIn('@SOLO_TRACK@', text)
                self.assertEqual('with your sound.' in text, mode == 'ambience')
                self.assertEqual('motion and sound.' in text, mode == 'ambience')
                self.assertEqual('A separate author makes the sound.' in text, mode == 'follow')

    def test_literal_role_off(self):
        template = self.work / 'custom.md'
        raw = 'Story.\n<!--SOUNDLATE-->\nKeep the bell visible at the cut.\n<!--/SOUNDLATE-->\nEnd.\n'
        template.write_text(raw)
        for cfg in ({}, dict(sound='ambience')):
            (self.work / 'config.json').write_text(json.dumps(dict(cfg, mode='solo', solo_role=str(template))))
            with self.subTest(cfg=cfg), patch.object(sys, 'argv', ['sched.py', str(self.work)]):
                scene = runpy.run_path(str(tree / 'sched.py'))
                self.assertEqual(scene['role'](scene['CFG']['solo_role']), raw)

    def test_off_brief_cannot_opt_in(self):
        (self.work / 'ROLE').write_text('solo\n')
        # fake.py uses ~/work, so run it with an isolated HOME.
        folder = self.work / 'private'
        folder.mkdir()
        (folder / 'work').symlink_to(self.work)
        subprocess.run([sys.executable, tree / 'kit/fake.py'], cwd=self.work, text=True, check=True,
                       input='The sound of this scene is made after the picture.',
                       env=dict(os.environ, HOME=str(folder), PILOT_FAKE_SLEEP='0'))
        self.assertFalse(any(s.get('events') for s in json.loads((self.out / 'contracts.json').read_text())['shots']))


if __name__ == '__main__':
    unittest.main(verbosity=2)
