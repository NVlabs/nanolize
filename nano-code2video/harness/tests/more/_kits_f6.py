# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# kits.py as it was before the operate kit (branch f6, 0aba9d2), kept unchanged below this line: operator_wire.py holds the
# reader of today against it. Not used by the harness.
"""Optional kits: kits made for one kind of element, named only to the sessions that work on such an element.

A kit of this sort lives in a folder of its own under kit/ and declares itself in a `kit.json` there:

    {"name": "closeup", "readme": "README.md",
     "gives": [{"for": ["hand"], "needs": "assets", "line": "what it gives, in one line"}, ...]}

`for` lists kinds of element as a contract tags them: `shot.targets[].risk`, the tag that also gets an element
its close look (see "Optional fields of contracts.json" in SCENE.md). `needs` names one switch of the run's
configuration, or a list of them, that has to be on for that line (`assets`: the line uses the library of
external material; a switch of the kit's own, off unless the run's config.json sets it, keeps a part of a kit
back until it has been accepted).

note() is the one entry. It returns the text that follows a role's text, and that text is empty unless the
contract tags an element of one of the kit's kinds in what the session works on: for a builder its package (a
target whose `part` starts with the package id), for a shot or a fix session its shot, for a session that works
across the scene any shot. A contract without such a tag therefore gives every session exactly the text it has
without the kit, and no session and no task is added in either case. The kit's README carries the detail; only
the sessions named here are pointed to it.

Nothing in this file may stop, fail or delay a scene: whatever goes wrong, the note is empty.
"""
import json
from pathlib import Path

# which part of the contract a role works on; a role that is not listed never gets a note
SCOPE = {'BUILDER.md': 'package', 'R2.md': 'package', 'SHOT.md': 'shot', 'FIX.md': 'shot', 'REVISE.md': 'shot', 'MOTION.md': 'scene'}
MOST = 6                                            # elements named in one note


def declared(kitx):
    """The optional kits of a kit folder: [{name, readme, gives: [{for, line, needs?}]}]. A kit whose
    declaration cannot be read, or whose README is not there, is left out."""
    out = []
    for p in sorted(Path(kitx).glob('*/kit.json')):
        try:
            d = json.loads(p.read_text())
            readme = str(d.get('readme') or 'README.md')
            gives = [dict(g, **{'for': [str(k).strip().lower() for k in g['for']]}) for g in d['gives']
                     if isinstance(g, dict) and isinstance(g.get('for'), list) and str(g.get('line') or '').strip()]
            if gives and (p.parent / readme).is_file():
                out.append(dict(name=p.parent.name, readme=readme, gives=gives))
        except Exception:
            continue
    return out


def tagged(contract, scope, kw=None):
    """The tagged elements in what a session of this scope works on: [(shot id, kind, what it is)].
    kw: the names a role text is filled with (ID: the package of a builder; SID: the shot of a shot session)."""
    kw = kw or {}
    pid, sid = str(kw.get('ID') or '').upper(), str(kw.get('SID') or '').upper()
    out = []
    for s in contract.get('shots') or []:
        if not isinstance(s, dict) or (scope == 'shot' and str(s.get('id') or '').upper() != sid):
            continue
        for t in s.get('targets') or []:
            if not isinstance(t, dict) or not str(t.get('risk') or '').strip():
                continue
            part = str(t.get('part') or '')
            if scope == 'package' and not (pid and (part.upper() == pid or part.upper().startswith(pid + '_'))):
                continue
            what = ' '.join(str(t.get('what') or part or t['risk']).split())
            out.append((str(s.get('id') or ''), str(t['risk']).strip().lower(), what))
    return out


def note(role, kitx, contract, kw=None, cfg=None):
    """The text to put after the text of `role` ('' for nearly everybody). contract: the hand-over contract (a
    path or the dict itself). cfg: the run's configuration, for the `needs` of a line."""
    try:
        scope = SCOPE.get(role)
        kits = declared(kitx) if scope else []
        if not kits:
            return ''
        con = contract if isinstance(contract, dict) else json.loads(Path(contract).read_text())
        tags = tagged(con, scope, kw)
        if not tags:
            return ''
        text = ''
        for k in kits:
            lines, kinds = [], set()
            for g in k['gives']:
                hit = {kind for _, kind, _ in tags} & set(g['for'])
                needs = g.get('needs') or []
                if hit and all((cfg or {}).get(n) for n in ([needs] if isinstance(needs, str) else needs)):
                    lines.append(' '.join(str(g['line']).split()))
                    kinds |= hit
            if not lines:
                continue
            seen = []
            for sid, kind, what in tags:
                e = '%s (`%s`, shot %s)' % (what, kind, sid)
                if kind in kinds and e not in seen:
                    seen.append(e)
            more = ' and %d more' % (len(seen) - MOST) if len(seen) > MOST else ''
            text += ('\n\n**A kit for an element of your contract.** The contract tags as easily coming out wrong: %s%s. '
                     '`~/kit/%s/` is made for that kind of element:\n\n%s\n\nRead `~/kit/%s/%s` before you build or animate '
                     'it. The kit is an offer, not a rule: where it does not fit, work as you would have, and say so in '
                     'your report.\n' % ('; '.join(seen[:MOST]), more, k['name'], '\n'.join('- ' + x for x in lines),
                                         k['name'], k['readme']))
        return text
    except Exception:
        return ''
