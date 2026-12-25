# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Every module of a group folder is found where the install has it, in a process that has done nothing else.

For each .py file of the group folders (c2vtree.GROUPS; the libraries and the programs that live there), in a fresh
interpreter that knows nothing of this test's environment (-I: no PYTHONPATH, no current folder on sys.path):

1. without the install on sys.path the name is unknown: nothing else on this machine answers to it.
2. `sys.path.insert(0, TREE); import c2vtree; import NAME`: the module that is imported is the file c2vtree.find()
   names. One interpreter per module, so that no import works only because another module was imported first.
3. the same with kit/ in front of the install, the order of the farm worker inside Blender (pworker.py).
   A module that asks for Blender itself (bpy) at its top is looked up without being run. So is a program that
   reads its command line when it is loaded (sys.argv or parse_args at its top, outside `if __name__ ==
   '__main__':`, read from its text): an import would start it; it is looked up, and its text is compiled.
4. the group folders are searched at the place of the install root, not behind everything that was put on sys.path
   since: with another folder in front of the root that has a file of the same name, that file is found (as when the
   module was in the root); when the root is then put in front again, as the drivers do with their own folder, the
   install's module is found again. (With the folders merely appended to sys.path the other file would win there.)
5. a copy of the install put in front on sys.path of the same interpreter is searched with its own group folders,
   again as when its modules were in its root. c2vtree itself stays the module of the install that imported it
   first (c2vtree.ROOT is that install's): a program that needs a copy as its install starts a process of its own,
   as the tests that make a copy of the tree do.
6. two things the usual finder of a folder does hold for the group folders too: an install root that was put on
   sys.path by a relative name stays the folder it was when it was first searched, wherever the program goes
   afterwards; and a file put into a group folder while the program runs is found, at once after
   importlib.invalidate_caches() and a second later without it.

With no group folder (GROUPS = ()) there is nothing to import; parts 4 to 6 are shown with a stand-in install."""
import ast
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402

modules = sorted((p.stem, str(p)) for g in c2vtree.GROUPS for p in (tree / g).glob('*.py'))


def starts_when_loaded(path):
    """Whether the file reads its command line at its top, outside `if __name__ == '__main__':` and outside functions."""
    for st in ast.parse(Path(path).read_text(), filename=path).body:
        t = st.test if isinstance(st, ast.If) else None
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) or (
                isinstance(t, ast.Compare) and isinstance(t.left, ast.Name) and t.left.id == '__name__'):
            continue
        if any(isinstance(n, ast.Attribute) and n.attr in ('argv', 'parse_args') for n in ast.walk(st)):
            return True
    return False


ONE = r'''
import importlib.util, sys
name, want, how, paths = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
if not paths:
    print('unknown' if importlib.util.find_spec(name) is None else 'known: ' + str(importlib.util.find_spec(name).origin))
    raise SystemExit(0)
for p in paths:
    sys.path.insert(0, p)
import c2vtree
assert str(c2vtree.find(name + '.py')) == want, c2vtree.find(name + '.py')
spec = importlib.util.find_spec(name)
assert spec is not None and spec.origin == want, 'found at %s' % (spec and spec.origin)
if how == 'look':
    compile(open(want, encoding='utf-8').read(), want, 'exec')
    print('looked up, a program that starts when it is loaded')
    raise SystemExit(0)
try:
    mod = __import__(name)
except ImportError as e:
    if e.name not in ('bpy', 'mathutils', 'bmesh'):
        raise
    print('looked up, needs ' + e.name)
else:
    assert mod.__file__ == want, mod.__file__
    print('imported')
'''


def one(name, want, how, *paths):
    p = subprocess.run([sys.executable, '-B', '-I', '-c', ONE, name, want, how, *map(str, paths)], capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, '%s with sys.path %s:\n%s' % (name, list(map(str, paths)), (p.stdout + p.stderr)[-3000:])
    return p.stdout.strip().split('\n')[-1]


count = dict(imported=0, looked=0, program=0)
for name, want in modules:
    how = 'look' if starts_when_loaded(want) else 'import'
    said = one(name, want, how)
    assert said == 'unknown', 'without the install, `import %s` finds something else: %s' % (name, said)
    for paths in ((tree,), (tree, tree / 'kit')):   # inserted at the front one after the other: the last is first
        said = one(name, want, how, *paths)
        assert (how == 'look') == said.startswith('looked up, a program'), (name, how, said)
        count['program' if how == 'look' else 'imported' if said == 'imported' else 'looked'] += 1
assert count['imported'], 'no module of a group folder was imported'
print('1-3 %d modules of %d group folders: unknown without the install; with it, and with kit/ in front of it, each is the file c2vtree.find() names '
      '(%d imports in an interpreter of their own, %d looked up without being run because they ask for Blender, %d because they are programs '
      'that start when they are loaded)' % (len(modules), len(c2vtree.GROUPS), count['imported'], count['looked'], count['program']), flush=True)

# ---------------------------------------------------------------- 4 to 6, with a stand-in install
tmp = Path(tempfile.mkdtemp(prefix='tree_imports-'))
a, b, front = tmp / 'a', tmp / 'b', tmp / 'front'
text = (tree / 'c2vtree.py').read_text()
assert text.count('\nGROUPS = ') == 1
head, rest = text.split('\nGROUPS = ', 1)
for d in (a, b):
    (d / 'shelf').mkdir(parents=True)
    (d / 'desk').mkdir()
    (d / 'c2vtree.py').write_text(head + "\nGROUPS = ('shelf', 'desk')\n" + rest.split('\n', 1)[1])      # this install's c2vtree with two stand-in folders
    (d / 'shelf' / 'book.py').write_text('HERE = %r\n' % d.name)
front.mkdir()
(front / 'book.py').write_text("HERE = 'front'\n")           # a file with the name of a group module, in a folder that is no install


def said(code, *args):
    p = subprocess.run([sys.executable, '-B', '-I', '-c', code, *map(str, args)], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, (p.stdout, p.stderr[-2000:])
    return p.stdout.split()


ORDER = r'''
import importlib.util, sys
a, front = sys.argv[1:]
before = list(sys.path)
sys.path.insert(0, a)
import c2vtree
assert sys.path == [a] + before, 'c2vtree changed sys.path'
sys.path.insert(0, front)
first = importlib.util.find_spec('book').origin        # [front, a]: the other folder is in front of the install
sys.path.insert(0, a)
import book                                              # [a, front, a]: the install is in front again
print(first, book.__file__)
'''
got = said(ORDER, a, front)
assert got == [str(front / 'book.py'), str(a / 'shelf' / 'book.py')], got
print('4 the group folders are searched at the place of the install root on sys.path: a folder in front of the root wins, the root put in front '
      'again wins back, and sys.path is as the program left it', flush=True)

TWO = r'''
import sys
a, b = sys.argv[1:]
sys.path.insert(0, a)
import c2vtree
sys.path.insert(0, b)
import book
print(book.HERE, c2vtree.ROOT.name)
'''
assert said(TWO, a, b) == ['b', 'a'], said(TWO, a, b)
OWN = 'import sys; sys.path.insert(0, sys.argv[1]); import c2vtree, book; print(book.HERE, c2vtree.ROOT.name)'
assert said(OWN, b) == ['b', 'b'], said(OWN, b)
print('5 a copy of the install in front on sys.path is searched with its own group folders; c2vtree.ROOT stays the first install\'s, and in a '
      'process of its own the copy is the install', flush=True)

AWAY = r'''
import os, sys
os.chdir(sys.argv[1])
sys.path.insert(0, 'a')
import c2vtree
os.chdir('/')
import book
print(book.HERE, book.__file__)
'''
assert said(AWAY, tmp) == ['a', str(a / 'shelf' / 'book.py')], said(AWAY, tmp)
LATE = r'''
import importlib, os, sys, time
a = sys.argv[1]
sys.path.insert(0, a)
import c2vtree, book                                     # the names in the group folders have been read
with open(os.path.join(a, 'shelf', 'late.py'), 'w') as f:
    f.write("HERE = 'late'\n")
importlib.invalidate_caches()
import late
with open(os.path.join(a, 'desk', 'later.py'), 'w') as f:
    f.write("HERE = 'later'\n")
try:
    import later
    at_once = 'at-once'
except ImportError:
    at_once = 'not-at-once'
time.sleep(1.2)
import later
print(late.HERE, later.HERE, at_once)
'''
got = said(LATE, a)
assert got[:2] == ['late', 'later'], got
shutil.rmtree(tmp, ignore_errors=True)
print('6 an install root named by a relative path stays the folder it was after a chdir; a file put into a group folder later is found after '
      'invalidate_caches() and a second later without it (%s)' % got[2], flush=True)
print('tree_imports: ok')
