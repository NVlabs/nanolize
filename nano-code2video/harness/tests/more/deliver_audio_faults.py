# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Check failure paths beyond deliver_master. All encodes are small CPU fixtures."""
import argparse
import unittest
from unittest.mock import patch

from _film import *
import deliver
import evidence
import masterpeak as mp
sys.path.insert(0, str(tree / 'kit/qc'))
import qc
import qc_sound


def quiet(*a):
    pass


class Audio(unittest.TestCase):
    def test_threshold(self):
        x = np.zeros((2000, 2))
        x[777] = np.rint(32768 * 10 ** (-0.996 / 20))
        wav = root / 'threshold.wav'
        master.save_wav(wav, x)
        tp = mp.true_peak(x / 32768)
        self.assertTrue(-1 < tp < -.995, tp)
        rec = deliver.master(wav, lambda: dict(rc=0), wav, 1, '192k', dict(master_peak='report'), log=quiet, where=root)
        self.assertTrue(rec['peak']['over'], tp)

    def test_qc_boundary(self):
        x = np.zeros((2000, 2))
        x[777] = 10 ** (-.996 / 20)
        findings, _ = qc_sound.analyse(x, 48000, dict(qc.DEFAULTS, ceiling_dbtp=-1))
        self.assertIn('sound_true_peak', [f['kind'] for f in findings])

    def test_qc_explicit_config(self):
        write(root / 'cfg.json', dict(master_peak='fix', master_ceiling_dbtp=-3, qc_set={}))
        args = argparse.Namespace(config=str(root / 'cfg.json'), set=None)
        self.assertEqual(qc.thresholds(args).get('ceiling_dbtp'), -3)

    def test_nonfinite(self):
        with patch.object(mp, 'measure', return_value=dict(true_peak_db=2.0)):
            rec = deliver.master(root / 'notused', lambda: dict(rc=0), None, 1, '192k',
                                 dict(master_peak='report', master_ceiling_dbtp='NaN'), log=quiet, where=root)
        self.assertIn('error', rec['peak'])

    def test_encode(self):
        d = root / 'encode'
        deliver.master(d / 'master.mp4', lambda: dict(rc=1, error='no space'), None, 1, '192k', {}, log=quiet, where=d)
        r = deliver.read(d)
        self.assertTrue(r['lacks'] and r['retry']['made'] == 1)

    def test_scene(self):
        # No session launches. The team asked for sound but its task left no WAV.
        d = root / 'noaudio'
        write(d / 'config.json', dict(res=[256, 144], fable=False))
        write(d / 'tasks/snd.json', dict(kind='codex', name='snd'))
        write(d / 'hand/contracts.json', dict(resolution=[256, 144], shots=[dict(id='S1', frames=12)]))
        write(d / 'farm/plan.json', dict(groups=[dict(sid='S1', frames=12)]))
        (d / 'farm/out').mkdir()
        for i, p in enumerate(pictures(12), 1):
            (d / ('farm/out/%04d.png' % (1000 + i))).write_bytes(p)
        with patch.object(lib.C, 'RUN', d):
            s = module('sched', d)
            s.log = quiet
            result = s.stage_film({})
        self.assertFalse(result['sound']['ok'])
        self.assertTrue(any('silent' in x for x in deliver.lines(d / 'film')[0]))

    def check_repair(self, mode):
        d = root / mode
        d.mkdir()
        wav, dest = d / 'sound.wav', d / 'master.mp4'
        a = np.sin(np.arange(24000) * .1) * 10000
        master.save_wav(wav, np.column_stack([a, a]))
        for i, p in enumerate(pictures(12), 1):
            (d / ('%06d.png' % i)).write_bytes(p)
        initial = {}

        def one():
            rec = master.encode(ff, d / '%06d.png', wav, dest, 12, 20, audio_rate='192k')
            self.assertEqual(rec['rc'], 0)
            rec['sha256'] = initial['hash'] = evidence.digest(dest)
            initial['wav'] = wav.read_bytes()
            return rec

        real_measure, real_resound = mp.measure, mp.resound
        calls = []

        def measure(path, *a):
            calls.append(path)
            if mode == 'read' and len(calls) == 2:
                raise RuntimeError('read failed after audio encode')
            m = real_measure(path, *a)
            if len(calls) == 1 or mode == 'cap':      # force an overshoot even if the local encoder differs
                tp = 1.0 - (len(calls) - 1) / 100.0  # (cap: each new file peaks a little lower and is still over: only the bound on tries ends it)
                m.update(true_peak_db=tp, true_peak_db_raw=tp)
            if mode == 'worse' and len(calls) == 2:   # the encoder answers a lower track with a higher peak
                m.update(true_peak_db=1.5, true_peak_db_raw=1.5)
            return m

        def resound(src, track, tmp, *a):
            if mode == 'mute':
                track = d / 'mute.wav'
                master.save_wav(track, np.zeros((24000, 2)))
            return real_resound(src, track, tmp, *a)
        with patch.object(mp, 'measure', measure), patch.object(mp, 'resound', resound):
            rec = deliver.master(dest, one, wav, 12, '192k', dict(master_peak='fix', master_peak_tries=4), log=quiet, where=d)
        self.assertEqual(rec['sha256'], evidence.digest(dest))
        if mode == 'cap':
            self.assertEqual(len(rec['peak']['fixed']), 2)
        else:
            self.assertEqual(evidence.digest(dest), initial['hash'])
            self.assertTrue(wav.read_bytes() == initial['wav'])
            self.assertTrue(rec['peak']['over'])
            self.assertIn('failed', rec['peak']['fixed'][0])
        if mode == 'worse':                           # not taken: the master is no quieter, and says why it is still over
            self.assertEqual(len(rec['peak']['fixed']), 1)
            self.assertIn('no lower than before', rec['peak']['fixed'][0]['failed'])
            self.assertEqual(rec['peak']['track']['gain_db'], 0.0)
            lacks = deliver.read(d)['lacks']
            self.assertEqual(sorted(lacks), ['master master.mp4'])
            self.assertTrue(lacks['master master.mp4']['why'].startswith('the repair failed: encoded again '), lacks)
            self.assertFalse((d / 'sound.gain.json').exists())
        self.assertTrue(deliver.read(d)['lacks'])
        self.assertFalse(list(d.glob('.*resound*')))

    def test_read(self):
        self.check_repair('read')

    def test_worse(self):
        self.check_repair('worse')

    def test_silence(self):
        self.check_repair('mute')

    def test_cap(self):
        self.check_repair('cap')

    def test_mix(self):
        song = root / 'music.wav'
        master.save_wav(song, noise(2))
        f, show, sc = film_run([[12], [12]], cfg=dict(music=str(song), qc=False))
        f.log = quiet
        (root / 'A/sound/ambience.wav').write_bytes(b'truncated')
        real = master.decode_music
        calls = []

        def transient(*a):
            calls.append(a[0])
            if len(calls) == 1:
                raise OSError('injected music read error')
            return real(*a)
        with patch.object(master, 'decode_music', transient):
            r, _ = f.make_cut(show, sc, only='4k')
        self.assertEqual(len(calls), 2)
        self.assertTrue(r['sound']['music'] and r['sound']['covered'])
        record = deliver.read(run / 'film')
        self.assertTrue(any('A' in v['what'] for v in record['lacks'].values()))
        self.assertTrue(any(t['state'] == 'repaired' for t in record['tasks'].values()))


unittest.main(argv=['deliver_audio_faults'], verbosity=2)
