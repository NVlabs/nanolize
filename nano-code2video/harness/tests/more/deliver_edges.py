# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Delivery across cached stage boundaries and malformed evidence. No worker or session."""
from _film import *
import unittest
import contextlib
import io
from unittest.mock import patch
import deliver
import lanerun


def quiet(*a):
    pass


class Edges(unittest.TestCase):
    def test_record_read(self):
        d = root / 'broken'
        d.mkdir()
        path = d / 'delivery.json'
        path.write_text('{')
        with self.assertRaises(RuntimeError):
            deliver.lack('new', 'missing caption', where=d)
        self.assertEqual(path.read_text(), '{')
        self.assertNotEqual(deliver.last(0, quiet, where=d), 0)

    def test_record_write(self):
        import masterpeak
        d = root / 'full'
        with patch.object(masterpeak, 'measure', return_value=dict(true_peak_db=2.5)), patch.object(os, 'replace', side_effect=OSError('full')):
            with self.assertRaises(RuntimeError):
                deliver.master(d / 'm.mp4', lambda: dict(rc=0), None, 24, '256k', dict(master_peak='report'), quiet, d)

    def test_film_publication_error(self):
        f, show, sc = film_run([[12]], cfg=dict(cut_judges=0, qc=False), prefix='write')
        write(run / 'stage/2-scenes.json', sc)
        (run / 'stage/3-cut.json').unlink(missing_ok=True)
        (run / 'failed.flag').unlink(missing_ok=True)
        (run / 'stop.flag').unlink(missing_ok=True)
        deliver.lack('graphics S1', 'no caption', where=root / 'writeA/film')
        f.stage_cut = lambda *a: dict(files={}, parts=[dict(scene='writeA', frames=12)])
        real = os.replace

        def replace(a, b):
            if Path(b) == run / 'film/delivery.json':
                raise OSError('could not store delivery')
            return real(a, b)
        with patch.object(lib, '_beat', quiet), patch.object(os, 'replace', replace), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(f.main(), 1)
        self.assertFalse((run / 'stop.flag').exists())
        self.assertTrue((run / 'failed.flag').exists())
        (run / 'stage/3-cut.json').unlink(missing_ok=True)
        (run / 'failed.flag').unlink(missing_ok=True)
        (run / 'stop.flag').unlink(missing_ok=True)

    def test_long_last_line(self):
        where = root / 'many'
        for i in range(12):
            deliver.lack('graphics %02d' % i, 'missing caption %02d' % i, 'multiple\nlines of detail ' * 16, where=where)
        got = []
        deliver.last(0, got.append, where=where)
        self.assertEqual(len(got[0].splitlines()), 1)
        for i in range(12):
            self.assertIn('missing caption %02d' % i, got[0])

    def test_partial_look_report(self):
        import lookfarm
        dest = root / 'partial'
        write(dest / 'lensfilm_run.json', {'frames': 1})
        with self.assertRaises(RuntimeError):
            lookfarm._report(dest, ['1001'])

    def test_nonfinite_samples(self):
        import masterpeak
        with self.assertRaises(ValueError):
            masterpeak.numbers(np.array([np.nan, .99, 0]), 48000)

    def test_film_request(self):
        # An ordinary completed cut and the same pictures with changed audio or policy.
        song = root / 'song.wav'
        master.save_wav(song, noise(1))
        f, show, sc = film_run([[12]], cfg=dict(cut_judges=0, music=str(song), master_peak='report', qc=False))
        (run / 'stage/3-cut.json').unlink(missing_ok=True)
        (run / 'failed.flag').unlink(missing_ok=True)
        (run / 'stop.flag').unlink(missing_ok=True)
        write(run / 'stage/2-scenes.json', sc)
        write(run / 'stage/0-music.json', dict(ok=True))
        with patch.object(lib, '_beat', quiet), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            # Exercise the driver's request, stage reuse and receipt, without encoding again.
            f.stage_cut = lambda *a: dict(files={}, parts=[dict(scene='A', frames=12)])
            self.assertEqual(f.main(), 0)
            f.stage_cut = lambda *a: self.fail('a cached cut was run again')
            self.assertEqual(f.main(), 0)
            first = song.read_bytes()
            for change in ('track', 'mode', 'ceiling', 'scene'):
                with self.subTest(change=change):
                    song.write_bytes(first)
                    f.CFG.update(master_peak='report', master_ceiling_dbtp=-1)
                    if change == 'track':
                        master.save_wav(song, noise(1, seed=19))
                    elif change == 'mode':
                        f.CFG['master_peak'] = 'off'
                    elif change == 'ceiling':
                        f.CFG['master_ceiling_dbtp'] = -7
                    else:
                        (root / 'A/sound/ambience.wav').unlink()
                    (run / 'failed.flag').unlink(missing_ok=True)
                    (run / 'stop.flag').unlink(missing_ok=True)
                    self.assertEqual(f.main(), 1)
                    self.assertIn('QuestionChanged', (run / 'failed.flag').read_text())

    def test_scene_request(self):
        scene = root / 'cached'
        write(scene / 'config.json', dict(res=[256, 144], fable=False))
        (scene / 'stage').mkdir()
        s = module('sched', scene)
        def build():
            return dict(files={})
        # Without the feature the stage gets no new fields.
        with patch.object(lib.C, 'RUN', scene), patch.object(lib, 'guard', quiet), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(set(s.stage('7-film', build)), {'files', '_start', '_end'})
            s.CFG.update(master_peak='fix')
            with self.assertRaises(lib.QuestionChanged):
                s.stage('7-film', build)
            (scene / 'stage/7-film.json').unlink()
            s.stage('7-film', build)
            s.CFG.update(master_ceiling_dbtp=-5)
            with self.assertRaises(lib.QuestionChanged):
                s.stage('7-film', build)

    def test_truncated(self):
        p = root / 'truncated.wav'
        master.save_wav(p, noise(3.5))
        p.write_bytes(p.read_bytes()[:44 + 4800 * 4])  # a 3.5 s header, only 0.1 s of audio
        s = module('sched')
        self.assertFalse(s.sound_ok(p, 3.5)['ok'])
        with self.assertRaises((EOFError, ValueError)):
            master.read_wav(p)

    def test_picture_clock(self):
        import masterpeak
        d = root / 'clock'
        d.mkdir()
        for i, b in enumerate(pictures(24), 1):
            (d / ('%06d.png' % i)).write_bytes(b)
        wav, src, dest = d / 'a.wav', d / 'a.mp4', d / 'b.mp4'
        master.save_wav(wav, noise(1))
        self.assertEqual(master.encode(ff, d / '%06d.png', wav, src, 24, 18)['rc'], 0)
        for variant, args in (
                ('48 fps', ['-itsscale', '0.5', '-i', src, '-i', src, '-map', '0:v', '-map', '1:a',
                            '-bsf:v', 'setts=pts=PTS:dts=DTS:duration=256', '-video_track_timescale', '24576']),
                ('display', ['-i', src, '-aspect', '4:3']),
                ('header', ['-i', src, '-bsf:v', 'h264_metadata=sample_aspect_ratio=3/2'])):
            with self.subTest(variant=variant):
                subprocess.run([ff, '-y', '-v', 'error', '-threads', '1', *args, '-c', 'copy', dest], check=True)
                self.assertNotEqual(masterpeak.picture_hash(src, ff), masterpeak.picture_hash(dest, ff))

    def test_malformed(self):
        def attempt1(name, lane):
            d = lib.code_task(name, [], 'check', ngpu=0)
            (d / 'work').unlink()
            (d / 'work').symlink_to('attempt-1')
            write(d / 'attempt-1/out' / (lane + '.json'), {})
            record(d)
            return dict(task=name, state='asked')

        def failed(names):
            for n in names:
                record(run / 's' / n, 1)
            return lib.wait(names)
        l = lanerun.Lanes(dict(CFG=dict(archive=True, people=True), S=run / 's', RUN=run, REF=run / 'ref', Q=run / 'q',
                               HAND=run / 'hand', wait=failed, log=quiet))
        l.wait_for = failed
        write(l.file(), {k: dict(shots=dict(S1=attempt1(k + '_S1', k))) for k in ('archive', 'people')})
        l.printed(dict(groups=[dict(sid='S1', frames=12)]))
        self.assertFalse(l.licences()['release_ok'])
        for lane in ('archive', 'people'):
            self.assertEqual(l.rec()[lane]['shots']['S1']['state'], 'not checked')
            self.assertIn(lane + ' check S1', deliver.read()['lacks'])
            self.assertTrue((run / 'tasks' / (lane + '_S1r.json')).exists())

    def test_no_pack(self):
        r = root / 'archive'
        write(r / 'hand/contracts.json', dict(shots=[dict(id='S2', frames=12)]))
        l = lanerun.Lanes(dict(CFG=dict(archive=True, archive_items=['portrait']), RUN=r, REF=r / 'ref', HAND=r / 'hand', log=quiet))
        with patch.object(lib.C, 'RUN', r):
            l.checks('archive', {})
            l.printed(dict(groups=[dict(sid='S2', frames=12)]))
            self.assertFalse(l.licences()['release_ok'])
            self.assertIn('archive check S2', deliver.read()['lacks'])

    def test_pool(self):
        pool = root / 'pool'
        r = pool / 'one'
        write(r / 'sched.json', dict(script='sched.py'))
        (pool / 'runs.txt').write_text('one\n')
        write(r / 'report.json', dict(sessions=[]))
        deliver.lack('graphics S1', 'no caption', where=r / 'film')
        (r / 'stop.flag').touch()
        subprocess.run([sys.executable, tree / 'poolreport.py', pool], check=True, stdout=subprocess.DEVNULL)
        self.assertEqual(lib.read_json(pool / 'pool_report.json')['runs'][0].get('lacks'), ['no caption'])

    def test_solo_redo(self):
        for stage in ('1-solo', '1-design'):
            with self.subTest(stage=stage):
                r = root / stage
                write(r / 'config.json', dict(mode='solo'))
                pin(r)
                write(r / ('stage/' + stage + '.json'), dict(_end=10))
                (r / 'q').mkdir()
                (r / 'stop.flag').touch()
                write(r / 'tasks/author.json', dict(born=9))
                write(r / 'tasks/print.json', dict(born=11))
                p = subprocess.run([sys.executable, tree / 'redo.py', r, '--from', '6-farm'], capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertTrue((r / 'tasks/author.json').is_file())
                self.assertFalse((r / 'tasks/print.json').exists())


unittest.main(argv=['deliver_edges'], verbosity=2)
