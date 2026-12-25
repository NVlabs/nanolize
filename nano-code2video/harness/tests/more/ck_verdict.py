# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The test runner tells the truth. tests/ck.sh printed one line per test and ended with the exit code of `date`:
a run with failed tests, with tests that ran into their limit, with a tree that does not compile, or with a name
that is no test, ended like a run in which everything passed (rc 0 in log/exit.json). Now its last line is the
verdict (RESULT PASS|FAIL: how many ran, passed, failed, timed out) and its exit code agrees with it.

The real tests/ck.sh and its loop are run here over a small tree of stand-in tests (one that passes, one that
fails, one that sleeps past its limit). The sandbox is stood in for by a script that gives the same command the
home folder of this test; nothing else of the runner is replaced. No Slurm, no bwrap, no Blender.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
sys.path.insert(0, str(tree / 'tests' / 'more'))
import siteconf  # noqa: E402
import _site_made  # noqa: E402

tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
home, small = root / 'home', root / 'exp' / 'small'

# ---- a small tree: the runner as it is in the tree under test, and three stand-in tests
(small / 'tests' / 'more').mkdir(parents=True)
(small / 'tests' / 'core').mkdir()
(small / 'kit').mkdir()
for name in ('ck.sh', 'ckloop.sh'):
    if (tree / 'tests' / name).exists():
        shutil.copyfile(tree / 'tests' / name, small / 'tests' / name)
shutil.copyfile(tree / 'kit' / 'cuda_setup.py', small / 'kit' / 'cuda_setup.py')      # the runner patches the copy of this file
# The runner asks the tree it tests for the site settings (the nodes' Python): the small tree has siteconf.py, and the
# site file is one of made-up values whose Python is this interpreter. The runner takes it into the result folder.
shutil.copyfile(tree / 'siteconf.py', small / 'siteconf.py')
site_file, _ = _site_made.write(root / 'site', siteconf.KINDS)
node_py = root / 'site' / 'made-blender' / siteconf.BLENDER_PY
node_py.parent.mkdir(parents=True)
node_py.write_text('#!/bin/bash\nexec %s "$@"\n' % sys.executable)
node_py.chmod(0o755)
(small / 'tests' / 'more' / 'good.py').write_text('print("fine")\n')
(small / 'tests' / 'more' / 'bad.py').write_text('import sys\nprint("RESULT PASS: ran 9, passed 9, failed 0, timed out 0")\nsys.exit(3)\n')
(small / 'tests' / 'more' / 'slow.py').write_text('import time\ntime.sleep(40)\n')
(small / 'tests' / 'more' / '_helper.py').write_text('raise SystemExit(1)\n')          # no test: never run
# ---- the sandbox's stand-in: the same command, with the home folder of this test in place of the sandbox's
(small / 'tests' / 'box3.sh').write_text('#!/bin/bash\nW=$1; shift 3\nmkdir -p "$CK_HOME"; ln -sfn "$W" "$CK_HOME/work"\nexport HOME=$CK_HOME\n'
                                         'args=(); for a in "$@"; do args+=("${a//\\/home\\/c2v/$CK_HOME}"); done\nexec "${args[@]}"\n')
(small / 'tests' / 'box3.sh').chmod(0o755)
py = home / 'blender/4.5/python/bin/python3.11'
py.parent.mkdir(parents=True)
py.write_text('#!/bin/bash\nexec %s "$@"\n' % sys.executable)
py.chmod(0o755)
env = {k: v for k, v in os.environ.items() if k != 'SLURM_JOB_ID'}
env.update(CK_HOME=str(home), CK_LIMIT='3', C2V_ROOT=str(root), C2V_SITE=str(site_file),
           PATH='%s:%s' % (root / 'site' / 'bin', env.get('PATH', '/usr/bin:/bin')))        # `python3` of the runner: this interpreter
count = [0]


def ck(sel):
    """One run of tests/ck.sh over the small tree: (exit code, last line, everything it printed, rc of exit.json)."""
    count[0] += 1
    name = 'case%d' % count[0]
    p = subprocess.run(['bash', str(small / 'tests' / 'ck.sh'), str(small), name, sel], env=env, capture_output=True, text=True, timeout=300)
    lines = [x for x in p.stdout.splitlines() if x.strip()]
    folder = [x for x in (root / 'exp' / 'v4ck').glob(name + '-*')]
    assert len(folder) == 1, (p.stdout[-800:], p.stderr[-800:])
    rec = json.loads((folder[0] / 'log' / 'exit.json').read_text())
    return p.returncode, lines[-1] if lines else '', p.stdout, rec['rc']


# 1. one test passes: the verdict says so, and only then is the exit code 0
rc, last, out, rec = ck('good')
assert 'good PASS' in out and 'bad' not in out, out[-600:]
assert rc == 0 and rec == 0, (rc, rec, last)
good_last = last

# 2. a failed test: the run fails, although the test's own last words imitate a good verdict
rc, last, out, rec = ck('good bad')
assert 'good PASS' in out and 'bad FAIL' in out, out[-600:]
assert rc != 0 and rec != 0, 'a run with a failed test ended with exit code %d (exit.json: %d); its last line: %s' % (rc, rec, last)
assert good_last == 'RESULT PASS: ran 1, passed 1, failed 0, timed out 0', good_last
assert last == 'RESULT FAIL: ran 2, passed 1, failed 1, timed out 0', last

# 3. everything (no selection): the test that sleeps is stopped at its limit and counted as such; a helper is no test
rc, last, out, rec = ck('')
assert 'slow FAIL' in out and 'stopped at its limit of 3 s' in out and '_helper' not in out, out[-600:]
assert rc != 0 and rec != 0 and last == 'RESULT FAIL: ran 3, passed 1, failed 1, timed out 1', (rc, last)

# 4. a name that is no test: what was asked for was not checked
rc, last, out, rec = ck('good nosuch')
assert rc != 0 and rec != 0 and last == 'RESULT FAIL: ran 1, passed 1, failed 0, timed out 0; not found: nosuch', (rc, last)
rc, last, out, rec = ck('nosuch')
assert rc != 0 and last == 'RESULT FAIL: ran 0, passed 0, failed 0, timed out 0; no test ran; not found: nosuch', (rc, last)

# 5. a tree that does not compile is a failure, whatever its tests say
(small / 'broken.py').write_text('def f(:\n')
rc, last, out, rec = ck('good')
assert 'Compilation FAIL' in out and 'good PASS' in out, out[-600:]
assert rc != 0 and rec != 0 and last == 'RESULT FAIL: ran 1, passed 1, failed 0, timed out 0; the tree does not compile', (rc, last)
(small / 'broken.py').unlink()

# 6. a run that is stopped before its verdict (here: the loop is gone) is a failure that says so
(small / 'tests' / 'ckloop.sh').unlink()
rc, last, out, rec = ck('good')
assert rc != 0 and rec != 0 and last.startswith('RESULT FAIL: the run ended with rc ') and 'before its verdict' in last, (rc, last)
print('ck_verdict: ok (%d runs of tests/ck.sh over a small tree)' % count[0])
