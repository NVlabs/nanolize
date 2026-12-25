# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Safety properties of the edit, including what the cut actually plays. No model or GPU."""
from _editsafe import *
import c2vtree
import editsafe as es
import unittest
import os

def reading(a, b):
    return {'run': 'clock', 'from': a, 'to': b}


def clip(i, a, b):
    return dict(id='A.S%d' % i, frames=24, handle=2, readings=[reading(a, b)])


up = [dict(name='clock', order='up')]
ordered = [clip(1, 0, 23), clip(2, 24, 47)]
whole = [part(c['id'], 1, 24) for c in ordered]
extended = [part('A.S1', 1, 26), part('A.S2', -1, 24)]


class Safety(unittest.TestCase):
    def test_handle_reversal(self):
        self.assertTrue(timelib.check_readings(whole, ordered, up)['ok'])
        result = timelib.check_readings(extended, ordered, up)
        self.assertFalse(result['ok'], result)
        self.assertIn('22', result['problems'][0])
        self.assertIn('25', result['problems'][0])
        self.assertTrue(timelib.check_readings(extended, ordered, [dict(up[0], slack=3)])['ok'])

    def test_inside(self):
        self.assertFalse(timelib.check_readings(whole[:1], [clip(1, 10, 0)], up)['ok'])
        self.assertTrue(timelib.check_readings(whole[:1], [clip(1, 10, 0)], [dict(up[0], order='any')])['ok'])

    def test_epoch(self):
        c = [clip(1, 1700000000, 1700000000), clip(2, 1700000001, 1700000001)]
        self.assertFalse(timelib.check_readings(whole[::-1], c, up)['ok'])

    def test_statement(self):
        self.assertFalse(es.close(1700000900., 1700000000.))
        self.assertTrue(es.close(0.1 + 0.2, 0.3))

    def test_reassigned(self):
        p = root / 'shot_s1_readings.py'
        p.write_text('READINGS = %r\nREADINGS = %r\n' % ([reading(0, 23)], [reading(40, 63)]))
        self.assertIsNone(es.stated(root, 'S1'))

    def test_unresolved(self):
        (root / 'shot_s1_readings.py').write_text('READINGS = []\n')
        c = dict(id='S1', frames=24, readings=[dict(run='clock', channel='ticks')])
        row = es.lock_row(dict(valid=True, dir=root), 'S1', dict(shots=[c]), dict(shot_readings=True), run)
        self.assertIs(row.get('valid'), False, row)
        self.assertIn('ticks', row['why'])
        self.assertTrue(es.cut_runs(whole[:1], [dict(c, id='A.S1')], dict(timeline_runs=True), run))

    def test_sampling(self):
        for rate, t0, a in [(2., .2, np.arange(10)), (0., 0., np.arange(10)), (24., 0., np.full(24, np.nan)),
                            (24., 0., np.arange(23)), (24., -.01, np.arange(24))]:
            with self.subTest(rate=rate, t0=t0):
                np.savez(root / 'channels.npz', rate=rate, t0=t0, c_x=a)
                with self.assertRaises(ValueError):
                    es.from_data(root, 'x', 0, 24)
        np.savez(root / 'channels.npz', rate=480., t0=0., c_x=np.arange(20000))
        self.assertEqual(es.from_data(root, 'x', 0, 960), (0., 19180.))

    def test_cut(self):
        # A fallback in show order goes straight to make_cut. It must not encode a backwards clock.
        f, show, sc = film_run([[24, 24]], cfg=dict(timeline_runs=True, qc=False), handle=2)
        write(f.SHARED / 'timeline.json', dict(runs=up))
        clips = f.clips_of(show, sc)
        clips[0]['readings'], clips[1]['readings'] = [reading(24, 47)], [reading(0, 23)]
        with self.assertRaisesRegex(f.ScenesBlocked, 'clock'):
            f.make_cut(show, sc, clips=clips, only='4k')

    def test_unpublished(self):
        d = root / 'pending'
        write(d / 'farm/plan.json', dict(groups=[dict(sid='S1', frames=24, handle=1)]))
        (d / 'farm/out').mkdir()
        (d / 'farm/workers').mkdir()
        (d / 'farm/workers/w.hb').touch()
        for i in (1000, 1025):
            (d / ('farm/out/%04d.png' % i)).write_bytes(b'pending')
        self.assertEqual(es.spare_open(d), ['S1'])
        self.assertEqual(es.counted(d), {'S1': [0, 1]})

    def test_claim(self):
        d = root / 'claim'
        write(d / 'q/run/c_edit.json@dead', dict(name='edit'))
        write(d / 'q/done/edit.json', dict(name='edit'))
        write(d / 'tasks/edit.json', dict(name='edit'))
        dest = es.set_aside(d, {}, 'test')
        self.assertFalse((d / 'q/run/c_edit.json@dead').exists())
        self.assertTrue((dest / 'q/run/c_edit.json@dead').exists())


    def test_channel_at_cut(self):
        d = root / 'nonlinear'
        write(d / 'hand/contracts.json', dict(shots=[dict(id='S1', frames=24,
              readings=[dict(run='clock', channel='display')])]))
        write(d / 'farm/plan.json', dict(groups=[dict(sid='S1', frames=24, handle=2)]))
        data = d / 'set/data'
        data.mkdir(parents=True)
        cfg = dict(timeline_runs=True)
        write(d / 'shared/timeline.json', dict(runs=up))
        values = np.full(24, 77.)
        values[0], values[-1] = 0., 100.
        def get():
            np.savez(data / 'channels.npz', rate=24., t0=0., c_display=values)
            return dict(ordered[0], **es.clip(d, 'S1', cfg, 'A'))
        a, b = get(), clip(2, 50, 60)
        self.assertEqual(timelib.value_at(a['readings'][0], 12, 24), 77)
        cut = [part('A.S1', 1, 12), whole[1]]
        self.assertFalse(timelib.check_readings(cut, [a, b], up)['ok'])
        self.assertTrue(es.cut_runs([part('A.S1', 0, 12)], [a], cfg, d / 'shared'))
        self.assertTrue(timelib.check_readings(whole[:1], [a], up)['ok'])
        values[11] = 40.
        self.assertFalse(timelib.check_readings(whole[:1], [get()], up)['ok'])
        self.assertTrue(timelib.check_readings(whole[:1], [get()], [dict(up[0], order='any')])['ok'])

    def test_conform(self):
        music = root / 'slower.wav'
        clicks(music, 109., 30.)
        f, show, sc = film_run([[24, 24]], cfg=dict(timeline_runs=True, music=str(music),
                                                   conform_shift=0, conform_grow=2), handle=2, prefix='m')
        write(f.SHARED / 'timeline.json', dict(runs=up))
        clips = f.clips_of(show, sc)
        for c, expected in zip(clips, ordered):
            c['readings'] = expected['readings']
        by = {c['id']: c for c in clips}
        parts, k = f.lay(whole, by, None)
        report = f.late_music(show, beatlib.grid(120., 30.), parts, by, root / 'conform', None, clips)['report']
        self.assertFalse(report['done'], report)
        self.assertIn('clock', report['why'])

    def test_film_declared(self):
        d = root / 'saved'
        cfg = dict(timeline_runs=True)
        write(d / 'timeline.json', dict(runs=[dict(name='clock', order='any')]))
        ed = es.edit_record(whole[::-1], ordered, cfg, d)
        self.assertTrue(ed['readings']['ok'])
        self.assertIn('declared', ed['readings'])
        write(d / 'timeline.json', dict(runs=up))
        with self.assertRaises(lib.QuestionChanged):
            es.verify_runs({}, ed, cfg, d)

    def test_edited_contract(self):
        p = root / 'cache' / 'hand/contracts.json'
        def get():
            return es.clip(p.parents[1], 'S1', dict(timeline_runs=True), 'A')['readings'][0]['from']
        write(p, dict(shots=[dict(ordered[0], id='S1')]))
        when = p.stat().st_mtime_ns
        self.assertEqual(get(), 0)
        write(p, dict(shots=[dict(ordered[1], id='S1')]))
        os.utime(p, ns=(when, when))
        self.assertEqual(get(), 24)

    def test_uses_only_range(self):
        f, show, sc = film_run([[24, 24]], cfg=dict(edit_wait_min=0), handle=2, prefix='r')
        first = f.clips_of(show, sc)
        def replace(fid):
            import hashlib
            path = root / 'rA' / 'farm/out' / ('%04d.png' % fid)
            other = path.with_name('2014.png').read_bytes()
            self.assertNotEqual(path.read_bytes(), other)
            path.write_bytes(other)
            receipt = path.with_suffix('.json')
            write(receipt, dict(lib.read_json(receipt), sha256=hashlib.sha256(other).hexdigest()))
        use = [part('A.S1', 0, 24)]
        replace(2010)
        later = f.clips_of(show, sc)
        self.assertTrue(es.unchanged(use, first, later))
        replace(1000)
        last = f.clips_of(show, sc)
        self.assertFalse(es.unchanged(use, later, last))
        self.assertTrue(es.unchanged(whole, later, last))
        self.assertIn('frame 0', es.named(es.differences(later, last)))

    def test_reduced_request(self):
        pool = root / 'reduced'
        groups = [dict(sid='S1', frames=960, handle=39, handle_asked=48),
                  dict(sid='S2', frames=24, handle=1, handle_asked=48)]
        write(pool / 'a/farm/plan.json', dict(groups=groups))
        es.settle(pool / 'film', pool, ['a'], dict(scenes={'a': dict(ok=True)}), dict(edit_wait_min=0))
        row = es.report(pool / 'film')['spare']['scenes']['a']
        self.assertEqual(row['asked'], dict(S1=48, S2=48))
        self.assertEqual(row['planned'], dict(S1=39, S2=1))
        self.assertEqual(row['counted'], dict(S1=0, S2=0))

    def test_named_stop(self):
        old = [dict(id='A.S%d' % i, sid='S%d' % i, scene='a', delivery='old', pictures={'5': 'same'}) for i in range(1, 5)]
        new = [dict(c, delivery='new') for c in old]
        new[-1]['pictures'] = {'5': 'changed'}
        why = es.named(es.differences(old, new))
        self.assertIn('A.S4', why)
        self.assertIn('frame 5', why)
        self.assertNotIn('A.S1', why)

    def test_interrupt(self):
        from unittest.mock import patch
        d = root / 'restore'
        write(d / 's/edit/.made', 'answered')
        write(d / 'stage/3-edit.json', dict(ok=True, slate='abc', edl=whole))
        rename = os.rename
        def stop(src, dst):
            rename(src, dst)
            if src == d / 's/edit':
                raise KeyboardInterrupt()
        with patch.object(os, 'rename', stop), self.assertRaises(KeyboardInterrupt):
            es.set_aside(d, {}, 'test')
        with patch.object(es, 'HOME', [None]):
            es.taken(d, 'abc')
        self.assertTrue((d / 's/edit/.made').is_file())

    def test_many(self):
        rows = [dict(reading(i, i + 1), run='display %d' % i) for i in range(60)]
        self.assertEqual(timelib.shot_readings(rows), (rows, []))
        self.assertEqual(len(timelib.load_runs([dict(name=r['run']) for r in rows])[0]), 60)

    def test_io_failure(self):
        d = root / 'cannot_save'
        write(d / 'sources', 'in the way')
        from unittest.mock import patch
        with patch.dict(es.LISTS, {'123': ordered}), self.assertRaises(OSError):
            es.keep_list(d, '123')


    def test_deadline(self):
        # The driver dies when the time is up, before the count is on disk. Pictures come. The next driver counts
        # what the first one saw in time, and says that the shot was still in work.
        from unittest.mock import patch
        pool = root / 'deadline'
        d = pool / 'a'
        write(d / 'farm/plan.json', dict(groups=[dict(sid='S1', frames=24, handle=1)]))
        (d / 'farm/out').mkdir()
        (d / 'farm/workers').mkdir()
        hb = d / 'farm/workers/w.hb'
        hb.touch()

        class Clock:
            t = 1000.0

            def time(self):
                return self.t

            def sleep(self, s):
                self.t += s
                os.utime(hb, (self.t, self.t))
        clock, save = Clock(), es.wj
        os.utime(hb, (clock.t, clock.t))
        film, sc, cfg, quiet = pool / 'film', dict(scenes={'a': dict(ok=True)}), dict(edit_wait_min=1), lambda *a: None

        def dies(path, obj):
            if any(e.get('ended') for e in obj.get('scenes', {}).values()):
                raise KeyboardInterrupt()
            save(path, obj)
        with patch.object(es, 'time', clock):
            with patch.object(es, 'wj', dies), self.assertRaises(KeyboardInterrupt):
                es.settle(film, pool, ['a'], sc, cfg, quiet)
            self.assertEqual(clock.t, 1060.0)
            for i in (1000, 1025):
                (d / ('farm/out/%04d.png' % i)).write_bytes(b'late')
                write(d / ('farm/out/%04d.json' % i), dict(frame=i))
            write(d / 'farm/handles/g00.json', dict(ended=True))
            clock.t = 1062.0
            os.utime(hb, (clock.t, clock.t))
            self.assertEqual(es.counted(d), {'S1': [1, 1]})
            es.settle(film, pool, ['a'], sc, cfg, quiet)
        row = es.report(film)['spare']['scenes']['a']
        self.assertEqual((row['state'], row['counted'], row['open']), ('bound', dict(S1=0), ['S1']), row)

    def test_look_applied(self):
        # After a scene's look pass the film sets aside what the farm publishes: nothing to wait for, nothing counted.
        d = root / 'graded'
        write(d / 'farm/plan.json', dict(groups=[dict(sid='S1', frames=24, handle=1)]))
        write(d / 'farm/look.json', dict(state='applied', look_id='L1'))
        (d / 'farm/out').mkdir()
        (d / 'farm/workers').mkdir()
        (d / 'farm/workers/w.hb').touch()
        for i in (1000, 1025):
            (d / ('farm/out/%04d.png' % i)).write_bytes(b'plain')
            write(d / ('farm/out/%04d.json' % i), dict(frame=i))
        self.assertEqual(es.spare_open(d), [])
        self.assertEqual(es.counted(d), {'S1': [0, 1]})
        for i in (1000, 1025):
            write(d / ('farm/out/%04d.json' % i), dict(frame=i, look_id='L1'))
        self.assertEqual(es.counted(d), {'S1': [1, 1]})

    def test_statement_forms(self):
        # One statement, in either way of writing it. Anything beside it is no statement.
        p = root / 'forms' / 'shot_s1_readings.py'
        p.parent.mkdir()
        for text in ('READINGS = [{"run": "clock", "from": 0, "to": 5}]\n', 'READINGS: list = [{"run": "clock", "from": 0, "to": 5}]\n',
                     '"""What the shot shows."""\nREADINGS = ({"run": "clock", "from": 0, "to": 5},)\n'):
            p.write_text(text)
            self.assertEqual(es.stated(p.parent, 'S1'), [reading(0, 5)], text)
        for text in ('READINGS: list\n', 'READINGS = [{"run": "clock", "from": 0, "to": 5}]\nimport os\n', 'READINGS = make()\n', 'X = []\n'):
            p.write_text(text)
            self.assertIsNone(es.stated(p.parent, 'S1'), text)

    def test_by_hand(self):
        # A film that was already cut: the stop names everything that has to go aside, the sessions too, and
        # promises no resume that would only stop again.
        from unittest.mock import patch
        d = root / 'cutfilm'
        (d / 'stage').mkdir(parents=True)
        a = [dict(id='A.S1', scene='A', sid='S1', frames=48, delivery='0' * 64)]
        b = [dict(id='A.S1', scene='A', sid='S1', frames=48, delivery='1' * 64)]
        ed = dict(ok=True, slate='old')
        with patch.dict(es.LISTS, dict(old=a, new=b)):
            self.assertTrue(es.edit_reason(d, ed, 'new').endswith(es.RESUME))
            write(d / 'stage/3-cut.json', dict(parts=[dict(clip='A.S1')], request='r0'))
            why = es.edit_reason(d, ed, 'new')
            self.assertTrue(why.startswith('edit sources changed: scene A shot S1 (`A.S1`): '), why)
            for must in ('The film was already cut', 'stage/3-edit.json', 'stage/3-cut.json', 'edit/', 'film/', 's/NAME', 'tasks/NAME.json',
                         'q/done/NAME.json', 'edit2', 'cont_*', '--resume', 'session inputs changed'):
                self.assertIn(must, why)
            self.assertNotIn(es.RESUME, why)
            why = es.cut_reason(d, dict(request='r0'), 'r1', 'new', ed)
            self.assertTrue(why.startswith('cut sources changed: '), why)
            for must in ('cont_*', 'q/done/NAME.json', 'stage/3-cut.json'):
                self.assertIn(must, why)
            self.assertNotIn('stage/3-edit.json', why)
        with patch.dict(es.LISTS, dict(new=b)):          # the list of the edit was not kept
            es.list_path(d, 'old').unlink()
            why = es.edit_reason(d, ed, 'new')
            self.assertIn('cannot be named', why)
            self.assertIn('s/NAME', why)
            self.assertNotIn(es.RESUME, why)
            (d / 'stage/3-cut.json').unlink()
            self.assertTrue(es.edit_reason(d, ed, 'new').endswith(es.RESUME))


    def test_reset_once(self):
        # A place where the run may start again lets it do so once: a cut that goes away and comes back plays it backwards.
        c = [dict(id='B.S1', frames=24, readings=[reading(15, 20)]), dict(id='B.S2', frames=24, readings=[reading(25, 30)]),
             dict(id='C.S1', frames=24, readings=[reading(0, 5)]), dict(id='C.S2', frames=24, readings=[reading(5, 10)])]
        runs = [dict(up[0], resets=['C'])]
        plan = [part(x['id'], 1, 24) for x in c]
        self.assertTrue(timelib.check_readings(plan, c, runs)['ok'])
        woven = [part('B.S2', 1, 24), part('C.S1', 1, 24), part('B.S1', 1, 24), part('C.S2', 1, 24)]
        result = timelib.check_readings(woven, c, runs)
        self.assertFalse(result['ok'], result)
        self.assertIn('`C.S2` reads 5', result['problems'][0])


    def test_hand_contract(self):
        # A contract written by hand whose fields of these names hold something else does not stop the review of the plan.
        import importlib.util
        from pathlib import Path
        spec = importlib.util.spec_from_file_location('guard_measure', c2vtree.ROOT / 'kit' / 'animatic' / 'measure.py')
        measure = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(measure)
        con = dict(shots=[dict(id='S1', readings=3), dict(id='S2', readings=[reading(5, 9)]), dict(id='S3', readings=[reading(2, 4)])],
                   runs=[dict(name='clock', order='up', slack='a little', resets=7)])
        flags = measure.reading_flags([dict(id='A', contract=con)])
        self.assertEqual([f['where'] for f in flags], [['S2', 'S3']], flags)


    def test_list_not_kept(self):
        # An edit whose list is not on disk: no other one is paid for, and the stop says what to do. With a cut the
        # film goes on to the stop that names what to move aside.
        from unittest.mock import patch
        d = root / 'nolist'
        write(d / 'stage/3-edit.json', dict(ok=True, slate='older', edl=whole))
        with patch.object(es, 'HOME', [None]), patch.dict(es.LISTS, dict(newer=ordered)):
            with self.assertRaisesRegex(RuntimeError, 'move aside by hand'):
                es.taken(d, 'newer')
            self.assertTrue((d / 'stage/3-edit.json').exists())
            write(d / 'stage/3-cut.json', dict(parts=whole, request='r0'))
            self.assertEqual(es.taken(d, 'newer'), 'newer')
            self.assertIn('s/NAME', es.edit_reason(d, dict(ok=True, slate='older'), 'newer'))


    def test_unreadable_timeline(self):
        cfg = dict(timeline=True, timeline_runs=True)
        draft, shared = root / 'draft', root / 'published'
        draft.mkdir()
        shared.mkdir()
        (draft / 'timeline.json').write_text('{"runs":')
        got = es.show_runs(cfg, draft, shared, 2, log=lambda *a: None)
        self.assertEqual(got['runs']['declared'], [])
        self.assertIn('timeline.json', got['runs']['notes'][0])
        (shared / 'timeline.json').write_text('{"runs":')
        with self.assertRaises(ValueError):
            es.show_runs(cfg, draft, shared, 2, log=lambda *a: None)

    def test_resets_for_scene(self):
        # A place where a run may start again is named for the film. Each scene is told its own shots, so the review
        # of its plan reads a step back there as the film's check of the cut does.
        import importlib.util
        from pathlib import Path
        spec = importlib.util.spec_from_file_location('guard_measure2', c2vtree.ROOT / 'kit' / 'animatic' / 'measure.py')
        measure = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(measure)
        d = root / 'places'
        write(d / 'timeline.json', dict(runs=[dict(up[0], resets=['A.S2', 'B'])]))
        cfg = dict(timeline_runs=True)
        a, b = (es.scene_cfg(cfg, d, x)['shot_readings'] for x in 'AB')
        self.assertEqual((a[0].get('resets'), b[0].get('resets')), (['S2'], None))
        self.assertEqual(es.scene_cfg(cfg, d)['shot_readings'][0]['resets'], ['A.S2', 'B'])
        self.assertEqual(es.scene_cfg({}, d, 'A'), {})
        shots = [dict(id='S1', readings=[reading(24, 47)]), dict(id='S2', readings=[reading(0, 23)])]
        flags = lambda runs: measure.reading_flags([dict(id='x', contract=dict(shots=shots, runs=es.declared(dict(shot_readings=runs))))])
        self.assertEqual(flags(a), [])
        self.assertEqual([f['where'] for f in flags(b)], [['S1', 'S2']])
        # and the film: the same two shots in plan order pass in scene A, where the run may start again at S2
        clips = [dict(id='A.S1', frames=24, readings=[reading(24, 47)]), dict(id='A.S2', frames=24, readings=[reading(0, 23)])]
        self.assertTrue(timelib.check_readings(whole, clips, es.film_runs(cfg, d))['ok'])


unittest.main(argv=[sys.argv[0]], verbosity=2)
