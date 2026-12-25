# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One flat name space: the root of the install, its group folders (c2vtree.GROUPS) and the top of kit/.

The root holds the scheduler, the commands an operator types, c2vtree.py and siteconf.py. Everything else is in the
group folders, under flat names (`import evidence`, `import supply`), found at the place of the install root on
sys.path (c2vtree.py). A group folder holds two kinds of file, and this test names which is which:

- a program (PROGRAMS below): started or named by its path (a driver, the node's programs, a Blender script, a
  module the sandbox mounts or a task folder gets a copy of, a command of the pool), or imported and started;
- a library: every other .py, only imported.

That holds only as long as, read from the text of the programs (nothing is imported or run here):

1. every folder at the top of the install is one this test knows, or a group folder; a group folder holds .py and
   .sh files and nothing else (no folder, no package, no data), is not empty and is not named like a module. The
   programs in the root are the ones this test names and no other: a module that is put there again is seen.
2. no module name exists twice among the root, the group folders and the top of kit/ (inside Blender the worker
   has kit/ first on sys.path, then the root, which answers for the group folders), no file name exists twice
   among the root and the group folders (c2vtree.find() would give the first and never the second), and no module
   of a group folder is named like a module of the standard library.
3. the bootstrap line.
   a. every program outside the group folders that imports a module of a group folder imports c2vtree at its top,
      earlier in the file: without it the module is not found, and where the import is optional (`try: import
      closure`) the program would take its other branch without a word. One other form holds: a program that
      imports group modules only inside functions may import c2vtree as the first statement of its
      `if __name__ == '__main__':` instead; then every program of the install that imports it has c2vtree at its
      own top. The kit runs in the sandbox, where the install is not: the modules of SANDBOX reach it as files the
      sandbox shows beside it (box.sh: ~/proof; a task folder), so the kit imports those without c2vtree, and
      each of them loads with nothing but its neighbours of SANDBOX (3c). For every other module the kit is held
      to the rule like any program; the imports that are carried out where another program has done the bootstrap
      are named one by one, with the reason (ELSEWHERE), and an entry that names no import any more fails.
   b. a program of a group folder that has a command line is started with its own folder first on sys.path, not
      the root: before the first module of the tree it imports at its top it puts the install root there and
      imports c2vtree (`sys.path.insert(0, ROOT)`, then `import c2vtree`), at its top or as the first statements
      of an `if __name__ == '__main__':` that stands before that import; one that imports modules of the tree
      only inside its functions has the two lines at its top or at the start of its `if __name__ == '__main__':`.
   c. a module of SANDBOX imports, at its top, no module of the tree but those of SANDBOX and no c2vtree, unless
      the import is optional (in a `try`) or belongs to its command line (under `if __name__ == '__main__':`).
4. every optional import of a module of this install names one that c2vtree.find() finds.
5. a library has no command line and does not look for the install beside itself (no `__main__`, no sys.argv, no
   argparse, no `__file__`); the install root is c2vtree.ROOT. A program may have a command line, and it never
   takes its own folder for the install: wherever it says `__file__` it says the folder above its own
   (`Path(__file__).resolve().parent.parent`). The one program that means its own folder is named here with the
   reason (OWN_FOLDER).

With no group folder (GROUPS = ()) parts 3 and 5 have nothing to look at; 1, 2 and 4 hold for the root alone."""
import ast
import re
import sys
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402

assert c2vtree.ROOT == tree, c2vtree.ROOT
GROUPS = list(c2vtree.GROUPS)
KNOWN = {'docs', 'films', 'hero', 'judge', 'kit', 'roles', 'scenes', 'tests', 'tools', 'trials',
         'kit_bare'}                                 # kit_bare: made by mkbare.sh in an install that ran the hero experiment
ASIDE = {'__pycache__', '.git'}
ROOT_PROGRAMS = {'c2vtree.py', 'siteconf.py', 'sched.py',                                       # the two every program needs, the scheduler
                 'configref.py', 'gate.py', 'redo.py', 'records.py', 'report.py', 'poolreport.py', 'usage.py', 'restart.sh'}   # what an operator types
PROGRAMS = set("""
    adopt agent ask beats compare dnexp dnexp_job farmfit farmjanitor farmprice fileio film flow fq hero hold lanes lib lookfarm
    masterpeak mkchome mkrun morehomes notify pilots profiles proofrun pworker realcheck refonly release relock relook relook_job
    second supply take variant""".split())           # in a group folder and no library: started or named by its path (see above)
SANDBOX = {'fq', 'farmprice', 'farmfit', 'lookfarm', 'fileio'}      # also loaded where the install is not: ~/proof (box.sh), a task folder
ELSEWHERE = {                                        # (file, module): an import that is carried out where another program has done the bootstrap, or none is needed
    ('kit/lockqueue.py', 'flow'): 'inside worker(), which runs in node/pworker.py: that program has imported c2vtree (3b)',
    ('kit/lockqueue.py', 'release'): 'the same',
    ('hero/herobuild.py', 'hero'): 'runs in the sandbox as out/herobuild.py: `hero` there is the module the hero session wrote beside it',
}
OWN_FOLDER = {'fq': 'sys.path.insert(0, str(Path(__file__).resolve().parent))'}    # farmprice.py and farmfit.py are beside it, here and in ~/proof
ROOT_FORM = re.compile(r'Path\(__file__\)\.resolve\(\)\.parent\.parent(?![\w.]*\.parent)')


def py(folder):
    return sorted(p for p in folder.glob('*.py'))


def parse(path):
    return ast.parse(path.read_text(), filename=str(path))


def imports(mod):
    """(line, top-level name, at the top of the module?) of every import statement, anywhere in the file."""
    out = []

    def walk(node, top):
        for ch in ast.iter_child_nodes(node):
            inner = top and not isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda))
            if isinstance(ch, ast.Import):
                out.extend((ch.lineno, a.name.split('.')[0], top) for a in ch.names)
            elif isinstance(ch, ast.ImportFrom) and not ch.level and ch.module:
                out.append((ch.lineno, ch.module.split('.')[0], top))
            walk(ch, inner)

    walk(mod, True)
    return sorted(out)


def is_main(st):
    """`if __name__ == '__main__':` at the top of a module."""
    t = st.test if isinstance(st, ast.If) else None
    return isinstance(t, ast.Compare) and isinstance(t.left, ast.Name) and t.left.id == '__name__'


def is_c2vtree(st):
    return isinstance(st, ast.Import) and st.names[0].name == 'c2vtree'


def is_root_first(st):
    """`sys.path.insert(0, ...)`: a statement at the top that puts a folder first on sys.path (also under an `if`, as
    `if str(HERE) not in sys.path:`)."""
    if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) or is_main(st):
        return False
    for c in ast.walk(st):
        if (isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == 'insert' and isinstance(c.func.value, ast.Attribute)
                and c.func.value.attr == 'path' and isinstance(c.func.value.value, ast.Name) and c.func.value.value.id == 'sys'
                and len(c.args) == 2 and isinstance(c.args[0], ast.Constant) and c.args[0].value == 0):
            return True
    return False


def command_line(mod):
    """Whether the module has a command line: an `if __name__` at its top, or sys.argv / parse_args read at its top."""
    for st in mod.body:
        if is_main(st):
            return True
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        for node in ast.walk(st):
            if isinstance(node, ast.Attribute) and node.attr in ('argv', 'parse_args'):
                return True
    return False


# ---------------------------------------------------------------- 1. the folders
assert len(set(GROUPS)) == len(GROUPS) and all(g and '/' not in g and g not in KNOWN for g in GROUPS), GROUPS
dirs = {p.name for p in tree.iterdir() if p.is_dir()} - ASIDE
missing = [g for g in GROUPS if g not in dirs]
assert not missing, 'c2vtree.GROUPS names folders that are not there: %s' % missing
unknown = sorted(d for d in dirs - KNOWN - set(GROUPS) if any((tree / d).rglob('*.py')))
assert not unknown, ('a folder with programs that is neither known to this test nor in c2vtree.GROUPS: %s (its modules are not on '
                     'sys.path, not pinned and not read for docs/CONFIG.md)' % unknown)
for g in GROUPS:
    odd = sorted(p.name for p in (tree / g).iterdir() if p.name not in ASIDE and (p.is_dir() or p.suffix not in ('.py', '.sh') or p.name == '__init__.py'))
    assert not odd, 'the group folder %s/ holds something that is neither a .py nor a .sh file: %s' % (g, odd)
    assert py(tree / g) or list((tree / g).glob('*.sh')), 'the group folder %s/ is empty' % g
at_root = {p.name for p in tree.iterdir() if p.is_file() and p.suffix in ('.py', '.sh')}
assert at_root == ROOT_PROGRAMS, ('the programs in the root of the install are not the ones this test names: %s is there and not named, %s is named '
                                  'and not there (a program belongs in the group folder of what it does)'
                                  % (sorted(at_root - ROOT_PROGRAMS), sorted(ROOT_PROGRAMS - at_root)))

# ---------------------------------------------------------------- 2. one name, one module
where = {}
for folder in [tree] + [tree / g for g in GROUPS] + [tree / 'kit']:
    for p in py(folder):
        where.setdefault(p.stem, []).append(str(p.relative_to(tree)))
for p in (tree / 'kit').iterdir():                  # a package at the top of the kit is a name too (`import flora`)
    if p.is_dir() and (p / '__init__.py').is_file():
        where.setdefault(p.name, []).append(str(p.relative_to(tree)) + '/')
twice = {n: w for n, w in where.items() if len(w) > 1}
assert not twice, 'a module name exists twice among the root, the group folders and the top of kit/: %s' % twice
files = {}
for folder in [tree] + [tree / g for g in GROUPS]:
    for p in folder.iterdir():
        if p.is_file() and p.suffix in ('.py', '.sh'):
            files.setdefault(p.name, []).append(str(p.relative_to(tree)))
twice = {n: w for n, w in files.items() if len(w) > 1}
assert not twice, 'a file name exists twice among the root and the group folders (c2vtree.find gives the first): %s' % twice
group_modules = {p.stem: p for g in GROUPS for p in py(tree / g)}
std = sorted(set(group_modules) & set(sys.stdlib_module_names))
assert not std, 'a module of a group folder has the name of a module of the standard library: %s' % std
named = sorted(set(GROUPS) & set(where))
assert not named, 'a group folder has the name of a module: %s' % named
stale = sorted((PROGRAMS | SANDBOX | set(OWN_FOLDER)) - set(group_modules))
assert not stale and SANDBOX <= PROGRAMS and set(OWN_FOLDER) <= PROGRAMS, 'this test names programs that are in no group folder: %s' % stale
libraries = {n: p for n, p in group_modules.items() if n not in PROGRAMS}

# ---------------------------------------------------------------- 3a. the bootstrap line, outside the group folders
def starts_with_c2vtree(mod):
    """`import c2vtree` is the first statement of the module's `if __name__ == '__main__':`."""
    return any(is_main(st) and is_c2vtree(st.body[0]) for st in mod.body)


programs = [p for p in tree.rglob('*.py')
            if not ({'tests', 'kit_bare'} | ASIDE) & set(p.relative_to(tree).parts[:-1]) and p.relative_to(tree).parts[0] not in GROUPS]
late, users, at_start, rows_of, beside, elsewhere = [], 0, {}, {}, 0, set()
for p in programs:
    mod = parse(p)
    rows = rows_of[p] = imports(mod)
    in_kit = p.relative_to(tree).parts[0] == 'kit'
    rel = str(p.relative_to(tree))
    needs = [(line, name, top) for line, name, top in rows if name in group_modules and not (in_kit and name in SANDBOX) and (rel, name) not in ELSEWHERE]
    elsewhere |= {(rel, name) for line, name, top in rows if (rel, name) in ELSEWHERE}
    beside += sum(1 for line, name, top in rows if in_kit and name in SANDBOX)
    first = min((line for line, name, top in needs), default=None)
    if first is None:
        continue
    users += 1
    boot = min((line for line, name, top in rows if name == 'c2vtree' and top), default=None)
    if boot is not None and boot < first:
        continue
    if starts_with_c2vtree(mod) and not any(top for line, name, top in needs):
        at_start[p.stem] = p
        continue
    late.append('%s (line %d imports %s%s)' % (p.relative_to(tree), first, next(n for l, n, t in needs if l == first),
                                                '; c2vtree only at line %d' % boot if boot else '; no import of c2vtree at its top'))
assert not late, 'a program imports a module of a group folder before it imports c2vtree: %s' % '; '.join(late)
assert elsewhere == set(ELSEWHERE), 'this test excuses imports that are not there any more: %s' % sorted(set(ELSEWHERE) - elsewhere)
for p in programs:                                   # who imports a program that has c2vtree only at the start of its command line
    if p.relative_to(tree).parts[0] == 'kit' or p.stem in at_start:
        continue
    for line, name, top in rows_of[p]:
        if name in at_start and not any(n == 'c2vtree' and t and l < line for l, n, t in rows_of[p]):
            late.append('%s (line %d imports %s, which imports group modules inside its functions)' % (p.relative_to(tree), line, name))
assert not late, 'a program imports one that needs the group folders, and has no import of c2vtree at its top before it: %s' % '; '.join(late)

# ---------------------------------------------------------------- 3b. the bootstrap lines of a started program in a group folder
ours_all = set(group_modules) | {p.stem for p in py(tree)}


def booted_before(mod, first):
    """The line of `import c2vtree` that follows `sys.path.insert(0, ...)`, both before line `first` (None: anywhere): at
    the top of the module, or as the first statements of an `if __name__ == '__main__':` there. None: there is none."""
    for body in [mod.body] + [st.body[:2] for st in mod.body if is_main(st)]:
        put = None
        for st in body:
            if first is not None and st.lineno >= first:
                break
            if is_root_first(st):
                put = st.lineno
            elif is_c2vtree(st) and put is not None:
                return st.lineno
    return None


started, unbooted = 0, []
for name in sorted(PROGRAMS):
    p = group_modules[name]
    mod = parse(p)
    if not command_line(mod):
        continue
    started += 1
    rows = [(line, n, top) for line, n, top in imports(mod) if n in ours_all and n != 'c2vtree']
    if not rows:
        continue
    first = min((line for line, n, top in rows if top), default=None)      # at the top: carried out when the file is loaded, in this order
    if booted_before(mod, first) is None:                                   # inside functions only: carried out later, after the whole top
        unbooted.append('%s (line %d imports %s)' % (p.relative_to(tree), first or rows[0][0], next(n for l, n, t in rows if l == (first or rows[0][0]))))
assert not unbooted, ('a program of a group folder is started with its own folder on sys.path and imports a module of the tree before it has put '
                      'the install root there and imported c2vtree: %s' % '; '.join(unbooted))

# ---------------------------------------------------------------- 3c. what the sandbox shows beside the kit loads there
alone = []
for name in sorted(SANDBOX):
    mod = parse(group_modules[name])
    tried = {n.lineno for st in ast.walk(mod) if isinstance(st, ast.Try) for b in st.body for n in ast.walk(b) if isinstance(n, (ast.Import, ast.ImportFrom))}
    guarded = {n.lineno for st in mod.body if is_main(st) for n in ast.walk(st) if isinstance(n, (ast.Import, ast.ImportFrom))}
    for line, n, top in imports(mod):
        if top and n in ours_all and n not in SANDBOX and n != 'c2vtree' and line not in tried | guarded:
            alone.append('%s line %d imports %s' % (group_modules[name].relative_to(tree), line, n))
        if top and n == 'c2vtree' and line not in guarded:
            alone.append('%s line %d imports c2vtree at its top, where a copy outside the install has none' % (group_modules[name].relative_to(tree), line))
assert not alone, 'a module that is also loaded where the install is not needs more than its neighbours there: %s' % '; '.join(alone)

# ---------------------------------------------------------------- 4. optional imports
ours = {}
for p in tree.rglob('*.py'):                         # every module of this install outside the kit and the tests, wherever it is
    rel = p.relative_to(tree).parts
    if not ({'tests', 'kit', 'kit_bare', 'hero', 'docs', 'tools', 'trials'} | ASIDE) & set(rel[:-1]):
        ours.setdefault(p.stem, []).append(p)
silent, optional = [], 0
for p in programs + sorted(group_modules.values()):
    for node in ast.walk(parse(p)):
        if not isinstance(node, ast.Try):
            continue
        for name in {n for line, n, top in imports(ast.Module(body=node.body, type_ignores=[]))}:
            if name not in ours:
                continue
            optional += 1
            if not c2vtree.has(name + '.py'):
                silent.append('%s line %d: `%s` is at %s, where c2vtree does not look' % (
                    p.relative_to(tree), node.lineno, name, [str(x.relative_to(tree)) for x in ours[name]]))
assert not silent, 'an optional import would fail without a word: %s' % '; '.join(silent)

# ---------------------------------------------------------------- 5. a library is a library; a program does not take its folder for the install
grown = []
for name, p in sorted(libraries.items()):
    for node in ast.walk(parse(p)):
        what = None
        if isinstance(node, ast.Name) and node.id in ('__file__', '__name__'):
            what = node.id
        elif isinstance(node, ast.Constant) and node.value == '__main__':
            what = "'__main__'"
        elif isinstance(node, ast.Attribute) and node.attr == 'argv' and isinstance(node.value, ast.Name) and node.value.id == 'sys':
            what = 'sys.argv'
        elif isinstance(node, (ast.Import, ast.ImportFrom)) and 'argparse' in [a.name for a in node.names] + [getattr(node, 'module', None)]:
            what = 'argparse'
        if what:
            grown.append('%s line %d: %s' % (p.relative_to(tree), node.lineno, what))
assert not grown, ('a library of a group folder has a command line or looks for the install beside itself (a program that is started by its '
                   'path is named in PROGRAMS of this test; the install root is c2vtree.ROOT): %s' % '; '.join(grown))
beside_itself, said = [], 0
for name in sorted(PROGRAMS):
    p = group_modules[name]
    lines = p.read_text().split('\n')
    at = {}
    for node in ast.walk(parse(p)):
        if isinstance(node, ast.Name) and node.id == '__file__':
            at[node.lineno] = at.get(node.lineno, 0) + 1
    for lineno, n in sorted(at.items()):
        said += n
        line = lines[lineno - 1]
        if name in OWN_FOLDER and line.split('#')[0].strip() == OWN_FOLDER[name]:
            continue
        if len(ROOT_FORM.findall(line.split('  #')[0])) != n:
            beside_itself.append('%s line %d: %s' % (p.relative_to(tree), lineno, line.strip()[:120]))
assert not beside_itself, ('a program of a group folder says `__file__` and not the folder above its own (Path(__file__).resolve().parent.parent): '
                           'its own folder is not the install: %s' % '; '.join(beside_itself))
print('tree_names: %d group folders with %d libraries and %d programs, %d programs in the root; %d module names among the root, the group folders and '
      'the top of kit/, none twice; %d programs outside the folders import a group module, each after c2vtree%s (the kit imports %d times what the '
      'sandbox shows beside it); %d programs of the folders have a command line, each puts the root on sys.path and imports c2vtree before its '
      'first module of the tree; %d optional imports of modules of the install, all found; `__file__` %d times in the programs, each the folder above '
      '(but the %d named in OWN_FOLDER)'
      % (len(GROUPS), len(libraries), len(PROGRAMS), len(at_root), len(where), users,
         ' (%s: at the start of its command line, it imports them inside functions)' % ', '.join(sorted(at_start)) if at_start else '',
         beside, started, optional, said, len(OWN_FOLDER)))
