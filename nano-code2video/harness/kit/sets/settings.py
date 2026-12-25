# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Settings of a scene: named values the same scene can be built again with (the weather, the time of day, a prop
that is there or not), so that a second film differs from the first in that one thing and in nothing else.

    contracts.json:  "settings": {"dial": {"default": "roman", "values": ["roman", "arabic"], "what": "...", "data": false}}
    a build:         blender ... -P out/build.py -- --shot S1 --set dial=arabic          (--set may be given more than once)
    other programs:  python3 out/simulate.py --set dial=arabic                           (the same flag, anywhere on the line)
    at a shell:      C2V_SET='{"dial": "arabic"}' python3 out/simulate.py                (a JSON object; a convenience only:
                     the harness starts its tasks with an empty environment and always passes --set)
    in a module:     import settings
                     if settings.get('dial') == 'roman': ...

This file is given to a scene that has settings as out/settings.py, beside out/build.py (the build script that
knows --set); the harness reads the copy in its kit (kit/sets/). A scene without settings has neither, and the name
`settings` means nothing there.

get(NAME) is the value this process was started with: the one given with --set, else the one in C2V_SET, else the
`default` of the contract. Nothing else is read, so a process started without either gives the film as it was made.
The contract is the contracts.json next to the program that runs (out/), so a program outside Blender needs no
argument for it.
An entry of the block may be written short: a list is its `values` with the first as default, a single value is a
default that any value of the same kind may replace. `data: true` says that the setting changes what the scene's
data program computes; every other setting must leave that data as it is (variant.py checks it).

A --set that names a setting the contract does not have, or a value that is not among its `values`, is an error at
once: a variant that silently renders the film again is worse than none. report() says which settings no code asked
for; build.py writes that into out/preview/build_report.json (`settings`) and prints it.

Plain Python: no bpy, no numpy. The harness reads this file too (norm(), for the contract a lead hands over)."""
import json
import math
import os
import re
import sys

ENV = 'C2V_SET'
NAME = re.compile(r'[A-Za-z][A-Za-z0-9_]*\Z')
MOST = 12                                           # settings in one contract: each is a film somebody may ask for

_S = None                                           # the state of this process, made at the first question


def scalar(v):
    return isinstance(v, (str, int, float, bool)) and (not isinstance(v, float) or math.isfinite(v))


def norm(block):
    """A `settings` block as every reader wants it: {name: {default, what, data[, values]}}, and what was wrong with
    the block as written (texts; an entry that cannot be used is left out and named there). Never raises."""
    out, problems = {}, []
    if block is None:
        return out, problems
    if not isinstance(block, dict):
        return out, ['"settings" is not an object: left out']
    for name, e in block.items():
        if not isinstance(name, str) or not NAME.match(name):
            problems.append('setting %r: a name is letters, digits and _ and starts with a letter: left out' % (name,))
            continue
        if len(out) >= MOST:
            problems.append('more than %d settings: %s left out' % (MOST, name))
            continue
        if isinstance(e, list):
            e = dict(values=e)
        elif scalar(e):
            e = dict(default=e)
        if not isinstance(e, dict):
            problems.append('setting %s: neither an object, a list of values nor a value: left out' % name)
            continue
        values = e.get('values')
        if values is not None and (not isinstance(values, list) or not values or not all(scalar(v) for v in values)):
            problems.append('setting %s: "values" is not a list of texts, numbers or true/false: left out' % name)
            continue
        if values:
            values = [v for i, v in enumerate(values) if not any(same(v, w) for w in values[:i])]
        default = e.get('default', values[0] if values else None)
        if not scalar(default):
            problems.append('setting %s: no usable "default": left out' % name)
            continue
        if values and not any(same(default, v) for v in values):
            problems.append('setting %s: default %r is not among its values: added to them' % (name, default))
            values = [default] + values
        row = dict(default=default, what=str(e.get('what') or '').strip(), data=e.get('data') is True)
        if values:
            row['values'] = values
        out[name] = row
    return out, problems


def same(a, b):
    """Equal as settings are: true is not 1, and "1" is not 1."""
    return type(a) is type(b) and a == b or (not isinstance(a, (bool, str)) and not isinstance(b, (bool, str)) and a == b)


def shown(v):
    """A value as it is written after NAME= on a command line."""
    return v if isinstance(v, str) else json.dumps(v)


def typed(name, v, entry):
    """The value of setting NAME that `v` stands for (a text from a command line, or a JSON value). ValueError when
    the setting does not take it."""
    if not scalar(v):
        raise ValueError('setting %s needs a text, finite number or switch' % name)
    values = entry.get('values')
    if values:
        for w in values:
            if same(v, w) or (isinstance(v, str) and v == shown(w)):
                return w
        raise ValueError('setting %s has no value %r (it has: %s)' % (name, v, ', '.join(shown(w) for w in values)))
    d = entry['default']
    if not isinstance(v, str) or isinstance(d, str):
        if type(v) is type(d) or (not isinstance(v, (bool, str)) and not isinstance(d, (bool, str))):
            return v
        raise ValueError('setting %s takes a value like %s, not %r' % (name, shown(d), v))
    try:                                            # a text from a command line for a setting that is a number or a switch
        if isinstance(d, bool):
            return {'true': True, 'on': True, '1': True, 'false': False, 'off': False, '0': False}[v.strip().lower()]
        if isinstance(d, int) and re.fullmatch(r'[+-]?[0-9]+', v.strip()):
            return int(v)
        x = float(v)
        if not math.isfinite(x):
            raise ValueError
        return int(x) if isinstance(d, int) and x == int(x) else x
    except (KeyError, ValueError):
        raise ValueError('setting %s takes a value like %s, not %r' % (name, shown(d), v))


def pairs(items):
    """['dial=arabic', ...] as [(name, text)]. ValueError for an item that is not NAME=VALUE."""
    out = []
    for it in items or []:
        name, eq, value = str(it).partition('=')
        if not eq or not NAME.match(name.strip()) or not value.strip():
            raise ValueError('--set takes NAME=VALUE, not %r' % (it,))
        out.append((name.strip(), value.strip()))
    return out


def chosen(declared, items=None, env=None):
    """{name: value} of what was asked for: C2V_SET first, then --set over it. ValueError for a setting or a value
    the contract does not have."""
    asked = []
    if env and str(env).strip():
        try:
            obj = json.loads(env)
        except ValueError:
            obj = None
        if not isinstance(obj, dict):
            raise ValueError('%s is not a JSON object: %r' % (ENV, str(env)[:120]))
        asked += list(obj.items())
    asked += pairs(items)
    out = {}
    for name, v in asked:
        if name not in declared:
            raise ValueError('no setting %r in contracts.json (it has: %s)' % (name, ', '.join(sorted(declared)) or 'none'))
        out[name] = typed(name, v, declared[name])
    return out


def find_contract():
    """contracts.json of the scene this process works on: next to the script it runs (a build, a module's own test,
    the data program), else in ./out, else here. None when there is none."""
    a, dirs = sys.argv, []
    for i, k in enumerate(a[:-1]):
        if k in ('-P', '--python'):
            dirs.append(os.path.dirname(os.path.abspath(a[i + 1])))
    if a and a[0] and not os.path.basename(a[0]).startswith('blender'):
        dirs.append(os.path.dirname(os.path.abspath(a[0])))
    for d in dirs + [os.path.abspath('out'), os.path.abspath('.')]:
        p = os.path.join(d, 'contracts.json')
        if os.path.isfile(p):
            return p
    return None


def command_line():
    """The --set items of this process: after `--` in Blender (what comes before belongs to Blender), anywhere otherwise."""
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    return [a[i + 1] for i, k in enumerate(a[:-1]) if k == '--set']


def use(contract=None, items=None, env=None):
    """Fix the settings of this process. contract: the contract (a dict), its path, or None to look for it; items:
    the --set items, None to read the command line; env: the text of C2V_SET, None to read the environment.
    ValueError for a setting or value the contract does not have. Called again, it starts afresh (tests)."""
    global _S
    if contract is None:
        contract = find_contract()
    if isinstance(contract, (str, os.PathLike)):
        try:
            with open(contract) as f:
                contract = json.load(f)
        except (OSError, ValueError):
            contract = None
    block = contract.get('settings') if isinstance(contract, dict) else None
    declared, problems = norm(block)
    given = chosen(declared, command_line() if items is None else items, os.environ.get(ENV) if env is None else env)
    _S = dict(declared=declared, problems=problems, given=given, read=[], undeclared=[])
    return _S


def state():
    return _S if _S is not None else use()


def get(name, default=None):
    """The value of a setting in this process. A name the contract does not declare gives `default` and is named in
    the report: code that asks for it works in a scene that has no such setting."""
    s = state()
    if name not in s['declared']:
        if name not in s['undeclared']:
            s['undeclared'].append(name)
        return default
    if name not in s['read']:
        s['read'].append(name)
    return s['given'].get(name, s['declared'][name]['default'])


def values():
    """Every setting with its value in this process (asking this way does not count as reading one)."""
    s = state()
    return {k: s['given'].get(k, e['default']) for k, e in s['declared'].items()}


def declared():
    return dict(state()['declared'])


def changes_data(names):
    """Does one of these settings change the scene's data (its entry says `data: true`)?"""
    d = state()['declared']
    return any(d.get(n, {}).get('data') for n in names)


def report():
    """What this process was started with and what its code asked for: values (all), given (those that are not the
    default by request), unread (declared, never asked for), undeclared (asked for, not in the contract)."""
    s = state()
    out = dict(values=values(), given=dict(s['given']), unread=sorted(k for k in s['declared'] if k not in s['read']),
               undeclared=sorted(s['undeclared']))
    if s['problems']:
        out['problems'] = list(s['problems'])
    return out


def environment(given):
    """The text of C2V_SET that hands these values to a program outside Blender."""
    return json.dumps(given, sort_keys=True)


def arguments(given):
    """The same values as --set items of a build command."""
    return [x for k in sorted(given) for x in ('--set', '%s=%s' % (k, shown(given[k])))]


def for_build(contract, items):
    """build.py's entry: fix the settings of this build. A wrong --set ends the build with the reason."""
    try:
        use(contract if isinstance(contract, dict) else {}, items or [])
    except ValueError as e:
        raise SystemExit('build.py: ' + str(e))
    return sys.modules[__name__]


def build_report(scene=None):
    """The `settings` entry of build_report.json, said on the build's output as well. With a scene (the build saves
    it), the values are written on it (`c2v_settings`): a saved file says which version of the scene it is."""
    rep = report()
    print('BUILD settings', json.dumps(rep['values'], sort_keys=True), '(given: %s)' % (json.dumps(rep['given'], sort_keys=True) if rep['given'] else 'none'))
    if rep['unread']:
        print('BUILD settings that nothing in this build read: ' + ', '.join(rep['unread']))
    if rep['undeclared']:
        print('BUILD settings asked for that contracts.json does not declare: ' + ', '.join(rep['undeclared']))
    for p in rep.get('problems', []):
        print('BUILD ' + p)
    if scene is not None:
        scene['c2v_settings'] = json.dumps(rep['values'], sort_keys=True)
    return rep
