# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Delivery at a restart, on a farm redo and with changed inputs. No sessions run."""
import unittest
from unittest.mock import patch
import contextlib
import io

from _film import *
import deliver
import lanerun
import lookfarm
import revfilm


def quiet(*a):
    pass


def finish_task(name, wait):
    return deliver.finish({}, {0: name}, wait, lambda k: dict(what='check'), log=quiet)[0]


class Replay(unittest.TestCase):
    def test_changed_seed(self):
        src = root / 'input.json'
        src.write_text('original')
        d = lib.code_task('arc_S4', [(src, 'out/input.json')], 'check', ngpu=0)
        record(d, 1)
        (d / 'inputs/out/input.json').write_text('different')
        with self.assertRaises(lib.QuestionChanged):
            finish_task(d.name, quiet)
        self.assertFalse((run / 'tasks/arc_S4r.json').exists())

    def test_changed_retry(self):
        d = lib.code_task('ppl_S7', [], 'check', ngpu=0)
        record(d, 1)
        lib.code_task('ppl_S7r', [], 'other check', ngpu=0)
        with self.assertRaises(lib.QuestionChanged):
            finish_task(d.name, quiet)

    def test_wrong_completion(self):
        d = lib.code_task('look_wrong', [], 'look', ngpu=0)
        record(d, 1)

        def wrong(names):
            write(run / 'q/done' / (names[0] + '.json'), dict(rc=0, question='different'))
            return lib.wait(names)
        with self.assertRaises(lib.QuestionChanged):
            finish_task(d.name, wrong)

    def test_look_result(self):
        # Exit zero, no summary or frames. The validation must count against each try.
        r = root / 'look'
        farm = r / 'farm'
        write(farm / 'plan.json', dict(groups=[dict(sid='S1', frames=1)]))
        write(farm / 'out/1001.json', dict(frame=1001, shot='S1'))
        write(farm / 'exr/S1.json', {})
        (farm / 'exr/1001.exr').touch()
        seen = []

        def incomplete(names):
            for n in names:
                seen.append(n)
                d = run / 's' / n
                shutil.copytree(d / 'inputs', d / 'attempt-test')
                (d / 'work').unlink()
                (d / 'work').symlink_to('attempt-test')
                record(d)
            return lib.wait(names)
        rec = lookfarm.apply(r, farm, dict(film_look='none'), [16, 16], wait=incomplete, log=quiet)
        self.assertEqual(rec['state'], 'failed')
        self.assertEqual(seen, [seen[0], seen[0] + 'r'])
        self.assertEqual(deliver.read(r / 'film')['tasks'][seen[0]]['state'], 'failed')

    def test_no_checks(self):
        # The inactive people/archive budget must not break a design-only scene.
        l = lanerun.Lanes(dict(CFG=dict(design='onpicture', lane_check_min='unused'), RUN=root / 'nochecks', log=quiet))
        self.assertEqual(l.collect()['people'], {})

    def test_picks(self):
        # A deliberate partial render has no clip and no print to lose.
        f = root / 'partial'
        l = lanerun.Lanes(dict(CFG=dict(design='onpicture'), RUN=f, log=quiet))
        e = dict(state='plain', trigger=dict(says='signal'), why='the farm did not render the whole shot from the file the graphics were laid out on')
        write(f / 'lanes/record.json', dict(design=dict(done=1, shots=dict(S1=e))))
        with patch.object(lib.C, 'RUN', f):
            self.assertEqual(l.printed(dict(groups=[dict(sid='S1', frames=3, pick=[1])])), {})
        self.assertFalse((f / 'film/delivery.json').exists())

    def test_publication(self):
        # The scheduler died after recording the vote, before publishing kept.json.
        f = root / 'won'
        frame = pictures(1)[0]
        h = hashlib.sha256(frame).hexdigest()
        d = f / 's/gfxp_S1r/work/out/frames'
        write(d / '1001.json', dict(sha256=h, plate_sha256='p'))
        (d / '1001.png').write_bytes(frame)
        write(f / 'farm/out/1001.json', dict(sha256='p'))
        e = dict(state='kept', trigger=dict(says='signal', source='director'), print=dict(dir=str(d), task='gfxp_S1r'))
        write(f / 'lanes/record.json', dict(design=dict(done=1, shots=dict(S1=e))))
        l = lanerun.Lanes(dict(CFG=dict(design='onpicture'), RUN=f, log=quiet))
        plan = dict(groups=[dict(sid='S1', frames=1)])
        self.assertEqual(l.printed(plan)['1001.png'], d / '1001.png')
        self.assertEqual(lanerun.clip(f, 'S1', 1000, 1).get('dir'), str(d))

    def test_redo(self):
        r = root / 'redo'
        write(r / 'config.json', dict(design='onpicture'))
        pin(r)
        write(r / 'stage/5-fix.json', dict(_end=5))
        write(r / 'stage/7-film.json', dict(_end=10))
        (r / 'q').mkdir()
        (r / 'stop.flag').touch()
        write(r / 'tasks/need_S1.json', dict(born=3))
        write(r / 'tasks/gfxp_S1r.json', dict(born=8))
        write(r / 'lanes/record.json', dict(design=dict(done=9, asked=dict(S1=dict(name='need_S1')),
                                                      shots=dict(S1=dict(state='kept', print=dict(task='gfxp_S1r'))))))
        write(r / 'lanes/kept.json', dict(S1={}))
        subprocess.run([sys.executable, tree / 'redo.py', r, '--from', '6-farm'], check=True)
        rec = lib.read_json(r / 'lanes/record.json', {})['design']
        self.assertEqual(rec['asked']['S1']['name'], 'need_S1')
        self.assertFalse(rec.get('done') or rec.get('shots') or (r / 'lanes/kept.json').exists())

    def test_seed_kept(self):
        src, dest = root / 'previous', root / 'revision'
        write(src / 'hand/contracts.json', dict(resolution=[256, 144]))
        (src / 'farm/out').mkdir(parents=True)
        (src / 'farm/out/1001.png').write_bytes(pictures(1)[0])
        deliver.lack('graphics S1', 'no caption', where=src / 'film', shot='S1')
        deliver.lack('master film.mp4', 'high peak', where=src / 'film', master=True)
        revfilm.seed_kept(dict(run=src, resolution=[256, 144], groups=[dict(sid='S1', base=1000, frames=1)]), dest, copies=1, log=quiet)
        self.assertEqual(deliver.lines(root / 'newfilm', [dest])[1], {'revision': ['no caption']})

    def test_stop_flag(self):
        # Complete a film from its checked, cached cut. Observe what is durable when the agent sees success.
        f, show, sc = film_run([[1]], cfg=dict(cut_judges=0), prefix='last')
        write(run / 'stage/2-scenes.json', sc)
        cut = dict(files={}, parts=[dict(scene='lastA', frames=1)], request=lib.fingerprint([f.slate(show, f.clips_of(show, sc)), None]))
        write(run / 'stage/3-cut.json', dict(cut, receipt=lib.fingerprint(cut)))
        deliver.lack('graphics S1', 'no caption', where=root / 'lastA/film')
        seen = []
        original = Path.write_text

        def observe(path, *a, **kw):
            if path == run / 'stop.flag':
                seen.append(deliver.read(run / 'film').get('scenes'))
            return original(path, *a, **kw)
        with patch.object(lib, '_beat', quiet), patch.object(Path, 'write_text', observe), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(f.main(), 0)
        self.assertEqual(seen, [{'lastA': ['no caption']}])


unittest.main(argv=['deliver_replay'], verbosity=2)
