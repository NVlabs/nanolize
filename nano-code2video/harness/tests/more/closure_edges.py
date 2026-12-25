# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Closure at the publication boundary and with incomplete evidence. No session or render."""
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import closure
import lib
import pilots


def quiet(*a):
    pass


def changed(*a, **kw):
    raise lib.QuestionChanged('different question')


def rec(fail, frame=1):
    return dict(what='spindle', level='none', findings=[], status='examined', frame=frame,
                votes=dict(codex=dict(answered=3, fail=fail)))


class Edges(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run_dir = r = Path(tmp.name)
        self.out = r / 's/lock_S1a/work/out'
        (self.out / 'check').mkdir(parents=True)
        (self.out / 'check/strip.png').write_bytes(b'strip')
        self.shot = dict(id='S1', frames=960)
        self.cfg = dict(closure='act', fix_min=10, closure_wait_min=1e-9)      # no wait, and not 0: with 0 nothing is looked at
        self.h = closure.Closure(dict(CFG=self.cfg, RUN=r, SCENE_LINE='A lathe.', log=quiet, daily=quiet,
                                      HAND=r, read_json=closure.read, code_task=quiet))
        self.elected = dict(S1=dict(dir=str(self.out)))
        closure.write(r / 'contracts.json', dict(shots=[self.shot]))
        lib.C.S, lib.C.Q = r / 's', r / 'q'

    def test_notes_published_whole(self):
        r = self.run_dir
        item = closure.add(r, 'qc', 'S1', 'lamp', 'lamp')
        closure.settle(r, item['id'], 'note', 'judge', 'visible', note='The lamp is missing.')
        path = closure.notes_file(r, 'S1')
        original = Path.write_text

        def interrupted(p, text, *a, **kw):
            if 'The lamp is missing.' in text and p.suffix != '.json':
                with p.open('w'):
                    raise SystemExit('writer killed')
            return original(p, text, *a, **kw)

        with patch.object(Path, 'write_text', interrupted), self.assertRaises(SystemExit):
            self.h.triage([self.shot], self.elected)
        self.h.triage([self.shot], self.elected)
        text, found = self.h.review('S1', '', False)
        self.assertTrue(found and 'The lamp is missing.' in text and path.read_text() == text)

    def test_no_zero_minute_round(self):
        self.cfg['fix_min'] = 0
        with patch.object(self.h, 'refused', return_value=['t0']):
            self.h.rounds(dict(shots=dict(S1=dict(version='S1a', dir=str(self.out)))), [self.shot], self.elected)
        self.assertFalse((self.run_dir / 'closure/spent.json').exists())

    def test_triage_change(self):
        closure.add(self.run_dir, 'qc', 'S1', 'lamp', 'lamp')
        with patch.object(lib, 'judge', changed), self.assertRaises(lib.QuestionChanged):
            self.h.triage([self.shot], self.elected)

    def test_round_change(self):
        with patch.object(self.h, 'refused', return_value=['t0']), patch.object(self.h, 'again', changed):
            with self.assertRaises(lib.QuestionChanged):
                self.h.rounds(dict(shots=dict(S1=dict(version='S1a', dir=str(self.out)))), [self.shot], self.elected)

    def test_finish_change(self):
        r = self.run_dir
        closure.write(self.h.finish_file('S1', 'dark'), dict(stage='asking', sid='S1', finish='dark', tag='S1a', strip='absent',
                      pictures=dict(asis='a', finish='f'), elements=[dict(k='t0', frame=1, box=[0, 0, 1, 1])], skipped=[], worse=[], at=time.time()))
        with patch.object(pilots, 'crop', quiet), patch.object(pilots, 'question', return_value='Q'), patch.object(lib, 'judge', changed):
            with self.assertRaises(lib.QuestionChanged):
                self.h.finish(dict(shots=self.elected), dict(shots=dict(S1=dict(look='dark', blend='x')), look=dict(S1={})))

    def test_second_change(self):
        r = self.run_dir
        self.shot['targets'] = [dict(risk='contact', box=[0, 0, 1, 1])]
        closure.write(r / 'contracts.json', dict(shots=[self.shot]))
        pilots.choose(r, 'S1', 'S1a')
        after = r / 's/lock_S1fix/work/out'
        (after / 'check').mkdir(parents=True)
        (after / 'check/proof_f480.png').touch()
        with patch.object(pilots, 'crop', quiet), patch.object(lib, 'judge', changed), self.assertRaises(lib.QuestionChanged):
            self.h.second([('S1', self.elected['S1'], dict(dir=after))])

    def test_closed_window(self):
        r = self.run_dir
        d = pilots.load(r)
        for tag, fail in [('S1a', 0), ('S1fix', 3)]:
            d['looks'][tag] = dict(shot='S1', close=dict(t0=rec(fail)))
            pilots.write(pilots.state_file(r, 'S1', tag), dict(elements=[dict(k='t0', frames=[95, 97])]))
        pilots.save(r, d)
        self.assertEqual(closure.compare_looks(r, 'S1', 'S1a', 'S1fix'), [])

    def test_invalid_configuration(self):
        import subprocess
        for i, bad in enumerate((dict(closure='active'), dict(closure='act', closure_drop='many'),
                                  dict(scene_cfg=dict(closure_wait_min=-1)), dict(closure_rounds=1.5),
                                  dict(closure_triage_min=float('inf')), dict(closure_sessions=True),
                                  dict(closure_seat='typo'))):
            with self.subTest(config=bad):
                name = 'run%d' % i
                p = subprocess.run([sys.executable, '-B', str(c2vtree.find('mkrun.py')),
                                    str(self.run_dir), name, '--no-auth', '--hold', '--config', json.dumps(bad)],
                                   capture_output=True, text=True)
                self.assertNotEqual(p.returncode, 0)
                self.assertIn('invalid config', p.stderr)
                self.assertFalse((self.run_dir / name).exists())

    def test_cached_second(self):
        r = self.run_dir
        pilots.choose(r, 'S1', 'S1a')
        post = r / 's/lock_S1fix/work/out'
        closure.write(self.h.second_file('S1', post), dict(stage='done', before='S1a', after='S1fix', worse=[]))
        pilots.write(pilots.state_file(r, 'S1', 'S1fix'), dict(
            stage='done', lock=str(post), elements=[dict(picture='p', judges=[dict(name='j', family='codex')])]))
        with patch.object(pilots, 'question', return_value='Q'), patch.object(lib, 'task_question', changed):
            with self.assertRaises(lib.QuestionChanged):
                self.h.second([('S1', self.elected['S1'], dict(dir=post))])

    def test_cached_finish(self):
        closure.write(self.h.finish_file('S1', 'dark'), dict(
            stage='done', tag='S1a', strip='s', skipped=[], worse=[], elements=[
                dict(k='t0', picture='p', judges=[dict(name='j', family='codex')])]))
        with patch.object(pilots, 'question', return_value='Q'), patch.object(lib, 'task_question', changed):
            with self.assertRaises(lib.QuestionChanged):
                self.h.finish(dict(shots=self.elected), dict(shots=dict(S1=dict(look='dark', blend='x')), look=dict(S1={})))

    def test_lost_automatic_package(self):
        r = self.run_dir
        regions = [dict(id='AX', title='hand on a lever')]
        before = dict(visible=dict(by_package=dict(AX=dict(pixel_share=.05))))
        after = dict(visible=dict(by_package=dict(AX=dict(pixel_share=.0499))))
        pilots.write(self.out / 'check/check.json', before)
        pre = pilots.close_begin(r, 'S1', self.out, self.shot, regions, self.cfg)
        self.assertEqual([e['k'] for e in pre['elements']], ['pax'])
        post = r / 's/lock_S1fix/work/out'
        pilots.write(post / 'check/check.json', after)
        (post / 'scene_s1.blend').touch()
        pilots.write(r / 'regions.json', regions)
        self.h.second([('S1', self.elected['S1'], dict(dir=post))])
        path = pilots.state_file(r, 'S1', 'S1fix')
        spec = pilots.read(path.with_name('spec.json')) or {}
        self.assertEqual([e['k'] for e in spec.get('elements', [])], ['pax'])

    def test_close_probe_lost_prefix(self):
        r = self.run_dir
        for tag, data in [('S1a', dict(status='measured', box=[0, 0, 1, 1])),
                          ('S1fix', dict(status='failed', error='no object is named AX_'))]:
            pilots.write(pilots.state_file(r, 'S1', tag),
                         dict(probe_result=dict(elements=dict(pax=dict(part='AX_', **data)))))
        self.assertTrue(closure.compare_looks(r, 'S1', 'S1a', 'S1fix'))

    def test_middle_on_tie(self):
        r = self.run_dir
        for frame in (1, 480):
            (self.out / 'check' / ('proof_f%03d.png' % frame)).touch()
        first = dict(frame=1, share=.1, box=[0, 0, .5, .5])
        mid = dict(frame=480, share=.1, box=[.5, .5, 1, 1])
        for tag, mode, expected in [('S1a', 'off', first), ('S1fix', 'act', mid)]:
            found = dict(first, status='measured', samples=[first, mid])
            pilots.write(pilots.state_file(r, 'S1', tag),
                         dict(stage='asking', tag=tag, lock=str(self.out), frames=960,
                              probe_result=dict(elements=dict(t0=found)), targets=[],
                              elements=[dict(k='t0', kind='contact', source='tag', named='contact', what='hand')]))
            with patch.object(pilots, 'crop', quiet):
                pilots.close_step(r, 'S1', dict(closure=mode, pilot_close_judges=0), final=True, tag=tag)
            rec = pilots.load(r)['looks'][tag]['close']['t0']
            self.assertEqual((rec['frame'], rec['box']), (expected['frame'], expected['box']))

    def test_missing_part(self):
        r = self.run_dir
        d = pilots.load(r)
        for tag, finding in [('S1a', dict(status='measured', seen=True)),
                             ('S1fix', dict(status='failed', error='no object is named LATHE_bit')),
                             ('lost', dict(status='failed', error='no probe result'))]:
            d['looks'][tag] = dict(shot='S1', targets={'0': dict(part='LATHE_bit', mode='direct', **finding)})
        pilots.save(r, d)
        self.assertFalse(closure.compare_looks(r, 'S1', 'S1a', 'lost'))
        self.assertTrue(closure.compare_looks(r, 'S1', 'S1a', 'S1fix'))

    def test_retry_at_cutoff(self):
        r = self.run_dir
        asked = []
        ask = lambda n, *a, **kw: asked.append(n)
        closure.add(r, 'qc', 'S1', 'lamp', 'lamp')
        closure.triage_begin(r, self.cfg, 'S1', 'pre', 'S1a', self.out, ask=ask)
        done = closure.triage_step(r, self.cfg, 'S1', 'pre', answer=lambda n: None, finished=lambda n: True, final=True, ask=ask)
        self.assertEqual(asked, ['triage_S1'])
        self.assertTrue(done and closure.items(r)[0]['state'] == 'left')

    def test_wrong_version(self):
        r = self.run_dir
        fid = closure.add(r, 'qc', 'S1', 'lamp', 'lamp flickers', version='a', fact='old text')['id']
        closure.triage_begin(r, self.cfg, 'S1', 'pre', 'S1a', self.out, ask=lambda *a, **kw: None)
        closure.add(r, 'qc', 'S1', 'lamp', 'lamp missing', version='b')
        closure.triage_step(r, self.cfg, 'S1', 'pre', answer=lambda n: dict(items=[dict(id='F1', verdict='no fault', note='Good.')]))
        self.assertEqual([x['id'] for x in closure.open_items(r)], [fid])
        self.assertNotIn('fact', closure.items(r)[0])

    def test_already_asked_change(self):
        r = self.run_dir
        closure.add(r, 'qc', 'S1', 'lamp', 'lamp')
        closure.triage_begin(r, self.cfg, 'S1', 'pre', 'S1a', self.out, ask=lambda *a, **kw: None)
        name = 'triage_S1'
        closure.write(r / 'tasks' / (name + '.json'), dict(name=name, dir=str(r / 's' / name), kind='codex', question='old'))
        with patch.object(lib, 'task_question', return_value='changed'), patch.object(lib, 'answer', return_value=None):
            with self.assertRaises(lib.QuestionChanged):
                closure.triage_step(r, self.cfg, 'S1', 'pre', finished=lambda n: True, ask=lambda *a, **kw: None)

    def test_conflicting_answers(self):
        r = self.run_dir
        closure.add(r, 'qc', 'S1', 'lamp', 'lamp')
        closure.triage_begin(r, self.cfg, 'S1', 'pre', 'S1a', self.out, ask=lambda *a, **kw: None)
        ans = dict(items=[dict(id='F1', verdict='fault', note='No light.'), dict(id='F1.', verdict='no fault', note='Good.')])
        closure.triage_step(r, self.cfg, 'S1', 'pre', answer=lambda n: ans)
        self.assertEqual(closure.items(r)[0]['state'], 'left')

    def test_empty_finish(self):
        r = self.run_dir
        closure.write(self.h.finish_file('S1', 'dark'), dict(stage='done', sid='S1', finish='dark', tag='S1a',
                      elements=[dict(k='t0', kind='contact', named='contact', what='hand')],
                      after=dict(t0=dict(status='not examined')), skipped=[], worse=[]))
        res = self.h.finish(dict(shots=self.elected), dict(shots=dict(S1=dict(look='dark', blend='x')), look=dict(S1={})))
        self.assertEqual(res['look']['S1']['closure'], dict(looked=[], skipped=['t0'], worse=[]))

    def test_fix_published_whole(self):
        r = self.run_dir
        frozen = pilots.state_file(r, 'S1', 'S1a').with_name('fix.md')
        pilots.write(frozen.with_name('state.json'), dict(tag='S1a', sid='S1', lock=str(self.out), stage='done', at=1))
        original = Path.write_text

        def interrupted(p, text, *a, **kw):
            if text == 'Address this.':
                with p.open('w'):
                    raise SystemExit('writer killed')
            return original(p, text, *a, **kw)

        def run_look():
            return pilots.close_look(r, [(self.shot, self.out)], [], self.cfg)
        with patch.object(pilots, 'fix_items', return_value='Address this.'):
            with patch.object(Path, 'write_text', interrupted), self.assertRaises(SystemExit):
                run_look()
            self.assertEqual(run_look(), {'S1': 'Address this.'})

    def test_redo(self):
        import subprocess
        r = self.run_dir
        for d in ('q', 'set_r1', 'set'):
            (r / d).mkdir()
        closure.write(r / 'config.json', self.cfg)
        closure.write(r / 'sched.json', dict(script='sched.py'))
        lib.release.pin(r, self.cfg)
        closure.write(r / 'stage/3-look.json', dict(_end=1.0))
        closure.write(r / 'stage/5-fix.json', dict(_end=2.0))
        closure.write(r / 'stage/6-farm.json', dict(_end=3.0))
        closure.add(r, 'qc', 'S1', 'shot', 'a shot finding')
        closure.write(r / 'closure/before_farm.json', closure.load(r))
        closure.add(r, 'motion', 'S1', 'low', 'old motion')
        d = pilots.load(r)
        pilots.flag(d, 'motion', 'S1', 'low', 'old motion')
        pilots.flag(d, 'card', 'S1', 'vote', 'old card')
        pilots.save(r, d)

        def redo(stage):
            (r / 'stop.flag').touch()
            p = subprocess.run([sys.executable, '-B', str(c2vtree.ROOT / 'redo.py'), str(r),
                                '--from', stage], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

        redo('6-farm')
        self.assertEqual([it['source'] for it in closure.items(r)], ['qc'])
        self.assertEqual([f['pilot'] for f in pilots.load(r)['flagged']], ['card'])
        redo('4-shots')
        self.assertEqual(closure.items(r), [])
        self.assertEqual(pilots.load(r)['flagged'], [])

    def test_film_selection(self):
        film = self.run_dir / 'film'
        closure.write(film / 'config.json', dict(scene_runs=['take', 'partial', 'unused']))
        closure.write(film / 'stage/1-show.json', dict(scenes=[{}, {}]))
        closure.write(film / 'stage/2-scenes.json', dict(scenes=dict(take=dict(ok=True), partial=dict(ok=False))))
        for name in ('film', 'take', 'partial', 'unused'):
            r = self.run_dir / name
            r.mkdir(exist_ok=True)
            fid = closure.add(r, 'qc', 'S1', name, name)['id']
            closure.settle(r, fid, 'left', 'rule', name)
        rep = closure.report(film)
        self.assertEqual(set(rep['scenes']), {'take'})
        self.assertEqual(sorted(x['text'] for x in rep['left']), ['film', 'take'])
        self.assertEqual(rep['tally']['items'], 2)

    def test_refusal_first_seen_after_fix(self):
        r = self.run_dir
        d = pilots.load(r)
        tag = 'S1fix2'
        rejected = dict(rec(3), level='address', kind='contact',
                        votes=dict(codex=dict(answered=3, fail=3), claude=dict(answered=3, fail=3)))
        d['looks'][tag] = dict(shot='S1', close=dict(t0=rejected))
        pilots.save(r, d)
        post = dict(dir=str(r / 's/lock_S1fix2/work/out'), closure_rounds=[dict(round=2)])
        self.h.settle_fix(dict(shots=dict(S1=post)), self.elected)
        item = closure.items(r)[0]
        self.assertEqual(item['state'], 'left')
        self.assertIn('closure_rounds', item['why'])

    def test_changed_probe_result(self):
        r = self.run_dir
        name = 'pilot_probe_S1fix'
        probe = r / 's' / name / 'work/out/probe/probe.json'
        closure.write(probe, dict(targets={}))
        closure.write(r / 'tasks' / (name + '.json'), dict(name=name, dir=str(r / 's' / name), kind='cmd', question='q'))
        closure.write(r / 'q/done' / (name + '.json'), dict(name=name, question='q', probe_sha256='before'))
        after = r / 's/lock_S1fix/work/out'
        pilots.write(pilots.state_file(r, 'S1', 'S1fix'), dict(tag='S1fix', sid='S1', lock=str(after),
                     frames=960, stage='probing', probe=name, at=time.time(), elements=[], targets=[]))
        import evidence
        with patch.object(lib, 'task_question', return_value='q'), patch.object(evidence, 'admit', return_value=probe.read_bytes()):
            with self.assertRaises(lib.QuestionChanged):
                pilots.choose(r, 'S1', 'S1a')
                self.h.second([('S1', self.elected['S1'], dict(dir=str(after)))])

    def test_bad_ledger(self):
        p = self.run_dir / 'findings.json'
        p.write_text('{"items": [')
        with self.assertRaises(ValueError):
            closure.add(self.run_dir, 'qc', 'S1', 'lamp', 'lamp')
        self.assertEqual(p.read_text(), '{"items": [')


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1], verbosity=2)
