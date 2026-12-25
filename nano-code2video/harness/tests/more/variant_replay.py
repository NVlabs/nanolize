# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A variant at the places where one goes wrong quietly: a folder half made, a queue half written, a request that
arrives while the variant ends, a scheduler started again over files that are no longer what it left, a scene that
was changed or taken back, a build that failed inside and saved a file all the same, a request that could never be
made. No worker and no node: the functions of variant.py are called with stand-in files. (Started from the tests of
the review of the first version; each case fails on that version.)

  publication     a folder is there whole and pinned, or not at all
  live_claim      a queue that was being written is never seen by a worker, and no frame is ever in two chunks
  beside_wake     a side by side asked for at the end of a variant is not left behind an end mark
  width           two widths of one side by side are two films
  new_parent      a variant of a film that was made again is not handed out as that film's: refused, `stale`
  changed_seed, changed_blend, farm_cache, delivery_cache
                  a scheduler started again waits (blocked.json) when the scene's files, a frame or a master are not
                  what they were, before any task is handed out or anything is encoded
  failed_shot, flat
                  a lock whose shot module failed, a view whose check frame is one tone: not admitted
  lost_data_rule  a shot built again whose lock did not pass a rule on the scene's data that the film's lock passed
  bad_frames      two GPUs refuse the same frame: the farm closes and the variant stops; one does not stop it
  cost            every frame with a receipt is counted, also one whose worker wrote no line
  clean_data, bad_data, data_pin, mixed, default_does_not_waive_equality
                  the data of a scene: compared for real, against the chosen version, in an empty folder
  options, job, beside_plan, failed_request, retry, view_clock, dependency, revision, graphic, prioritize_config, env
                  what is refused before anything is made, and what the status says
  zz_redo         redo.py takes the variants away with the farm and the film they were made from"""
import inspect
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *  # noqa: E402,F401,F403
import evidence, fq, release, variant as V  # noqa: E402


def _no_exit(code=0):
    """A scheduler that finds its run is not its own leaves at once (lib.guard: os._exit(0)); here that would end
    the tests with the code of a pass."""
    raise AssertionError('the scheduler gave its run up (os._exit %s)' % code)


os._exit = _no_exit

s = module()
scene(s)
con = lib.read_json(s.HAND / 'contracts.json')
con['settings'] = dict(lamp=['on', 'off'], wind=dict(default=0, data=True))
for dest in (s.HAND, s.SET):
    write(dest / 'contracts.json', con)
lock = s.lock('S1a', 'S1', [deliver(s)], 'wide')
seed = lock / 'inputs/out'
shutil.copytree(lock / 'inputs', lock / 'attempt')
(lock / 'work').unlink()
(lock / 'work').symlink_to('attempt')
blend = lock / 'work/out/scene_s1.blend'
blend.write_bytes(b'loft' * 400)
(run / 'farm/out').mkdir(parents=True)
(run / 'film/seq').mkdir(parents=True)
for k in range(1, 10):                              # the film as it was cut: what a side by side stands beside
    (run / 'film/seq' / ('%06d.png' % k)).write_bytes(b'picture %d' % k)
group = dict(sid='S1', blend=str(blend), frames=9, length=9, sha256=V.digest(blend), version='S1a')
write(run / 'farm/plan.json', dict(groups=[group]))
mesh = V.parse(['--view', 'mesh'])[0]
dry = V.parse(['--set', 'lamp=off'])[0]
MADE = dict(files=dict(S1=dict(blend=str(blend), task='mk_S1', sha256=group['sha256'], frame_s=1)))


class Interrupted(BaseException):
    pass


def waits(v):
    """The marker of a variant that stopped to wait, as a text; '' when it does not wait (or failed instead)."""
    rec = V.read(Path(v) / 'blocked.json') or {}
    return '' if (Path(v) / 'failed.flag').exists() else '%s %s' % (rec.get('kind') or '', rec.get('reason') or '')


def farm_stage(v, p, conf=None):
    """stage_farm as this tree has it (the first version took no config)."""
    args = (lib, v, p, MADE, conf or {})
    return V.stage_farm(*args[:len(inspect.signature(V.stage_farm).parameters)])


class Variant(TestCase):
    def new(self, ask=mesh):
        return V.create(run, self._testMethodName, ask)

    def start(self, v):
        with patch.object(lib, '_beat', lambda: None):
            lib.init(v, None)

    def test_publication(self):
        with patch.object(release, 'pin', side_effect=Interrupted):
            self.assertRaises(Interrupted, self.new)
        self.assertEqual([p.name for p in (run / 'variants').iterdir() if 'test_publication' in p.name], [])
        v, _, _ = self.new()
        release.verify(v)

    def test_live_claim(self):
        v, plan, _ = self.new()
        farm = v / 'farm'
        real = Path.write_text

        def interrupt(path, *a, **kw):
            if path == farm / 'ready':
                raise Interrupted
            return real(path, *a, **kw)

        with patch.object(Path, 'write_text', interrupt):
            self.assertRaises(Interrupted, V.farm_queue, v, plan, MADE)
        (farm / 'workers/a.hb').touch()
        first = fq.Queue(farm, 'a').claim() if (farm / 'open').exists() else None
        V.farm_queue(v, plan, MADE)
        second = fq.Queue(farm, 'b').claim()
        frames = [f for c in (first, second) if c for f in c.frames]
        self.assertEqual(sorted(frames), list(range(1001, 1010)))
        V.farm_queue(v, plan, MADE)                 # and a third start adds nothing
        self.assertIsNone(fq.Queue(farm, 'c').claim())

    def test_beside_wake(self):
        v, _, _ = self.new()
        (v / 'stop.flag').touch()
        ask = V.parse(['--beside', 'film'])[0]
        real = Path.unlink

        def interrupt(p, *a, **kw):
            if p == v / 'stop.flag':
                raise Interrupted
            return real(p, *a, **kw)

        with patch.object(Path, 'unlink', interrupt):
            self.assertRaises(Interrupted, self.new, ask)
        self.assertEqual(V.left(v)['state'], 'to be made')      # the mark is there and the side by side is not: not done
        self.new(ask)
        self.assertFalse((v / 'stop.flag').exists())

    def test_width(self):
        v, _, _ = self.new(V.parse(['--view', 'mesh', '--beside', 'film'])[0])
        self.new(V.parse(['--beside', 'film', '--beside-width', '128'])[0])
        names = V.left(v)['beside_to_make']
        self.assertEqual(len(set(names)), 2, names)
        self.assertRaises(V.Refuse, V.parse, ['--beside', 'film', '--beside-width', '127'])

    def test_new_parent(self):
        v, _, _ = self.new()
        (v / 'stop.flag').touch()
        write(run / 'farm/plan.json', dict(groups=[dict(group, version='S1b')]))
        try:
            self.assertRaises(V.Refuse, self.new)
            self.assertTrue(V.left(v)['state'].startswith('stale'), V.left(v)['state'])
            self.assertEqual(V.main([str(run), v.name, '--view', 'mesh', '--pool', str(root)]), 2)
        finally:
            write(run / 'farm/plan.json', dict(groups=[group]))
        self.assertEqual(self.new()[2], 'as it was')

    def held(self, v, word):
        """Start the scheduler: it must hand out nothing, encode nothing, and wait with `word` in its reason."""
        with patch.object(lib, '_beat', lambda: None), patch.object(V, 'stage_make', side_effect=AssertionError('dispatched')) as make, \
                patch.object(V, 'stage_film', side_effect=AssertionError('encoded')) as film:
            V.host(v, None)
            make.assert_not_called()
            film.assert_not_called()
        self.assertIn('QuestionChanged', waits(v))
        self.assertIn(word, waits(v))
        self.assertTrue(V.left(v)['state'].startswith(('waiting', 'stale', 'broken')), V.left(v)['state'])

    def test_changed_seed(self):
        v, p, _ = self.new(dry)
        if hasattr(V, 'sources_still'):
            V.sources_still(lib, p)                 # as it was handed out: nothing to say
        source = seed / 'build.py'
        original = source.read_bytes()
        try:
            source.write_bytes(original + b'# different build')
            self.held(v, 'lock_S1a')
        finally:
            source.write_bytes(original)

    def test_changed_blend(self):
        v, p, _ = self.new(dry)
        original = blend.read_bytes()
        try:
            blend.write_bytes(original + b'x')
            self.held(v, 'S1')
        finally:
            blend.write_bytes(original)

    def test_proof(self):
        v, _, _ = self.new()
        write(v / 'samecam.json', dict(same=False))
        before = release.proof_files(v)
        write(v / 'samecam.json', dict(same=True))
        self.assertNotEqual(before, release.proof_files(v))

    def test_retry(self):
        v, _, _ = self.new()
        for suffix, rc in [('', 1), ('r1', 0)]:
            file = 'mk_S1' + suffix + '.json'
            write(v / 'tasks' / file, dict(cmd='make'))
            write(v / 'q/done' / file, dict(rc=rc, lost=bool(rc)))
        self.assertEqual(V.left(v)['tasks']['mk_S1'], 'done')

    def test_flat(self):
        v, p, _ = self.new()
        row, = p['shots']
        rep = dict(source_sha256=group['sha256'], blend_sha256=group['sha256'],
                   spec=row['make'][0]['spec'], camera=dict(same=True, frames=9), errors=[], originals_left=[],
                   resolution=p['resolution'], materials={}, accent=[], near=1, far=4, line_px=.1,
                   compositor='off', motion_blur=False, dof=False, samples=1,
                   check=[dict(mean=.13, std=0., frame=1)])
        write(v / (blend.name + '.json'), rep)
        shutil.copyfile(blend, v / blend.name)

        def check(lib, jobs, verify):
            verify('mk_S1', v)
            raise AssertionError('accepted a flat frame')

        with patch.object(V, 'tasks_done', check):
            self.assertRaisesRegex(ValueError, 'one tone', V.stage_make, lib, v, p, tree / 'kit')

    def test_bad_frames(self):
        v, p, _ = self.new()
        self.start(v)
        farm = v / 'farm'
        write(farm / 'bad/node1-gpu0-11.json', dict(frame=1004, reason='flat (std 0.00000)', wid='a'))
        with patch.object(V.time, 'sleep', side_effect=Interrupted):
            self.assertRaises(Interrupted, farm_stage, v, p)        # one GPU: it may be the GPU's fault, the farm goes on
            self.assertFalse((farm / 'closed').exists())
            write(farm / 'bad/node2-gpu3-12.json', dict(frame=1004, reason='flat (std 0.00000)', wid='b'))
            self.assertRaisesRegex(RuntimeError, 'frame 4 of S1 was refused by 2 GPUs', farm_stage, v, p)
        self.assertTrue((farm / 'closed').exists())

    def test_cost(self):
        v, p, _ = self.new()
        self.start(v)
        farm = v / 'farm'
        rows = []
        for f in range(1, 10):                      # nine receipts; the worker of the last frame was stopped before its line
            write(farm / 'out' / ('%04d.json' % (1000 + f)), dict(frame=1000 + f, shot='S1', f=f, render_s=2.0))
            if f < 9:
                rows.append(dict(kind='frame', frame=1000 + f, shot='S1', f=f, render_s=2.0, load_s=0.5, total_s=2.5, published=True))
        rows.append(dict(kind='frame', frame=1003, shot='S1', f=3, render_s=1.0, load_s=3.0, published=False))     # a copy that lost
        (farm / 'records/w.jsonl').write_text('\n'.join(json.dumps(r) for r in rows) + '\n')
        with patch.object(evidence, 'farm', return_value='proof'):
            res = farm_stage(v, p)
        per = res['seconds_per_frame']['S1']
        self.assertEqual((per['frames'], per['render_s']), (9, 2.0), per)
        self.assertEqual((per['with_loading_s'], per['frames_with_loading_time'], res['frames_without_record']), (2.5, 8, 1), res)
        self.assertAlmostEqual(res['gpu_hours'], round((8 * 2.5 + 4.0 + 2.0) / 3600, 3))

    def test_clean_data(self):
        data = seed / 'data'
        data.mkdir()
        prog = seed / 'simulate.py'
        prog.write_text('pass')
        try:
            for filename in V.DATA_FILES:
                (data / filename).write_text('old')
            write(data / 'META.json', dict(program='simulate.py'))
            task = V.resolve(run, 'fresh', dry)['shots'][0]['make'][0]
            prefix = task['cmd'].split(' && cd ~/work && blender')[0]
            self.assertIn('cd again', prefix)
            d = root / 'home'
            shutil.copytree(seed, d / 'work/out')
            (d / 'blender').symlink_to(Path.home() / 'blender')
            subprocess.run(['bash', '-c', prefix], env=dict(os.environ, HOME=str(d)), check=True)
            for filename in V.DATA_FILES:           # a program that writes nothing leaves nothing to compare with
                self.assertFalse((d / 'work/again/out/data' / filename).exists())
                self.assertTrue((d / 'work/out/data' / filename).is_file())
        finally:
            shutil.rmtree(data)
            prog.unlink()

    def test_revision(self):
        p = run / 'stage/5-revise.json'
        write(p, dict(shots=dict(S1=dict(protect=['aperture']))))
        try:
            self.assertIn('aperture', V.source(run)['shots'][0]['protect'])
        finally:
            p.unlink()

    def test_bad_data(self):
        data = seed / 'data'
        data.mkdir()
        (seed / 'simulate.py').write_text('pass\n')
        try:
            write(data / 'META.json', dict(program='simulate.py'))
            self.assertRaises(V.Refuse, V.resolve, run, 'missing', dry)
            (data / 'META.json').write_text('{')
            self.assertRaises(V.Refuse, V.resolve, run, 'broken', dry)
        finally:
            shutil.rmtree(data)
            (seed / 'simulate.py').unlink()

    def test_default_does_not_waive_equality(self):
        p = V.resolve(run, 'mixed', V.parse(['--set', 'lamp=off', '--set', 'wind=0'])[0])
        self.assertFalse(p['settings']['data'])

    def test_prioritize_config(self):
        path = root / 'many.json'
        write(path, dict(settings={'k%d' % i: False for i in range(12)}))
        cc, note = {}, {}
        V.settings_contract(path, cc, note, {'requested': True})
        block, errors = V.kit_settings().norm(cc['settings'])
        self.assertIn('requested', block)
        self.assertEqual(errors, [])
        self.assertIn('k11', note['settings'])      # and the declaration that did not fit is named

    def test_env(self):
        ks = V.kit_settings()
        block = ks.norm(dict(level=1.0))[0]
        for v in ('[2]', 'null', '{}', '1e400'):
            with self.subTest(v=v):
                self.assertRaises(ValueError, ks.chosen, block, env='{"level":' + v + '}')

    def test_options(self):
        for args in (['--res', '0', '0'], ['--res', '144', '81'], ['--blur', 'of'], ['--style', 'oil'], ['--shots', ','], ['--look', 'grey']):
            with self.subTest(args=args), self.assertRaises(V.Refuse):
                V.resolve(run, 'bad', V.parse(['--view', 'mesh'] + args)[0])
        for args in (['--style', 'solid'], ['--frames', '2:4'], ['--res', '128', '72']):      # they say how a variant is made: not alone
            with self.subTest(args=args), self.assertRaises(V.Refuse):
                V.parse(['--beside', 'film'] + args)
        clipped = V.resolve(run, 'long', V.parse(['--view', 'mesh', '--frames', '5:400'])[0])
        self.assertEqual(clipped['frames'], 5)
        self.assertTrue(any('ends after the film' in w for w in clipped['warnings']), clipped['warnings'])

    def test_graphic(self):
        hand = run / 'hand/contracts.json'
        self.assertEqual(V.settings_note('GRAPHIC.md', hand, dict(solo_role='GRAPHIC.md')), '')
        self.assertIn('settings.get', V.settings_note('GRAPHIC.md', hand, dict(solo_role='GRAPHIC.md', settings=dict(lamp=True))))

    def test_dependency(self):
        other, _, _ = self.new()
        self.assertRaises(V.Refuse, V.create, run, 'early0', V.parse(['--view', 'mesh', '--beside', 'nobody'])[0])
        self.assertFalse((run / 'variants/early0').exists())
        # one that is on its way may be named: the side by side waits for its film; one that failed may not
        v, _, _ = V.create(run, 'early1', V.parse(['--view', 'mesh', '--beside', other.name])[0])
        self.assertEqual(V.left(v)['beside_to_make'], ['beside_%s_pair.mp4' % other.name])
        (other / 'failed.flag').write_text('no')
        self.assertRaises(V.Refuse, V.create, run, 'early2', V.parse(['--view', 'mesh', '--beside', other.name])[0])

    def test_beside_plan(self):
        v, _, _ = self.new()
        self.assertEqual(V.main([str(run), v.name, '--plan', '--beside', 'nonexistent']), 2)

    def test_view_clock(self):
        v, p, _ = self.new()
        self.start(v)
        with patch.object(lib, 'wait', side_effect=Interrupted):
            self.assertRaises(Interrupted, V.stage_make, lib, v, p, tree / 'kit')
        task = V.read(v / 'tasks/mk_S1.json')
        self.assertEqual(task.get('clock'), 'start')        # its minutes count from the moment a node starts it
        self.assertEqual(task.get('minutes'), 26)           # 25 and one for every forty frames the camera is read at

    def test_job(self):
        v, _, _ = self.new()
        for options in (dict(kind='cpu', gpu=True), dict(kind='gpu4', minutes=5), dict(kind='gpu4', minutes=30, longest=26.0)):
            with self.subTest(options=options):
                self.assertRaises(V.Refuse, V.job, v, **options)
        self.assertIn('-t', V.job(v, kind='cpu', gpu=False))
        self.assertIn('-t', V.job(v, kind='gpu4', minutes=40, longest=26.0))
        self.assertEqual(V.left(v)['longest_task_min'], 26.0)

    def test_failed_request(self):
        v, _, _ = self.new()
        (v / 'failed.flag').write_text('failed shot')
        self.assertNotEqual(V.main([str(run), v.name, '--view', 'mesh', '--pool', str(root)]), 0)

    def test_data_pin(self):
        data = seed / 'data'
        data.mkdir()
        prog = seed / 'simulate.py'
        prog.write_text('pass')
        contract, stage = run / 'hand/contracts.json', run / 'stage/2-build.json'
        old = contract.read_bytes()
        try:
            write(contract, dict(con, data=dict(program='simulate.py')))
            for filename in V.DATA_FILES:
                (data / filename).write_text('old')
            write(data / 'META.json', dict(program='simulate.py'))
            pin = {str(path.relative_to(seed)): V.digest(path) for path in [*data.iterdir(), prog]}
            write(stage, dict(data=dict(pin=pin)))
            plan = V.resolve(run, 'pinned', dry)
            self.assertTrue(plan['shots'][0]['make'][0]['data']['film'])
            prog.write_text('print(1)')
            self.assertRaises(V.Refuse, V.resolve, run, 'other', dry)
        finally:
            contract.write_bytes(old)
            stage.unlink(missing_ok=True)
            shutil.rmtree(data)
            prog.unlink()

    def test_mixed(self):
        data = seed / 'data'
        data.mkdir()
        prog = seed / 'simulate.py'
        prog.write_text('pass')
        try:
            for filename in V.DATA_FILES:
                (data / filename).write_text('old')
            write(data / 'META.json', dict(program='simulate.py'))
            combo = V.parse(['--set', 'wind=1', '--set', 'lamp=off'])[0]
            self.assertRaises(V.Refuse, V.resolve, run, 'two', combo)
        finally:
            shutil.rmtree(data)
            prog.unlink()

    def test_failed_shot(self):
        v, p, _ = self.new(dry)
        out = v / 'sample'
        (out / 'check').mkdir(parents=True)
        (out / 'preview').mkdir()
        shutil.copyfile(blend, out / blend.name)
        (out / 'shot_s1.py').write_text('def apply(): raise ValueError()')
        write(out / 'preview/build_report.json', dict(base=dict(ok=True), shot=dict(ok=False, error='lost projected lighting'),
                                                      shots=[dict(id='S1', ok=True)], settings=dict(values=dict(lamp='off'))))
        write(out / 'check/check.json', dict(shot='S1', errors=[], rules=dict(not_black=True), blend_sha256=group['sha256']))
        write(out / 'samecam.json', dict(same=True, groups=['camera'], frames=9, paths=[], tolerance=1e-6, against_sha256=group['sha256']))

        def check(lib, jobs, verify):
            verify('mk_S1', out)
            raise AssertionError('accepted a failed shot')

        with patch.object(V, 'tasks_done', check):
            self.assertRaisesRegex(ValueError, 'module is missing or failed: lost projected lighting', V.stage_make, lib, v, p, tree / 'kit')

    def test_lost_data_rule(self):
        # The film's shot was held to the scene's data by its lock. The same shot built with another value, whose lock
        # did not judge that rule or has it no more, is not admitted; a rule the film's lock did not pass is not asked.
        out = Path(tempfile.mkdtemp()) / 'out'
        (out / 'check').mkdir(parents=True)
        (out / 'preview').mkdir()
        cam = dict(name='CAM', lens=35.0)
        write(out / 'preview/build_report.json', dict(base=dict(ok=True), shots=[dict(id='S1', ok=True, camera=cam)], saved='scene_s1.blend'))
        rules = {k: True for k in V.TECHNICAL}
        film = dict(rules, data_match_ok=True, data_sampling_ok=True, data_noise_ok=None)

        def judged(was, **more):
            write(out / 'check/check.json', dict(shot='S1', errors=[], rules=dict(rules, **more), as_delivered=dict(camera=cam), timing=dict(est_frame_s=2.0)))
            return V.lock_ok(evidence, out, 'S1', False, was)

        judged(film, data_match_ok=True, data_sampling_ok=True)             # as the film's: admitted
        judged(None)                                                        # a scene without data: nothing more is asked
        for more in (dict(data_sampling_ok=True), dict(data_match_ok=None, data_sampling_ok=True), dict(data_match_ok=True, data_sampling_ok=None)):
            with self.subTest(more=more):
                self.assertRaisesRegex(ValueError, 'not held to the scene\'s data', judged, film, **more)
        self.assertRaisesRegex(ValueError, 'the lock failed data_match_ok', judged, film, data_match_ok=False, data_sampling_ok=True)

    def test_farm_cache(self):
        v, p, _ = self.new()
        groups = V.farm_queue(v, p, MADE)
        write(v / 'stage/1-make.json', MADE)
        write(v / 'stage/2-farm.json', dict(groups=groups, evidence='previous'))
        # A recorded farm stage over frames that are gone: the encoder must never see them.
        self.held(v, '1001')

    def test_delivery_cache(self):
        ask = V.parse(['--view', 'mesh', '--beside', 'film', '--layout', 'wipe'])[0]
        v, p, _ = self.new(ask)
        files = {}
        for name, _, _ in p['films']:
            (v / name).write_bytes(b'encoded film')
            files[name] = dict(rc=0, sha256=V.digest(v / name))
        track, wipe = v / 'film/sound.wav', v / 'beside_film_wipe.mp4'
        track.write_bytes(b'track')
        wipe.write_bytes(b'comparison')
        order = [k for k, _ in V.film_order(p)]
        write(v / 'film/frames.json', order)
        write(v / 'stage/3-film.json', dict(files=files, sound=dict(sha256=V.digest(track))))
        side = dict(file=wipe.name, rc=0, sha256=V.digest(wipe))
        if hasattr(V, 'pictures_id'):               # what the side by side was made with, as stage_beside records it
            side.update(film_frames=order, other_id=V.pictures_id([run / 'film/seq' / ('%06d.png' % k) for k in order]))
        write(v / 'stage/4-beside-film-wipe.json', side)
        (v / 'stop.flag').touch()
        self.assertEqual(V.left(v)['state'], 'done')
        for path in (track, wipe, v / next(iter(files))):
            original = path.read_bytes()
            with self.subTest(path=path.name):
                try:
                    path.write_bytes(bytes(len(original)))
                    self.assertIn(path.name, V.left(v)['state'])
                finally:
                    path.write_bytes(original)
        cut = run / 'film/seq/000003.png'           # the film was cut again: the side by side is of the cut before
        original = cut.read_bytes()
        try:
            cut.write_bytes(b'another picture, longer')
            self.assertIn('the pictures of the film', V.left(v)['state'])
        finally:
            cut.write_bytes(original)
            os.utime(cut, ns=(1, 1))
        side.update(other_id=V.pictures_id([run / 'film/seq' / ('%06d.png' % k) for k in order]))
        write(v / 'stage/4-beside-film-wipe.json', side)
        name = next(iter(files))
        (v / name).unlink()
        self.new(V.parse(['--beside', 'film', '--layout', 'pair'])[0])
        self.held(v, name)

    def test_zz_redo(self):
        v, _, _ = self.new()
        (v / 'stop.flag').touch()
        write(run / 'stage/5-fix.json', dict(_end=time.time(), shots={}))
        (run / 'stop.flag').touch()
        p = subprocess.run([sys.executable, str(tree / 'redo.py'), str(run), '--from', '6-farm'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertFalse((run / 'variants').exists(), p.stdout)
        kept = list(run.glob('redo-*/variants/%s/plan.json' % v.name))
        self.assertEqual(len(kept), 1, p.stdout)


if __name__ == '__main__':
    main(argv=[sys.argv[0]], verbosity=2)
