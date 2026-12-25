# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Boundary cases for proof, one per finding of the reviews of 035aea5 (each fails there): a report must not read clean
on the wrong motion, the wrong bytes, another generation or a program that failed.

    python proof_regressions.py TREE        exit 0 = pass        (numpy, ffmpeg; no Blender, no GPU)

The reader tested here is the kit's own (telemetry.Data), which is what reads a data folder where the kit has no
channels module; nothing here is about any film."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

tree = Path(sys.argv.pop(1)).resolve()
sys.path[:0] = [str(tree), str(tree / 'kit')]
import c2vtree  # noqa: E402,F401
import proofs as p
import proofrun
import telemetry as tm


class Checks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def data(self, name='data', rate=480, t0=0.):
        d = self.root / name
        d.mkdir(parents=True)
        np.savez(d / 'channels.npz', rate=float(rate), t0=t0, c_x=np.arange(960, dtype=float))
        (d / 'events.jsonl').write_text('')
        (d / 'META.json').write_text(json.dumps(dict(program='simulate.py', provisional=False, rate=float(rate), t0=t0, steps=960,
                                                     covers=[t0, t0 + 959 / rate], seconds=960 / rate, fps=24, events=0,
                                                     channels=dict(x=dict(shape=[960], unit='', what='a count')))))
        return d

    def test_clock(self):
        d = self.data()
        self.assertTrue(p._same_data(d, self.data('copy'))[0])
        for changed in (self.data('rate', 240), self.data('start', t0=-1)):
            self.assertFalse(p._same_data(d, changed)[0])

    def test_files_beside_the_channels(self):
        # a second subject: a hoist whose program keeps a table of its rope beside the channels
        a, b = self.data('again'), self.data('film')
        for d, metres in ((a, 4.2), (b, 4.2)):
            (d / 'hoist_rope.json').write_text(json.dumps(dict(metres=metres)))
        (b / 'NOTES.md').write_text('what the author wrote\n')                     # the data lane's, not the program's
        (a / 'debug.txt').write_text('a file of another name is not of the version: the lane does not carry it\n')
        self.assertTrue(p._same_data(a, b)[0] and p._same_data(a, b, ('data/channels.npz', 'data/hoist_rope.json'))[0])
        (b / 'shot_left.json').write_text('{}')                                         # what a shot's build left in the film's folder
        self.assertFalse(p._same_data(a, b)[0])
        self.assertTrue(p._same_data(a, b, ('data/channels.npz', 'data/hoist_rope.json'))[0], 'not of the pinned version: not held against it')
        self.assertFalse(p._same_data(a, b, ('data/hoist_rope.json', 'data/shot_left.json'))[0], 'pinned, and the program does not give it')
        (b / 'hoist_rope.json').write_text(json.dumps(dict(metres=6.3)))
        same, rows = p._same_data(a, b, ('data/channels.npz', 'data/hoist_rope.json'))
        self.assertFalse(same)
        self.assertEqual([r['channel'] for r in rows if not r['same']], ['hoist_rope.json'])
        (b / 'hoist_rope.json').unlink()
        self.assertFalse(p._same_data(a, b, ('data/channels.npz',))[0], 'the program gives a file the film does not have')

    def test_working_rate(self):
        prog = self.root / 'simulate.py'
        prog.write_text('import numpy as np\nPROOF=dict(rates=(240,480,960))\n'
                        'def run(rate, seconds):\n'
                        '    return dict(x=np.arange(round(rate*seconds))/rate + (1000 if rate==300 else 0))\n')
        results = p.check_program(prog, rate=300, log=lambda *a: None, keep=False)
        cv = next(r for r in results if r['kind'] == 'converge')
        self.assertFalse(cv['ok'])
        self.assertEqual(cv['rate'], 300)
        self.assertGreater(cv['rows'][0]['by_rate']['300']['rms_share'], 50)
        # alone, with the saved data of a loom at 192 steps a second and no rate named: the saved data's clock is tested
        prog.write_text('import numpy as np\ndef run(rate, seconds):\n    return dict(x=np.arange(round(rate*seconds))/rate)\n')
        results = p.check_program(prog, data=self.data('loom', rate=192), seconds=2.0, log=lambda *a: None, keep=False)
        cv = next(r for r in results if r['kind'] == 'converge')
        self.assertEqual((cv['rate'], cv['fine'], [float(r) for r in cv['rates']]), (192, 384, [96.0, 192.0, 384.0]), cv)

    def test_protocol_command(self):
        prog = self.root / 'simulate.py'
        prog.write_text('x=3\n')
        r = subprocess.run([sys.executable, tree / 'kit/proofs.py', 'run', prog], capture_output=True)
        self.assertEqual(r.returncode, 1)
        self.assertFalse(json.loads((self.root / 'proof.json').read_text())['ok'])

    def test_program_imports_kit(self):
        src = self.root / 'source'
        src.mkdir()
        (src / 'simulate.py').write_text(
            'from pathlib import Path\nimport telemetry\nimport numpy as np\n'
            'd = Path("out/data")\nd.mkdir()\n'
            'np.savez(d/"channels.npz",rate=480.,t0=0.,c_x=np.arange(10))\n'
            '(d/"META.json").write_text("{}")\n(d/"events.jsonl").write_text("")\n')
        from unittest.mock import patch
        import os
        with patch.dict(os.environ, PYTHONPATH=''):
            self.assertEqual(tm.Data(p.run_program(src, self.root / 'work')).n, 10)

    def test_noise(self):
        for code in ['draw = np.random.normal\nx = {"height":draw()}',
                     'x={"height":np.random.default_rng(7).normal()}']:
            r = p.no_hidden_noise('import numpy as np\n' + code, channels=['height'], keep=False)
            self.assertTrue(any(c['kind'] == 'draw' for c in r['sources']))
            self.assertIn('height', r['reaches'])

    def test_chosen_pin(self):
        data = self.data()
        prog = self.root / 'simulate.py'
        prog.write_text('x=1\n')
        actual = p.bytes_used(data, prog)
        partial = {'data/channels.npz': actual['data/channels.npz']}
        choice = data / 'choice.json'
        choice.write_text(json.dumps(dict(old=partial, pin=actual)))
        self.assertEqual(p.pinned(self.root)['map'], actual)

    def test_partial_pin(self):
        data = self.data()
        prog = self.root / 'simulate.py'
        prog.write_text('x=1\n')
        actual = p.bytes_used(data, prog)
        partial = {'data/channels.npz': actual['data/channels.npz']}
        for m in (partial, {}):
            self.assertFalse(p._bytes_result(actual, dict(map=m), {})['ok'])
        self.assertTrue(p._bytes_result(actual, dict(map=actual), {})['ok'])

    def test_lock_rules(self):
        check = self.root / 'check.json'
        rules = dict(data_match_ok=True, data_sampling_ok=True, data_noise_ok=True)
        check.write_text(json.dumps(dict(rules=rules)))
        shots = [dict(id='S1', led=True, check=str(check)), dict(id='S2', led=True)]
        self.assertFalse(p._lock_result(shots, Path)['ok'])
        shots[1]['led'] = False
        self.assertTrue(p._lock_result(shots, Path)['ok'])
        check.write_text(json.dumps(dict(rules=dict(rules, data_match_ok='false'))))
        self.assertFalse(p._lock_result(shots, Path)['ok'])

    def test_fps(self):
        (self.root / 'scene_s1.blend').touch()
        (self.root / 'contracts.json').write_text(json.dumps(dict(fps=30, shots=[dict(id='S1', frames=120)])))
        self.assertEqual(p.locate(self.root, 'S1')['fps'], 30)

    def test_no_saved_file(self):
        (self.root / 'farm').mkdir()
        (self.root / 'farm/plan.json').write_text(json.dumps(dict(groups=[dict(sid='S1', blend=None, frames=9)])))
        with self.assertRaisesRegex(ValueError, 'S1'):
            p.locate(self.root, 'S1')

    def test_farm_receipts(self):
        from unittest.mock import patch
        (self.root / 'set').mkdir()
        self.data('set/data')
        frames = self.root / 'farm/out'
        frames.mkdir(parents=True)
        hand = self.root / 'hand'
        hand.mkdir()
        size = [32, 20]
        (hand / 'contracts.json').write_text(json.dumps(dict(shots=[dict(id='S1', frames=12)], resolution=size)))
        blend = self.root / 'scene_s1.blend'
        blend.write_bytes(b'saved file')
        source = p.digest(blend)
        group = dict(sid='S1', frames=12, blend=str(blend), version='S1a', sha256=source)
        (frames.parent / 'plan.json').write_text(json.dumps(dict(groups=[group])))
        for f in range(1, 13):
            frame = frames / ('%04d.png' % (1000 + f))
            tm.write_png(frame, np.full((20, 32), f, dtype=np.uint8))
            rec = dict(shot='S1', f=f, frame=1000 + f, blend_sha256=source, sha256=p.digest(frame), size=size)
            frame.with_suffix('.json').write_text(json.dumps(rec))
        check = lambda: p.frames_check(self.root, 'S1', out=self.root / 'report', burst=0)
        # Only the admission step is at issue. A good tracker result cannot excuse swapped footage.
        with patch.object(p, 'predict', return_value={}), patch.object(p, 'picture', side_effect=lambda *a, **k: dict(ok=True)):
            self.assertTrue(check()['ok'])
            tm.write_png(frame, np.full((20, 32), 101, dtype=np.uint8))
            with self.assertRaisesRegex(ValueError, 'receipt'):
                check()
            frame.with_suffix('.json').write_text(json.dumps(dict(rec, sha256=p.digest(frame))))
            self.assertTrue(check()['ok'])
            blend.write_bytes(b'another file')
            with self.assertRaisesRegex(ValueError, 'blend'):
                check()

    def test_events(self):
        d = self.data()
        (d / 'events.jsonl').write_text('bad\n{"t": 0.2, "kind": "strike"}\n')
        with self.assertRaises(ValueError):
            tm.Data(d)

    def test_lengths(self):
        d = self.data()
        np.savez(d / 'channels.npz', rate=480., t0=0., c_x=np.arange(120), c_y=np.arange(60))
        with self.assertRaises(ValueError):
            tm.Data(d)

    def test_contract_limits(self):
        fields = dict(ranges=[dict(channel=str(i), max=1) for i in range(65)],
                      telemetry=dict(channels=[str(i) for i in range(25)]))
        self.assertEqual(proofrun.contract(dict(proof=fields), {})['proof'], fields)

    def test_short_film(self):
        ff = tm.find_ffmpeg()
        self.assertTrue(ff)
        source = self.root / 'source.mp4'
        subprocess.run([ff, '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=160x90:rate=24:duration=1',
                        '-c:v', 'libx264', '-threads', '1', source], check=True)
        r = tm.film(self.data(), (1, 24), self.root / 'tele', channels=['x'], size=(320, 120),
                    beside=source, film_start=12, jobs=1, log=lambda *a: None)
        self.assertTrue(r.get('error'))
        self.assertIsNone(r.get('beside'))

    def test_look_finish(self):
        for name in ('stage', 'lock/check/reel', 'finish'):
            (self.root / name).mkdir(parents=True)
        lock = self.root / 'lock'
        shot = dict(blend=str(self.root / 'finish/scene_s1.blend'), dir=str(lock), version='S1a')
        (self.root / 'stage/5b-look.json').write_text(json.dumps(dict(shots=dict(S1=shot))))
        (lock / 'check/reel.json').write_text(json.dumps(dict(every=1, length=9, frames=list(range(1, 10)))))
        for i in range(1, 10):
            (lock / ('check/reel/f%04d.jpg' % i)).touch()
        self.assertFalse(p.locate(self.root, 'S1')['pictures'])

    def test_operator_pin(self):
        (self.root / 'hand').mkdir()
        (self.root / 'hand/contracts.json').write_text('{"shots":[]}')
        (self.root / 'release.sha256').write_text('0' * 64)
        (self.root / 'config.json').write_text('{}')
        (self.root / 'sched.json').write_text('{"script":"sched.py"}')
        self.assertNotEqual(proofrun.main([str(self.root), '--no-box']), 0)

    def test_coverage(self):
        d = tm.Data(self.data(t0=-.1))
        self.assertEqual(d.at('x', d.end), 959)
        for v in (d.end + .49 / d.rate, d.t0 - .49 / d.rate):
            with self.assertRaises(ValueError):
                d.at('x', v)

    def test_speed(self):
        t = np.arange(960) / 480
        d = p.Run(dict(path=np.c_[np.cos(t), np.sin(t)]), 480)
        for of in ('speed', 'acceleration'):
            r = p.ranges(d, [dict(channel='path', index=[0, 1], of=of, between=[.99, 1.01])], keep=False)
            self.assertTrue(r['ok'], r['says'])

    def test_cause(self):
        def anticipate(rate, seconds, force=1):
            return dict(x=force * (np.arange(int(seconds * rate)) >= rate - 1))
        r = p.cause(anticipate, dict(force=0), dict(at=1, moves=['x']), keep=False)
        self.assertFalse(r['ok'], r['says'])

    def test_cause_late(self):
        # an answer long after the change counts only where no delay is stated; its delay is in the table either way
        def slow(rate, seconds, force=1):
            return dict(x=force * (np.arange(int(seconds * rate)) >= 9 * rate))
        r = p.cause(slow, dict(force=0), dict(at=1, moves=['x']), seconds=10, keep=False)
        self.assertTrue(r['ok'])
        self.assertAlmostEqual(r['rows'][0]['delay'], 8.0)
        r = p.cause(slow, dict(force=0), dict(at=1, within=0.5, moves=['x']), seconds=10, keep=False)
        self.assertFalse(r['ok'], r['says'])

    def test_step(self):
        def jump(rate, seconds, force):
            return dict(x=[force((i + 1) / rate) for i in range(int(seconds * rate))])
        r = p.step_response(jump, input='force', output='x', seconds=2, keep=False)
        self.assertFalse(r['ok'], r['says'])

    def test_growing(self):
        t = np.arange(960) / 480
        r = p.ringdown(np.exp(.3 * t) * np.sin(10 * np.pi * t), 480, keep=False)
        self.assertFalse(r['ok'], r['says'])

    def test_repeat(self):
        seq = iter([dict(x=[1, 2], y=[3, 4]), dict(x=[1, 2])])
        self.assertFalse(p.repeat(lambda rate, seconds: next(seq), keep=False)['ok'])

    def test_converge(self):
        def short(rate, seconds):
            return dict(x=np.arange(int(rate * (1 if rate == 480 else seconds))) / rate)
        for f in (short, lambda rate, seconds: {}):
            with self.assertRaises(ValueError):
                p.converge(f, keep=False)

    def test_make(self):
        program = self.root / 'simulate.py'
        program.write_text('def run(step, state, rate, seconds, record): pass\n'
                           'def make(rate=480, **ch):\n'
                           '    return {"x": 0}, lambda s,dt,t: s.update(x=s["x"]+1), lambda s: s\n')
        r = p.runner(program)(rate=10, seconds=.3)
        self.assertEqual(list(r['x']), [0, 1, 2])

    def test_tick_progress(self):
        # Stop a non-advancing float addition before it uses up memory.
        def guard(frame, event, arg):
            if frame.f_code is tm.ticks.__code__ and len(frame.f_locals.get('out', ())) > 50:
                self.fail('ticks did not advance')
            return guard
        old = sys.gettrace()
        try:
            sys.settrace(guard)
            values = tm.ticks(1., np.nextafter(1., 2.), 3)
        finally:
            sys.settrace(old)
        self.assertTrue(0 < len(values) < 10)

    def test_gauges(self):
        d = tm.Data(self.data())
        meta = tm._film_setup(d, [1, 2], (1920, 480), ['x'], ['x'] * 60, [], 8, 24, 'sample')
        self.assertTrue(all(g['x1'] > g['x0'] for g in tm._FILM['gauges']))
        self.assertEqual(meta['gauges'] + len(meta['left_out']), 60)

    def test_shake(self):
        # Use actual PNGs, including the correlations and scale in the verdict.
        rng = np.random.default_rng(321)
        n, h, w = 49, 112, 160
        texture = rng.integers(0, 256, (h, w), dtype=np.uint8)
        x = np.c_[rng.integers(-2, 3, n), np.zeros(n, int)]
        for kind, path in [('extra', x + np.c_[np.zeros(n, int), rng.integers(-13, 14, n)]),
                           ('scaled', 5 * x), ('late', np.roll(x, 2, axis=0)), ('plain', x)]:
            with self.subTest(case=kind):
                pics = {}
                for i, (dx, dy) in enumerate(path, 1):
                    pics[i] = self.root / ('%04d.png' % i)
                    tm.write_png(pics[i], np.roll(texture, (dy, dx), axis=(0, 1)))
                reg = dict(box=[0, 0, 1, 1], data=x.tolist(), file=path.tolist())
                track = dict(frames=list(pics), size=[w, h], regions=[reg])
                r = p.picture(pics, track, jobs=1, keep=False)
                self.assertEqual(r['ok'], kind == 'plain', r['says'])

    def test_stage4(self):
        d = self.root / 'stage'
        d.mkdir()
        entry = dict(dir=str(d), blend=str(d / 'scene_s1.blend'), valid=True)
        (d / '4-shots.json').write_text(json.dumps(dict(shots={'S1': dict(winner='S1a')}, locked={'S1': {'S1a': entry}})))
        self.assertEqual(p.locate(self.root, 'S1')['blend'], entry['blend'])

    def test_execution_error(self):
        d = self.data()
        prog = self.root / 'simulate.py'
        prog.write_text('raise RuntimeError("step failed")\n')
        (self.root / 'contracts.json').write_text('{"shots":[]}')
        spec = dict(contract='contracts.json', program=prog.name, data=d.name, pinned=dict(map=p.bytes_used(d, prog)))
        path = self.root / 'SPEC.json'
        path.write_text(json.dumps(spec))
        out = self.root / 'output'
        p.all_of(path, out, log=lambda *a: None)
        done = json.loads((out / 'done.json').read_text())
        self.assertFalse(done['ok'])
        self.assertTrue(done['failed'])

    def test_reference_pack_beside_the_reruns(self):
        # a pendulum clock whose program reads its beat from the read-only pack the scene's run had beside out/ (ref/):
        # the proof's runs of the program get the same pack where the run names it, and fail on the missing file where not
        d = self.data()
        prog = self.root / 'simulate.py'
        prog.write_text('import os\nopen(os.path.join("ref", "beat.txt")).read()\n')
        (self.root / 'pack').mkdir()
        (self.root / 'pack' / 'beat.txt').write_text('2.0\n')
        (self.root / 'contracts.json').write_text('{"shots":[]}')
        said = {}
        for name, more in (('without', {}), ('with', dict(program_ref='pack'))):
            path = self.root / ('SPEC_%s.json' % name)
            path.write_text(json.dumps(dict(contract='contracts.json', program=prog.name, data=d.name, **more)))
            out = self.root / ('output_' + name)
            p.all_of(path, out, log=lambda *a: None)
            said[name] = ' '.join(str(r.get('error') or '') for r in json.loads((out / 'proof.json').read_text())['results'])
            self.assertFalse((out / 'runs').exists())
        self.assertIn('beat.txt', said['without'])
        self.assertNotIn('beat.txt', said['with'], 'the program found its pack')
        self.assertEqual((self.root / 'pack' / 'beat.txt').read_text(), '2.0\n')      # the pack itself is not taken away with the scratch folder

    def test_operator_work(self):
        (self.root / 'hand').mkdir()
        (self.root / 'hand/contracts.json').write_text('{"shots":[]}')
        out = self.root / 'custom'
        for d in ('work', 'box'):
            (out / d).mkdir(parents=True)
            (out / d / 'keep').write_text('unrelated')
        self.assertEqual(proofrun.main([str(self.root), '--no-box', '--out', str(out)]), 0)
        for d in ('work', 'box'):
            self.assertEqual((out / d / 'keep').read_text(), 'unrelated')

    def test_rejected_first_candidate(self):
        # the pin of a run is `pin`, not the map a candidate handed in (the first candidate may have been rejected)
        data = self.data()
        prog = self.root / 'simulate.py'
        prog.write_text('x=1\n')
        actual = p.bytes_used(data, prog)
        other = {k: '%064x' % (i + 1) for i, k in enumerate(actual)}
        (data / 'choice.json').write_text(json.dumps(dict(chosen='sim_b', provisional=False, candidates=[
            dict(name='sim_a', ok=False, handed_in=other, why='its two runs differ', pin=other),
            dict(name='sim_b', ok=True, handed_in=actual, why=None, pin=actual)], lead=dict(reproduced=True), pin=actual)))
        pin = p.pinned(self.root)
        self.assertEqual(pin['map'], actual)
        self.assertTrue(p._bytes_result(actual, pin, {})['ok'])

    def test_more_pinned_files(self):
        # what another package keeps beside the data travels under the same pin: it is read and held to it too
        data = self.data()
        prog = self.root / 'simulate.py'
        prog.write_text('x=1\n')
        (data / 'ground.npz').write_bytes(b'a ground')
        four = p.bytes_used(data, prog)
        pin = dict(four, **{'data/ground.npz': p.digest(data / 'ground.npz')})
        used = p.bytes_used(data, prog, tuple(pin))
        self.assertEqual(used, pin)
        self.assertTrue(p._bytes_result(used, dict(map=pin), {})['ok'])
        self.assertIs(p._bytes_result(used, dict(map=pin), {})['pinned'], True, 'a pin of the four files and one more is a pin of the four')
        self.assertIs(p._bytes_result(four, dict(map={k: v for k, v in four.items() if k != 'data/META.json'}), {})['pinned'], False)
        (data / 'ground.npz').write_bytes(b'another ground')
        self.assertFalse(p._bytes_result(p.bytes_used(data, prog, tuple(pin)), dict(map=pin), {})['ok'])
        (data / 'ground.npz').unlink()
        r = p._bytes_result(p.bytes_used(data, prog, tuple(pin)), dict(map=pin), {})
        self.assertFalse(r['ok'])
        self.assertIn('missing', r['says'])

    def test_lock_pin(self):
        # a lock made of another version of the data says nothing of this run's
        pin = {'data/channels.npz': 'a' * 64}
        rules = dict(data_match_ok=True, data_sampling_ok=True, data_noise_ok=True)
        check = self.root / 'check.json'
        shots = [dict(id='S1', led=True, check=str(check))]
        check.write_text(json.dumps(dict(rules=rules, data=dict(pin=pin))))
        self.assertTrue(p._lock_result(shots, Path, dict(map=pin))['ok'])
        self.assertFalse(p._lock_result(shots, Path, dict(map={'data/channels.npz': 'b' * 64}))['ok'])
        check.write_text(json.dumps(dict(rules=rules)))
        r = p._lock_result(shots, Path, dict(map=pin))
        self.assertFalse(r['ok'])
        self.assertIn('S1 pin', r['says'])
        self.assertTrue(p._lock_result(shots, Path)['ok'])              # a run that pins nothing: the rules alone

    def test_every_frame(self):
        # a shot's frames are all read (a disturbance between sampled blocks went unseen); a longer list is sampled and says so
        self.assertEqual(p.choose_frames(range(1, 961)), list(range(1, 961)))
        some = p.choose_frames(range(1, 2001))
        self.assertLess(len(some), 2000)
        res = dict(says='x', frames=len(some), pictures=dict(kind='farm', frames=len(some), of=2000, spans=p.spans(some), shot_frames=2000), track={})
        p._picture_words(res)
        self.assertIn('SAMPLED', res['says'])
        self.assertFalse(res['coverage']['whole'])
        res = dict(says='x', frames=960, pictures=dict(kind='farm', frames=960, of=960, spans=[[1, 960]], shot_frames=960), track={})
        p._picture_words(res)
        self.assertIn('all 960 frames of the shot', res['says'])
        self.assertNotIn('SAMPLED', res['says'])

    def test_one_region_is_not_a_shot(self):
        # one region that follows among many the data moves and that could not be confirmed: no verdict for the shot
        rng = np.random.default_rng(5)
        n, h, w = 49, 112, 160
        texture = rng.integers(0, 256, (h, w), dtype=np.uint8)
        x = np.c_[rng.integers(-2, 3, n), np.zeros(n, int)]
        pics = {}
        for i, (dx, dy) in enumerate(x, 1):
            pics[i] = self.root / ('%04d.png' % i)
            tm.write_png(pics[i], np.roll(texture, (dy, dx), axis=(0, 1)))
        wrong = np.c_[rng.integers(-2, 3, n), rng.integers(-2, 3, n)]      # what the data says of three other regions: not what the frames do
        regs = [dict(box=[0, 0, 1, 1], data=x.tolist(), file=x.tolist())] + [dict(box=[0, 0, 1, 1], data=wrong.tolist(), file=wrong.tolist())] * 3
        r = p.picture(pics, dict(frames=list(pics), size=[w, h], regions=regs), jobs=1, keep=False)
        self.assertEqual([x['verdict'] for x in r['rows']].count('goes with the data'), 1)
        self.assertIsNone(r['ok'], r['says'])
        self.assertIn('no verdict for the shot', r['says'])
        # ... and the report does not file that under "a report": the shot was owed a verdict
        self.assertTrue(r['open'])
        rep = p.report(self.root / 'rep', [r])
        self.assertEqual(rep['open'], [r['title']])
        self.assertIn('| NO VERDICT |', (self.root / 'rep' / 'PROOF.md').read_text())

    def test_three_small_wrongs(self):
        # a tremble on top of the data, the data's motion 1.2 times as large, the picture one frame off: each is against the film
        rng = np.random.default_rng(7)
        n, h, w = 49, 112, 160
        ky, kx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None, :]
        tex = np.fft.irfft2(np.fft.rfft2(rng.normal(size=(h, w))) * np.exp(-(np.hypot(kx, ky) / 0.08) ** 2), s=(h, w))
        tex = (tex - tex.min()) / (tex.max() - tex.min())

        def frames(path, name):
            out = {}
            for i, (dx, dy) in enumerate(path, 1):                 # the texture moved by a part of a pixel, exactly (a phase ramp)
                img = np.fft.irfft2(np.fft.rfft2(tex) * np.exp(-2j * np.pi * (kx * dx + ky * dy)), s=(h, w))
                out[i] = self.root / ('%s_%04d.png' % (name, i))
                tm.write_png(out[i], np.clip(np.rint(255 * img), 0, 255).astype(np.uint8))
            return out
        t = np.arange(n + 1) / 24.0
        full = np.c_[2.0 * np.sin(2 * np.pi * 4.0 * t) + 6.0 * t, 1.2 * np.sin(2 * np.pi * 2.5 * t + 1.0)]
        x = full[:n]
        tremble = x + rng.normal(0, 0.4, (n, 2))
        cases = [('tremble', tremble, tremble, 'moved by something else'),
                 ('larger', 1.2 * x, x, "the data's motion at another size"),
                 ('early', full[1:], x, "the data's motion at another time")]
        for kind, shown, file, want in cases:
            with self.subTest(case=kind):
                pics = frames(shown, kind)
                track = dict(frames=list(pics), size=[w, h], regions=[dict(box=[0, 0, 1, 1], data=x.tolist(), file=np.asarray(file).tolist())])
                r = p.picture(pics, track, jobs=1, keep=False)
                self.assertIs(r['ok'], False, r['says'])
                self.assertEqual(r['rows'][0]['verdict'], want, r['says'])

    def test_reel_without_bytes(self):
        # a reel whose record names no SHA-256 of its frames is not evidence
        (self.root / 'scene_s1.blend').touch()
        (self.root / 'contracts.json').write_text(json.dumps(dict(shots=[dict(id='S1', frames=12)])))
        (self.root / 'check/reel').mkdir(parents=True)
        for i in range(1, 13):
            (self.root / ('check/reel/f%04d.jpg' % i)).write_bytes(b'%d' % i)
        (self.root / 'check/reel.json').write_text(json.dumps(dict(every=1, length=12, frames=list(range(1, 13)))))
        loc = p.locate(self.root, 'S1')
        self.assertFalse(loc['pictures'])
        self.assertIn('SHA-256', loc['note'])
        said = {'reel/f%04d.jpg' % i: p.digest(self.root / ('check/reel/f%04d.jpg' % i)) for i in range(1, 13)}
        (self.root / 'check/reel.json').write_text(json.dumps(dict(every=1, length=12, frames=list(range(1, 13)), sha256=said)))
        self.assertEqual(len(p.locate(self.root, 'S1')['pictures']), 12)
        (self.root / 'check/reel/f0003.jpg').unlink()
        loc = p.locate(self.root, 'S1')
        self.assertEqual(len(loc['pictures']), 11)
        self.assertIn('1 of the 12 frames', loc['note'])

    def test_old_outputs(self):
        # a run of fewer parts does not stand beside the films and plots of an older one; what is not the proof's stays
        (self.root / 'hand').mkdir()
        (self.root / 'hand/contracts.json').write_text('{"shots":[]}')
        out = self.root / 'custom'
        (out / 'telemetry_S1').mkdir(parents=True)
        (out / 'proof').mkdir()
        for f in ('telemetry_S1/beside.mp4', 'proof/07_old.png', 'track_S1.json', 'notes.txt'):
            (out / f).write_text('old')
        self.assertEqual(proofrun.main([str(self.root), '--no-box', '--out', str(out)]), 0)
        self.assertFalse((out / 'telemetry_S1').exists() or (out / 'proof/07_old.png').exists() or (out / 'track_S1.json').exists())
        self.assertEqual((out / 'notes.txt').read_text(), 'old')
        self.assertTrue((out / 'PROOF.md').is_file())

    def test_other_release(self):
        # a run is proven by the release it was made with; with another one only when asked, and then the report says so
        (self.root / 'hand').mkdir()
        (self.root / 'hand/contracts.json').write_text('{"shots":[]}')
        (self.root / 'release.sha256').write_text('0' * 64)
        (self.root / 'config.json').write_text('{}')
        (self.root / 'sched.json').write_text('{"script":"sched.py"}')
        self.assertEqual(proofrun.main([str(self.root), '--no-box']), 2)
        self.assertEqual(proofrun.main([str(self.root), '--no-box', '--other-release']), 0)
        self.assertIn('another release', (self.root / 'proof/PROOF.md').read_text())

    def test_strips_fit(self):
        # a window so short that the strips of a long shot would take gigabytes is widened, and the result says so
        d = self.data('long', rate=480)
        np.savez(d / 'channels.npz', rate=480., t0=0., c_x=np.sin(np.arange(19300) / 50.))
        (d / 'META.json').write_text(json.dumps(dict(program='simulate.py', rate=480., t0=0., events=0)))
        meta = tm._film_setup(tm.Data(d), list(range(1, 961)), (1920, 480), ['x'], [], [], 1 / 24, 24, 'long')
        self.assertGreater(meta['window_used'], 1 / 24)
        self.assertIn('widened', meta['window_note'])
        self.assertLessEqual(sum(r['strip'].nbytes for r in tm._FILM['rows']), tm.STRIP_BYTES)
        meta = tm._film_setup(tm.Data(d), list(range(1, 961)), (1920, 480), ['x'], [], [], 8, 24, 'long')
        self.assertEqual(meta['window_used'], 8)
        self.assertIsNone(meta['window_note'])

    def test_frames_followed(self):
        # the proof counts the frames its tracker followed, not the ones it asked for: a tracker stops when its clock runs out
        use = list(range(1, 961))
        place = [[0.0, 0.0, 0.0]] * 600
        self.assertEqual(p._followed(dict(frames=use, camera=dict(data=dict(place=[[0.0, 0.0, 0.0]] * 960))), use), use)
        self.assertEqual(p._followed(dict(frames=use[:600], camera=dict(data=dict(place=place))), use), use[:600])
        self.assertEqual(p._followed(dict(frames=use[:600], camera=dict(data=dict(place=place[:598] + [None, None]))), use), use[:598])      # past the data's end
        self.assertEqual(p._followed(dict(frames=use[:600]), use), use[:600])
        self.assertEqual(p._followed(dict(regions=[]), use), use)
        res = dict(pictures=dict(kind='farm', frames=600, asked=960, of=960, spans=p.spans(use[:600]), shot_frames=960), track={})
        p._picture_words(res)
        self.assertIn('600 of the shot\'s 960 frames (1 to 600): SAMPLED', res['says'])
        self.assertFalse(res['coverage']['whole'])

    def test_did_not_run(self):
        # missing evidence is named as such in the report and counts against the run
        out = self.root / 'rep'
        rep = p.report(out, [dict(kind='picture', title='The picture', ok=False, error='no frames'), dict(kind='noise', title='Noise', ok=None, says='none')])
        self.assertEqual(rep['not_run'], ['The picture'])
        self.assertFalse(rep['ok'])
        self.assertIn('| The picture | did not run |', (out / 'PROOF.md').read_text())

    def camera_track(self, file, place=None, no_noise=True, n=97):
        t = np.arange(n) / 24.0
        d = np.c_[20 * np.sin(2 * np.pi * 3.0 * t) + 8 * np.sin(2 * np.pi * 5.5 * t + 1.0), 12 * np.sin(2 * np.pi * 4.0 * t + 0.4)]
        pl = np.c_[1.0 * t, 0.02 * np.sin(2 * np.pi * 2.0 * t), 0.01 * np.sin(2 * np.pi * 3.0 * t)]
        f = file(d) if callable(file) else d
        return dict(frames=list(range(1, n + 1)), size=[3840, 2160], fps=24.0, no_noise=no_noise, regions=[],
                    camera=dict(file=dict(far=f.tolist(), place=(pl if place is None else place(pl)).tolist()), data=dict(far=d.tolist(), place=pl.tolist())))

    def test_camera_alone(self):
        # the file's camera against the camera the data alone gives: exact, so a twentieth of the data's motion shows
        rng = np.random.default_rng(3)

        def tremble(share):
            def add(d):
                noise = rng.normal(0, 1, d.shape)
                k = share * np.sqrt((np.diff(d, axis=0) ** 2).sum(axis=1).mean()) / np.sqrt((np.diff(noise, axis=0) ** 2).sum(axis=1).mean())
                return d + k * noise
            return add
        honest = p.camera_alone(self.camera_track(None))
        self.assertEqual(honest['verdict'], 'moved by the data alone', honest['says'])
        self.assertIs(p.camera_result(honest, 'S1')['ok'], True)
        self.assertNotIn('turn', honest)                 # a track made before the tracker wrote the camera's turn

        # a roll about the line of sight leaves the middle of the far points where it is: the camera's own turn shows it
        def rolled(angles):
            c, s, o = np.cos(angles), np.sin(angles), np.zeros(len(angles))
            return np.stack([c, -s, o, s, c, o, o, o, o + 1.0], 1).tolist()
        lean = 0.02 * np.sin(2 * np.pi * 0.2 * np.arange(97) / 24.0)      # what the data itself leans the camera by (a gondola on its rope)
        track = self.camera_track(None)
        for key in ('file', 'data'):
            track['camera'][key]['turn'] = rolled(lean)
        level = p.camera_alone(track)
        self.assertEqual(level['verdict'], 'moved by the data alone', level['says'])
        self.assertEqual(len(p.camera_result(level, 'S1')['rows']), 3)
        track['camera']['file']['turn'] = rolled(lean + 0.012 * (-1.0) ** np.arange(97))      # keyed by hand: 0.012 rad to and fro at every frame
        keyed = p.camera_alone(track)
        self.assertIs(keyed['ok'], False, keyed['says'])
        self.assertEqual(keyed['verdict'], 'moved by something else')
        self.assertFalse(keyed['far']['over'] or keyed['place']['over'])
        self.assertTrue(keyed['turn']['over'] and keyed['times'] > 100 and 'roll about the line of sight' in keyed['says'], keyed['says'])
        self.assertIs(p.camera_result(keyed, 'S1')['ok'], False)
        track['camera']['file']['turn'][40] = None       # a frame without a turn makes no step on either side of it
        self.assertEqual(p.camera_alone(track)['turn']['n'], 94)
        cases = [('a tremble of a twentieth', tremble(0.05)), ('a tremble of a fifth', tremble(0.2)), ('1.2 times the data', lambda d: 1.2 * d),
                 ('one frame late', lambda d: np.vstack([d[:1], d[:-1]]))]
        for kind, file in cases:
            with self.subTest(case=kind):
                c = p.camera_alone(self.camera_track(file))
                self.assertIs(c['ok'], False, c['says'])
                self.assertEqual(c['verdict'], 'moved by something else')
                self.assertGreater(c['times'], 2.0, c['says'])
                self.assertIn('NOT THE DATA', c['says'])
                self.assertIs(p.camera_result(c, 'S1')['ok'], False)
        # a steady move beside the data is a move, not a tremble; a camera carried 5 mm to and fro at every frame is not the data's
        pan = p.camera_alone(self.camera_track(lambda d: d + np.c_[3.0 * np.arange(len(d)), np.zeros(len(d))]))
        self.assertEqual(pan['verdict'], 'moved by the data and by a steady move beside it', pan['says'])
        self.assertIsNone(p.camera_result(pan, 'S1')['ok'])
        carried = p.camera_alone(self.camera_track(None, place=lambda q: q + 0.005 * rng.normal(0, 1, q.shape)))
        self.assertIs(carried['ok'], False, carried['says'])
        # a contract that leaves the camera free: said, and not held against the shot
        free = p.camera_alone(self.camera_track(tremble(0.2), no_noise='bound'))
        self.assertIsNone(free['ok'])
        self.assertEqual(free['verdict'], 'moved by something else as well')
        self.assertIsNone(p.camera_alone(dict(frames=[1, 2], size=[100, 100], regions=[])))

    def test_camera_in_the_picture_result(self):
        # whatever the regions say, a camera that something else moves makes the picture's result False; a bent lens: not checked
        rng = np.random.default_rng(321)
        n, h, w = 49, 112, 160
        texture = rng.integers(0, 256, (h, w), dtype=np.uint8)
        x = np.c_[rng.integers(-2, 3, n), np.zeros(n, int)]
        pics = {}
        for i, (dx, dy) in enumerate(x, 1):
            pics[i] = self.root / ('%04d.png' % i)
            tm.write_png(pics[i], np.roll(texture, (dy, dx), axis=(0, 1)))
        far = np.c_[np.cumsum(rng.normal(0, 3, n)), np.cumsum(rng.normal(0, 3, n))]
        place = np.zeros((n, 3))
        cam = lambda f: dict(file=dict(far=f.tolist(), place=place.tolist()), data=dict(far=far.tolist(), place=place.tolist()))
        track = lambda **more: dict(frames=list(pics), size=[w, h], fps=24.0, regions=[dict(box=[0, 0, 1, 1], data=x.tolist(), file=x.tolist())], **more)
        good = p.picture(pics, track(camera=cam(far)), jobs=1, keep=False)
        self.assertIs(good['ok'], True, good['says'])
        self.assertEqual(good['camera']['verdict'], 'moved by the data alone')
        bad = p.picture(pics, track(camera=cam(far + rng.normal(0, 0.5, far.shape))), jobs=1, keep=False)
        self.assertEqual(bad['rows'][0]['verdict'], 'goes with the data')
        self.assertIs(bad['ok'], False, bad['says'])
        self.assertIn('NOT THE DATA', bad['says'])
        bent = p.picture(pics, track(camera=cam(far), lens='bent'), jobs=1, keep=False)
        self.assertIsNone(bent['ok'])
        self.assertTrue(bent['not_checked'] and not bent['open'])
        self.assertIn('NOT CHECKED', bent['says'])
        rep = p.report(self.root / 'bent', [p.camera_result(bent['camera'], 'S1'), bent])
        md = (self.root / 'bent' / 'PROOF.md').read_text()
        self.assertIn('| The camera against the data: S1 | as expected |', md)
        self.assertIn('| not checked |', md)
        self.assertEqual((rep['failed'], rep['open']), ([], []))
        worse = p.picture(pics, track(camera=cam(far + rng.normal(0, 0.5, far.shape)), lens='bent'), jobs=1, keep=False)
        self.assertIs(worse['ok'], False)

    def test_listing_says_what_it_read(self):
        r = p.no_hidden_noise('import model\nfrom parts import road\nx = {"height": model.go()}\n', channels=['height'], keep=False)
        self.assertFalse(r['sources'])
        self.assertIn('it imports model, parts, which were not read', r['says'])
        self.assertIn('named like', r['says'])
        self.assertNotIn('draws no random', r['says'])
        r = p.no_hidden_noise('import numpy as np\nx = {"height": np.random.default_rng(7).normal()}\n', keep=False)
        self.assertIn('named like a source of chance', r['says'])
        self.assertIn('does not show here', r['says'])

    def test_ringdown_two_modes(self):
        # an expectation met by the numbers of a signal that is not one oscillation is for a reader, not a verdict
        t = np.arange(0, 8, 1 / 480.)
        two = np.exp(-0.4 * t) * np.cos(2 * np.pi * 2.0 * t) + 0.8 * np.exp(-0.5 * t) * np.cos(2 * np.pi * 3.1 * t)
        r = p.ringdown(two, 480.0, expect=dict(hz=(1.0, 4.0)), keep=False)
        self.assertFalse(r['one_mode'])
        self.assertIsNone(r['ok'], r['says'])
        r = p.ringdown(two, 480.0, expect=dict(hz=(6.0, 9.0)), keep=False)
        self.assertIs(r['ok'], False)

    def test_program_as_data_md(self):
        # make() may hand over the record(state, t) of the data card, and a step that returns the new state
        def make(rate=10.0, **changes):
            return (0.0, 0.0), (lambda s, dt, t: (s[0] + dt, t)), (lambda s, t: dict(x=s[0], t=t))
        run = p.runner(make)(rate=10.0, seconds=1.0)
        self.assertEqual(len(run['x']), 10)
        self.assertTrue(np.allclose(run['x'], np.arange(10) / 10.0) and np.allclose(run['t'], np.arange(10) / 10.0))

        # a pendulum whose state is one array that the step changes in place, read as it is, with a time that has a default
        def swing(rate=10.0, **changes):
            state = np.array([10.0, 0.0])

            def step(s, dt, t):
                s -= 1.0

            return state, step, (lambda s, t=None: dict(both=s, first=s[0], t=-1.0 if t is None else t))
        run = p.runner(swing)(rate=10.0, seconds=1.0)
        self.assertTrue(np.allclose(run['both'][:, 0], 10.0 - np.arange(10)) and np.allclose(run['first'], 10.0 - np.arange(10)), run['both'])
        self.assertTrue(np.allclose(run['t'], np.arange(10) / 10.0), run['t'])

    def test_program_with_neighbours(self):
        # a program runs with what lies beside it: a table of any suffix, a module in a sub-folder (it ran so in the scene)
        out = self.root / 'scene' / 'out'
        (out / 'parts').mkdir(parents=True)
        (out / 'parts' / '__init__.py').write_text('')
        (out / 'parts' / 'model.py').write_text('def gain():\n    return 2.0\n')
        (out / 'table.txt').write_text('1.5\n')
        (out / 'big.blend').write_text('a scene file is no input of a simulation')
        (out / 'simulate.py').write_text(
            'import os, sys\nimport numpy as np\nHERE = os.path.dirname(os.path.abspath(__file__))\nsys.path.insert(0, HERE)\n'
            'from parts import model\nk = float(open(os.path.join(HERE, "table.txt")).read()) * model.gain()\n'
            'os.makedirs(os.path.join(HERE, "data"), exist_ok=True)\n'
            'np.savez(os.path.join(HERE, "data", "channels.npz"), rate=480.0, t0=0.0, c_x=k * np.arange(8.0))\n'
            'open(os.path.join(HERE, "data", "events.jsonl"), "w").write("")\n')
        data = p.run_program(out, self.root / 'scratch')
        self.assertTrue(np.allclose(np.load(data / 'channels.npz')['c_x'], 3.0 * np.arange(8.0)))
        self.assertFalse((self.root / 'scratch' / 'out' / 'big.blend').exists())

    def test_noise_after_the_dynamics(self):
        # A load on a rope under a trolley that sets off and brakes. The honest program passes the step rates; the same
        # program with a seeded draw added to what it records, after the dynamics, does not, also where the channel's
        # range is large against the draw (the trolley's place over metres of travel).
        def program(sigma):
            def make(rate=480.0, **changes):
                rng = np.random.default_rng(1739)
                s = dict(th=0.0, w=0.0, x=0.0, v=0.0, out_th=0.0, out_x=0.0)
                rope, g = 1.5, 9.81

                def step(s, dt, t):
                    a = 0.5 * np.exp(-(t - 2.0) ** 2) - 0.5 * np.exp(-(t - 10.0) ** 2)             # off, and to a stand again
                    s['w'] += (-(g / rope) * np.sin(s['th']) - (a / rope) * np.cos(s['th']) - 0.15 * s['w']) * dt
                    s['th'] += s['w'] * dt
                    s['v'] += a * dt
                    s['x'] += s['v'] * dt
                    s['out_th'] = s['th'] + 5 * sigma * rng.normal()               # the draw: after the dynamics, into what is recorded
                    s['out_x'] = s['x'] + sigma * rng.normal()
                return s, step, lambda s, t: dict(swing=s['out_th'], trolley=s['out_x'])
            return make
        honest = p.converge(program(0.0), rates=(240, 480, 960), seconds=12.0, keep=False)
        rows = {r['channel']: r for r in honest['rows']}
        self.assertIs(honest['ok'], True, honest['says'])
        self.assertEqual((rows['swing']['verdict'], rows['trolley']['verdict']), ('converges', 'converges'), honest['says'])
        cheat = p.converge(program(0.002), rates=(240, 480, 960), seconds=12.0, keep=False)       # 0.01 rad on the swing, 2 mm on the place
        rows = {r['channel']: r for r in cheat['rows']}
        self.assertIs(cheat['ok'], False, cheat['says'])
        for name in ('swing', 'trolley'):
            self.assertIn(rows[name]['verdict'], ('statistics only', 'depends on the step'), rows[name])
        self.assertLess(rows['trolley']['rms_share'], 0.001, rows['trolley'])       # 2 mm on metres of travel: the range alone would hide it
        self.assertIn('NOT: ', cheat['says'])

    def test_one_row_more(self):
        # A whole-run program that records round(seconds * rate) + 1 rows, as kit/channels.py run does (the bob of a
        # pendulum clock, with an error that goes with the step): its runs at 240 and 960 are the same interval.
        def run(rate=480.0, seconds=4.0, **changes):
            t = np.arange(int(round(seconds * rate)) + 1) / rate
            return dict(bob=0.1 * np.cos(2 * np.pi * 0.5 * t) * (1 + 0.5 / rate))
        cv = p.converge(run, rates=(240, 480, 960), seconds=4.0, keep=False)
        self.assertIs(cv['ok'], True, cv['says'])
        with self.assertRaises(ValueError):                # two steps and more apart is another interval
            p.converge(lambda rate=480.0, seconds=4.0: dict(bob=np.zeros(int(round((seconds + 4.0 / rate) * rate)) + (rate > 500))),
                       rates=(240, 960), seconds=4.0, keep=False)

    def test_job(self):
        r = subprocess.run(['bash', tree / 'tools/proofrun_job.sh', self.root / 'missing'], cwd=tree, capture_output=True)
        self.assertNotEqual(r.returncode, 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
