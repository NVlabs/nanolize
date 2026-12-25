# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Optional kits: kits made for one kind of element, named only to the sessions that work on such an element.

A kit of this sort lives in a folder of its own under kit/ and declares itself in a `kit.json` there:

    {"name": "closeup", "readme": "README.md",
     "gives": [{"for": ["hand"], "needs": "assets", "line": "what it gives, in one line"}, ...]}

`for` lists kinds of element as a contract tags them: `shot.targets[].risk`, the tag that also gets an element
its close look (see "Optional fields of contracts.json" in SCENE.md). `needs` names one switch of the run's
configuration, or a list of them, that has to be on for that line (`assets`: the line uses the library of
external material; a switch of the kit's own, off unless the run's config.json sets it, keeps a part of a kit
back until it has been accepted).

A declaration with `"offer_version": 2` may say three things more, and a declaration without it is read as it
always was, whatever else it carries (an older kit may use the same names for notes of its own):
- `says`, in a line of `gives`: words of which one has to stand in what the contract says the element is (its
  `what`, word by word; an element without a `what` never matches): a kit for a clothed, gloved figure is not
  offered for a bare hand.
- `"lead": {"needs": "switch", "line": "..."}`: a paragraph for the session that writes the contract (LEAD.md),
  which says how to tag an element so that the kit is offered. It is given only while every switch of its
  `needs` is on, and a `lead` without `needs` is never given, so a run that sets no such switch has the lead's
  text unchanged.
- its switches are read strictly: on for JSON true, the number 1 and the words on, true, yes, 1; off for
  everything else, so that "off", "false", "no" and "0" written as text are off. (A declaration without the
  version keeps the old reading, in which any value that is not empty is on.)

note() is the one entry. It returns the text that follows a role's text, and that text is empty unless the
contract tags an element of one of the kit's kinds in what the session works on: for a builder its package (a
target whose `part` starts with the package id), for a shot or a fix session its shot, for a session that works
across the scene any shot. A contract without such a tag therefore gives every session exactly the text it has
without the kit, and no session and no task is added in either case. The kit's README carries the detail; only
the sessions named here are pointed to it.

Nothing in this file may stop, fail or delay a scene: whatever goes wrong, the note is empty.
"""
import json
import re
import sys
import time
from pathlib import Path

import runnames

# which part of the contract a role works on; a role that is not listed never gets a note
SCOPE = {'BUILDER.md': 'package', 'R2.md': 'package', 'SHOT.md': 'shot', 'FIX.md': 'shot', 'REVISE.md': 'shot', 'MOTION.md': 'scene'}
MOST = 6                                            # elements named in one note


def _text(p, tries=3):
    """The text of a declaration. A read that fails for a moment (a busy file system) is tried again, since a
    kit that is left out changes what a session is asked; one that stays unreadable is named on stderr."""
    for k in range(tries):
        try:
            return p.read_text()
        except FileNotFoundError:
            raise
        except OSError as e:
            if k == tries - 1:
                print('kits: %s cannot be read (%s): what this kit offers is left out' % (p, e), file=sys.stderr)
                raise
            time.sleep(0.15 * (k + 1))


def declared(kitx):
    """The optional kits of a kit folder: [{name, readme, gives: [{for, line, needs?}]}] (a version 2 kit
    also has `version` and may have `lead`). A kit whose declaration cannot be read, or whose README is not
    there, is left out."""
    out = []
    for p in sorted(Path(kitx).glob('*/kit.json')):
        try:
            d = json.loads(_text(p))
            readme = str(d.get('readme') or 'README.md')
            gives = [dict(g, **{'for': [str(k).strip().lower() for k in g['for']]}) for g in d['gives']
                     if isinstance(g, dict) and isinstance(g.get('for'), list) and str(g.get('line') or '').strip()]
            if gives and (p.parent / readme).is_file():
                two = d.get('offer_version') == 2
                if not two:                         # an older kit may use these names for notes of its own
                    for g in gives:
                        g.pop('says', None)
                lead = d.get('lead') if two and isinstance(d.get('lead'), dict) else None
                out.append(dict(dict(name=p.parent.name, readme=readme, gives=gives), **({'lead': lead} if lead else {}),
                                **({'version': 2} if two else {})))
        except Exception:
            continue
    return out


def tagged(contract, scope, kw=None, require_what=False):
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
            if require_what and not t.get('what'):
                continue
            what = ' '.join(str(t.get('what') or part or t['risk']).split())
            out.append((str(s.get('id') or ''), str(t['risk']).strip().lower(), what))
    return out


def _set(value):
    """A switch read strictly: on for JSON true, the number 1 and the words on, true, yes, 1."""
    if isinstance(value, str):
        return value.strip().lower() in ('on', 'true', 'yes', '1')
    return value is True or (isinstance(value, (int, float)) and not isinstance(value, bool) and value == 1)


def _on(needs, cfg, strict=False):
    """Every switch of `needs` is on. strict: read as a version 2 kit's switches are (see the top)."""
    return all(_set((cfg or {}).get(n)) if strict else (cfg or {}).get(n)
               for n in ([needs] if isinstance(needs, str) else needs))


def keeps_targets(kitx, cfg=None):
    """True while a version 2 kit has a line whose own switches are all on. Such a kit is offered by the
    `targets` of the lead's contract, so the scheduler keeps them even in a run whose pilots, the other
    readers of those fields, are off. A run that sets no such switch is told False."""
    try:
        return any(g.get('needs') and _on(g['needs'], cfg, True)
                   for k in declared(kitx) if k.get('version') == 2 for g in k['gives'])
    except Exception:
        return False


def lead(kitx, cfg=None):
    """What follows the lead's text: the `lead` paragraph of every kit whose switches are on ('' when none is)."""
    text = ''
    for k in declared(kitx):
        ld = k.get('lead') or {}
        line = ' '.join(str(ld.get('line') or '').split())
        if line and ld.get('needs') and _on(ld['needs'], cfg, k.get('version') == 2):
            text += '\n\n**A kit you can call for (`~/kit/%s/`).** %s\n' % (k['name'], line)
    return text


def matches(g, kind, what):
    """Does this target ask for the offer? Use the same words in planning and in the prompt."""
    says = {str(w).lower() for w in g.get('says') or []}
    return kind in g['for'] and (not says or bool(says & set(re.findall('[a-z]+', what.lower()))))


def note(role, kitx, contract, kw=None, cfg=None):
    """The text to put after the text of `role` ('' for nearly everybody). contract: the hand-over contract (a
    path or the dict itself). cfg: the run's configuration, for the `needs` of a line."""
    try:
        if role in runnames.CONTRACT_ROLES:      # whoever writes the contract: the lead, or the one session of a solo run
            return lead(kitx, cfg)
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
            lines, named = [], set()
            for g in k['gives']:
                source = tagged(con, scope, kw, require_what=True) if g.get('says') else tags
                hit = {t for t in source if matches(g, t[1], t[2])}
                if hit and _on(g.get('needs') or [], cfg, k.get('version') == 2):
                    lines.append(' '.join(str(g['line']).split()))
                    named |= hit
            if not lines:
                continue
            seen = []
            for sid, kind, what in tags:
                e = '%s (`%s`, shot %s)' % (what, kind, sid)
                if (sid, kind, what) in named and e not in seen:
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
