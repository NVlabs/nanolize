# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The pin of a release reads every program of the install, wherever the program is (release.programs, c2vtree.py).

A program that is moved into a folder the pin does not read leaves the pin, and nothing says so: the run is still
"pinned" while one of its programs may change under it. So, with the folders of this install as c2vtree.GROUPS
names them:

1. release.programs() reads everything the install is made of: every .py and .sh in the root, in the group
   folders and in tools/, SCENE.md, and every file of roles/, judge/, kit/ and hero/. The set is made here by
   walking the tree, not by asking release.py. (A pin that walks the whole install reads more: docs/, trials/,
   pages; that is counted and printed, and is no fault.)
2. one byte changed in one Python program and in one shell program of the root, of every group folder and of
   tools/ (where the folder has one of that kind) gives another digest, and the old byte gives the old digest back
   (in a copy of the install; each digest in a fresh interpreter).
3. the same program in another folder of the install is another release.

No scheduler, no session, no Blender."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
import release  # noqa: E402

WHOLE = ('roles', 'judge', 'kit', 'hero')            # pinned as folders, with everything in them
CACHE = ('.pyc', '.pyo')


def made_of(root):
    """The program files of an install, as paths below its root."""
    out = {p for p in root.iterdir() if p.is_file() and (p.suffix in ('.py', '.sh') or p.name == 'SCENE.md')}
    for g in c2vtree.GROUPS:
        out |= {p for p in (root / g).iterdir() if p.is_file() and p.suffix in ('.py', '.sh')}
    out |= {p for p in (root / 'tools').iterdir() if p.is_file() and p.suffix in ('.py', '.sh')}
    for name in WHOLE:
        for folder, dirs, files in os.walk(root / name):
            dirs[:] = [d for d in dirs if d != '__pycache__']
            out |= {Path(folder) / f for f in files if Path(f).suffix not in CACHE}
    return {str(p.relative_to(root)) for p in out}


# ---------------------------------------------------------------- 1. the pin reads the whole install
assert release.ROOT == tree == c2vtree.ROOT, (release.ROOT, c2vtree.ROOT)
read, real = set(), release.file_id


def noting(path):
    read.add(str(Path(path).relative_to(tree)))
    return real(path)


release.file_id = noting
try:
    assert release.programs() == release.LOADED, 'the install changed while this test ran'
finally:
    release.file_id = real
want = made_of(tree)
assert not want - read, 'programs of the install that the pin does not read: %s' % sorted(want - read)[:40]
assert 'SCENE.md' in read, 'the pin does not read SCENE.md (it is looked for in the root of the install)'
for g in c2vtree.GROUPS:
    assert any(r.startswith(g + '/') for r in read), 'the pin reads nothing of %s/' % g
more = sorted({r.split('/')[0] if '/' in r else r for r in read - want})
print('1 the pin reads the %d program files of the install: the root, %s, tools/ and the folders %s%s'
      % (len(want), ', '.join(g + '/' for g in c2vtree.GROUPS) or 'no group folder', ', '.join(WHOLE),
         ' (and %d more files, in: %s)' % (len(read - want), ', '.join(more)) if more else ''), flush=True)

# ---------------------------------------------------------------- 2. one byte, in every folder of programs
tmp = Path(tempfile.mkdtemp(prefix='tree_pin-'))
copy = tmp / 'install'
copy.mkdir()
for p in tree.iterdir():                             # the install without its tests; the folders pinned whole are the tree's own (they are only read)
    if p.name in WHOLE:
        (copy / p.name).symlink_to(p)
    elif p.is_dir() and p.name not in ('tests', 'kit_bare', '.git', '__pycache__'):
        shutil.copytree(p, copy / p.name, ignore=shutil.ignore_patterns('__pycache__'))
    elif p.is_file():
        shutil.copy2(p, copy / p.name)


def digest():
    p = subprocess.run([sys.executable, '-B', '-I', '-c', 'import sys; sys.path.insert(0, sys.argv[1]); import c2vtree, release; print(release.programs())', str(copy)],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 0 and len(p.stdout.strip()) == 64, p.stderr[-2000:]
    return p.stdout.strip()


first = digest()
assert first == release.LOADED, 'a copy of the programs is another release than the install'
flipped = []
LOADS = ('c2vtree.py', 'release.py')                 # what digest() itself loads: a changed byte there could stop it instead of changing the digest
for d in [copy] + [copy / g for g in c2vtree.GROUPS] + [copy / 'tools']:
    kinds = [sorted(x for x in d.iterdir() if x.suffix == suffix and x.name not in LOADS)[:1] for suffix in ('.py', '.sh')]
    assert kinds[0] or kinds[1], 'no program in %s' % d.relative_to(copy)
    for p in kinds[0] + kinds[1]:
        old = p.read_bytes()
        at = old.index(b' ')
        p.write_bytes(old[:at] + bytes([old[at] ^ 1]) + old[at + 1:])
        assert digest() != first, 'one byte changed in %s and the release is the same: the pin does not read it' % p.relative_to(copy)
        p.write_bytes(old)
        flipped.append(str(p.relative_to(copy)))
assert any(f.endswith('.sh') and '/' in f and f.split('/')[0] in c2vtree.GROUPS for f in flipped) or not any(
    list((tree / g).glob('*.sh')) for g in c2vtree.GROUPS), 'no shell program of a group folder was changed: %s' % flipped
assert digest() == first
print('2 one byte changed gives another release, in each of: %s' % ', '.join(flipped), flush=True)

# ---------------------------------------------------------------- 3. a program in another folder is another release
if c2vtree.GROUPS:
    p = sorted((copy / c2vtree.GROUPS[0]).glob('*.py'))[0]
    shutil.move(p, copy / p.name)
    assert digest() != first, '%s moved to the root of the install and the release is the same' % p.relative_to(copy)
    shutil.move(copy / p.name, p)
    if len(c2vtree.GROUPS) > 1:
        other = copy / c2vtree.GROUPS[1] / p.name
        shutil.move(p, other)
        assert digest() != first, '%s moved to %s/ and the release is the same' % (p.relative_to(copy), c2vtree.GROUPS[1])
        shutil.move(other, p)
    assert digest() == first
    print('3 a program moved to another folder of the install is another release', flush=True)
else:
    print('3 no group folder in this install: nothing to move', flush=True)
shutil.rmtree(tmp, ignore_errors=True)
print('tree_pin: ok')
