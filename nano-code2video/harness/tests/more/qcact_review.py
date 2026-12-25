# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Replay, freshness, timing and evidence tests for qc_act. Takes the install path."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

tree = Path(sys.argv.pop(1)).resolve()
sys.argv.insert(1, str(tree))
sys.path.insert(0, str(tree / 'tests/core'))
from fixture import run, root, lib, write, record, module, ff
sys.argv = [sys.argv[0]] + sys.argv[2:]
import qcact
import qcsort
import qcheck
import evidence
import numpy as np
sys.path.insert(0, str(tree / 'kit/qc'))
import qc

def quiet(*a):
    pass


def scene_ns(base):
    return dict(RUN=base, S=base / 's', FARM=base / 'farm', HAND=base / 'hand', log=quiet,
                CFG=dict(qc_act='act', judge_min=1, qc_judge=0, qc_wait_min=0), RX=128, RY=72)


def png():
    return subprocess.check_output([ff, '-loglevel', 'error', '-f', 'lavfi', '-i', 'testsrc=s=128x72',
                                    '-frames:v', '1', '-threads', '1', '-c:v', 'png', '-f', 'image2pipe', '-'])


class Review(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(dir=root))
        self.ns = scene_ns(self.base)
        self.scene = qcact.Scene(self.ns)

    def test_off_custom_role(self):
        s = module()
        role = self.base / 'custom.md'
        role.write_text('start\n<!--QCACT-->\nKeep the props on stage.\n<!--/QCACT-->\nend\n')
        s.CFG.update(mode='solo', solo_role=str(role), qc_act='off')
        self.assertEqual(s.role(s.CFG['solo_role']), role.read_text())
        self.assertNotIn('Sudden changes that are planned', s.scene(team=False))

    def test_join_dip(self):
        rate = 48000
        x = np.full((4 * rate, 2), .2, dtype=np.float32)
        x[2 * rate:5 * rate // 2] *= .16
        faults, _ = qc.snd.analyse(x, rate, qc.DEFAULTS, 96, 24, [48])
        gap, = [f for f in faults if f['kind'] == 'sound_gap' and f.get('at_cut')]
        qcsort.sort([gap], {})
        self.assertEqual(gap['verdict'], 'unexplained', gap)

    def test_last_step(self):
        contract = dict(shots=[dict(id='S1', frames=720), dict(id='S2', frames=24)])
        m = qcsort.planned(contract, data=[dict(t=14399/480, kind='impact', sound=False)])
        self.assertEqual([(k, r['frame']) for k, v in m.items() for r in v], [('S1', 720)])
        self.assertFalse(m['S1'][0]['sound'])

    def test_silent_data(self):
        m = qcsort.planned(dict(shots=[dict(id='S1', frames=24)]), data=[dict(t=.5, kind='impact', sound=False)])
        f = dict(kind='sound_jump', shot='S1', shot_frames=[13, 13])
        qcsort.sort([f], m)
        self.assertEqual(f['verdict'], 'unexplained', f)

    def test_short_hold(self):
        m = qcsort.planned(dict(shots=[dict(id='S1', frames=720, events=[dict(frame=10, what='hold', shows='hold', span=[10, 12])])]))
        f = dict(kind='hold', shot='S1', shot_frames=[10, 720])
        qcsort.sort([f], m)
        self.assertEqual(f['verdict'], 'unexplained', f)

    def test_disjoint_flashes(self):
        flashes = [dict(shot='S1', shot_frames=[k,k], where=box, kind='flash', measure=dict(codes=c))
                   for k, box, c in [(9, [0,0,.2,.2], 20), (13, [.8,.8,1,1], -20)]]
        self.assertEqual(qcsort.mirror(flashes, 4), flashes)

    def test_stale_crop(self):
        dst = self.base / 'old.png'
        dst.write_bytes(png())
        self.assertFalse(qcact.picture(ff, self.base / 'no-frame.png', dst))

    def test_failed_cut(self):
        film = module('film')
        folder = self.base / 'film'
        film.KIT = self.base / 'kit'
        film.CFG.update(qc_act='act', qc_judge=0, scene_runs=['take'])
        (film.KIT/'qc').mkdir(parents=True)
        (film.KIT/'qc/qc.py').write_text('raise SystemExit(7)\n')
        write(folder/'qc/qc.json', dict(frames=12, review=1, findings=[
            dict(kind='flash', id='Q001', severity='review', frames=[6,6], why='from the old edit')]))
        rep = film.quality(folder)
        self.assertEqual(rep['rc'], 7)
        ns = dict(vars(film), RUN=self.base, POOL=root, log=quiet)
        result = dict(qc=rep, frames=12, parts=[{'clip':'A.S1', 'scene':'take','from':1,'frames':12}])
        r = qcact.film(ns, result, {})['qc_read']
        self.assertEqual(r['state'], 'left', r)
        self.assertFalse((self.base/'repair').exists())
        self.assertFalse((self.base/'findings.json').exists())
        self.assertIsNone(rep['report'])

    def test_zero_exit_no_output(self):
        film = module('film')
        folder = self.base / 'film'
        film.KIT = self.base / 'kit'
        film.CFG.update(qc_act='report', qc_judge=0)
        (film.KIT/'qc').mkdir(parents=True)
        (film.KIT/'qc/qc.py').write_text('pass\n')
        write(folder/'qc/qc.json', dict(frames=12, review=0, findings=[]))
        self.assertIsNone(film.quality(folder)['report'])

    def test_changed_scene(self):
        farm = run / 'farm'
        con = run / 'hand/contracts.json'
        write(con, dict(shots=[]))
        write(farm/'plan.json', dict(groups=[]))
        self.assertEqual(qcheck.begin(run, farm, con, self.ns['CFG']), 'qc_scene')
        d = run/'s/qc_scene'
        shutil.copytree(d/'inputs', d/'gen')
        (d/'work').unlink()
        (d/'work').symlink_to('gen')
        write(d/'work/out/qc/qc.json', dict(frames=1, review=0, findings=[]))
        record(d)
        self.assertTrue(evidence.admit(d))
        write(con, dict(shots=[dict(id='S1',frames=12)]))
        with self.assertRaises(lib.QuestionChanged):
            qcheck.begin(run, farm, con, self.ns['CFG'], log=quiet)

    def test_failed_attempt(self):
        name = 'qc_scene2'
        path = run / 's' / name
        d = lib.code_task(name, [], 'false', ngpu=0)
        shutil.copytree(d/'inputs', d/'old')
        (d/'work').unlink()
        (d/'work').symlink_to('old')
        write(d/'work/out/qc/qc.json', dict(frames=12, review=0, findings=[]))
        record(d, rc=1)
        self.assertIsNone(evidence.admit(path))
        r = dict(left=[])
        self.assertIsNone(qcact.Scene(scene_ns(run)).report(name, dict(wait=0), r, dict(groups=[])))
        self.assertTrue(r['left'])

    def test_silent_target(self):
        plan = qcsort.planned(dict(shots=[dict(id='S1', frames=24, targets=[dict(part='pillar', window=[5,9])])]))
        f = dict(kind='sound_jump', shot='S1', shot_frames=[5,5])
        qcsort.sort([f],plan)
        self.assertEqual(f['verdict'],'unexplained')

    def test_published_report_changed(self):
        name = 'published'
        d = lib.code_task(name, [], 'true', ngpu=0)
        shutil.copytree(d/'inputs',d/'ok')
        (d/'work').unlink()
        (d/'work').symlink_to('ok')
        qc = d/'work/out/qc/qc.json'
        write(qc,dict(frames=12,review=1,findings=[dict(kind='flash',severity='review')]))
        record(d,qc_files=lib.release.folder(d/'work/out'))
        write(qc,dict(frames=12,review=0,findings=[]))
        s = qcact.Scene(scene_ns(run))
        with self.assertRaises(lib.QuestionChanged):
            s.report(name,dict(wait=0),dict(left=[]),dict(groups=[]))

    def test_slate_tracks_events(self):
        film = module('film')
        film.POOL = self.base
        film.CFG.update(qc_act='act',scene_runs=['entry'])
        path = self.base / 'entry/hand/contracts.json'
        write(path,dict(shots=[dict(id='S1',frames=12)]))
        show = dict(scenes=[{}])
        clips = [dict(id='A.S1',scene='entry')]
        prior = film.slate(show,clips)
        write(path,dict(shots=[dict(id='S1',frames=12,events=[dict(frame=7,what='flash')])]))
        self.assertNotEqual(prior,film.slate(show,clips))
        film.CFG.update(qc_act='off')
        self.assertEqual(film.slate(show,clips),lib.fingerprint([film.source_order(1),clips]))

    def test_seat_budget_after_restart(self):
        original = 'qcj_f_S2_step'
        folder = self.base / 'views'
        folder.mkdir()
        for k in range(1,4):
            (folder / ('%d.png'%k)).touch()
        views = dict(dir=str(folder), fmt='%d.png', a=2,b=2,lo=1,hi=3)
        fs = [dict(kind=k,shot='S2',shot_frames=[2,2],verdict='unexplained',pics=views,**{'class':'content'})
              for k in ['flash','step']]
        write(run/'tasks'/(original+'.json'),dict(name=original))
        try:
            with patch.object(qcact,'picture',return_value=True), patch.object(lib,'judge',return_value=1) as ask, \
                 patch.object(qcact,'wait_done',return_value={}), patch.object(lib,'ballot',return_value=dict(verdict='planned',reason='test')), \
                 patch.dict(lib.C.SUB,{original:dict(hard=1)}):
                qcact.seat(fs,[],{},dict(judge=1,judge_min=1),dict(spent={}), 'f',folder,quiet)
                self.assertEqual([c.args[0] for c in ask.call_args_list],[original])
                self.assertEqual(fs[1]['verdict'],'explained')
        finally:
            (run/'tasks'/(original+'.json')).unlink()

    def test_short_pass(self):
        name = 'short_scan'
        d = lib.code_task(name, [], 'true', ngpu=0)
        shutil.copytree(d/'inputs', d/'ok')
        (d/'work').unlink()
        (d/'work').symlink_to('ok')
        write(d/'work/out/qc/qc.json', dict(frames=1,review=0,findings=[]))
        record(d)
        rec = dict(left=[])
        rows = qcact.Scene(scene_ns(run)).report(name,dict(wait=0),rec,dict(groups=[dict(sid='S1',frames=12)]))
        self.assertIsNone(rows)
        self.assertTrue(rec['left'])

    def test_bad_journal_source(self):
        farm = self.ns['FARM']
        p = farm / 'out/1001.png'
        p.parent.mkdir(parents=True)
        p.write_bytes(png())
        old = evidence.digest(p)
        row = dict(frame=1001, shot='S1', f=1, size=[128,72], blend_sha256='b', sha256=old)
        write(p.with_suffix('.json'), row)
        g = [dict(sid='S1', frames=1, sha256='b')]
        write(farm / 'plan.json', dict(groups=g))
        evidence.farm(p.parent, g, [128,72])
        src = self.base / 'new.png'
        src.write_bytes(p.read_bytes() + b'changed after the journal was written')
        write(src.with_suffix('.json'), dict(row,sha256='a'*64))
        j = self.base / 'qcact/farm/install.json'
        write(j, dict(frames=[dict(id=1001,was=old,sha256='a'*64,png=str(src),json=str(src.with_suffix('.json')))]))
        try:
            self.scene.recover()
        except lib.QuestionChanged:
            pass
        self.assertEqual(evidence.digest(p), old)
        evidence.farm(p.parent, g, [128,72])

    def test_replay_seat(self):
        pics = self.base / 'pictures'
        pics.mkdir()
        b = png()
        for k in range(1,4):
            (pics / ('%d.png' % k)).write_bytes(b)
        f = dict(shot='S1',kind='flash',shot_frames=[2,2],verdict='unexplained',
                 pics=dict(dir=str(pics),fmt='%d.png',a=2,b=2,lo=1,hi=3))
        f['class'] = 'content'
        with patch.object(lib, 'judge', side_effect=lib.QuestionChanged('changed picture')):
            with self.assertRaises(lib.QuestionChanged):
                qcact.seat([f], [], {}, dict(judge=1,judge_min=1), {}, 'f', pics, quiet)

    def test_late_second(self):
        path = run / 'farm'
        cfg = scene_ns(run)
        name = 'late_test'
        write(path / 'plan.json', dict(groups=[dict(sid='S1', frames=12)]))
        write(run / 'hand/contracts.json', dict(shots=[dict(id='S1', frames=12)]))
        d = lib.code_task(name, [], 'true', ngpu=0)
        shutil.copytree(d / 'inputs', d / 'ok')
        (d / 'work').unlink()
        (d / 'work').symlink_to('ok')
        write(d / 'work/out/qc/qc.json', dict(frames=12, review=1, findings=[
            dict(id='Q005', kind='black_frame', files=['1008.png', '1008.png'], severity='review')]))
        record(d)
        read = dict(task=name, more=dict(act=dict(passes=1, again=dict(exchanged=[1012]))))
        with patch.object(qcact, 'TASK2', name):
            result = qcact.Scene(cfg).late(read)
        self.assertIn('late', result['more']['act'])
        late = result['more']['act']['late']
        self.assertEqual(late['report']['task'], name)
        self.assertEqual([x['id'] for x in late['unexplained']], ['Q005'])

    def test_empty_orders(self):
        write(self.base / 'film/qc/qc.json', dict(frames=12, review=0, findings=[]))
        cfg = dict(qc_act='act', qc_judge=0, judge_min=1, scene_runs=['take'])
        ns = dict(RUN=self.base, POOL=root, log=quiet, CFG=cfg, film_timeline=lambda: None)
        report = dict(rc=0, report=str(self.base / 'film/qc/qc.json'))
        result = dict(qc=report, frames=12, parts=[{'clip':'A.S1', 'scene':'take','from':1,'frames':12}])
        r = qcact.film(ns, result, {})['qc_read']
        self.assertEqual(r['state'], 'done', r)
        self.assertFalse((r.get('repair') or {}).get('command'))
        self.assertFalse((self.base / 'repair/rev.json').exists())
        self.assertNotIn('launch.sh', (self.base / 'film/qc/READ.md').read_text())

    def test_whole_freeze(self):
        shot = dict(id='S1',frames=12)
        check = self.base / 'lock/work/out/check'
        (check / 'reel').mkdir(parents=True)
        nums = list(range(1, 13))
        write(check / 'reel.json', dict(frames=nums, every=1))
        names = ['f%04d.jpg' % i for i in nums]
        for name in names:
            (check / 'reel' / name).write_bytes(b'test')
        write(self.ns['HAND'] / 'contracts.json', dict(shots=[shot]))
        cfg = self.ns['CFG']
        def publish(name, files, cmd, **kw):
            d = lib.code_task(name, files, cmd, **kw)
            shutil.copytree(d/'inputs', d/'gen')
            (d/'work').unlink()
            (d/'work').symlink_to('gen')
            write(d / 'work/out/qc_S1/qc.json', dict(frames=12, review=0, findings=[
                dict(id='Q001', kind='still_shot', files=[names[0], names[-1]], severity='info')]))
            record(d)
        scene = qcact.Scene(dict(scene_ns(run), HAND=self.ns['HAND'], CFG=cfg, code_task=publish))
        scene.early([shot], dict(S1=dict(dir=str(check.parent))))
        self.assertIn('still shot', scene.notes.get('S1', ''))

    def test_bound_not_finite(self):
        self.assertTrue(np.isfinite(qcact.settings(dict(qc_act='act', qc_wait_min='inf'))['wait']))


    def test_damaged_ledger_preserved(self):
        book = self.base / 'findings.json'
        original = b'{"items":[{"source": "another"'
        book.write_bytes(original)
        qcact.ledger(self.base, [dict(id='qc:S1:flash', state='left')], log=quiet)
        self.assertEqual(book.read_bytes(), original)

    def test_timecode(self):
        self.assertEqual(qcact.timecode(1440), '1:00.0')
        self.assertEqual(qcact.timecode(1441), '1:00.0')

    def test_rollback_interruption(self):
        farm = self.ns['FARM']
        a = farm/'qc-before/1001.png'
        a.parent.mkdir(parents=True)
        a.write_bytes(png())
        g = [dict(sid='S1',frames=1,sha256='b')]
        old = dict(frame=1001, shot='S1', f=1, size=[128,72], blend_sha256='b', sha256=evidence.digest(a))
        write(a.with_suffix('.json'),old)
        write(farm/'plan.json',dict(groups=g))
        b = self.base/'replacement.png'
        b.write_bytes(subprocess.check_output([ff,'-loglevel','error','-f','lavfi','-i','testsrc2=s=128x72',
                                              '-frames:v','1','-threads','1','-c:v','png','-f','image2pipe','-']))
        new = dict(old,sha256=evidence.digest(b),qc_again=True)
        write(b.with_suffix('.json'),new)
        p = farm/'out/1001.png'
        write(p.with_suffix('.json'),new)
        shutil.copyfile(a,p)  # killed after restoring the old PNG, before restoring its receipt
        j = self.base/'qcact/farm/install.json'
        write(j,dict(rollback='farm refused exchange',frames=[dict(id=1001,was=old['sha256'],sha256=new['sha256'],
                                                                   png=str(b),json=str(b.with_suffix('.json')))]))
        self.ns.update(farm_evidence=lambda rows:evidence.farm(p.parent,rows,[128,72]))
        self.scene.recover()
        self.assertEqual(evidence.digest(p),old['sha256'])
        self.assertFalse(j.exists())
        evidence.farm(p.parent,g,[128,72])

    def test_off_ignores_journal(self):
        j = self.base/'qcact/farm/install.json'
        write(j,dict(frames=[]))
        for cfg in [dict(qc_act='off'),dict(qc=False,qc_act='act')]:
            self.ns['CFG'] = cfg
            self.scene.recover()
            self.assertTrue(j.is_file())

    def test_owner_rejection(self):
        from types import SimpleNamespace
        def reject(*a,**kw):
            raise ValueError('reject')
        f = dict(kind='flash',shot='S1',shot_frames=[5,5])
        row = qcact.item('qc',f,'report','open','qcact','unknown','a')
        with patch.dict(sys.modules,closure=SimpleNamespace(add=reject)):
            qcact.ledger(self.base,[row],log=quiet)
        self.assertFalse((self.base/'findings.json').exists())

    def test_edge(self):
        # Run only the ndarray comparator, with a supplied previous image.
        import ast
        path = tree/'kit/qc/again.py'
        node = next(f for f in ast.parse(path.read_text()).body if isinstance(f,ast.FunctionDef) and f.name=='against')
        a=np.zeros((768,1366,3),dtype=np.float32)
        n=dict(pixels=lambda p:np.zeros_like(a),np=np)
        exec(compile(ast.Module([node],type_ignores=[]),str(path),'exec'),n)
        a[:,-1]=1
        self.assertGreater(n['against'](a,None)['tile'],qcact.SAME_TILE)

    def test_reserved(self):
        cfg = dict(scene_runs=['rev'])
        ns = dict(RUN=self.base,POOL=root,log=quiet,CFG=cfg)
        f = dict(id='Q001',kind='flash',shot='A.S1',scene='A',run='rev',shot_frames=[1,1])
        with self.assertRaises(ValueError):
            qcact.repair_orders(ns,[f],{},[dict(clip='A.S1',scene='rev',frames=24)])

    def test_solo_redo(self):
        root = self.base
        (root / 'q').mkdir()
        (root / 'stop.flag').touch()
        write(root / 'stage/1-solo.json', dict(_end=1))
        write(root / 'stage/6-farm.json', dict(_end=2))
        write(root / 'stage/6b-qc.json', dict(_end=3))
        write(root / 'sched.json', dict(script='sched.py'))
        write(root / 'config.json', dict(mode='solo', qc_act='act'))
        lib.release.pin(root, dict(mode='solo', qc_act='act'))
        p = subprocess.run([sys.executable, str(tree/'redo.py'),str(root),'--from','6-farm','--dry'],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)

    def test_changed_pixels_after_success(self):
        name = 'pixels_test'
        farm = self.base/'farm'
        con = self.base/'hand/contracts.json'
        write(con, dict(shots=[]))
        write(farm/'plan.json', dict(groups=[dict(sid='S1',frames=1,sha256='locked')]))
        p = farm / 'out/1001.png'
        p.parent.mkdir()
        p.write_bytes(png())
        def run_check():
            write(p.with_suffix('.json'), dict(frame=1001, f=1, shot='S1', blend_sha256='locked', size=[128,72],
                                               sha256=evidence.digest(p)))
            evidence.farm(p.parent, lib.read_json(farm/'plan.json')['groups'], [128,72])
            return qcheck.begin(run, farm, con, self.ns['CFG'], log=quiet, name=name)
        self.assertEqual(run_check(), name)
        d = run/'s'/name
        shutil.copytree(d/'inputs', d/'ok')
        (d/'work').unlink()
        (d/'work').symlink_to('ok')
        write(d / 'ok/out/qc/qc.json', dict(frames=1, findings=[]))
        record(d)
        self.assertTrue(evidence.admit(d))
        p.write_bytes(subprocess.check_output([ff,'-loglevel','error','-f','lavfi','-i','testsrc2=s=128x72',
                                               '-frames:v','1','-threads','1','-c:v','png','-f','image2pipe','-']))
        with self.assertRaises(lib.QuestionChanged):
            run_check()

    def test_picked_neighbours(self):
        name = 'partial'
        p = self.ns['FARM']/'out'
        p.mkdir(parents=True)
        for i in (1001,1006,1012):
            (p/('%d.png'%i)).touch()
        d = lib.code_task(name, [], 'true', ngpu=0)
        shutil.copytree(d/'inputs', d/'answer')
        (d/'work').unlink()
        (d/'work').symlink_to('answer')
        write(d/'work/out/qc/qc.json',dict(frames=3,review=1,findings=[
            dict(kind='flash',severity='review',files=['1006.png','1006.png'])]))
        record(d)
        scene = qcact.Scene(dict(scene_ns(run), FARM=self.ns['FARM']))
        plan = dict(groups=[dict(sid='S1',frames=3,length=12,pick=[1,6,12])])
        found, = scene.report(name,dict(wait=0),dict(left=[]),plan)
        pics = found['pics']
        self.assertEqual([qcact._beside(pics,1006,k) for k in (-1,1)], [1001,1012])

    def test_changed_jpeg(self):
        folder = self.base/'shot/work/out/check'
        (folder/'reel').mkdir(parents=True)
        write(folder/'reel.json',dict(frames=list(range(1,9)), every=1))
        for n in range(1,9):
            (folder/'reel'/('f%04d.jpg'%n)).write_bytes(b'first')
        s = qcact.Scene(dict(scene_ns(run), code_task=lib.code_task))
        s.CFG.update(qc_early_wait_min=0)
        hand = [dict(id='S1',frames=8)]
        chosen = dict(S1=dict(dir=str(folder.parent)))
        with patch.object(qcact,'EARLY_TASK','jpeg_test'):
            s.early(hand,chosen)
            self.assertTrue((run/'tasks/jpeg_test.json').exists())
            (folder/'reel/f0002.jpg').write_bytes(b'new image')
            with self.assertRaises(lib.QuestionChanged):
                s.early(hand,chosen)

    def test_saturated_cluster(self):
        stats = dict(equal=False,mean=.0012,max=255.0,tile=.7083)
        self.assertFalse(qcact.same_picture(dict(sha256='new', against=stats),dict(sha256='old')))

    def test_order_locations(self):
        cfg = dict(qc_act='act', qc_judge=0, judge_min=1, scene_runs=['entry'])
        ns = dict(RUN=self.base, POOL=root, log=quiet, CFG=cfg)
        parts = [dict(clip='A.S1', scene='entry', frames=900)]
        fs = [dict(id='Q%03d'%k,kind='flash',shot='A.S1',scene='A',run='entry',shot_frames=[k*12,k*12],
                   why='there is a bright patch near the upper right, 32 codes brighter than the frame before and after')
              for k in range(1,69)]
        result = qcact.repair_orders(ns,fs,{},parts)
        note = lib.read_json(Path(result['revision']))['scenes'][0]['notes']['S1']['note']
        self.assertLessEqual(len(note),6000)
        for f in fs:
            self.assertIn('frame %d:'%f['shot_frames'][0], note)

    def test_order_failed(self):
        write(self.base / 'film/qc/qc.json', dict(frames=12, review=1, findings=[
            dict(id='Q001',kind='flash',severity='review',frames=[6,6])]))
        cfg = dict(qc_act='act', qc_judge=0, judge_min=1, scene_runs=['entry'])
        ns = dict(RUN=self.base, POOL=root, log=quiet, CFG=cfg, film_timeline=lambda:None)
        report = dict(rc=0, report=str(self.base / 'film/qc/qc.json'))
        result = dict(qc=report, frames=12, parts=[{'clip':'A.S1', 'scene':'entry','from':1,'frames':12}])
        with patch.object(qcact, 'repair_orders', side_effect=OSError('disk full')):
            read = qcact.film(ns,result,{})['qc_read']
        self.assertEqual(read['state'], 'left')
        self.assertFalse(any(x['state']=='repair' for x in lib.read_json(self.base/'findings.json')['items']))

    def test_missing_task(self):
        s = qcact.Scene(dict(self.ns,stage=lambda name,fn:fn()))
        result = s.farm()
        self.assertIn('more', result)
        act = result['more']['act']
        self.assertEqual(act['state'], 'left')
        self.assertIn('no task',act['left'][0]['why'])


if __name__ == '__main__':
    unittest.main(argv=['qcact_review'], verbosity=2)
