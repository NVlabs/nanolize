# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""out/build.py of a scene with settings. Given; its interface is fixed.

It is the build script of the kit (~/kit/build.py: read its header for the options, they are all here) with one
option more:

    blender -b --factory-startup -t 8 -P out/build.py -- [the options of ~/kit/build.py] [--set NAME=VALUE ...]

--set NAME=VALUE builds the scene with another value of one of its settings (the `settings` of contracts.json; a
module reads them with `import settings; settings.get(NAME)`, see out/settings.py, which is given as well). Without
--set the scene is built with the defaults, which is the film. out/preview/build_report.json then has `settings`:
the values of this build (`values`), those that were asked for (`given`), the settings no code read (`unread`) and
the names code asked for that the contract does not have (`undeclared`). With --preview and no --shot every shot is
set up in a Blender of its own: a setting counts as read when the build of one shot read it. A file saved with
--save carries the values it was built with (the scene's custom property `c2v_settings`).

Why a file of its own: a scene that has no settings gets the kit's build script exactly as it always was, and this
one runs that same script, so the two cannot drift apart. A scene whose build script is another one (out/build_base.py
is given beside this file) is built by that one, with the same option more.
"""
import json
import os
import sys
import time

import bpy

KIT = '/home/c2v/kit'
HERE = os.path.dirname(os.path.abspath(__file__))
READS = 'C2V_SET_READS'                             # a folder: the builds of the single shots leave their reports there


def take_sets(argv):
    """The --set items of the command line, taken out of it: the kit's script does not know the option."""
    if '--' not in argv:
        return []
    at, items, rest = argv.index('--') + 1, [], []
    a = argv[at:]
    i = 0
    while i < len(a):
        if a[i] == '--set':
            if i + 1 >= len(a):
                raise SystemExit('build.py: --set takes NAME=VALUE')
            items.append(a[i + 1])
            i += 2
        else:
            rest.append(a[i])
            i += 1
    argv[at:] = rest
    return items


def module():
    """The settings module under the name the scene's code imports: the given one beside this file, else the kit's."""
    import importlib.util
    for d in (HERE, os.path.join(KIT, 'sets')):
        p = os.path.join(d, 'settings.py')
        if os.path.isfile(p):
            spec = importlib.util.spec_from_file_location('settings', p)
            m = sys.modules['settings'] = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            return m
    raise SystemExit('build.py: no settings.py beside this file and none in the kit')


def contract():
    try:
        with open(os.path.join(HERE, 'contracts.json')) as f:
            con = json.load(f)
        return con if isinstance(con, dict) else {}
    except (OSError, ValueError):
        return {}


def merged(reports):
    """One report for the builds of several shots: a setting is unread only if no build read it, a name is undeclared
    if one build asked for it; builds that did not agree on the values are a problem and are named."""
    out = dict(reports[0])
    out['unread'] = sorted(set.intersection(*[set(r.get('unread') or []) for r in reports]))
    out['undeclared'] = sorted(set().union(*[set(r.get('undeclared') or []) for r in reports]))
    problems = []
    for r in reports:
        for p in r.get('problems') or []:
            if p not in problems:
                problems.append(p)
    if any(r.get('values') != out.get('values') or r.get('given') != out.get('given') for r in reports):
        problems.append('the builds of the shots did not have the same values of the settings')
    out.pop('problems', None)
    if problems:
        out['problems'] = problems
    return out


def patch(path, rep, since):
    """Put `settings` into the report the kit's script has just written. A report from before this build is left."""
    try:
        if os.path.getmtime(path) < since - 2:
            return
        with open(path) as f:
            full = json.load(f)
        full['settings'] = rep
        tmp = path + '.%d.tmp' % os.getpid()
        with open(tmp, 'w') as f:
            json.dump(full, f, indent=1)
        os.replace(tmp, path)
    except (OSError, ValueError) as e:
        print('BUILD settings: the report could not be completed:', e)


def leave(folder, rep):
    """The report of this build for the build that started it (the preview of every shot)."""
    try:
        tmp = os.path.join(folder, '.%d.tmp' % os.getpid())
        with open(tmp, 'w') as f:
            json.dump(rep, f)
        os.replace(tmp, os.path.join(folder, '%d-%d.json' % (os.getpid(), time.time() * 1000)))
    except OSError as e:
        print('BUILD settings: the report could not be handed up:', e)


def collect(folder):
    out = []
    for n in sorted(os.listdir(folder)):
        if n.endswith('.json'):
            try:
                with open(os.path.join(folder, n)) as f:
                    out.append(json.load(f))
            except (OSError, ValueError):
                pass
    return out


def run():
    if KIT not in sys.path:
        sys.path.insert(0, KIT)
    try:
        import samehash
    except ImportError:                                 # a kit of the run's own, older than this script
        print('BUILD note: the kit has no samehash.py: a build that depends on hash() or on the order of a set differs from run to run')
    else:
        samehash.start()                                # before anything is taken from the command line or left on the disk
    began = time.time()
    items = take_sets(sys.argv)
    sets = module()
    sets.for_build(contract(), items)               # a setting or a value the contract does not have ends the build here
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    every = '--preview' in a and '--shot' not in a  # each shot in a Blender of its own (the kit's script starts them)
    given = sets.state()['given']
    # The Blenders of the single shots are started by the kit's script, without --set: they get the values this way.
    os.environ[sets.ENV] = sets.environment(given)
    up = os.environ.get(READS)
    reads = None
    if every:
        reads = os.path.join(HERE, '.settings-reads-%d' % os.getpid())      # a name the kit's script does not copy
        os.makedirs(reads, exist_ok=True)
        os.environ[READS] = reads

    @bpy.app.handlers.persistent
    def stamp(*_):
        text = json.dumps(sets.values(), sort_keys=True)
        for sc in bpy.data.scenes:                  # a saved file says which version of the scene it is
            sc['c2v_settings'] = text
    bpy.app.handlers.save_pre.append(stamp)

    src = os.path.join(HERE, 'build_base.py')       # a scene whose build script is not the kit's own (a scene led by data:
    if not os.path.isfile(src):                     # the kit's with a tail): given beside this file, and run in its place
        src = os.path.join(KIT, 'build.py')
    with open(src) as f:
        code = compile(f.read(), src, 'exec')
    try:
        exec(code, {'__name__': '__main__', '__file__': os.path.abspath(__file__), '__builtins__': __builtins__})
    finally:
        rep = sets.build_report()
        if every:
            import shutil
            below = collect(reads)
            if below:                               # this process built nothing itself: it says what the builds of the shots said
                rep = merged(below)
                print('BUILD settings of %d builds: unread %s, undeclared %s' % (len(below), rep['unread'], rep['undeclared']))
            shutil.rmtree(reads, ignore_errors=True)
        elif up and os.path.isdir(up):
            leave(up, rep)
        patch(os.path.join(HERE, 'preview', 'build_report.json'), rep, began)


run()
