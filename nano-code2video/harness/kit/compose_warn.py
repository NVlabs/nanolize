# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Things a kit could not do, in the report of the build which found them.

    from compose_warn import warn
    warn('dropped', 'The latch had no room to turn.', where='TOP_latch', frames=[3, 5], amount=2, unit='mm')

The builder of the scene sets the package, including while importing its module. A kit need not know which
package called it. Outside such a build this call does nothing. There is one build per Blender process.
"""
import math
import operator
import re

_warnings = None


def begin(shot):
    global _warnings, _build_shot
    _warnings, _build_shot = {}, shot
    owner('base')


def owner(package, shot=None):
    global _package, _shot
    _package, _shot = package, shot or _build_shot


def warn(kind, text, *, where=None, frames=None, amount=None, unit=None):
    """Give a kind the contract can name and the reason. Optional frames are inclusive, an amount needs units."""
    if _warnings is None:
        return
    row = dict(package=_package, shot=_shot, kind=kind, text=text)
    if where is not None:
        row['where'] = where
    if amount is not None or unit is not None:
        if amount is None or isinstance(amount, bool) or not math.isfinite(amount):
            raise ValueError('A warning needs a finite amount.')
        row.update(amount=float(amount), unit=unit)
    for key in ('kind', 'text', 'where', 'unit'):
        if key in row and not (isinstance(row[key], str) and row[key].strip()):
            raise ValueError('A warning needs words for ' + key)
    if not re.fullmatch('[a-z][a-z0-9_]*', kind):
        raise ValueError('A warning kind needs lower case letters, digits or underscores, starting with a letter.')
    if frames is not None:
        first, last = frames
        if isinstance(first, bool) or isinstance(last, bool) or operator.index(first) > operator.index(last):
            raise ValueError('Give the first and last frames of the warning in order.')
        row['frames'] = [int(first), int(last)]
    _warnings.setdefault(_package, []).append(row)


def printer(kind):
    """Keep the kit's words in the log as well. The kind comes from the call site, never a guess from the text."""
    def say(*args, **kw):
        print(*args, **kw)
        warn(kind, ' '.join(map(str, args)))
    return say


def _put(rep, warnings):
    rep.update(warnings=warnings, warning_count=sum(len(rows) for rows in warnings.values()))


def finish(rep):
    """A kit can also refuse by raising. A build that continues with stand-ins should name that loss too."""
    for row in rep['packages']:
        if 'error' in row or row.get('status') == 'missing, stand-ins kept':
            owner(row['id'])
            warn('dropped', row.get('error') or row['status'])
    for key in ('base', 'finish', 'surface', 'motion', 'look', 'cams', 'shot'):
        row = rep[key]
        if row and 'error' in row:
            owner(key if key != 'shot' else 'shot_' + _build_shot.lower())
            warn('dropped', row['error'])
    for setup in rep.get('shots', []):
        if not setup['ok']:
            owner('base', setup['id'])
            warn('dropped', setup.get('error', 'No camera after setup.'))
    _put(rep, _warnings)


def combine(result, reports):
    """An isolated preview starts a fresh build for each shot. Keep what every one of them said."""
    warnings = {}
    for rep in reports:
        for package, rows in rep['warnings'].items():
            warnings.setdefault(package, []).extend(rows)
    _put(result, warnings)
