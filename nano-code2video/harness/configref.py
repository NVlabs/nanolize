#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Which settings the programs of this install read, found by reading the programs, and the reference that lists them.

    python3 configref.py                 check docs/CONFIG.md against the code (exit 1 when a setting is missing, is
                                         read nowhere or has another default; a "read by" column or a section that
                                         is out of date is said, and does not fail)
    python3 configref.py --update        rewrite docs/CONFIG.md: defaults and readers from the code, new rows added,
                                         rows of settings that nothing reads any more taken out; the meaning and the
                                         "since" of a row are kept as written
    python3 configref.py --keys          print the settings found, one per line

Three kinds of setting are found:
  config   a key of a run's config.json: `CFG = dict(key=default, ...)` at the top of a driver, CFG['key'],
           CFG.get('key', d), cfg.get('key', d), cfg['key'], lib.cfg('key', d) and, for the pilots,
           on(cfg, 'name') (the key `pilot_name`). A config goes by the names cfg, CFG or anything_cfg; a program
           that keeps one under another name hides its keys from this file. Drivers are sched.py (a scene),
           film.py (a film) and the experiment drivers; the modules they share are read too.
  env      an environment variable a program reads (PILOT_*, SUPPLY_*, BOX_*, C2V_*)
  option   an option of `supply.py POOL auto`
A switch that an optional kit declares (`needs` in kit/NAME/kit.json; kits.py reads it by the name the kit gives) is
a config key too: off unless a run's config.json sets it.
mkrun.py uses known() to refuse a config key that nothing reads (a misspelt key would otherwise do nothing, silently).
Standard library only; the programs are parsed, never run."""
import ast
import json
import re
import sys
from pathlib import Path

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import runnames

ROOT = Path(__file__).resolve().parent
DOC = ROOT / 'docs' / 'CONFIG.md'
HOLDER = re.compile(r'(\w*_)?(cfg|CFG)')                            # names a config dictionary goes by: cfg, CFG, scene_cfg, any *_cfg
SKIP = ('configref.py',)                                         # this file names settings without reading them
DRIVERS = dict(runnames.DRIVERS)
ENV = re.compile(r'^(PILOT|SUPPLY|BOX|C2V)_[A-Z0-9_]+$')
SECTIONS = [('scene', 'A scene (sched.py)'), ('film', 'A film (film.py)'), ('shared', 'Read by more than one driver, or by a shared module'),
            ('other', 'Experiment drivers'), ('env', 'Environment of a node, the supply and the tools'), ('option', 'Options of `supply.py POOL auto`')]
NOT_YET = '(not described yet)'


def text(node):
    try:
        s = ast.unparse(node)
    except Exception:
        return '?'
    return re.sub(r'\s+', ' ', s)


def is_holder(node):
    """A name that holds a config, also as `(cfg or {})`, `self.cfg`, `C.CFG`."""
    if isinstance(node, ast.BoolOp):
        return any(is_holder(v) for v in node.values)
    if isinstance(node, ast.Name):
        return bool(HOLDER.fullmatch(node.id))
    if isinstance(node, ast.Attribute):
        return bool(HOLDER.fullmatch(node.attr))
    return False


def const(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def scan_file(path):
    """[(kind, key, default text or None, line, declared in the driver's CFG)] of one program."""
    out = []
    try:
        tree = ast.parse(path.read_text())
    except SyntaxError:
        return out
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id == 'CFG' \
                and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id == 'dict':
            for kw in node.value.keywords:
                if kw.arg:
                    out.append(('config', kw.arg, text(kw.value), node.lineno, True))
        elif isinstance(node, ast.Subscript) and is_holder(node.value) and const(node.slice) is not None:
            out.append(('config', const(node.slice), None, node.lineno, False))
        elif isinstance(node, ast.Call):
            f, a = node.func, node.args
            if isinstance(f, ast.Attribute) and f.attr in ('get', 'setdefault', 'pop') and a and const(a[0]) is not None:
                if is_holder(f.value):
                    out.append(('config', const(a[0]), text(a[1]) if len(a) > 1 and f.attr == 'get' else None, node.lineno, False))
                elif text(f.value) in ('os.environ', 'environ') and ENV.match(const(a[0])):
                    out.append(('env', const(a[0]), text(a[1]) if len(a) > 1 else None, node.lineno, False))
            elif (isinstance(f, ast.Name) and f.id == 'cfg' or isinstance(f, ast.Attribute) and f.attr == 'cfg' and text(f.value) == 'lib') \
                    and a and const(a[0]) is not None:
                out.append(('config', const(a[0]), text(a[1]) if len(a) > 1 else None, node.lineno, False))
            elif isinstance(f, ast.Name) and f.id == 'on' and len(a) == 2 and is_holder(a[0]) and const(a[1]) is not None:
                out.append(('config', 'pilot_' + const(a[1]), "as pilots", node.lineno, False))
                out.append(('config', 'pilots', "'report'", node.lineno, False))
            elif isinstance(f, ast.Name) and f.id == 'opt' and len(a) == 2 and const(a[0]) and const(a[0]).startswith('--'):
                out.append(('option', const(a[0]), text(a[1]), node.lineno, False))
        elif isinstance(node, ast.Subscript) and text(node.value) in ('os.environ', 'environ') and const(node.slice) and ENV.match(const(node.slice)):
            out.append(('env', const(node.slice), None, node.lineno, False))
        elif isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], (ast.In, ast.NotIn)) \
                and const(node.left) and const(node.left).startswith('--') and text(node.comparators[0]) in ('rest', 'sys.argv'):
            if path.name == 'supply.py':
                out.append(('option', const(node.left), 'off', node.lineno, False))
    return out


def scan(root=ROOT):
    """{(kind, key): dict(default=..., files=[...], scope=...)} over the programs of the install."""
    found = {}
    # the root and the group folders of the install (c2vtree.GROUPS), in the order of the file names: the order a flat root had
    files = sorted((p for d in [root] + [root / g for g in c2vtree.GROUPS] for p in d.glob('*.py') if p.name not in SKIP), key=lambda p: p.name)
    rank = lambda name, decl: (0 if name == 'sched.py' else 1 if name == 'film.py' else 2 if name not in DRIVERS else 3, 0 if decl else 1)
    for p in files:
        for kind, key, default, line, decl in scan_file(p):
            if kind == 'option' and p.name != 'supply.py':
                continue
            e = found.setdefault((kind, key), dict(default=None, files=[], best=None))
            if p.name not in e['files']:
                e['files'].append(p.name)
            # one default is shown: the one the scene driver declares, else the film driver's, else a shared module's
            if default is not None and (e['best'] is None or rank(p.name, decl) < e['best']):
                e['default'], e['best'] = default, rank(p.name, decl)
    # shell programs: the root and the group folders in the order of the file names (the order a flat root had), then tools/
    shells = sorted((p for d in [root] + [root / g for g in c2vtree.GROUPS] for p in d.glob('*.sh')), key=lambda p: p.name)
    for sh in shells + sorted((root / 'tools').glob('*.sh')):
        for m in re.finditer(r'\$\{?((?:PILOT|SUPPLY|BOX|C2V)_[A-Z0-9_]+)(?::-((?:[^{}]|\{[^}]*\})*))?\}?', sh.read_text()):
            e = found.setdefault(('env', m.group(1)), dict(default=None, files=[], best=None))
            name = 'tools/' + sh.name if sh.parent == root / 'tools' else sh.name
            if name not in e['files']:
                e['files'].append(name)
            if e['default'] is None and m.group(2):
                e['default'] = repr(m.group(2))
    for kj in sorted((root / 'kit').glob('*/kit.json')):            # the switches a kit asks for: kits.py reads them by name
        try:
            gives = json.loads(kj.read_text()).get('gives') or []
        except (ValueError, OSError, AttributeError):
            continue
        for g in gives:
            needs = g.get('needs') if isinstance(g, dict) else None
            for n in [needs] if isinstance(needs, str) else needs if isinstance(needs, list) else []:
                e = found.setdefault(('config', str(n)), dict(default=None, files=[], best=None))
                for name in ('kits.py', 'kit/%s/kit.json' % kj.parent.name):
                    if name not in e['files']:
                        e['files'].append(name)
                if e['default'] is None:
                    e['default'] = 'off'
    for (kind, key), e in found.items():
        if kind != 'config':
            e['scope'] = kind
            continue
        main = {DRIVERS[f] for f in e['files'] if DRIVERS.get(f) in ('scene', 'film')}
        beside = [f for f in e['files'] if f not in DRIVERS]
        e['scope'] = main.pop() if len(main) == 1 and not beside else 'shared' if main or beside else 'other'
    return found


def known(root=ROOT):
    """The config keys some program reads."""
    return {key for (kind, key) in scan(root) if kind == 'config'}


def show(default):
    if default is None:
        return '(none)'
    return default if len(default) <= 60 else default[:57] + '...'


def rows_of(doc_text):
    """{(kind, key): (meaning, since)} of the reference as written."""
    out, kind = {}, None
    for line in doc_text.split('\n'):
        m = re.match(r'^## (.*)$', line)
        if m:
            kind = next((k for k, title in SECTIONS if title == m.group(1).strip()), None)
        m = re.match(r'^\| `([^`]+)` \|(.*)\|\s*$', line)
        if m and kind:
            cells = [c.strip() for c in re.split(r'(?<!\\)\|', m.group(2))]
            if len(cells) >= 4:
                k = 'env' if kind == 'env' else 'option' if kind == 'option' else 'config'
                out[(k, m.group(1))] = dict(default=cells[0].strip('`'), meaning=cells[1], files=cells[2], since=cells[3], section=kind)
    return out


def cell(s):
    return s.replace('|', '\\|')


def render(found, old):
    head = ['# Settings', '',
            'Every setting the programs of this install read: the keys of a run\'s `config.json`, the environment variables',
            'of a node, the supply and the tools, and the options of the supply. A key that is not given takes the default shown.',
            '',
            'This file is checked against the code: `python3 configref.py` fails when a setting that a program reads is',
            'missing here, when one listed here is read nowhere, or when a default differs. After a change in the programs,',
            '`python3 configref.py --update` brings the defaults and the "read by" column up to date and adds the new rows;',
            'write their meaning by hand (rows that still say "%s" are counted by the check and do not fail it).' % NOT_YET,
            '`mkrun.py` refuses a config key that is not in the code (`--allow-unknown` lets it through).',
            '',
            'A film\'s `scene_cfg` is the config of each of its scenes: its keys are those of a scene.', '']
    out = list(head)
    for sec, title in SECTIONS:
        items = sorted((key, e) for (kind, key), e in found.items() if e['scope'] == sec)
        if not items:
            continue
        out += ['## ' + title, '', '| setting | default | meaning | read by | since |', '|---|---|---|---|---|']
        for key, e in items:
            kind = sec if sec in ('env', 'option') else 'config'
            o = old.get((kind, key), {})
            out.append('| `%s` | `%s` | %s | %s | %s |' % (key, cell(show(e['default'])), o.get('meaning') or NOT_YET,
                                                         ', '.join(e['files']), o.get('since') or 'new'))
        out.append('')
    return '\n'.join(out)


def check(found, old):
    """(what fails the check, settings without a meaning yet, rows whose "read by" or section is out of date)"""
    bad, notes, stale = [], [], []
    for (kind, key), e in sorted(found.items()):
        o = old.get((kind, key))
        if o is None:
            bad.append('not in the reference: %s `%s` (read by %s)' % (kind, key, ', '.join(e['files'])))
        else:
            if o['default'] != cell(show(e['default'])):
                bad.append('default of `%s` differs: the reference says %s, the code %s' % (key, o['default'], show(e['default'])))
            if o['meaning'] == NOT_YET:
                notes.append(key)
            if o['files'] != ', '.join(e['files']) or o['section'] != e['scope']:
                stale.append(key)
    for (kind, key) in sorted(old):
        if (kind, key) not in found:
            bad.append('in the reference but read nowhere: %s `%s`' % (kind, key))
    return bad, notes, stale


def main():
    found = scan()
    if '--keys' in sys.argv:
        for (kind, key), e in sorted(found.items()):
            print('%-7s %-28s %-8s %-40s %s' % (kind, key, e['scope'], show(e['default'])[:40], ','.join(e['files'])))
        return 0
    old = rows_of(DOC.read_text()) if DOC.exists() else {}
    if '--update' in sys.argv:
        gone = [k for k in old if k not in found]
        DOC.parent.mkdir(exist_ok=True)
        DOC.write_text(render(found, old))
        new = [k for k in found if k not in old]
        print('%s written: %d settings, %d new, %d taken out%s' % (DOC, len(found), len(new), len(gone), (': ' + ', '.join(k for _, k in gone)) if gone else ''))
        return 0
    bad, notes, stale = check(found, old)
    for b in bad:
        print(b)
    print('%d settings in the code, %d in the reference, %d differences, %d without a meaning yet%s' % (
        len(found), len(old), len(bad), len(notes), (': ' + ', '.join(notes[:12])) if notes else ''))
    if stale:                                       # not a failure: the row is there and its default is right
        print('%d rows whose "read by" or section is out of date (--update brings them up to date): %s' % (len(stale), ', '.join(stale[:12])))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
