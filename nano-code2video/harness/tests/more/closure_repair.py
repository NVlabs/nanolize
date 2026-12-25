# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Closure where a check could not be made, where time is nought, at the scene's last word, and at a finish. No
session, no render: the judges' answers and the rendered frames are given by the test.

What must hold: a look that nobody answered is told as not verified, never as "nothing worse"; no minutes buy no
work; after the scene's last tally nothing is open, whoever adds a finding then; a triage seat is told which
pictures it did not get; the look at a finish sees every element on the frame it was judged on, in the finish and
in the file as it was, rendered alike; what judges of a finish say late, or find in a finish that is kept, is in the
ledger; an element that was rejected on a frame outside its frames is a remark for the author, not an order."""
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import closure
import evidence
import lib
import pilots


def quiet(*a, **kw):
    pass


def rec(fail=0, frame=6, level='none', status='examined', what='the hand on the lever', **more):
    """A close-look record as pilots.outcome leaves it: three judges of each family, `fail` of each reject."""
    n = 3 if status == 'examined' else 0
    return dict(what=what, kind='contact', named='contact', level=level, findings=['c1 (%d of 6 judges): it rests' % (2 * fail)] if fail else [],
                status=status, frame=frame, votes=dict(codex=dict(answered=n, fail=fail), claude=dict(answered=n, fail=fail)), **more)


def reply(fail):
    return dict(accept='fail' if fail else 'pass', reason='a gap under it' if fail else 'none', checks=[])


class Repair(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.r = r = Path(tmp.name)
        self.out = r / 's/lock_S1a/work/out'
        self.fix = r / 's/lock_S1fix/work/out'
        for d in (self.out, self.fix):
            (d / 'check').mkdir(parents=True)
        self.shot = dict(id='S1', frames=12, size='close')
        self.cfg = dict(closure='act', fix_min=10, fable=True, budget=dict(close=30))
        self.tasks = []
        self.h = closure.Closure(dict(CFG=self.cfg, RUN=r, SCENE_LINE='A lathe.', log=quiet, daily=quiet, HAND=r, read_json=closure.read,
                                      code_task=self.code_task, RX=128, RY=72))
        closure.write(r / 'contracts.json', dict(shots=[self.shot]))
        lib.C.S, lib.C.Q = r / 's', r / 'q'

    def code_task(self, name, files, cmd, **kw):
        self.tasks.append((name, cmd, kw))
        closure.write(self.r / 'q/done' / (name + '.json'), dict(name=name))      # the stand-in node has rendered at once

    def looks(self, **by_tag):
        """by_tag: {version: {element: record}}; every element is cut at the frame of its record."""
        d = pilots.load(self.r)
        for tag, close in by_tag.items():
            d['looks'][tag] = dict(shot='S1', close=close)
            pilots.write(pilots.state_file(self.r, 'S1', tag), dict(tag=tag, sid='S1', frames=12, elements=[
                dict(k=k, kind='contact', named='contact', source='tag', what=v['what'], frame=v.get('frame'), box=[.4, .4, .6, .6],
                     frames=v.get('window')) for k, v in sorted(close.items())], targets=[]))
        pilots.save(self.r, d)

    def item(self, fid):
        return next((x for x in closure.items(self.r) if x['id'] == fid), None)

    # ---- B3: a second look that judged nothing
    def test_unexamined_fix_is_told(self):
        r = self.r
        self.looks(S1a=dict(t0=rec(), t1=rec(what='the dial')), S1fix=dict(t0=rec(status='not examined')))
        pilots.choose(r, 'S1', 'S1a')
        with patch.object(pilots, 'close_look', quiet):
            self.assertEqual(self.h.second([('S1', dict(dir=str(self.out)), dict(dir=str(self.fix)))]), {})
        silent, gone = self.item('unverified:S1:close_t0'), self.item('unverified:S1:close_t1')
        self.assertTrue(silent and silent['state'] == 'left' and 'no judge answered' in silent['why'] and silent['version'] == 'S1fix', silent)
        self.assertTrue(gone and gone['state'] == 'left' and 'has no record of it' in gone['why'], gone)
        self.assertEqual(closure.tally(r)['open'], 0)
        # the judges answer after all: the scene's end takes the first back and keeps the second
        self.looks(S1fix=dict(t0=rec()))
        closure.close_scene(r, self.cfg, dict(S1=str(self.fix)), ask=quiet)
        self.assertEqual((self.item('unverified:S1:close_t0')['state'], self.item('unverified:S1:close_t0')['by']), ('dismissed', 'rule'))
        self.assertEqual(self.item('unverified:S1:close_t1')['state'], 'left')

    def test_look_outside_its_frames_is_told(self):
        self.looks(S1a=dict(t0=rec(frame=6, window=[2, 3])))
        closure.close_scene(self.r, self.cfg, dict(S1=str(self.out)), ask=quiet)
        it = self.item('unverified:S1:close_t0')
        self.assertTrue(it and it['state'] == 'left' and 'frame 6, outside the frames 2 to 3' in it['why'] and it['frames'] == [2, 3], it)

    # ---- M5, M6: no minutes, no work
    def test_zero_minutes_buy_nothing(self):
        r = self.r
        self.cfg.update(closure_wait_min=0, closure_triage_min=0)
        self.looks(S1a=dict(t0=rec()))
        pilots.choose(r, 'S1', 'S1a')
        called = []
        with patch.object(pilots, 'close_look', lambda *a, **kw: called.append(a)):
            self.assertEqual(self.h.second([('S1', dict(dir=str(self.out)), dict(dir=str(self.fix)))]), {})
        self.assertEqual(called, [])
        self.assertEqual(self.item('unverified:S1:close_t0')['state'], 'left')
        pilots.choose(r, 'S1', 'S1a')
        res = self.h.finish(dict(shots=dict(S1=dict(dir=str(self.out), blend=str(self.out / 'scene_s1.blend')))),
                            dict(shots=dict(S1=dict(look='dark', blend=str(r / 'fin/scene_s1.blend'))), look=dict(S1={})))
        self.assertEqual(self.tasks, [])
        self.assertEqual(res['look']['S1']['closure'], dict(looked=[], skipped=['t0'], worse=[]))
        self.assertIn('closure_wait_min is 0', self.item('unverified:S1:finish_t0')['why'])
        closure.add(r, 'qc', 'S1', 'lamp', 'the lamp flickers')
        asked = []
        st = closure.triage_begin(r, self.cfg, 'S1', 'pre', 'S1a', self.out, ask=lambda n, *a, **kw: asked.append(n))
        self.assertEqual((asked, st['stage']), ([], 'done'))
        self.assertIn('closure_triage_min is 0', self.item('qc:S1:lamp')['why'])

    # ---- M4: the last tally, and a finding that comes after it
    def test_nothing_is_open_after_the_last_word(self):
        r = self.r
        closure.add(r, 'qc', 'S1', 'lamp', 'the lamp flickers')
        late, write = [], closure.write

        def racing(path, obj):                      # another program adds a finding while the scene says its last word
            if Path(path).name == 'done.json':
                late.append(threading.Thread(target=closure.add, args=(r, 'qc', 'S1', 'door', 'the door moves')))
                late[0].start()
                time.sleep(.3)
            return write(path, obj)
        with patch.object(closure, 'write', racing):
            out = closure.close_scene(r, self.cfg, {}, ask=quiet)
        late[0].join()
        disk = closure.load(r)
        self.assertEqual([x['state'] for x in disk['items']], ['left', 'left'])
        self.assertEqual((out['tally']['open'], disk['scene']['tally']['open'], disk['scene']['tally']['items']), (0, 0, 1))
        self.assertEqual(self.item('qc:S1:door')['why'], closure.AFTER_END)
        again = closure.add(r, 'qc', 'S1', 'door', 'the door moves', version='b')       # found again on another version, after the end
        self.assertEqual((again['state'], closure.tally(r)['open']), ('left', 0))

    # ---- M7: the seat knows what it was not sent
    def test_seat_is_told_what_it_does_not_see(self):
        r = self.r
        (self.out / 'check/strip.png').write_bytes(b'strip')
        todo = []
        for n in range(14):
            p = r / ('pic%02d.png' % n)
            p.write_bytes(b'picture')
            todo.append(dict(id='qc:S1:k%02d' % n, source='qc', shot='S1', text='finding %d' % n, pictures=[str(p)], frames=None))
        pics, ids, text = closure.evidence_of(todo, self.out)
        blocks = text.split('\n\n')
        self.assertEqual((len(pics), len(ids), len(blocks)), (1 + closure.MAX_PICTURES, 14, 14))
        self.assertNotIn('could not be sent', blocks[11])
        for b in blocks[12:]:
            self.assertIn('1 picture(s) of this finding could not be sent', b)
            self.assertIn('"cannot tell"', b)

    # ---- M3 and the long take: every element on its own frame, in the finish and in the file as it was
    def finish_run(self, votes):
        """A look pass that chose the finish `dark` for S1, whose look saw t0 on frame 3, t1 on frame 9 and t2 outside
        its frames. votes: {(side, element): judges of each family that reject}."""
        r = self.r
        self.looks(S1a=dict(t0=rec(frame=3, window=[1, 5]), t1=rec(frame=9, what='the dial'), t2=rec(frame=5, window=[1, 2], what='the belt')))
        pilots.choose(r, 'S1', 'S1a')
        asked, cut = [], []

        def answers(run, name, prompt, pics, schema, model):
            side, _, _, k, seat = name.split('_')
            return reply(int(seat[-1]) < votes.get(('finish' if side == 'closef' else 'asis', k), 0))
        fx = dict(shots=dict(S1=dict(dir=str(self.out), blend=str(self.out / 'scene_s1.blend'))))
        res = dict(shots=dict(S1=dict(look='dark', blend=str(r / 's/lk_S1_dark/work/out/scene_s1.blend'))), look=dict(S1={}))
        with patch.object(evidence, 'admit', lambda d, inspect: dict(asis=str(d / 'asis'), finish=str(d / 'finish'))), \
                patch.object(pilots, 'crop', lambda ff, src, dst, box: cut.append((Path(src).parent.name, Path(src).name, Path(dst).name))), \
                patch.object(pilots, 'asker', lambda: lambda name, *a, **kw: asked.append(name)), patch.object(pilots, 'unasked', lambda n: False), \
                patch.object(pilots, 'checked_ballot', answers), patch.object(closure.time, 'sleep', quiet):
            res = self.h.finish(fx, res)
        return res, asked, cut

    def test_finish_is_seen_on_the_elements_frames(self):
        res, asked, cut = self.finish_run({('finish', 't1'): 2, ('asis', 't1'): 0})
        name, cmd, kw = self.tasks[0]
        self.assertEqual((len(self.tasks), name), (1, 'closer_S1a_dark'))
        self.assertEqual(cmd.count('closure_frames.py'), 2)
        self.assertIn('-- out/asis 128 72 3,9 ', cmd)
        self.assertIn('-- out/finish 128 72 3,9 ', cmd)
        self.assertEqual(kw['ro'], ['%s:asis' % self.out, '%s:finish' % (self.r / 's/lk_S1_dark/work/out')])
        self.assertEqual(sorted(cut), [('asis', 'f0003.png', 'finish_dark_t0_asis.png'), ('asis', 'f0009.png', 'finish_dark_t1_asis.png'),
                                       ('finish', 'f0003.png', 'finish_dark_t0.png'), ('finish', 'f0009.png', 'finish_dark_t1.png')])
        self.assertEqual(len(asked), 24)            # two elements, two sides, two families, three judges
        note = res['look']['S1']['closure']
        self.assertEqual((note['looked'], note['skipped']), (['t0', 't1'], ['t2']))
        self.assertEqual(note['worse'], ['the dial passes 2 of 6 judges, before it passed 6 of 6'])
        self.assertEqual((res['look']['S1']['winner'], res['look']['S1']['refused'], 'look' in res['shots']['S1']), ('asis', 'dark', False))
        self.assertEqual(closure.items(self.r), [])     # a finish that is not kept leaves nothing behind

    def test_like_is_compared_with_like(self):
        # the file as it was, rendered like the finish, is rejected by as many: the finish made nothing worse
        res, asked, cut = self.finish_run({('finish', 't1'): 2, ('asis', 't1'): 2})
        self.assertEqual((res['look']['S1']['closure']['worse'], res['shots']['S1'].get('look')), ([], 'dark'))

    # ---- M9: late answers of a finish look, and findings of a finish that is kept
    def test_finish_findings_reach_the_ledger(self):
        r = self.r
        e = dict(k='t0', kind='contact', named='contact', source='tag', what='the hand on the lever', frame=3, box=[0, 0, 1, 1], picture='p', control='c',
                 judges=[dict(name='%s_S1a_dark_t0_%s%d' % (pre, fam, j), family=fam, side=side)
                         for side, _, pre in closure.SIDES for fam in ('codex', 'claude') for j in range(3)])
        st = dict(stage='done', sid='S1', tag='S1a', finish='dark', strip='-', elements=[e], skipped=[], worse=[], kept=True, open=6,
                  after=dict(t0=rec(status='not examined')), control=dict(t0=rec()))
        closure.write(self.h.finish_file('S1', 'dark'), st)
        closure.finish_items(r, st)
        self.assertEqual(self.item('unverified:S1:finish_t0')['state'], 'left')
        with patch.object(pilots, 'checked_ballot', lambda run, name, *a: reply(name.startswith('closef_') and name[-1] in '01')):
            closure.finish_late(r, self.cfg, log=quiet)
        it = self.item('finish:S1:t0')
        self.assertTrue(it and it['state'] == 'open' and 'passes 2 of 6 judges, before it passed 6 of 6' in it['text'] and it['version'] == 'S1a+dark', it)
        self.assertEqual(closure.read(self.h.finish_file('S1', 'dark'))['open'], 0)
        # a finish that is kept within the rule, in which an element is newly not accepted: a finding for the end seat
        st2 = dict(st, finish='warm', after=dict(t0=rec(1, level='advise')), control=dict(t0=rec()))
        closure.finish_items(r, st2)
        closure.close_scene(r, self.cfg, {}, ask=quiet)
        self.assertEqual({x['id']: x['state'] for x in closure.items(r, source='finish')}, {'finish:S1:t0': 'left'})

    # ---- the second review, m3: the probe of a look at a fix gave nothing; nobody is asked about another picture
    def test_wrong_picture_is_not_asked_about(self):
        r = self.r
        asked = []
        for tag, lock, strict in (('S1a', self.out, False), ('S1fix', self.fix, True)):
            (lock / 'check/crop_s.png').write_bytes(b'the subject of the shot')
            pilots.write(pilots.state_file(r, 'S1', tag), dict(stage='asking', tag=tag, sid='S1', lock=str(lock), frames=12, probe_result=None, targets=[],
                         elements=[dict(k='t0', kind='contact', source='tag', named='contact', what='the hand on the lever', part='ARM_hand')]))
            pilots.close_step(r, 'S1', dict(pilot_close_judges=1), ask=lambda name, *a, **kw: asked.append(name), answer=lambda name: None,
                              finished=lambda name: True, final=True, tag=tag, strict=strict)
        looks = pilots.load(r)['looks']
        self.assertEqual(asked, ['close_S1a_t0_codex0'])        # the first look is the pilots' own and stays as it was
        self.assertEqual(looks['S1fix']['close']['t0']['status'], 'not examined')
        self.assertIn('the probe gave no place for the element', looks['S1fix']['close']['t0']['error'])

    # ---- M2: rejected on a frame outside its frames
    def test_off_window_rejection_is_a_remark(self):
        r = self.r
        close = dict(t0=rec(3, frame=480, level='address', what='the strap buckle', window=[300, 310]), t1=rec(3, frame=480, level='address', what='the dial'),
                     t2=rec(3, frame=480, level='address', what='the belt', window=[10, 20]))
        for k in close:
            close[k]['items'] = dict(c1=dict(notes=['it floats']))
        self.looks(S1a=close)
        pilots.choose(r, 'S1', 'S1a')
        text = pilots.fix_items(r, 'S1')
        self.assertEqual(text.count('\n- '), 3)
        closure.follow(r, 'S1', 'S1a')
        closure.settle(r, 'close:S1:t0', 'dismissed', 'triage_S1', 'the buckle is closed at its moment')
        closure.settle(r, 'close:S1:t2', 'left', 'triage_S1', 'cannot tell')
        new, must = self.h.look('S1', text, True)
        order, remark = new.split('Judged outside the frames the plan gives them')
        self.assertTrue(must and 'the dial' in order and 'the belt' not in order and 'the belt' in remark and 'frames 10 to 20' in remark, new)
        self.assertNotIn('strap buckle', new)
        self.assertEqual(self.h.look('S1', 'another text', False), (new, True))       # decided once
        # nothing but elements judged outside their frames: no fix session is opened for them alone
        closure.settle(r, 'close:S1:t1', 'dismissed', 'triage_S1', '-')
        (r / 'closure/S1/look.json').unlink()
        close.pop('t1')
        self.looks(S1a=close)
        pilots.choose(r, 'S1', 'S1a')
        new, must = self.h.look('S1', pilots.fix_items(r, 'S1'), True)
        self.assertTrue(not must and pilots.ADDRESS not in new and 'the belt' in new, new)
        self.cfg['closure'] = 'report'
        self.assertEqual(self.h.look('S1', text, True), (text, True))                 # "report" and off: the pilots' text as it is

    # ---- M6: what closure started is counted
    def test_spend_is_counted(self):
        r = self.r
        closure.write(r / 'closure/S1/second_S1fix.json', dict(stage='done', before='S1a', after='S1fix', worse=[]))
        closure.write(r / 'closure/S1/finish_dark.json', dict(stage='done', render='closer_S1a_dark', render_frames=[3, 9]))
        for name, minutes in [('triage_S1', 8), ('triage_S1r', 8), ('pilot_probe_S1fix', 10), ('pilot_probe_S1a', 10), ('close_S1fix_t0_codex0', 6),
                              ('close_S1a_t0_codex0', 6), ('closef_S1a_dark_t0_codex0', 6), ('closea_S1a_dark_t0_codex0', 6), ('closer_S1a_dark', 12)]:
            closure.write(r / 'tasks' / (name + '.json'), dict(name=name, minutes=minutes))
            closure.write(r / 'q/done' / (name + '.json'), dict(name=name, start=100.0, end=130.0))
        sp = closure.spent(r)
        self.assertEqual((sp['triage_seats'], sp['fix_look_probes'], sp['fix_look_judges'], sp['finish_look_judges'], sp['finish_look_renders']), (2, 1, 1, 2, 1))
        self.assertEqual((sp['triage_seats_minutes'], sp['finish_look_renders_minutes'], sp['triage_seats_seconds'], sp['frames_rendered']), (16.0, 12.0, 60, 4))
        lines = closure.report_lines(dict(tally={}, left=[], spent=sp))
        self.assertIn('2 triage seat(s)', lines[-1])
        self.assertIn('4 frame(s) rendered', lines[-1])


    def test_the_ledger_has_one_door(self):
        # Another package's check writes here. What it may rely on: a ledger that cannot be read is never
        # replaced, two places of one kind in one frame are two items, and only settle() says what became of one.
        r, book = self.r, self.r / 'findings.json'
        a = closure.add(r, 'qc', 'S1', 'flash_6-6', 'a flash at the lamp', frames=[6, 6], version='S1a', place='lamp', pictures=['a.png'])
        b = closure.add(r, 'qc', 'S1', 'flash_6-6', 'a flash at the window', frames=[6, 6], version='S1a', place=[40, 12, 80, 30], pictures=['b.png'])
        self.assertEqual((a['id'], b['id']), ('qc:S1:flash_6-6@lamp', 'qc:S1:flash_6-6@40_12_80_30'))
        self.assertEqual(sorted(x['pictures'][0] for x in closure.items(r, 'S1')), ['a.png', 'b.png'])       # the second did not replace the first
        self.assertEqual(closure.add(r, 'qc', 'S1', 'flash_6-6', 'a flash at the lamp', frames=[6, 6], version='S1a', place='lamp',
                                     pictures=['a.png'])['at'], a['at'])                                    # the same again is the same item
        self.assertEqual(closure.add(r, 'qc', 'S1', 'tear_3', 'a tear')['id'], 'qc:S1:tear_3')            # without a place the id is as it was
        self.assertNotIn('place', closure.items(r, source='qc')[-1])
        cut = [closure.add(r, 'filmqc', shot, 'shift_Q7', 'the master is darker than its frames', version='the cut') for shot in (None, '-')]
        self.assertEqual([(x['id'], x['shot']) for x in cut], [('filmqc:-:shift_Q7', None)] * 2)             # of the whole cut: no shot, one item
        self.assertEqual(len(closure.items(r, source='filmqc')), 1)
        closure.settle(r, cut[0]['id'], 'left', 'filmqc', 'nobody repairs a master here')
        closure.settle(r, a['id'], 'explained', 'rule', 'the plan has a lamp that fails')
        self.assertEqual([x['state'] for x in closure.items(r, 'S1')], ['explained', 'open', 'open'])
        self.assertIn('    left: - whole shot | the master is darker than its frames', '\n'.join(closure.report_lines(closure.report(r))))
        whole = book.read_bytes()
        for bad in (dict(state='repair'), dict(id='qc:S1:other'), dict(history=[])):                           # nothing settles itself on the way in
            with self.assertRaises(ValueError):
                closure.add(r, 'qc', 'S1', 'tear_3', 'a tear', **bad)
        for source, shot, key in (('qc:x', 'S1', 'k'), ('qc', 'S1:2', 'k'), ('qc', 'S1', '')):                 # an id two findings could share
            with self.assertRaises(ValueError):
                closure.add(r, source, shot, key, 'a tear')
        with self.assertRaises(ValueError):
            closure.add(r, 'qc', 'S1', 'a@b', 'a tear', place='c')
        self.assertEqual(book.read_bytes(), whole)
        # A damaged ledger: cut short, no list of items, an item without an id or with a state nobody gives.
        for text in (whole[:len(whole) // 2].decode(), '', '{"version": 1}', json.dumps(dict(version=1, items=[dict(state='open')])),
                     json.dumps(dict(version=1, items=[dict(id='qc:S1:k', state='gone')])), json.dumps(dict(version=1, items=['qc:S1:k']))):
            book.write_text(text)
            for call in (lambda: closure.add(r, 'qc', 'S1', 'tear_4', 'a tear'), lambda: closure.settle(r, b['id'], 'left', 'qc', 'so'),
                         lambda: closure.items(r), lambda: closure.tally(r)):
                with self.assertRaises(ValueError):
                    call()
            said = closure.report(r)                                                                           # the report of the run is still made, and says so
            self.assertTrue(said['unreadable'] and said['tally'] == {} and 'NOT COUNTED' in closure.report_lines(said)[1], said)
            self.assertEqual(book.read_text(), text)                                                           # kept as it is for a person to mend
            self.assertEqual([p.name for p in r.glob('.findings.json.*.tmp')], [])


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1], verbosity=2)
