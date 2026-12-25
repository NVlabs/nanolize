# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""End-to-end sound regression cases for the solo scheduler and the parent film."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

tree = Path(sys.argv.pop(1)).resolve()
sys.path[:0] = [str(tree), str(tree / 'kit'), str(tree / 'tests/more')]
import c2vtree  # noqa: E402,F401
import lib
import soundcheck
import soundlane
from _sound import peak, rd, scene, tasks


def sparse_script():
    return """
import sys, os
sys.path.insert(0, os.path.expanduser('~/kit'))
import soundcheck
import numpy as np
x = np.zeros(48000)
if os.environ.get('SOUND_TEST') != 'silent':
    x[24000:24100] = .015 * np.sin(np.arange(100) * 2 * np.pi / 48)
soundcheck.deliver('out', [dict(name='bell', what='a distant bell', samples=x)])
"""


class Follow(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.folder = Path(home.name)
        self.run_dir = self.folder / 'scene'
        self.cfg = dict(mode='solo', sound='follow', look_pass=False)

    def special(self, kind, **kw):
        here = tree / 'tests/more'
        plug = self.folder / 'plug.py'
        plug.write_text("""import runpy, sys
sys.path.insert(0, %r)
driver = runpy.run_path(%r)
def task_done(name, t, w, role):
    if name == 'sndf_a':
        (w / 'out/sound.py').write_text(%r)
    driver['task_done'](name, t, w, role)
""" % (str(here), str(here / '_sound_plug.py'), sparse_script()))
        env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(dict(self.cfg, farm_frames=kw.get('picks'))),
                   SOUND_TEST=kind, PLUG=str(plug))
        p = subprocess.run([sys.executable, '-B', here / '_scene.py', tree, self.run_dir],
                           env=env, capture_output=True, text=True, timeout=180)
        self.assertEqual(p.returncode, kw.get('rc', 0), p.stdout[-800:] + p.stderr[-400:])
        return rd(self.run_dir / 'stage/7-film.json')

    def test_sparse_clip(self):
        r = self.special('sparse')
        self.assertEqual(r['sound_follow']['state'], 'published')
        self.assertTrue(r['sound']['ok'])
        wav = self.run_dir / 'film/sound.wav'
        self.assertGreater(peak(wav), 400)
        rows = r['sound_follow']['in_film']         # the film carries the checked mix: the WAV sample for sample, each master decoded
        self.assertTrue(rows['track']['same'])
        self.assertTrue(all(rows[n]['ok'] for n in ('film_4k.mp4', 'film_1080.mp4')), rows)
        for sub in ['sound', 'film/stems']:
            self.assertTrue((soundcheck.mix_again(self.run_dir / sub) == soundcheck.read_wav(wav)[0]).all())

    def test_digital_silence(self):
        r = self.special('silent', rc=2)            # a film cut without its sound is no finished scene: it stops and says so
        self.assertEqual(r['sound_follow']['state'], 'silence')
        self.assertIn('silent', r['sound_follow']['reason'])
        blocked = rd(self.run_dir / 'blocked.json')
        self.assertEqual(blocked['kind'], 'Refused')
        self.assertIn('without the sound', blocked['reason'])
        self.assertFalse((self.run_dir / 'stop.flag').exists())

    def test_filtered_picks(self):
        self.assertEqual(self.special('sparse', picks=[100])['sound_follow']['state'], 'published')

    def test_solo_redo(self):
        d = self.run_dir
        self.special('sparse')
        before = (d / 'tasks/solo.json').read_bytes()
        p = subprocess.run([sys.executable, '-B', tree / 'redo.py', d, '--from', '6-farm'], capture_output=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertFalse((d / 'soundlane').exists())
        self.assertEqual(self.special('sparse')['sound_follow']['state'], 'published')
        self.assertEqual((d / 'tasks/solo.json').read_bytes(), before)

    def test_read_only(self):
        self.special('sparse')
        self.assertIn('%s:in' % (self.run_dir / 'soundlane/in'), tasks(self.run_dir)['sndf_a'].get('ro', []))

    def test_changed_program_or_frozen_input(self):
        for change in ('program', 'events'):
            with self.subTest(change=change):
                d = self.folder / change
                scene(tree, d, self.cfg, kill='before_6-farm')
                dec = rd(d / 'soundlane/decision.json')
                path = Path(dec['take']['gen']) / 'sound.py' if change == 'program' else d / 'soundlane/in/events.jsonl'
                path.write_text('')
                res, log = scene(tree, d)
                self.assertEqual(res['rc'], 2, log[-500:])
                self.assertEqual(rd(d / 'blocked.json')['kind'], 'QuestionChanged')
                self.assertFalse((d / 'sound').exists())

    def test_changed_cached_delivery(self):
        d = self.run_dir
        res, log = scene(tree, d, self.cfg)
        self.assertEqual(res['rc'], 0, log[-500:])
        before = (d / 'tasks/sndf_a.json').read_bytes()
        (d / 'sound/sound.py').write_text('raise RuntimeError()')
        next((d / 'film/stems').glob('01_*.wav')).unlink()
        res, log = scene(tree, d)
        self.assertEqual(res['rc'], 2, log[-500:])
        self.assertEqual(rd(d / 'blocked.json')['kind'], 'QuestionChanged')
        self.assertEqual(before, (d / 'tasks/sndf_a.json').read_bytes())

    def test_changed_targets(self):
        d = self.run_dir
        scene(tree, d, self.cfg, kill='sndgen_a1')
        lib.write_json(d / 'config.json', dict(rd(d / 'config.json'), sound_targets=dict(tracks_min=12)))
        res, log = scene(tree, d)
        self.assertEqual(res['rc'], 2, log[-500:])
        self.assertEqual(rd(d / 'blocked.json')['kind'], 'QuestionChanged')

    def test_after_cutoff_no_new_code(self):
        d = self.run_dir
        scene(tree, d, dict(self.cfg, sound_wait_min=0, sound_silent_ok=True), plug=dict(hold=['sndf_a']), kill='before_6-farm')
        res, log = scene(tree, d)
        self.assertEqual(res['rc'], 0, log[-500:])
        self.assertEqual([k for k in tasks(d) if k.startswith('snd')], ['sndf_a'])
        self.assertEqual(rd(d / 'stage/7-film.json')['sound_follow']['state'], 'silence')

    def test_lost_result_persists(self):
        d = self.run_dir
        name = 'sndf_a'
        task = dict(name=name, kind='codex', born=time.time()-600, hard=time.time()-181, question='q')
        lib.write_json(d / 'tasks/sndf_a.json', task)
        lib.write_json(d / 'q/todo/c_sndf_a.json', task)
        (d / 'q/done').mkdir()
        with patch.multiple(lib.C, RUN=d, Q=d / 'q', SUB={name: task}, create=True):
            rec = soundlane.Sound({}).done(name)
            self.assertTrue(rec['lost'])
            self.assertEqual(rd(d / 'q/done/sndf_a.json'), rec)
            self.assertFalse((d / 'q/todo/c_sndf_a.json').exists())

    def test_busy_slot_is_deferred(self):
        d = self.run_dir
        (d / 's').mkdir(parents=True)
        (d / 'soundlane/in').mkdir(parents=True)
        lib.write_json(d / 'soundlane/in/inputs.json', {})
        starts = self.folder / 'starts'
        starts.mkdir()
        (starts / ('s%d' % int(5000 / lib.SUBMIT_GAP))).touch()
        with patch.multiple(lib.C, RUN=d, Q=d / 'q', S=d / 's', SUB={}, create=True), \
                patch.object(lib, 'guard', lambda: None), patch.dict(os.environ, PILOT_STARTS=str(starts)), \
                patch.object(time, 'time', lambda: 5000.), patch.object(time, 'sleep', side_effect=AssertionError('blocked')):
            ns = dict(RUN=d, CFG=dict(self.cfg, sound_min=20, nolimit=False), log=print, prod=lib.submit,
                      session=lambda *a, **kw: lib.new_session(*a, pool=None, **kw))
            snd = soundlane.Sound(ns)
            snd.text = lambda: 'make the sound'
            snd.pump()
            self.assertFalse((d / 'tasks/sndf_a.json').exists())

    def test_expired_during_setup(self):
        d = self.run_dir
        for sub in ('s', 'tasks', 'q/todo', 'q/done', 'q/run'):
            (d / sub).mkdir(parents=True)
        with patch.multiple(lib.C, RUN=d, Q=d / 'q', S=d / 's', SUB={}, create=True), \
                patch.object(lib, 'guard', lambda: None), patch.object(time, 'time', lambda: 5030.):
            seat = lib.new_session('sndchk_a1', '', 'code', pool=None, warm=False)
            with self.assertRaises(RuntimeError):
                lib.submit('sndchk_a1', seat, kind='cmd', cmd='true', ngpu=0, submit_before=5029.)
            self.assertFalse((d / 'tasks/sndchk_a1.json').exists())
            self.assertFalse((d / 'q/todo/c_sndchk_a1.json').exists())

    def test_parent_film_refuses_before_registration(self):
        d = self.run_dir
        lib.write_json(d / 'config.json', dict(scene_runs=['A'], scene_cfg=dict(sound='follow'), allow_partial_film=True))
        a = self.folder / 'A'
        lib.write_json(a / 'config.json', dict(scene=str(d / 'scenes/1.md'), sound='follow'))
        lib.write_json(a / 'sched.json', dict(script='sched.py'))
        lib.release.pin(a, rd(a / 'config.json'))
        with patch.object(sys, 'argv', ['film.py', str(d)]):
            spec = importlib.util.spec_from_file_location('test_film', c2vtree.find('film.py', tree))
            f = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(f)
        with patch.object(lib.C, 'RUN', d), patch.object(time, 'sleep', side_effect=AssertionError('driver entered the wait loop')):
            with self.assertRaisesRegex(f.ScenesBlocked, 'follow'):
                f.stage_scenes(dict(scenes=[{}], titles=['one']))
        self.assertFalse((self.folder / 'runs.txt').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
