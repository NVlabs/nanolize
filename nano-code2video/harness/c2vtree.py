# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Where the programs of this install are.

The root of the install holds the documents, the scheduler (sched.py) and the commands an operator types
(gate.py, redo.py, restart.sh, records.py, report.py, poolreport.py, usage.py, configref.py), beside this module
and siteconf.py. Everything else is in the folders named in GROUPS, by what it does: the programs that are
started or named by their path (the drivers, the node agent, the Blender scripts, the modules the sandbox mounts,
the pool's programs; Python and shell) and the modules that are only imported. All of them keep their flat names
(`import evidence`, `import supply`, never `import common.evidence`; the folders are not packages), and
find('NAME.py') / find('NAME.sh') gives the path of a program wherever it is. Importing this module makes the
place the install root has on sys.path answer for those folders too: a name that is not in the root is looked
for in the group folders, at that very place in the search order. So every name resolves as it did when all
modules were in the root, whatever stands in front of the root or behind it, and however often a program puts
the root in front again. sys.path itself is not changed.

A program that imports a module of a group folder imports this module first. A program in a group folder that
is started by its path puts the install root (the folder above its own) on sys.path first, because the folder
of the script is not the root, and then imports this module. tests/more/tree_names.py holds that, and that no
module name exists twice among the root, the folders and the top of kit/. pool/release.py (the pin),
configref.py (the settings) and docs/mapref.py (the map) read GROUPS.

Standard library only: it is imported inside Blender (node/pworker.py) and by pool/release.py."""
import importlib.machinery
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
_SELF = str(ROOT / 'c2vtree.py')
GROUPS = ('common', 'stages', 'lanework', 'checks', 'filmwork', 'node', 'drivers', 'pool')


def folders(root=None):
    """The folders that hold the programs of an install: its root, then the group folders.
    root: another copy of this install, laid out like it (a test's copy); this install when not given."""
    root = ROOT if root is None else Path(root)
    return [root] + [root / g for g in GROUPS]


def find(name, root=None):
    """The file NAME (`evidence.py`) of an install, in its root or in one of its group folders."""
    for d in folders(root):
        if (d / name).is_file():
            return d / name
    raise FileNotFoundError('%s is no program of %s' % (name, ROOT if root is None else root))


def has(name, root=None):
    """Whether find(name, root) would find the file."""
    return any((d / name).is_file() for d in folders(root))


_LOADERS = ((importlib.machinery.ExtensionFileLoader, importlib.machinery.EXTENSION_SUFFIXES),
            (importlib.machinery.SourceFileLoader, importlib.machinery.SOURCE_SUFFIXES),
            (importlib.machinery.SourcelessFileLoader, importlib.machinery.BYTECODE_SUFFIXES))


class _Entry:
    """What the place of an install root on sys.path finds: the files of the root, then those of its group folders.

    A name the root does not have is looked up in a list of the names in the group folders, and only a folder that
    has it is asked: a name of the standard library costs no more than it did when all modules were in the root.
    The list is read when it is first needed and again when it is more than a second old, so a file put into a
    group folder while the program runs is found a second later at the latest (or at once after
    importlib.invalidate_caches(), which the import system asks for after any file made while it runs)."""

    def __init__(self, path, groups, root=None):
        if not os.path.isabs(path):                 # as the usual finder: the folder it is now, wherever the program goes later
            path = os.path.join(os.getcwd(), path)
        self.path = path
        self.root = root or importlib.machinery.FileFinder(path, *_LOADERS)
        self.folders = [os.path.join(path, g) for g in groups]
        self.finders = {}                           # group folder -> its finder, made when a name is first looked for in it
        self.names, self.listed = None, 0.0         # name -> the group folders with an entry `name` or `name.*`; when it was read

    def _names(self):
        names = {}
        for folder in self.folders:
            try:
                entries = os.listdir(folder)
            except OSError:
                continue
            for stem in {e.partition('.')[0] for e in entries}:
                names.setdefault(stem, []).append(folder)
        return names

    def find_spec(self, name, target=None):
        spec = self.root.find_spec(name, target)
        if spec is not None and spec.loader is not None:
            return spec
        if self.names is None or time.monotonic() - self.listed > 1:
            self.names, self.listed = self._names(), time.monotonic()
        for folder in self.names.get(name.rpartition('.')[2], ()):
            if folder not in self.finders:
                self.finders[folder] = importlib.machinery.FileFinder(folder, *_LOADERS)
            found = self.finders[folder].find_spec(name, target)
            if found is not None and found.loader is not None:
                return found
            spec = spec or found                    # a folder without __init__.py counts only if no module of that name follows
        return spec

    def invalidate_caches(self):
        self.root.invalidate_caches()
        self.names = None
        for finder in self.finders.values():
            finder.invalidate_caches()


def _groups(path):
    """The group folders of the install whose root is `path`: this install's, or what the c2vtree.py of a copy of
    it says (a test's copy, a frozen install, on sys.path of the same interpreter). None: no install root."""
    said = os.path.join(path, 'c2vtree.py')
    try:
        if os.path.samefile(said, _SELF):
            return GROUPS
        with open(said, encoding='utf-8') as f:
            line = re.search(r'^GROUPS = \((.*)\)$', f.read(), re.M)
        return tuple(re.findall(r"'([^']+)'", line.group(1))) if line else None
    except (OSError, ValueError):
        return None


def _hook(path):
    groups = _groups(path or os.curdir)
    if not groups:                                  # not an install root, or one without group folders: the usual finder
        raise ImportError('no install with group folders', path=path)
    return _Entry(path or os.curdir, groups)


_hook.c2vtree = True


def add():
    """Make the place of the install root on sys.path answer for the group folders. Nothing to do without groups;
    harmless when done before."""
    if not GROUPS:
        return
    if not any(getattr(h, 'c2vtree', False) for h in sys.path_hooks):
        sys.path_hooks.insert(0, _hook)             # for the places on sys.path that are first searched from now on
    for path, finder in list(sys.path_importer_cache.items()):     # and the places searched before: an install root among them
        if type(finder) is importlib.machinery.FileFinder:         # keeps its finder (and the folder it stood for), the groups behind it
            groups = _groups(finder.path)
            if groups:
                sys.path_importer_cache[path] = _Entry(finder.path, groups, finder)


add()
