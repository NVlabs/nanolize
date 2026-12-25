# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Run the sound branches of the dry-start driver with a local wait stub and an on-disk fixture."""
from pathlib import Path
import ast
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest

tree = Path(sys.argv.pop(1)).resolve()


class DrySound(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.run = self.root / 'run'

    def test_json_selects_mode(self):
        # Run the production shell conditional after the farm check. Stub the cluster and the report program.
        source = (tree / 'tools/drystart_job.sh').read_text()
        start = source.index('    "$PY" "$I/tools/drystart.py" "$POOL" "$RUN" farm || RC=1')
        branch = source[start:source.index('\n  else', start)]
        (self.root / 'tools').mkdir()
        (self.root / 'tools/drystart.py').write_text("import sys\nprint('MODE', sys.argv[-1])\n")
        env = dict(os.environ, D=str(self.root), I=str(self.root), PY=sys.executable, RUN=str(self.run),
                   POOL=str(self.root), T0='0')
        for cfg, expected in [('{"sound" :\n "follow"}', True), ('{"unused":{"sound":"follow"}}', False),
                              ('{"sound":"ambience"}', False), ('{"sound": "follow"}', True)]:
            with self.subTest(cfg=cfg):
                (self.root / 'dry.json').write_text(cfg)
                p = subprocess.run(['bash', '-uc', 'wait_for() { return 0; }\n' + branch],
                                   text=True, capture_output=True, env=env, check=True)
                self.assertIn('MODE farm', p.stdout)
                self.assertEqual('MODE sound' in p.stdout, expected)

    def checks(self, n, gap):
        src = tree / 'tools/drystart.py'
        node, = [x for x in ast.parse(src.read_text()).body if isinstance(x, ast.If)
                 and ast.unparse(x.test) == "mode == 'sound'"]
        run = self.run
        (run / 'soundlane/in').mkdir(parents=True)
        (run / 'config.json').write_text(json.dumps(dict(sound='follow', sound_cands=n)))
        (run / 'ambience.wav').write_bytes(b'sealed')
        files = {'ambience.wav': hashlib.sha256(b'sealed').hexdigest()}
        take = dict(gen=str(run), usable=True, check=str(run / 'check.json'), files=files)
        (run / 'soundlane/decision.json').write_text(json.dumps(dict(take=take)))
        (run / 'soundlane/in/picture.json').write_text(json.dumps(dict(pairs=48000, events=dict(count=1+int(gap)))))
        events = dict(tracks=dict(bell=dict(kinds=dict(ring=dict(events=1, matched=1)))),
                      kinds=dict(ring=dict(events=1, tracks=['bell'])))
        if gap:
            events['kinds']['tap'] = dict(events=1, tracks=[])
        (run / 'check.json').write_text(json.dumps(dict(ok=True, sum=dict(ok=True), format=dict(samples=48000),
                                                        events=events)))
        done = [dict(name=fmt % c) for c in 'abc'[:n] for fmt in ('sndf_%s', 'sndchk_%s1', 'sndgen_%s1')]
        results = []
        env = dict(Path=Path, run=run, done=done, mode='sound', rj=lambda p, default: json.loads(Path(p).read_text()),
                   say=lambda ok, *a: results.append(bool(ok)))
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(src), 'exec'), env)
        return results

    def test_multiple_candidates(self):
        self.assertEqual(self.checks(2, False), [True] * 4)

    def test_unanswered_kind(self):
        self.assertEqual(self.checks(1, True), [True, True, True, False])


if __name__ == '__main__':
    unittest.main(verbosity=2)
