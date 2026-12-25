# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What of a lead's plan was not taken as it was written.

A plan has limits: `max_packages`, `max_shots`, the lengths a shot and the scene may have, the fields a shot may
carry. sched.norm_regions and sched.norm_contracts bring a plan inside them, and did so without a word: of a list of
sixteen packages the last two were gone, and what the brief asked for in them was never built, by nobody's decision.
This file compares what the lead wrote with what was kept and says every difference in a sentence.

  packages()   more packages than the limit: a hole in the set, so the first lead's plan is refused with their names, and
               the second lead is told (sched.LEAD_AGAIN: the harness gives a lead a second try anyway). A second list that
               is too long is cut, because a third lead would cost more time than the packages are worth; so is the
               first one when the second lead leaves nothing usable.
  contract()   shots that were left out, lengths that were changed, fields that could not be used.
  tell()       what was cut goes into the hand-over's note (stage/1-lead.json), the scheduler's log, and, where a package
               or a shot is lost, the pool's alarm.log."""
import re
import time

import gate


class TooMany(str):
    """Why a plan is refused that would lose packages."""


def ident(v, most):
    return re.sub(r'[^A-Z0-9]', '', str(v if v is not None else '').upper())[:most]


def packages(raw, kept, limit, con):
    """(the sentence about the packages beyond the limit, or None; [the packages left out for another reason]; [what of
    the others is not as it was written]). con: the kept contract."""
    have, seen, over, gone, said = {r['id']: r for r in kept}, {}, [], [], []
    for r in raw:
        rid = ident(r['id'], 8)
        if not rid:
            gone.append('%r (no id that can be used)' % str(r['id'])[:40])
        elif rid in seen:
            gone.append('%r (its id is that of %r once both are cut to 8 letters)' % (str(r['id'])[:40], seen[rid]))
        elif not str(r.get('brief', '')).strip():
            gone.append('%s (no brief)' % rid)
        else:
            seen[rid] = str(r['id'])[:40]
            if rid not in have:
                over.append(rid)
                continue
            for key in ('inventory', 'disorder'):       # what a builder is asked to make, and is counted by later
                lost = len(r.get(key) or []) - len(have[rid][key])
                if lost:
                    said.append('package %s: %d of the %d rows of its "%s" left out: a row is {"thing": ..., "count": a whole number}' % (rid, lost, len(r[key]), key))
    if not over:
        return None, gone, said
    wanted = ['%s is the hero' % x for x in over if x == con.get('hero')]
    for s in con.get('shots') or []:
        wanted += ['%s must be seen in %s' % (x, s['id']) for x in over if x in (s.get('must_see') or [])]
        wanted += ['%s is a target of %s' % (x, s['id']) for x in over if any(ident(t.get('part'), 99).startswith(x) for t in s.get('targets') or [] if isinstance(t, dict))]
    return TooMany('regions.json has %d packages and this run builds %d at most ("max_packages"): %s would be left out%s. Put what belongs together '
                   'into one package, so that nothing is lost' % (len(kept) + len(over), limit, ', '.join(over), ' (%s)' % '; '.join(wanted) if wanted else '')), gone, said


def contract(raw, con, most):
    """([the shots that were left out], [what of the others is not as it was written]). most: the config's `max_shots`."""
    gone, said, kept = [], [], {s['id']: s for s in con['shots']}
    seen = set()
    for s in raw['shots']:
        sid = ident(s.get('id'), 4) if isinstance(s, dict) else ''
        if not sid or sid in seen:
            gone.append('%r (%s)' % (str(s.get('id') if isinstance(s, dict) else s)[:40], 'its id is that of another shot once both are cut to 4 letters' if sid else 'no id that can be used'))
            continue
        seen.add(sid)
        e = kept.get(sid)
        if e is None:
            gone.append('%s (%s)' % (sid, 'more than "max_shots", %d' % most if len(kept) >= most else 'the scene has no room for the shortest length of so many'))
            continue
        try:
            if s.get('frames') is not None and int(s['frames']) != e['frames']:
                said.append('%s asked for %d frames and has %d' % (sid, int(s['frames']), e['frames']))
        except (TypeError, ValueError):
            said.append('%s: "frames" %r is no number, it has %d' % (sid, str(s['frames'])[:40], e['frames']))
        if str(s.get('size', '')).lower() != e['size']:
            said.append('%s: "size" %r is not wide, medium or close: taken as %s' % (sid, str(s.get('size', ''))[:40], e['size']))
        said += ['%s: "%s" %s cannot be used: left out' % (sid, k, str(s[k])[:60]) for k in ('subject', 'camera_zone', 'lens_mm', 'handle', 'shutter') if s.get(k) is not None and k not in e]
        if s.get('protect') is not None:
            bad = [str(x)[:40] for x in (s['protect'] if isinstance(s['protect'], list) else [s['protect']]) if x not in (e.get('protect') or [])]
            said += ['%s: "protect" %s cannot be used: left out' % (sid, ', '.join(bad))] if bad else []
        for k, row in (('events', 'a "what" and a "frame" from 1 to %d' % e['frames']), ('targets', 'a "part" or a "box", and a "mode" or a "risk"')):
            lost = len(s[k]) - len(e[k]) if isinstance(s.get(k), list) and isinstance(e.get(k), list) else 0      # (where this run keeps them at all)
            if lost > 0:                            # a moment behind the end of a shot that was made shorter, as a rule
                said.append('%s: %d of the %d rows of its "%s" left out: a row has %s' % (sid, lost, len(s[k]), k, row))
    return gone, said


def tell(run, note, over, packs, shots, said, log):
    """over: the sentence of packages(); packs, shots: what else is left out whole; said: what is kept, but not as it was written."""
    lost = ([str(over).partition('. ')[0].replace('would be left out', 'are left out')] if over else []) + [
        '%s left out: %s' % (k, '; '.join(v)) for k, v in (('packages', packs), ('shots', shots)) if v]
    if not lost + said:
        return
    note['cut'] = lost + said
    log('the lead\'s plan was not taken as it was written:', '; '.join(note['cut']))
    if lost:
        try:
            with open(gate.pool_of(run) / 'alarm.log', 'a') as f:
                f.write('%s %s CUT %s: %s\n' % (time.strftime('%F %T'), run.name, run.name, '; '.join(lost)[:600]))      # (notify.alarm_groups drops the first name: a node's, as a rule)
        except OSError:
            pass
