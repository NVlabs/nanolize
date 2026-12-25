# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A local encode interrupted before its stage is saved. Built-in solo roles request sound too."""
import contextlib
import io
import unittest
from unittest.mock import patch

from _film import *
import deliver


def quiet(*a):
    pass


class Interrupt(unittest.TestCase):
    def test_film(self):
        music = root / 'music.wav'
        master.save_wav(music, noise(2))
        f, show, sc = film_run([[12]], cfg=dict(cut_judges=0, music=str(music), master_peak='report', qc=False))
        write(run / 'stage/2-scenes.json', sc)
        write(run / 'stage/0-music.json', dict(ok=True))
        calls = []

        def interrupt(*args):
            calls.append('first')
            raise KeyboardInterrupt()

        def finish(*args):
            calls.append('later')
            return dict(files={}, parts=[dict(scene='A', frames=12)])

        with patch.object(lib, '_beat', quiet), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            f.stage_cut = interrupt
            with self.assertRaises(KeyboardInterrupt):
                f.main()
            f.stage_cut = finish
            self.assertFalse((run / 'stage/3-cut.json').exists())
            master.save_wav(music, noise(2, seed=2))
            self.assertEqual(f.main(), 1)
            self.assertIn('QuestionChanged', (run / 'failed.flag').read_text())
            self.assertEqual(calls, ['first'])
            (run / 'failed.flag').unlink()
            master.save_wav(music, noise(2))
            self.assertEqual(f.main(), 0)
            self.assertEqual(calls, ['first', 'later'])

    def test_scene(self):
        d = root / 'partial'
        write(d / 'config.json', dict(res=[256, 144], master_peak='report', fable=False))
        (d / 'stage').mkdir()
        s = module('sched', d)

        def interrupt():
            raise KeyboardInterrupt()

        with patch.object(lib.C, 'RUN', d), patch.object(lib, 'guard', quiet), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(KeyboardInterrupt):
                s.stage('7-film', interrupt)
            self.assertFalse((d / 'stage/7-film.json').exists())
            s.CFG.update(master_peak='off')
            with self.assertRaises(lib.QuestionChanged):
                s.stage('7-film', lambda: dict(files={}))
            s.CFG.update(master_peak='report')
            self.assertEqual(s.stage('7-film', lambda: dict(files={}))['files'], {})

    def test_masters_bound(self):
        # A film with its published late sound, read again from its record: the masters and the track are the ones it made.
        for name, follow in (('bound', True), ('plain', False)):
            d = root / name
            write(d / 'config.json', dict(res=[256, 144], master_peak='report', fable=False))
            (d / 'stage').mkdir()
            (d / 'film').mkdir()
            s = module('sched', d)

            def cut():
                for n in ('sound.wav', 'film_4k.mp4'):
                    (d / 'film' / n).write_bytes(n.encode() * 400)
                return dict(dict(files={'film_4k.mp4': dict(rc=0)}), **(dict(sound_follow=dict(state='published')) if follow else {}))

            with patch.object(lib.C, 'RUN', d), patch.object(lib, 'guard', quiet), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual('follow_outputs' in s.stage('7-film', cut), follow)
                self.assertEqual(s.stage('7-film', cut)['files'], {'film_4k.mp4': dict(rc=0)})
                (d / 'film/film_4k.mp4').unlink()
                if follow:
                    with self.assertRaises(lib.QuestionChanged):
                        s.stage('7-film', cut)
                    (d / 'film/film_4k.mp4').write_bytes(b'another film' * 400)
                    with self.assertRaises(lib.QuestionChanged):
                        s.stage('7-film', cut)
                    (d / 'film/film_4k.mp4').write_bytes(b'film_4k.mp4' * 400)
                self.assertEqual(s.stage('7-film', cut)['files'], {'film_4k.mp4': dict(rc=0)})       # without the late sound: as before

    def test_missing_track(self):
        # Only the journal is needed. No session is started.
        for role, name in [('SOLO.md', 'solo'), ('GRAPHIC_SEQ.md', 'design'), ('GRAPHIC.md', 'solo')]:
            with self.subTest(role=role):
                d = root / role
                write(d / 'config.json', dict(res=[256, 144], mode='solo', solo_role=role, fable=False))
                write(d / ('tasks/%s.json' % name), dict(kind='codex', name=name))
                write(d / 'hand/contracts.json', dict(resolution=[256, 144], shots=[dict(id='S1', frames=12)]))
                write(d / 'farm/plan.json', dict(groups=[dict(sid='S1', frames=12)]))
                (d / 'farm/out').mkdir()
                for i in range(1, 13):
                    (d / ('farm/out/%04d.png' % (1000 + i))).write_bytes(b'frame')

                def encode(ff, frames, sound, dest, *args, **kw):
                    Path(dest).write_bytes(b'x' * 3000)
                    return dict(rc=0)

                with patch.object(lib.C, 'RUN', d), patch.object(master, 'encode', encode), patch.object(master, 'check', return_value=dict(ok=True)):
                    s = module('sched', d)
                    s.log = quiet
                    self.assertFalse(s.stage_film({})['sound']['ok'])
                self.assertIn('silent', str(deliver.lines(d / 'film')[0]))


unittest.main(argv=['deliver_interrupt'], verbosity=2)
