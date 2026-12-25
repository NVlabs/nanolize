# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What the report-only checks find is acted on or closed.

The pilots (pilots.py) and other checks report: a close look that the judges of one family or of every family did
not accept, a named thing that is not visible where the plan says, a vote that the facts of the shot would have
changed, a shot in which little moves. Without this module such a finding stays in a report, and the version that
is delivered (the fix of the elected version) is never looked at. Config `closure`:

    "off"     (default) nothing here runs: the tasks, prompts and records of a scene are what they were
    "report"  the ledger is kept, one judge seat per shot says of every finding whether a viewer would see a fault,
              and every finding is settled when the scene ends. Nothing reaches an author, no version is refused
    "act"     as "report", and: a finding the seat takes for a fault is a note in the review of the shot's fix
              session; the fix version that won its vote is looked at again (the same close look, the same probe)
              and is not kept when an element passes fewer judges than before; an element that the judges of every
              family still reject gets one more round of fixing; what stands after that is written down as left;
              the finish the look pass chose is looked at on the frames its elements were judged on, beside the
              file as it was rendered alike, and is not kept when it made one worse

In both modes a check that could not be made is told, never taken for passed: an element nobody answered about, one
that was judged outside the frames the plan gives it, a target the probe did not measure are items of the source
`unverified`, left with the reason (gaps, note_gaps, finish_items).

The ledger, RUN/findings.json, is the one record of what became of each finding. RUN/pilots.json stays what the
pilots measured and counted (their `confirmed` stays null: the ledger says what became of a flag). Shape:

    {"version": 1, "items": [{"id": "close:S3:t0", "source": "close|targets|card|motion|qc|filmqc|real|...",
      "shot": "S3", "frames": [a, b] or null, "text": "...", "level": "report|address",
      "state": "open|note|repair|dismissed|explained|left", "by": "the seat or 'rule' or 'closure'", "why": "...",
      "version": "the candidate or render it was found on", "at": 1766300000.0,
      ...  note (the words for the author), after ("cured" | "still" | "unverified": what the look at the
           delivered version found, with after_version, after_level, after_why), history (earlier settlements)}],
     "scene": {...},     # written when the scene ends: the tally, what was spent, the bounds
     "closed": 1766300000.0}   # the scene has said its last word: a finding added from now on is `left` at once

Other packages write through add() and settle() (a lock and an atomic replace: safe from several processes):

    it = closure.add(RUN, 'qc', 'S2', 'flicker_40', 'the lamp flickers', frames=[40, 52], version='S2a', pictures=[...])
    closure.settle(RUN, it['id'], 'explained', 'rule', 'the contract plans a lamp that fails at frame 40')
    closure.open_items(RUN, 'S2'); closure.tally(RUN)

They are the only door. Both raise, and write nothing, when the ledger cannot be read (a damaged file is kept as it
is: only a missing one is a new run) or when the finding cannot be told from another (a colon in the source or the
shot). A writer that is refused says so in its own record and never writes the file itself: an item written past
the door is not counted, not asked about and not in the report as this module knows it, and a ledger replaced by
an empty one loses what every other check found. Two places of one kind in one frame of one shot are two findings:
give add() place= (a name, a grid cell, a box), which becomes part of the id (source:shot:key@place, closure.ident()),
and settle by the id that add() returned.

An item that is open when the fix stage starts is put to the triage seat of its shot with the others; one that is
open when the scene ends is put to a seat then, and what nobody settles is `left` with the reason. So an item added
before the fix stage can become a note for the author; one added later cannot (no author session follows it).

Bounds (config): closure_rounds 1 (rounds of fixing after the first, per shot), closure_sessions 2 (author sessions
that closure may start in a scene: a fix session for a shot that would have had none, and the rounds),
closure_triage_min 8 (minutes of a triage seat; the seats of a stage are waited for at most twice that and a
minute), closure_wait_min 10 (minutes the look at a fix version is waited for), closure_drop 2 (an element is worse
when at least this many judges fewer pass it than before and as many more reject it; with 1 one judge of six who
answers differently about an element that did not change refuses a fix: about one unchanged element in fifteen).

Zero minutes buy nothing: with closure_triage_min 0 no seat is asked, with closure_wait_min 0 no look at a fix
version or a finish is started; what they would have judged is left with that reason.

A changed question (lib.QuestionChanged: a question, a picture or a result that is not what was asked or answered)
reaches the scheduler from every step here and stops the scene; it is never read as a judge who did not answer.
Any other failure is logged and leaves the step out. A restart asks nobody twice: every step keeps its state
(RUN/closure), a question is written down before it is asked, a decision that was made is checked against the
answers it counted and not made again.
"""
import contextlib
import math
import re
import fcntl
import json
import os
import time
from pathlib import Path

import c2vtree

HERE = c2vtree.ROOT
LEDGER = 'findings.json'
STATES = ('open', 'note', 'repair', 'dismissed', 'explained', 'left')
MAX_PICTURES = 12          # pictures of single findings one triage seat is sent, beside the shot's strip and middle frame
SCHEMA = 'triage_schema.json'
AFTER_END = 'it arrived after the scene had ended: no session works on it'


def validate(cfg):
    """Check operator inputs before starting work. An absent setting keeps its default."""
    if cfg.get('closure', 'off') not in ('off', 'report', 'act'):
        raise ValueError('closure must be off, report or act')
    if cfg.get('closure_seat') not in (None, 'codex', 'claude'):
        raise ValueError('closure_seat must be codex or claude')
    for key, minimum in (('closure_drop', 1), ('closure_sessions', 0), ('closure_rounds', 0)):
        if key in cfg and (type(cfg[key]) is not int or cfg[key] < minimum):
            raise ValueError('%s must be an integer >= %d' % (key, minimum))
    for key in ('closure_triage_min', 'closure_wait_min'):
        if key in cfg:
            v = cfg[key]
            if type(v) not in (int, float) or v < 0 or not math.isfinite(v * 120):
                raise ValueError('%s must be finite nonnegative minutes' % key)


def mode(cfg):
    """'off', 'report' or 'act'. A run that continues a delivered scene (`adopt`) keeps its own rule (`revise_close`)."""
    cfg = cfg or {}
    v = cfg.get('closure', 'off')
    if cfg.get('owner_rounds') and v == 'off':
        import owner
        if owner.on(cfg):
            return 'report'
    return v if v in ('report', 'act') and not cfg.get('adopt') else 'off'


import fileio
from fileio import read_json as read


def write(path, obj):
    fileio.write_json(path, obj, indent=1, sort_keys=True)


def tag_of(lock_out):
    """The name of a locked version (S1a, S1fix) from the folder that holds its check/ (as pilots.close_begin has it)."""
    name = Path(lock_out).parents[1].name
    return name[5:] if name.startswith('lock_') else name


# ---------------------------------------------------------------- the ledger

def load(run):
    # Only a missing ledger means a new run. Never replace a record that could not be read.
    try:
        d = json.loads((Path(run) / LEDGER).read_text())
    except FileNotFoundError:
        return dict(version=1, items=[])
    if not isinstance(d, dict) or d.get('version') != 1 or not isinstance(d.get('items'), list):
        raise ValueError('invalid findings ledger')
    if any(not isinstance(x, dict) or not isinstance(x.get('id'), str) or x.get('state') not in STATES for x in d['items']):
        raise ValueError('invalid findings ledger: an item without an id or with no state of the ledger')       # half a record is no record
    return d


@contextlib.contextmanager
def ledger(run):
    """The ledger of a run, held for one change: read under an exclusive lock and written back by an atomic replace
    when the change made a difference. Several tasks and programs may write; a reader never sees half a file."""
    run = Path(run)
    with open(run / ('.%s.lock' % LEDGER), 'a') as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        d = load(run)
        was = json.dumps(d, sort_keys=True)
        yield d
        # Some checks write here directly, even after the last author has finished.
        cfg = read(run / 'config.json') or {}
        if cfg.get('owner_rounds'):
            import owner
            if owner.on(cfg):
                owner.assign(run, d['items'])
        if json.dumps(d, sort_keys=True) != was:
            write(run / LEDGER, d)


def _past(it):
    """Keep the settlement an item had before it is settled otherwise or opened again."""
    it.setdefault('history', []).append({k: it.get(k) for k in ('state', 'by', 'why', 'version', 'at')})


OWN = ('id', 'state', 'by', 'why', 'at', 'history')     # what only the ledger itself says of an item


def ident(source, shot, key, place=None):
    """The id of a finding: source:shot:key, and source:shot:key@place when the check says where in the picture it
    sits. The id is split at its first two colons, so neither the source nor the shot may hold one. place: a word
    that is the same when the same thing is found again (the name of an object, a cell of a grid; a list of numbers
    is joined), so that two places of one kind in one frame are two items and the second does not replace the first.
    A finding of the whole cut has no shot: None, written - in the id."""
    shot = '-' if shot is None else shot
    if ':' in str(source) or ':' in str(shot) or not str(source) or not str(shot) or not str(key):
        raise ValueError('a finding needs a source and a shot without a colon, and a key: %r %r %r' % (source, shot, key))
    out = '%s:%s:%s' % (source, shot, key)
    if place is None:
        return out
    if isinstance(place, (list, tuple)):
        place = '_'.join('%g' % v for v in place)
    place = re.sub(r'[^A-Za-z0-9_.,-]+', '_', str(place))
    if not place or '@' in str(key):
        raise ValueError('a finding with a place needs a place, and a key without @: %r %r' % (key, place))
    return '%s@%s' % (out, place)


def add_many(run, rows):
    """Several findings in one measurement. Lock and replace the ledger once, with the same rules as add()."""
    if rows:
        with ledger(run) as d:
            batch = d, {it['id']: it for it in d['items']}
            for row in rows:
                add(run, _batch=batch, **row)


def add(run, source, shot, key, text, level='report', frames=None, version=None, place=None, _batch=None, **more):
    """A finding of a check enters the ledger and is open. Returns the item. Its id is source:shot:key (ident()). The
    same id again on the same version only brings the item up to date (what became of it stays); on another version
    the finding was found again: its settlement goes to `history` and it is open once more. more: anything that
    helps the seat that will judge it: fact (a line of the plan), pictures ([file, ...], PNG or JPEG). place: where
    in the picture it sits, when a check can find the same kind twice in one frame (ident()). shot: None (or '-')
    for a finding of the whole cut.

    This and settle() are the only door into the ledger. It raises and writes nothing when the ledger cannot be
    read, when the id would not be one finding's alone, or when `more` names what only the ledger says of an item
    (its state is settle()'s to give). Whoever is refused does not write the file itself."""
    if set(more) & set(OWN):
        raise ValueError('a finding does not bring its own %s' % ', '.join(sorted(set(more) & set(OWN))))
    shot = None if shot == '-' else shot        # a finding of the whole cut: the same item whoever writes it, with this module or without
    fid_ = ident(source, shot, key, place)
    new = dict(source=source, shot=shot, frames=frames, text=text, level=level, version=version, **more)
    if place is not None:
        new['place'] = place
    with (ledger(run) if _batch is None else contextlib.nullcontext(_batch[0])) as d:
        it = next((x for x in d['items'] if x['id'] == fid_), None) if _batch is None else _batch[1].get(fid_)
        if it is None:
            it = dict(id=fid_, state='open', by=None, why=None, at=time.time(), **new)
            d['items'].append(it)
            if _batch is not None:
                _batch[1][fid_] = it
        else:
            again = version is not None and it.get('version') != version
            if again:
                if it['state'] != 'open':
                    _past(it)
                # Facts, pictures, notes and after_* all belong to the earlier version.
                history = it.get('history')
                it.clear()
                it.update(id=fid_, state='open', by=None, why=None)
                if history:
                    it['history'] = history
            if again or any(it.get(k) != v for k, v in new.items()):
                it.update(new, at=time.time())
        if d.get('closed') and it['state'] == 'open':       # the scene has ended: nothing stays open, and nobody is left to judge it
            it.update(state='left', by='closure', why=AFTER_END)
    return dict(it)


def settle(run, fid, state, by, why, **more):
    """Say what became of an item: note (it went to the author), repair (a repair order), dismissed (not a fault),
    explained (the plan accounts for it) or left (it stands, and `why` says why nothing more is done). by: the seat
    that judged it, 'rule' or the name of the program. Returns the item, None when there is none of that id."""
    if state not in STATES[1:]:
        raise ValueError('no such state: %r' % (state,))
    return _settle(run, fid, state, by, why, None, **more)


def _settle(run, fid, state, by, why, _question, **more):
    new = dict(state=state, by=by, why=why, **more)
    with ledger(run) as d:
        it = next((x for x in d['items'] if x['id'] == fid), None)
        if it is None:
            return None
        if _question is not None:
            # A verdict belongs to the version asked about. The check and update share the lock.
            if not (it['state'] == 'open' or (it['state'] == 'left' and it.get('by') == 'closure')):
                return None
            if 'versions' in _question and it.get('version') != _question['versions'].get(fid):
                return None
        if any(it.get(k) != v for k, v in new.items()):
            if it['state'] != 'open':
                _past(it)
            it.update(new, at=time.time())
        return dict(it)


def items(run, shot=None, state=None, source=None):
    return [dict(x) for x in load(run)['items'] if (shot is None or x.get('shot') == shot) and (state is None or x.get('state') == state)
            and (source is None or x.get('source') == source)]


def open_items(run, shot=None):
    """What nobody has settled yet, of one shot or of the run, in a fixed order."""
    return sorted(items(run, shot, 'open'), key=lambda x: x['id'])


def tally(run, d=None):
    """How many findings there are, what became of them, by source, and what the look at the delivered version says
    of those that went to an author. d: the ledger as its holder has it (inside `with ledger(run)`), else the file."""
    out = dict(items=0, by_source={}, notes=dict(cured=0, still=0, unverified=0, unchecked=0), **{s: 0 for s in STATES})
    for x in (d or load(run))['items']:
        out['items'] += 1
        out[x['state']] += 1
        src = out['by_source'].setdefault(x.get('source'), {})
        src[x['state']] = src.get(x['state'], 0) + 1
        if x['state'] == 'note':
            out['notes'][x.get('after') or 'unchecked'] += 1
    return out


# ---------------------------------------------------------------- what the pilots found, into the ledger

def seats(rec):
    """(judges that passed the element, judges that rejected it) of one close-look record; None when nobody answered."""
    if not rec or rec.get('status') != 'examined':
        return None
    votes = (rec.get('votes') or {}).values()
    answered, fail = sum(v.get('answered', 0) for v in votes), sum(v.get('fail', 0) for v in votes)
    return answered - fail, fail


def regression(before, after, drop=2):
    """The one rule for "worse than before" of an element in two versions (its close-look records, pilots.outcome):
    at least `drop` judges fewer pass it than before and at least `drop` more reject it. A judge who did not answer
    makes nothing worse (he is one pass fewer and no rejection more), and a look that nobody answered proves
    nothing. Also worse: an element that was looked at before and now covers no pixel of the frames it is looked
    at in. Returns the sentence for the record, or None.
    drop 1 is "fewer than before" to the letter, and it answers to chance: judges asked twice about the same
    element do not all answer the same (in the close looks of ten delivered scenes one family split, one or two of
    three, in every eighth look), so that a second look at an element that did not change comes out one judge
    worse about once in fifteen, and one of ten elements about every second time (a model fitted to those looks,
    not a count). With 2 it is about once in seventy and once in eight."""
    what = (after or before or {}).get('what') or 'the element'
    a, b = seats(before), seats(after)
    if a and b and min(a[0] - b[0], b[1] - a[1]) >= max(1, int(drop)):
        return '%s passes %d of %d judges, before it passed %d of %d' % (what, b[0], sum(b), a[0], sum(a))
    if a and after and 'covers no pixel' in str(after.get('error') or ''):
        return '%s is no longer in the frames it was looked at in' % what
    return None


def compare_looks(run, sid, t0, t1, drop=2, unverified=None):
    """What the look at version t1 of a shot found worse than the look at version t0: sentences, [] when nothing.
    An element that one of the two looks saw outside the frames the plan gives it is not compared: a look at another
    moment proves nothing about it, so it refuses no version. What the rule would have said of such an element is
    appended to `unverified` (a list), for the record."""
    import pilots
    looks = pilots.load(run)['looks']
    a, b = looks.get(t0) or {}, looks.get(t1) or {}
    worse = []
    states = {t: read(pilots.state_file(run, sid, t)) or {} for t in (t0, t1)}

    def relevant(tag, k, rec):
        st = states[tag]
        window = next((e.get('frames') for e in st.get('elements', []) if e['k'] == k), None)
        # When nothing covered a pixel, only the probe has the frame number.
        probe = ((st.get('probe_result') or {}).get('elements') or {}).get(k) or {}
        frame = rec.get('frame') or probe.get('frame')
        return not window or (frame is not None and window[0] <= frame <= window[1])

    for k, r1 in sorted((b.get('close') or {}).items()):
        r0 = (a.get('close') or {}).get(k) or {}
        w = regression(r0, r1, drop)
        if not relevant(t0, k, r0) or not relevant(t1, k, r1):
            win = next((e.get('frames') for t in (t1, t0) for e in states[t].get('elements', []) if e['k'] == k and e.get('frames')), None)
            if w and win and unverified is not None:
                unverified.append('%s (seen outside frames %s to %s, where the plan places it: not counted)' % (w, win[0], win[1]))
            continue
        if w:
            worse.append(w)
    # Missing named objects have no frame, so test the probe itself independently of a crop.
    def measured_elements(tag):
        return (states[tag].get('probe_result') or {}).get('elements') or {}

    for k, now in measured_elements(t1).items():
        prev = measured_elements(t0).get(k) or {}
        part = now.get('part')
        if (part and prev.get('part') == part and prev.get('status') == 'measured' and prev.get('box')
                and now.get('status') == 'failed' and now.get('error') == 'no object is named ' + part):
            worse.append('the probe lost the previously visible element ' + part)
    for i, r1 in sorted((b.get('targets') or {}).items()):
        r0 = (a.get('targets') or {}).get(i) or {}
        # The probe distinguishes a missing object prefix from an unavailable ID render.
        missing = r1.get('status') == 'failed' and r1.get('error') == 'no object is named ' + r1['part']
        unseen = r1.get('status') == 'measured' and r1.get('seen') is False
        if r0.get('status') == 'measured' and r0.get('seen') is True and (missing or unseen):
            msg = ('the probe lost the previously visible target %s (%s)' if missing else
                   '%s (%s) was visible where the plan says and no longer is')
            worse.append(msg % (r1['part'], r1['mode']))
    return worse


def _said(rec, limit=600):
    """What the judges of a close look wrote about what they rejected, each remark once."""
    notes = [n for it in (rec.get('items') or {}).values() if it.get('fail') for n in it.get('notes') or []]
    notes += [r for v in (rec.get('votes') or {}).values() for r in v.get('reasons') or []]
    return ' / '.join(dict.fromkeys(n for n in notes if n and n != 'none'))[:limit]


def look_of(run, sid, tag):
    """What the close look and the target probe found in one version of a shot, by ledger id: raised (a finding),
    examined (somebody answered, or the probe measured), verified (the look saw the element inside the frames the
    plan gives it; a look at another frame proves nothing about it), and the fields of the item."""
    import pilots
    look = pilots.load(run)['looks'].get(tag) or {}
    st = read(pilots.state_file(run, sid, tag)) or {}
    win = {e['k']: e.get('frames') for e in st.get('elements') or []}
    told = {str(t['i']): t for t in st.get('targets') or []}
    out = {}
    for k, r in (look.get('close') or {}).items():
        w, f = win.get(k), r.get('frame')
        ps = seats(r)
        out['close:%s:%s' % (sid, k)] = dict(
            raised=r['level'] != 'none', examined=r['status'] == 'examined', verified=not w or (f is not None and w[0] <= f <= w[1]),
            item=dict(text='%s: %s' % (r['what'], '; '.join(r['findings']) or 'not accepted'), level='address' if r['level'] == 'address' else 'report',
                      frames=w or ([f, f] if f else None), look_level=r['level'], looked_at=f, window=w, picture=r.get('picture'), what=r['what'],
                      kind=r.get('named') or r.get('kind'), says=r.get('says'), passes=list(ps) if ps else None, wrote=_said(r)))
        if r.get('burst_frames'):
            out['close:%s:%s' % (sid, k)]['item']['burst_frames'] = r['burst_frames']
    for i, r in (look.get('targets') or {}).items():
        ok = r.get('status') == 'measured'
        out['targets:%s:%s' % (sid, i)] = dict(
            raised=ok and r.get('seen') is False, examined=ok, verified=True,
            item=dict(text='%s (%s) is not visible where and when the contract says' % (r['part'], r['mode']), level='report',
                      frames=r.get('window'), look_level='report', part=r['part'], mode=r['mode'], what=(told.get(i) or {}).get('what')))
    return out


def _after(it, tag, f):
    """Set beside a settled item what the look at another version (the one that is delivered) says of it."""
    if f is None:
        new = dict(after='unverified', after_why='the delivered version has no look at it')
    elif not f['examined']:
        new = dict(after='unverified', after_why='nobody answered about the delivered version, or the probe did not measure it')
    elif not f['verified']:
        new = dict(after='unverified', after_why='the look sees it at frame %s, outside the frames %s to %s the plan gives it'
                   % (f['item'].get('looked_at'), f['item']['window'][0], f['item']['window'][1]))
    else:
        new = dict(after='still' if f['raised'] else 'cured', after_why=f['item']['text'] if f['raised'] else None)
    new.update(after_version=tag, after_level=f['item'].get('look_level') if f and f['raised'] else None,
               after_passes=f['item'].get('passes') if f else None)
    if any(it.get(k) != v for k, v in new.items()):
        it.update(new, at=time.time())


def follow(run, sid, tag):
    """Version `tag` of the shot is the one that goes on. What its close look and its target probe found is brought
    into the ledger: a finding that has no item yet is added, open; an open item says what this look says; and
    beside an item that was settled on an earlier version is set what this look found (`after`): cured, still
    there, or not verified. Nothing that was settled is opened again. The same call again changes nothing."""
    found = look_of(run, sid, tag)
    with ledger(run) as d:
        mine = {x['id']: x for x in d['items'] if x.get('shot') == sid and x.get('source') in ('close', 'targets')}
        for fid, f in sorted(found.items()):
            it = mine.get(fid)
            if it is None:
                if f['raised']:
                    d['items'].append(dict(id=fid, source=fid.split(':')[0], shot=sid, state='open', by=None, why=None, version=tag,
                                           at=time.time(), **f['item']))
            elif it['state'] == 'open' or it.get('version') == tag:
                if f['raised']:
                    new = dict(f['item'], version=tag)
                    if any(it.get(k) != v for k, v in new.items()):
                        it.update(new, at=time.time())
                elif it['state'] == 'open' and f['examined']:
                    it.update(state='dismissed', by='rule', at=time.time(), why='the check took it back when its last answers were in'
                              if it.get('version') == tag else 'the check does not raise it on the version that goes on (%s)' % tag)
            else:
                _after(it, tag, f)
        for fid, it in mine.items():
            if fid not in found and it['state'] != 'open' and it.get('version') != tag:
                _after(it, tag, None)


def gaps(run, sid, tag, before=None):
    """What the look at version `tag` of a shot says nothing about, by ledger id (`unverified:<shot>:<close|targets>_<k>`):
    an element nobody answered about or whose picture could not be cut, an element that was judged on a frame outside
    the frames the plan gives it and passed there (one that was rejected there has its finding), a target the probe
    did not measure; and, with `before` (the version this one replaced), what the look at that version had judged and
    this look has no record of. A check that could not be made is not a check that passed: these are told."""
    import pilots
    looks = pilots.load(run)['looks']
    recs, found, out = looks.get(tag) or {}, look_of(run, sid, tag), {}
    for fid, f in sorted(found.items()):
        if f['examined'] and (f['verified'] or f['raised']):
            continue
        src, k = fid.split(':')[0], fid.split(':', 2)[2]
        r, it = (recs.get(src) or {}).get(k) or {}, f['item']
        if not f['examined']:
            why = ('no picture of it could be cut: %s' % str(r['error'])[:160] if src == 'close' and r.get('error') else
                   'the judges who answered could tell nothing of it from the picture they were shown' if src == 'close' and r.get('status') == 'not observed' else
                   'no judge answered about it within the time of the look' if src == 'close' else
                   'the probe did not measure it: %s' % str(r.get('error') or r.get('status'))[:160])
        else:
            why = ('it was judged on frame %s, outside the frames %s to %s the plan gives it: the lock has no still inside them'
                   % (it.get('looked_at'), it['window'][0], it['window'][1]))
        out['unverified:%s:%s_%s' % (sid, src, k)] = dict(
            of=fid, frames=it.get('window') or it.get('frames'), why=why,
            text='%s: not verified in version %s' % (it.get('what') or it.get('part') or k, tag))
    if before:
        for fid, f in sorted(look_of(run, sid, before).items()):
            if f['examined'] and fid not in found:
                out['unverified:%s:%s_%s' % (sid, fid.split(':')[0], fid.split(':', 2)[2])] = dict(
                    of=fid, frames=f['item'].get('window') or f['item'].get('frames'),
                    why='the look at version %s judged it and the look at version %s has no record of it' % (before, tag),
                    text='%s: not verified in version %s' % (f['item'].get('what') or f['item'].get('part') or fid, tag))
    return out


def note_gaps(run, sid, tag, before=None):
    """The ledger says what the look at the version that goes on left unverified: each gap is an item that stands
    (`left`), with the reason; one that a later answer closed is taken back. The same call again changes nothing."""
    found = gaps(run, sid, tag, before)
    with ledger(run) as d:
        mine = {x['id']: x for x in d['items'] if x.get('source') == 'unverified' and x.get('shot') == sid
                and x['id'].split(':', 2)[2].startswith(('close_', 'targets_'))}       # not those of a finish look (finish_items)
        for fid, g in sorted(found.items()):
            new = dict(source='unverified', shot=sid, frames=g['frames'], text=g['text'], level='report', version=tag, of=g['of'],
                       state='left', by='closure', why=g['why'])
            it = mine.get(fid)
            if it is None:
                d['items'].append(dict(id=fid, at=time.time(), **new))
            elif any(it.get(k) != v for k, v in new.items()):
                _past(it)
                it.update(new, at=time.time())
        for fid, it in mine.items():
            if fid not in found and it['state'] == 'left' and it.get('by') == 'closure':
                _past(it)
                it.update(state='dismissed', by='rule', at=time.time(), why='the look at the version that goes on (%s) has judged it since' % tag)
    return found


def replaced(run, sid, tag):
    """The version of a shot that the delivered one (tag) took the place of, where a step of closure knows it: the
    one its look was compared with, else the elected version the triage before the fix stage saw. None when the
    delivered version is that one."""
    run = Path(run)
    was = (read(run / 'closure' / str(sid) / ('second_%s.json' % tag)) or {}).get('before') or (read(state_file(run, sid, 'pre')) or {}).get('tag')
    return was if was and was != tag else None


def take_in(run, sid=None):
    """The flags of the facts card and of the motion measure (of one shot, or all) enter the ledger."""
    import pilots
    d = pilots.load(run)
    for f in d['flagged']:
        if f['pilot'] in ('card', 'motion') and (sid is None or f['shot'] == sid):
            key = f['id'].split(':', 2)[2]
            more = dict(fact=(d['card'].get(f['shot'] + key[4:]) or {}).get('text')) if f['pilot'] == 'card' else {}
            add(run, f['pilot'], f['shot'], key, f['text'], **more)


def in_window(it):
    w, f = it.get('window'), it.get('looked_at')
    return not w or (f is not None and w[0] <= f <= w[1])


def card_rule(run, it):
    """A flag of the facts card that needs no judge: the sentence that dismisses it, or None. The flag says that
    judges who knew the facts of the shot chose differently between two versions. When both of those lost the
    election, or when the facts speak for the version that won, there is nothing in it for the film."""
    import pilots
    sid = it['shot']
    r = ((read(Path(run) / 'stage' / '4-shots.json') or {}).get('shots') or {}).get(sid) or {}
    ok = [c['name'] for c in r.get('candidates') or [] if c.get('valid')]
    win, tg = r.get('winner'), it['id'].split(':', 2)[2][4:].lstrip('_')      # vote_01: the first and the second usable candidate
    try:
        a, b = (ok[int(tg[0])], ok[int(tg[1])]) if tg else (ok[0], ok[1])
    except (IndexError, ValueError):
        return None
    if win not in (a, b):
        return 'the two versions this flag compares (%s and %s) both lost the election: neither is in the film' % (a, b)
    rec = pilots.load(run)['card'].get(sid + ('_' + tg if tg else '')) or {}
    side, changed = 'first' if win == a else 'second', rec.get('changed') or []
    if changed and all(((rec.get('fields') or {}).get(k) or {}).get('shadow') == side for k in changed):
        return 'with the facts of the shot the judges lean to the version that was elected (%s) on %s' % (win, ', '.join(changed))
    return None


def rules(run, sid=None, phase='pre'):
    """Settle what needs no judge. Before the fix stage (phase 'pre') an element that the judges of every family
    rejected, seen inside its frames, is a note without triage: the review of the fix session lists it already."""
    for it in open_items(run, sid):
        if it['source'] == 'card':
            why = card_rule(run, it)
            if why:
                settle(run, it['id'], 'dismissed', 'rule', why)
        elif it['source'] == 'close' and phase == 'pre' and it.get('level') == 'address' and in_window(it):
            settle(run, it['id'], 'note', 'rule', 'the judges of every family rejected the element: the review of the fix session lists it')


# ---------------------------------------------------------------- triage: one judge seat per shot

def state_file(run, sid, phase):
    """The state of a shot's triage: before the fix stage (phase 'pre') or when the scene ends ('end')."""
    return Path(run) / 'closure' / 'end' / ('%s.json' % sid) if phase == 'end' else Path(run) / 'closure' / str(sid) / 'pre.json'


def span(frames):
    if not frames:
        return ''
    return 'frame %s' % frames[0] if frames[0] == frames[1] else 'frames %s to %s' % (frames[0], frames[1])


def reel_picture(lock_out, frames):
    """A picture of the frames a finding is about, where the lock kept a reel of the shot (a long take): the reel's
    frame nearest to the middle of those frames, as (file, frame). None where there is no reel."""
    have = [f for f in (read(Path(lock_out) / 'check' / 'reel.json') or {}).get('frames') or [] if type(f) is int]
    if not have or not frames:
        return None
    mid = (frames[0] + frames[1]) // 2
    f = min(have, key=lambda x: (abs(x - mid), x))
    p = Path(lock_out) / 'check' / 'reel' / ('f%04d.jpg' % f)
    return (p, f) if p.is_file() else None


SEEN = dict(direct='seen directly', small='seen directly, small in the frame', reflection='seen in a reflection', glass='seen through glass',
            volume='seen as light in haze')     # the modes of a named target, in words a seat can read


def describe(key, it, own, reel=None):
    """One finding as the triage seat reads it. own: the names of its pictures in the session."""
    src, where = it.get('source'), span(it.get('frames'))
    pic = ' (%s)' % ', '.join(own) if own else ''
    if src == 'close':
        head = '%s: ' % it.get('what')
        burst = it.get('burst_frames')
        where = span([burst[0], burst[-1]]) if burst else 'frame %s' % it.get('looked_at')
        t = ('%s%s. %s who looked at one element alone, cut out of %s, did not accept it. The element: %s (%s).%s What they '
             'named: %s' % (key, pic, 'Judges' if it.get('level') == 'address' else 'Some of the judges',      # all of them only where every family rejected it
                            where, it.get('what'), it.get('kind'),
                            ' The plan says it is: %s.' % it['says'].rstrip('.') if it.get('says') else '',
                            it['text'][len(head):] if it['text'].startswith(head) else it['text']))
        if it.get('wrote'):
            t += ' They wrote: %s' % it['wrote']
        if it.get('window') and not in_window(it):
            t += ('\nThe plan places this in %s; the cut-out is of frame %s, outside them. If the finding is about what the thing does '
                  'at its moment and nothing you have shows that moment, answer "cannot tell".' % (span(it['window']), it.get('looked_at')))
    elif src == 'targets':
        t = ('%s%s. A measurement of the saved shot: %s%s, which the plan names as something to be seen (%s) in %s, is not visible '
             'there.' % (key, pic, it.get('part'), ' (%s)' % it['what'] if it.get('what') else '', SEEN.get(it.get('mode'), it.get('mode')),
                         where or 'the whole shot'))
    elif src == 'card':
        t = ('%s%s. Judges who were told the facts of this shot chose differently between two versions of it than judges who were not: '
             '%s. The facts, from the plan:\n%s\nLook at the pictures of the version that goes on: does it contradict one of these facts '
             'in a way a viewer would see?' % (key, pic, it['text'], it.get('fact') or '(not kept)'))
    elif src == 'motion':
        t = '%s%s. A measurement of the rendered frames: %s.' % (key, pic, it['text'].rstrip('.'))
    else:
        t = '%s%s. %s%s%s' % (key, pic, it['text'], ' (%s)' % where if where else '', '\n' + str(it['fact']) if it.get('fact') else '')
    if reel:
        t += '\n%s is frame %d of the shot, small.' % (own[-1], reel)
    return t


def evidence_of(todo, lock_out):
    """What a triage seat gets for these findings: ([(file, name in the session)], {F1: item id, ...}, their text).
    No picture of the shot at all: nothing, and the seat is not asked."""
    ck = Path(lock_out) / 'check'
    pics = [(p, n) for p, n in ((ck / 'strip.png', 'SHOT.png'), (ck / 'mid_small.jpg', 'MID.jpg')) if p.is_file()]
    if not pics:
        return [], {}, ''
    ids, blocks, extra = {}, [], 0
    for n, it in enumerate(todo, 1):
        key, own, reel = 'F%d' % n, [], None
        ids[key] = it['id']
        files = [it['picture']] if it.get('picture') else []
        files += [p for p in it.get('pictures') or [] if isinstance(p, str)]
        near = reel_picture(lock_out, it.get('frames')) if it.get('source') != 'close' or not in_window(it) else None
        if near:
            files.append(str(near[0]))
        lost = 0
        for p in files:
            p = Path(p)
            if p.is_file() and p.suffix.lower() in ('.png', '.jpg', '.jpeg') and extra < MAX_PICTURES:
                own.append('%s%s%s' % (key, chr(96 + len(own)) if own else '', p.suffix.lower()))
                pics.append((p, own[-1]))
                extra += 1
                reel = near[1] if near and str(p) == str(near[0]) else None
            else:
                lost += 1
        blocks.append(describe(key, it, own, reel))
        if lost:                                    # the seat is told what it does not see: no verdict on a picture it never got
            blocks[-1] += ('\n%d picture(s) of this finding could not be sent with this question (%s). If the pictures you have do not '
                           'show it, answer "cannot tell".' % (lost, 'a question carries at most %d pictures of single findings' % MAX_PICTURES
                                                             if extra >= MAX_PICTURES else 'the file is gone or is no PNG or JPEG'))
    return pics, ids, '\n\n'.join(blocks)


def question(text, pics, scene_line=''):
    names = [n for _, n in pics]
    shown = []
    if 'SHOT.png' in names:
        shown.append('SHOT.png shows four frames in order, left to right across the top row, then the bottom row')
    if 'MID.jpg' in names:
        shown.append('MID.jpg is its middle frame')
    if len(names) > len(shown):
        shown.append('a finding that has pictures of its own names them (%s)' % ', '.join(n for n in names if n not in ('SHOT.png', 'MID.jpg')))
    return ((HERE / 'judge' / 'TRIAGE.md').read_text().replace('@SCENE_LINE@', scene_line or 'a scene of a film.')
            .replace('@PICTURES@', '; '.join(shown) + '.').replace('@ITEMS@', text))


def seat_model(cfg):
    """The family of the triage seat: `closure_seat` ("claude" or "codex"); without it Claude where the run has Claude
    judges (`fable`), else Codex."""
    return cfg.get('closure_seat') or ('claude' if cfg.get('fable') else 'codex')


def _asker(ask):
    import pilots
    return pilots.asker(ask)            # an advisory seat: it leaves the last prepared homes alone and gets no control twin


def _leave(run, st, why):
    """The findings of a seat that gave no answer stand, with the reason. Only what no seat and no rule has settled."""
    for fid in (st.get('ids') or {}).values():
        _settle(run, fid, 'left', 'closure', why, st)


def _apply(run, cfg, st, ans, by, late=False):
    """The answer of a triage seat, item by item. fault: a note for the author (config "act", before the fix stage);
    where no author follows it stands, with the note. no fault: dismissed. cannot tell: it stands."""
    got = {}
    for x in ans['items']:
        key = ' '.join(str(x.get('id')).split()).strip('.:').upper()
        # Duplicate or blank replies cannot settle a finding as dismissed.
        got[key] = x if key not in got and x['note'].strip() else None
    # the notes of a shot are written once (Closure.triage): an answer that comes after that reaches no author
    fixed = st['phase'] == 'pre' and notes_file(run, st['sid']).exists()
    act = st['phase'] == 'pre' and mode(cfg) == 'act' and not late and not fixed
    said = {}
    for key, fid in sorted(st['ids'].items()):
        it = next(iter(x for x in load(run)['items'] if x['id'] == fid), None)
        if not it or not (it['state'] == 'open' or (it['state'] == 'left' and it.get('by') == 'closure')):
            continue                                # settled otherwise since it was asked about
        x = got.get(key)
        if not x:
            _settle(run, fid, 'left', 'closure', 'the triage seat %s gave no unambiguous answer for this finding' % by, st)
            continue
        note = ' '.join(x['note'].split())
        said[fid] = x['verdict']
        if x['verdict'] == 'no fault':
            _settle(run, fid, 'dismissed', by, note, st)
        elif x['verdict'] == 'cannot tell':
            _settle(run, fid, 'left', by, 'the triage seat could not tell from its pictures: ' + note, st)
        elif act:
            _settle(run, fid, 'note', by, 'a viewer would see a fault', st, note=note)
        else:
            _settle(run, fid, 'left', by, _question=st, note=note, why='a fault for the triage seat; ' + (
                'it answered after its time, so the note reached no author' if late else
                '`closure` is "report", so the note was not handed to the author' if st['phase'] == 'pre' and mode(cfg) != 'act' else
                'it answered after the notes of the shot were written (the triage failed once and was made again), so the note reached no author'
                if st['phase'] == 'pre' else
                'it was found after the last author session of the scene'))
    return said


def _ballot(run, st, name):
    import pilots
    return pilots.checked_ballot(run, name, st['prompt'], [(Path(p), n) for p, n in st['pictures']], SCHEMA, st['model'])


def triage_begin(run, cfg, sid, phase, tag, lock_out, scene_line='', ask=None, log=print):
    """Put the open findings of a shot to one judge seat. The question is written down before it is asked, so that a
    restart asks the same seat the same thing and nobody twice. Returns the state (stage 'asked' or 'done')."""
    import lib
    f = state_file(run, sid, phase)
    st = read(f)
    if st and st.get('stage') != 'asking':
        if ask is None and st.get('answered'):
            _ballot(run, st, st['answered'])
        return st
    if not st:
        todo = open_items(run, sid)
        if cfg.get('compose'):
            import compose_report
            todo = (compose_report.delivered(Path(run), todo) if phase == 'end'
                    else compose_report.current(Path(run), sid, tag, todo))
        st = dict(sid=sid, phase=phase, tag=tag, stage='done', ids={}, at=time.time())
        if todo:
            st['versions'] = {it['id']: it.get('version') for it in todo}
            pics, ids, text = evidence_of(todo, lock_out)
            st['ids'] = ids or {'F%d' % n: it['id'] for n, it in enumerate(todo, 1)}
            if float(cfg.get('closure_triage_min', 8)) <= 0:      # no minutes: no seat is bought that nobody waits for
                _leave(run, st, 'closure_triage_min is 0: no triage seat was asked')
            elif pics:
                st.update(stage='asking', name='triage_%s%s' % (sid, '_end' if phase == 'end' else ''), model=seat_model(cfg),
                          prompt=question(text, pics, scene_line), pictures=[[str(p), n] for p, n in pics],
                          minutes=float(cfg.get('closure_triage_min', 8)))
            else:
                _leave(run, st, 'there is no picture of the shot to show a triage seat')
        write(f, st)
        if st['stage'] == 'done':
            return st
    try:
        _asker(ask)(st['name'], st['prompt'], [(Path(p), n) for p, n in st['pictures']], SCHEMA, minutes=st['minutes'], model=st['model'])
        st['stage'] = 'asked'
    except lib.QuestionChanged:
        raise
    except Exception as e:                           # no prepared home to spare, a picture that is gone
        log('triage seat', st['name'], 'not asked:', repr(e)[:200])
        _leave(run, st, 'the triage seat was not asked: ' + repr(e)[:160])
        st.update(stage='done', unasked=repr(e)[:200])
    write(f, st)
    return st


def triage_step(run, cfg, sid, phase, ask=None, answer=None, finished=None, final=False, log=print):
    """Move a shot's triage on without waiting. True when it is done. A seat that ended without an answer in the
    form of its schema is asked once more (the same question, a fresh session). final: the time is up; what has no
    answer by now stands with that reason, and an answer that comes later is taken in when the scene ends."""
    f = state_file(run, sid, phase)
    st = read(f)
    if not st or st.get('stage') == 'done':
        return True
    if st['stage'] == 'asking':
        st = triage_begin(run, cfg, sid, phase, st['tag'], None, ask=ask, log=log)
        if st['stage'] == 'done':
            return True
    import lib
    schema = json.loads((HERE / 'judge' / SCHEMA).read_text())
    is_done = finished or (lambda n: (lib.C.Q / 'done' / (n + '.json')).exists())
    name = st['name'] + ('r' if st.get('again') else '')
    a = answer(name) if answer else _ballot(run, st, name)
    if isinstance(a, dict) and lib.valid_answer(a, schema):
        st.update(stage='done', answered=name, verdicts=_apply(run, cfg, st, a, name))
    elif is_done(name) and not st.get('again') and not final:
        try:
            _asker(ask)(st['name'] + 'r', st['prompt'], [(Path(p), n) for p, n in st['pictures']], SCHEMA, minutes=st['minutes'], model=st['model'])
            st['again'] = True
            log('triage seat', st['name'], 'ended without an answer: asked once more')
        except lib.QuestionChanged:
            raise
        except Exception as e:
            _leave(run, st, 'the triage seat %s gave no answer and could not be asked again: %s' % (name, repr(e)[:120]))
            st.update(stage='done', unanswered=True)
    elif is_done(name) and st.get('again'):
        _leave(run, st, 'the triage seat gave no answer in the form of its schema (asked twice)')
        st.update(stage='done', unanswered=True)
    elif final:
        _leave(run, st, 'the triage seat %s did not answer within its time (closure_triage_min)' % name)
        st.update(stage='done', open=True)
    write(f, st)
    return st['stage'] == 'done'


def triage_wait(run, cfg, sids, phase, sleep=time.sleep, log=print, **kw):
    """Wait for the triage seats of these shots: until each has answered or ended, and never longer than twice
    closure_triage_min minutes and a minute from the first question."""
    live = [s for s in sids if (read(state_file(run, s, phase)) or {}).get('stage') != 'done']
    if not live:
        return
    limit = min((read(state_file(run, s, phase)) or {}).get('at') or time.time() for s in live) + 120 * float(cfg.get('closure_triage_min', 8)) + 60
    while True:
        late = time.time() >= limit
        live = [s for s in live if not triage_step(run, cfg, s, phase, final=late, log=log, **kw)]
        if late or not live:
            return
        sleep(5)


def late_answers(run, cfg, answer=None, log=print):
    """Seats that had not answered when their time was up: an answer that is there now settles their findings. No
    note of theirs reaches an author any more."""
    import lib
    schema = json.loads((HERE / 'judge' / SCHEMA).read_text())
    for f in sorted((Path(run) / 'closure').glob('*/pre.json')) + sorted((Path(run) / 'closure' / 'end').glob('*.json')):
        st = read(f) or {}
        if not st.get('open'):
            continue
        for name in (st['name'] + 'r', st['name']):
            if answer is None and not (Path(run) / 'tasks' / (name + '.json')).is_file():
                continue
            a = answer(name) if answer else _ballot(run, st, name)
            if isinstance(a, dict) and lib.valid_answer(a, schema):
                st.update(open=False, answered=name, verdicts=_apply(run, cfg, st, a, name, late=True))
                write(f, st)
                log('triage seat', name, 'answered after its time: taken in')
                break


NOTES_HEAD = ('\n## Findings of the checks that a reviewer confirmed\n\n'
              'Checks that only report raised these about this shot, and a reviewer who looked at the evidence takes each for a fault '
              'that a viewer of the film would see. Treat them like the problems the reviewers listed.\n\n')


def notes_text(run, sid):
    """The notes of a shot's triage seat as a part of the review its fix session reads ('' when there is none)."""
    # the frames of a finding, where the plan gives them; the frame a cut-out was made of is no place to fix
    when = lambda it: it.get('window') if it.get('source') == 'close' else it.get('frames')
    lines = ['- %s%s' % (it['note'], ' (%s)' % span(when(it)) if when(it) else '')
             for it in sorted(items(run, sid, 'note'), key=lambda x: x['id']) if it.get('note')]
    return NOTES_HEAD + '\n'.join(lines) + '\n' if lines else ''


def notes_file(run, sid):
    return Path(run) / 'closure' / str(sid) / 'notes.md'


def spend(run, cfg, name):
    """May closure start this author session? Yes when it is counted already (a restart) or the scene has started
    fewer than closure_sessions of them; then it is counted."""
    f = Path(run) / 'closure' / 'spent.json'
    sp = read(f) or dict(sessions=[])
    if name in sp['sessions']:
        return True
    if len(sp['sessions']) >= int(cfg.get('closure_sessions', 2)):
        return False
    sp['sessions'].append(name)
    write(f, sp)
    return True


# ---------------------------------------------------------------- the end of a scene, and after it

def spent(run):
    """What closure started in a run and what it cost, from the journal of the tasks (RUN/tasks, RUN/q/done): its
    author sessions, its triage seats, the probes and judges of the looks at fix versions, the judges and the
    render tasks of the looks at finishes; for each kind how many tasks, the minutes they were given and the
    seconds the ended ones took; and the frames the finish looks rendered."""
    run = Path(run)
    tags = sorted((read(f) or {}).get('after') or '-' for f in (run / 'closure').glob('*/second_*.json'))
    kinds = dict(triage_seats=['triage_*'], fix_look_probes=['pilot_probe_%s' % t for t in tags], fix_look_judges=['close_%s_*' % t for t in tags],
                 finish_look_judges=['closef_*', 'closea_*'], finish_look_renders=['closer_*'])
    out = dict(author_sessions=(read(run / 'closure' / 'spent.json') or {}).get('sessions') or [],
               second_looks=len(tags), finish_looks=len(list((run / 'closure').glob('*/finish_*.json'))),
               frames_rendered=sum(2 * len((read(f) or {}).get('render_frames') or []) for f in (run / 'closure').glob('*/finish_*.json')
                                   if (read(f) or {}).get('render')))
    for kind, pats in kinds.items():
        n, minutes, seconds = 0, 0.0, 0.0
        for pat in pats:
            for f in (run / 'tasks').glob(pat + '.json'):
                t, r = read(f) or {}, read(run / 'q' / 'done' / f.name) or {}
                n, minutes = n + 1, minutes + float(t.get('minutes') or 0)
                seconds += max(0.0, float(r.get('end') or 0) - float(r.get('start') or 0)) if r else 0.0
        out[kind] = n
        out[kind + '_minutes'], out[kind + '_seconds'] = round(minutes, 1), round(seconds)
    return out


def summary(run, cfg, d=None):
    """What the ledger holds and what closure spent, for the log, the ledger's own `scene` entry and the report. d: the
    ledger as its holder has it (inside `with ledger(run)`), so that the tally is of that very state."""
    run = Path(run)
    left = [dict(id=x['id'], shot=x.get('shot'), frames=x.get('frames'), text=x.get('text'), why=x.get('why'), by=x.get('by'),
                 **({'owner': x['owner']} if x.get('owner') else {}),
                 **({'note': x['note']} if x.get('note') else {}))
            for x in sorted((x for x in (d or load(run))['items'] if x.get('state') == 'left'), key=lambda x: x['id'])]
    return dict(mode=mode(cfg), tally=tally(run, d), left=left, spent=spent(run),
                bounds=dict(closure_rounds=int(cfg.get('closure_rounds', 1)), closure_sessions=int(cfg.get('closure_sessions', 2)),
                            closure_triage_min=float(cfg.get('closure_triage_min', 8)), closure_wait_min=float(cfg.get('closure_wait_min', 10)),
                            closure_drop=int(cfg.get('closure_drop', 2))))


def _close(run, cfg, why, done=None):
    """The last word of a scene, under one lock: what is still open stands with its reason, the ledger is closed
    (a finding that is added from now on stands at once, see add), and the tally that is published is the tally of
    this very state. done: the file that says the scene has ended, written before the lock is given up."""
    with ledger(run) as d:
        for it in d['items']:
            if it['state'] == 'open':
                it.update(state='left', by='closure', why=why(it), at=time.time())
        d['closed'] = d.get('closed') or time.time()
        out = summary(run, cfg, d)
        d['scene'] = dict({k: v for k, v in out.items() if k != 'left'}, ended=(d.get('scene') or {}).get('ended') or time.time())
        if done:
            write(done, dict(at=time.time()))
    return out


def close_scene(run, cfg, versions, scene_line='', sleep=time.sleep, log=print, **kw):
    """The scene's last step: nothing stays open. versions: {shot: the lock folder of its delivered version}. What
    came since the fix stage (the look at the delivered version, the motion measure, late judges) is taken in; what
    a rule settles is settled; the rest goes to one seat per shot, which is waited for within its bound; what is
    open after that stands, with the reason. kw: ask, answer, finished (tests). Returns the summary."""
    run = Path(run)
    for sid, lock_out in sorted(versions.items()):
        tag = tag_of(lock_out)
        follow(run, sid, tag)
        note_gaps(run, sid, tag, replaced(run, sid, tag))
    take_in(run)
    rules(run, None, 'end')
    late_answers(run, cfg, answer=kw.get('answer'), log=log)
    finish_late(run, cfg, log=log)
    live = []
    for sid in sorted({str(it.get('shot')) for it in open_items(run)}):
        if sid not in versions:
            continue
        st = triage_begin(run, cfg, sid, 'end', tag_of(versions[sid]), versions[sid], scene_line, ask=kw.get('ask'), log=log)
        if st['stage'] != 'done':
            live.append(sid)
    triage_wait(run, cfg, live, 'end', sleep=sleep, log=log, **kw)
    # one lock for the last sweep, the tally and the word that the scene has ended: a finding that another program
    # adds meanwhile is either in this tally or, after it, stands at once (add)
    return _close(run, cfg, lambda it: 'no seat settled it before the scene ended' if str(it.get('shot')) in versions
                  else 'it belongs to no delivered shot of this scene', done=run / 'closure' / 'end' / 'done.json')


def late(run, cfg, answer=None, log=print):
    """For `python3 checks/pilots.py RUN`, after the scene has ended: what arrived since (a judge of a look, a triage seat,
    the motion measure) settles its items. Nobody is asked, nothing is started and nothing is opened again: a
    finding that is new now stands, with that reason. None when the run has no closure or has not ended."""
    run = Path(run)
    if mode(cfg) == 'off' or not (run / 'closure' / 'end' / 'done.json').is_file():
        return None
    import pilots
    for sid in sorted(pilots.load(run)['chosen']):
        tag = pilots.chosen(run, sid)
        follow(run, sid, tag)
        note_gaps(run, sid, tag, replaced(run, sid, tag))
    take_in(run)
    rules(run, None, 'end')
    late_answers(run, cfg, answer=answer, log=log)
    finish_late(run, cfg, log=log)
    out = _close(run, cfg, lambda it: AFTER_END)
    return dict(tally=out['tally'], left=len(out['left']))


def report(run):
    """For report.py: the tally, what was spent and the items that were left, of a scene; of a film, those of its
    scenes together. None for a run without a ledger. A ledger that cannot be read is not counted and is named
    (`unreadable`): the report of the run is made all the same, and says so."""
    try:
        return _report(Path(run))
    except ValueError as e:
        return dict(tally={}, left=[], unreadable='%s: %s' % (Path(run).name, str(e)[:160]))


def _report(run):
    # Match film.used_runs and clips_of when there is a show and a delivery record.
    planned = (read(run / 'config.json') or {}).get('scene_runs') or []
    if planned:
        n = len((read(run / 'stage/1-show.json') or {}).get('scenes') or []) or len(planned)
        delivery = (read(run / 'stage/2-scenes.json') or {}).get('scenes') or {}
        planned = [name for name in planned[:n] if not delivery or (delivery.get(name) or {}).get('ok')]
    names = [n for n in planned if (run.parent / str(n) / LEDGER).is_file()]
    if names:
        scenes = {n: report(run.parent / n) for n in names}
        own = summary(run, read(run / 'config.json') or {}) if (run / LEDGER).is_file() else None
        total = {}
        for r in list(scenes.values()) + ([own] if own else []):
            for k, v in r['tally'].items():
                if isinstance(v, int):
                    total[k] = total.get(k, 0) + v
        bad = '; '.join(r['unreadable'] for r in scenes.values() if r.get('unreadable'))
        return dict(tally=total, scenes={n: dict(tally=r['tally'], spent=r.get('spent')) for n, r in scenes.items()},
                    left=[dict(x, scene=n) for n, r in scenes.items() for x in r['left']] + (own['left'] if own else []), **({'unreadable': bad} if bad else {}))
    if not (run / LEDGER).is_file():
        return None
    out = summary(run, read(run / 'config.json') or {})
    return dict(tally=out['tally'], spent=out['spent'], left=out['left'], ended=bool((load(run).get('scene') or {}).get('ended')))


def report_lines(found):
    """The lines report.py prints for what report() returned."""
    t = found['tally']
    lines = ['findings of the report-only checks: %d (note %d, dismissed %d, explained %d, repair %d, left %d, open %d)'
             % (t.get('items', 0), t.get('note', 0), t.get('dismissed', 0), t.get('explained', 0), t.get('repair', 0), t.get('left', 0), t.get('open', 0))]
    if found.get('unreadable'):
        lines.append('    NOT COUNTED, a ledger that could not be read (the file is kept as it is): %s' % found['unreadable'])
    for x in found['left']:
        lines.append('    left: %s%s %s | %s | %s' % ('%s ' % x['scene'] if x.get('scene') else '', x.get('shot') or '-', span(x.get('frames')) or 'whole shot',
                                                    str(x.get('text'))[:120], str(x.get('why'))[:160]))
        if x.get('owner'):
            lines[-1] += ' | owner ' + x['owner']
    for name, sp in [('', found.get('spent'))] + [(n + ' ', s.get('spent')) for n, s in sorted((found.get('scenes') or {}).items())]:
        if sp:                                      # what closure itself started, so that its cost is in the report beside what it found
            minutes = sum(v for k, v in sp.items() if k.endswith('_minutes'))
            lines.append('    %sclosure started: %d author session(s), %d triage seat(s), %d look(s) at fix versions (%d probe(s), %d judge(s)), '
                         '%d look(s) at finishes (%d judge(s), %d frame(s) rendered); %.0f minutes given to these tasks'
                         % (name, len(sp.get('author_sessions') or []), sp.get('triage_seats', 0), sp.get('second_looks', 0), sp.get('fix_look_probes', 0),
                            sp.get('fix_look_judges', 0), sp.get('finish_looks', 0), sp.get('finish_look_judges', 0), sp.get('frames_rendered', 0), minutes))
    return lines


# ---------------------------------------------------------------- the look at a finish: counting, and what it leaves in the ledger

SIDES = (('finish', 'picture', 'closef'), ('asis', 'control', 'closea'))      # (side, the element's field for its cut-out, the judges' prefix)


def finish_pictures(st, e, side):
    """What a judge of one side of an element got: the cut-out and, where the lock has one, the strip of the shot."""
    strip = Path(st.get('strip') or '-')
    return [(Path(e['picture' if side == 'finish' else 'control']), 'CROP.png')] + ([(strip, 'SHOT.png')] if strip.is_file() else [])


def finish_count(run, cfg, st):
    """The votes of a look at a finish as they are now: (the outcome per element in the finish, the outcome per
    element in the file as it was, the sentences of what the finish made worse, how many judges are still out).
    Every answer is taken through the checks of a binding vote: a changed question stops the scene, it is no
    missing answer."""
    import lib
    import pilots
    schema = json.loads((HERE / 'judge' / 'close_schema.json').read_text())
    got, waiting = {}, 0
    for e in st['elements']:
        for j in e.get('judges') or []:
            a = pilots.checked_ballot(run, j['name'], pilots.question(e), finish_pictures(st, e, j.get('side', 'finish')), 'close_schema.json', j['family'])
            if isinstance(a, dict) and lib.valid_answer(a, schema):
                got[j['name']] = a
            elif not (lib.C.Q / 'done' / (j['name'] + '.json')).exists():
                waiting += 1
    fams = pilots.families(cfg)
    of = lambda e, side: pilots.outcome(dict(e, judges=[j for j in e.get('judges') or [] if j.get('side', 'finish') == side]), got, fams, pilots.sat(cfg))
    after, control = {e['k']: of(e, 'finish') for e in st['elements']}, {e['k']: of(e, 'asis') for e in st['elements']}
    worse = [w for e in st['elements'] for w in [regression(control[e['k']], after[e['k']], cfg.get('closure_drop', 2))] if w]
    return after, control, worse, waiting


def finish_items(run, st, late=False, drop=2):
    """A finish that is kept: what its look found enters the ledger, open, for the seat at the end of the scene. An
    element the judges do not accept in the finish and accepted in the file as it was; an element nobody judged on
    one of the two sides (it stands at once: not verified); and, when judges answered after the finish was kept
    (late), an element that passes fewer of them than in the file as it was."""
    sid, ver = st['sid'], '%s+%s' % (st['tag'], st['finish'])
    for e in st['elements']:
        k = e['k']
        a, c = (st.get('after') or {}).get(k) or {}, (st.get('control') or {}).get(k) or {}
        w = regression(c, a, drop) if late else None
        pics = [p for p in (e.get('picture'), e.get('control')) if p and Path(p).is_file()]
        frames = e.get('burst_frames') or [e.get('frame')]
        span_seen = [frames[0], frames[-1]] if frames[0] else None
        if not seats(a) or not seats(c):
            it = add(run, 'unverified', sid, 'finish_%s' % k, '%s: not verified in the finish %s' % (e.get('what') or k, st['finish']),
                     frames=span_seen, version=ver)
            if it['state'] == 'open':
                settle(run, it['id'], 'left', 'closure', st.get('why') or e.get('error') or 'no judge answered about it in the finish, or in the file as it was, '
                       'within the time of the look (closure_wait_min)')
            continue
        for old in items(run, sid, 'left', 'unverified'):       # judged since: what said "not verified" is taken back
            if old['id'] == 'unverified:%s:finish_%s' % (sid, k) and old.get('by') == 'closure' and old.get('version') == ver:
                settle(run, old['id'], 'dismissed', 'rule', 'the judges of the look at the finish answered after their time')
        if w or (a.get('level') not in (None, 'none') and c.get('level') == 'none'):
            add(run, 'finish', sid, k, 'in the finish %s: %s' % (st['finish'], w or '%s: %s' % (a.get('what'), '; '.join(a.get('findings') or []) or 'not accepted')),
                level='report', frames=span_seen, version=ver, pictures=pics,
                fact='The first picture of this finding is the element in the finish, the second the same place in the file as it was.')


def finish_late(run, cfg, log=print):
    """Judges of a look at a finish who were still out when it was counted: what they say now is counted (read only:
    nobody is asked, the finish stays what it is) and enters the ledger."""
    for f in sorted((Path(run) / 'closure').glob('*/finish_*.json')):
        st = read(f) or {}
        if st.get('stage') != 'done' or not st.get('open') or not st.get('kept'):
            continue
        st['after'], st['control'], worse, st['open'] = finish_count(run, cfg, st)
        st['late'] = worse
        write(f, st)
        finish_items(run, st, late=True, drop=cfg.get('closure_drop', 2))
        log('finish', st['finish'], 'of', st['sid'], ': judges answered after it was kept;', 'worse: %s' % '; '.join(worse) if worse else 'nothing worse')


# ---------------------------------------------------------------- inside the scene scheduler

class Closure:
    """The hooks of sched.py. ns: the scheduler's own names (its configuration, its folders, its functions). With
    `closure` off every method returns at once what leaves the scene as it is."""

    def __init__(self, ns):
        self.ns = ns

    @property
    def cfg(self):
        return self.ns['CFG']

    @property
    def run(self):
        return Path(self.ns['RUN'])

    def mode(self):
        return mode(self.cfg)

    def log(self, *a):
        self.ns['log']('closure:', *a)

    def failed(self, what, e):
        import lib
        if isinstance(e, lib.QuestionChanged):
            raise e
        self.log(what, 'left out:', repr(e)[:300])

    # ------------------------------------------------------------ before the fix sessions
    def triage(self, shots, elected):
        """The fix stage is about to write its reviews: what the checks flagged in each elected version enters the
        ledger, rules settle what they can, and the rest of each shot goes to one judge seat. Waited for within
        closure_triage_min; then the notes of each shot are fixed for good."""
        try:
            if self.mode() == 'off' or self.cfg['fix_min'] <= 0:
                return
            run, live = self.run, []
            try:
                for s in shots:
                    sid = s['id']
                    if sid not in elected:
                        continue
                    tag = tag_of(elected[sid]['dir'])
                    if not read(state_file(run, sid, 'pre')):
                        follow(run, sid, tag)
                        take_in(run, sid)
                        rules(run, sid, 'pre')
                    st = triage_begin(run, self.cfg, sid, 'pre', tag, elected[sid]['dir'], self.ns['SCENE_LINE'], log=self.log)
                    if st['stage'] != 'done':
                        live.append(sid)
                triage_wait(run, self.cfg, live, 'pre', log=self.log)
            except Exception as e:
                # The notes are written all the same. Without them the fix sessions of this pass get reviews without
                # notes, and a restart of the stage in which the triage works would write notes into the review of a
                # session that exists: its inputs changed, and the scene stops to wait for a person. What is open
                # stays open for the seat at the end of the scene; an answer that comes later reaches no author
                # (_apply). A changed question still stops the scene (failed).
                self.failed('the triage before the fix stage', e)
            for s in shots:
                if s['id'] in elected and not notes_file(run, s['id']).exists():      # written once: a fix stage that is run again hands on the same
                    path = notes_file(run, s['id'])
                    path.parent.mkdir(parents=True, exist_ok=True)
                    # Only the final name freezes the review on replay.
                    tmp = path.with_name('.notes.%d.tmp' % os.getpid())
                    tmp.write_text(notes_text(run, s['id']) if self.mode() == 'act' else '')
                    os.replace(tmp, path)
            t = tally(run)
            self.log('before the fix stage: %d findings; note %d, dismissed %d, left %d, open %d' % (t['items'], t['note'], t['dismissed'], t['left'], t['open']))
        except Exception as e:
            self.failed('the triage before the fix stage', e)

    def review(self, sid, text, found):
        """The review of a shot and whether it has a finding, with closure's notes added ("act"). A shot that would
        have had no fix session gets one for its notes while the scene has such sessions to spend."""
        try:
            if self.mode() != 'act' or not notes_file(self.run, sid).is_file():
                return text, found
            notes = notes_file(self.run, sid).read_text()
            if not notes:
                return text, found
            f = state_file(self.run, sid, 'pre')
            st = read(f) or {}
            if 'session' not in st:
                st['session'] = 'review' if found else 'own' if spend(self.run, self.cfg, sid + 'fix') else 'bound'
                write(f, st)
            if st['session'] == 'bound':
                for it in items(self.run, sid, 'note'):
                    if it.get('note'):
                        settle(self.run, it['id'], 'left', 'closure', 'the scene had no author session left for it (closure_sessions): the note was not handed on')
                return text, found
            return text + notes, True
        except Exception as e:
            self.failed('the notes for the fix session of %s' % sid, e)
            return text, found

    def look(self, sid, text, must):
        """The pilots' text of a shot's close look for its review, and whether it opens a fix session. With "act" an
        element that every family rejected on a frame outside the frames the plan gives it is no order to the
        author: the judges saw another moment. It went to the triage seat; here it is listed as a remark that says
        so, left out when the seat found no fault in it, and by itself it opens no fix session (a note of the seat
        does). Decided once (closure/<shot>/look.json): a fix stage that is run again hands on the same."""
        try:
            if self.mode() != 'act' or not text:
                return text, must
            import pilots
            f = self.run / 'closure' / str(sid) / 'look.json'
            st = read(f)
            if not st:
                lines, head = text.split('\n'), pilots.ADDRESS + ' (the judges of every family rejected the element):'
                off = {'- %s (%s, frame %s)' % (it.get('what'), it.get('kind'), it.get('looked_at')): it
                       for it in items(self.run, sid, source='close') if it.get('level') == 'address' and not in_window(it)}
                st = dict(text=text, must=must, moved=[], dropped=[])
                if head in lines and off:
                    i = j = lines.index(head) + 2
                    keep, moved = [], []
                    while j < len(lines) and lines[j].startswith('- '):
                        k = j + 1
                        while k < len(lines) and lines[k].startswith('  '):
                            k += 1
                        it = off.get(lines[j])
                        if it is None:
                            keep += lines[j:k]
                        elif it['state'] == 'dismissed':
                            st['dropped'].append(it['id'])
                        else:
                            st['moved'].append(it['id'])
                            moved += lines[j:k] + ['  - The judges saw frame %s; the plan places this in %s. Take it as a remark about another moment, '
                                                   'not as a rejection.' % (it.get('looked_at'), span(it['window']))]
                        j = k
                    new = lines[:i - 2] + (lines[i - 2:i] + keep + [''] if keep else []) + lines[j + 1:]
                    if moved:
                        new += ['Judged outside the frames the plan gives them (a remark each, no order):', ''] + moved + ['']
                    st.update(text='\n'.join(new), must=bool(keep))
                write(f, st)
            return st['text'], bool(st['must'])
        except Exception as e:
            self.failed('the close look in the review of %s' % sid, e)
            return text, must

    # ------------------------------------------------------------ the fix version is looked at
    def second_file(self, sid, lock_out):
        return self.run / 'closure' / str(sid) / ('second_%s.json' % tag_of(lock_out))

    def second(self, todo):
        """todo: [(shot id, the version before, the fix version that won its vote)] as sched.locked gives them. The
        close look and the target probe run on each fix version (the look uses the lock's own proofs, cut at the
        elements; waited for closure_wait_min minutes) and are set beside the look at the version before. Returns
        {shot id: why the fix is not kept} for the shots where an element came out worse; for the others the look
        at the fix is now the shot's and the ledger says what it found."""
        out = {}
        try:
            if self.mode() != 'act' or not todo:
                return out
            import pilots
            ns, run, cfg = self.ns, self.run, self.cfg
            by = {s['id']: s for s in ns['read_json'](Path(ns['HAND']) / 'contracts.json')['shots']}
            todo = [x for x in todo if pilots.chosen(run, x[0])]         # a shot without a look (no element, no target, the pilots off) has nothing to compare
            fresh = [(sid, post) for sid, _, post in todo if not read(self.second_file(sid, post['dir']))]
            no_time = float(cfg.get('closure_wait_min', 10)) <= 0        # no minutes: no probe and no judge is bought that nobody waits for
            if fresh and not no_time:
                pilots.close_look(run, [(by[sid], post['dir']) for sid, post in fresh], ns['read_json'](Path(ns['HAND']) / 'regions.json') or [],
                                  dict(cfg, pilot_close_wait_min=cfg.get('closure_wait_min', 10)), task=ns['code_task'], log=ns['log'], strict=True)
            for sid, pre, post in todo:
                f = self.second_file(sid, post['dir'])
                st = read(f)
                if not st:
                    t0, t1, aside = tag_of(pre['dir']), tag_of(post['dir']), []
                    st = dict(stage='done', before=t0, after=t1, at=time.time(), unverified=aside,
                              worse=[] if no_time else compare_looks(run, sid, t0, t1, cfg.get('closure_drop', 2), aside),
                              **({'no_look': 'closure_wait_min is 0'} if no_time else {}))
                    write(f, st)
                    if aside:
                        self.log('shot', sid, 'the look at', t1, 'saw outside its frames, and did not count:', '; '.join(aside))
                else:
                    import lib
                    if (st.get('before'), st.get('after')) != (tag_of(pre['dir']), tag_of(post['dir'])):
                        raise lib.QuestionChanged('saved comparison refers to different versions: ' + sid)
                    pilots.check_saved_look(run, read(pilots.state_file(run, sid, st['after'])) or {})
                if st['worse']:
                    pilots.choose(run, sid, st['before'])           # the look at the version before is the shot's again
                    out[sid] = 'rejected: the close look at the fix: ' + '; '.join(st['worse'])
                    self.log('shot', sid, 'the fix', st['after'], 'is not kept:', '; '.join(st['worse']))
                else:
                    pilots.choose(run, sid, st['after'])
                    follow(run, sid, st['after'])
                    # what the look at the fix could not judge is no "nothing worse": the ledger says it was not verified
                    gone = note_gaps(run, sid, st['after'], st['before'])
                    if gone:
                        self.log('shot', sid, 'the fix', st['after'], 'is kept with', len(gone), 'thing(s) not verified:', sorted(g['of'] for g in gone.values()))
        except Exception as e:
            self.failed('the look at the fix versions', e)
        return out

    def refused(self, sid, lock_out):
        """The elements of the shot's delivered version that the judges of every family reject, where the look saw
        them inside the frames the plan gives them. [] unless the look at that version is the shot's."""
        import pilots
        tag = tag_of(lock_out)
        if pilots.chosen(self.run, sid) != tag:
            return []
        found = look_of(self.run, sid, tag)
        return sorted(fid.split(':', 2)[2] for fid, f in found.items() if fid.startswith('close:') and f['item']['look_level'] == 'address'
                      and f['verified'])

    def round_text(self, sid, f, rnd):
        import pilots
        look = pilots.state_file(self.run, sid, tag_of(f['dir'])).with_name('fix.md')
        head = ['# Review of %s (version %s), round %d\n' % (sid, f['version'], rnd),
                'This version was looked at again %s. What is listed under "%s" is still rejected by the judges of every family. Work on '
                'that and on nothing else, and keep everything else in the shot as it is.\n'
                % ('after its fix' if f.get('fixed') else 'after the fix of it was not kept (%s)' % f.get('fix'), pilots.ADDRESS)]
        return '\n'.join(head) + (look.read_text() if look.is_file() else pilots.fix_items(self.run, sid))

    def rounds(self, res, shots, elected):
        """After the fix stage has chosen: a shot whose delivered version still has an element that every family
        rejects gets one more fix session on that version (closure_rounds rounds, within closure_sessions), made,
        locked, voted on and looked at like the first. Then every note of the stage is settled by what became of
        its shot. res: the record of the fix stage, changed in place. Returns the records of the new sessions."""
        recs = {}
        try:
            if self.mode() != 'act' or self.cfg['fix_min'] <= 0:
                return recs
            run, cfg = self.run, self.cfg
            try:
                for rnd in range(2, 2 + int(cfg.get('closure_rounds', 1))):
                    todo = []
                    for s in shots:
                        sid, f = s['id'], res['shots'].get(s['id']) or {}
                        if not f.get('dir') or sid not in elected:
                            continue
                        rf = run / 'closure' / sid / ('round%d.json' % rnd)
                        st = read(rf)
                        if not st:                  # decided once: a fix stage that is run again makes the same rounds
                            still = self.refused(sid, f['dir'])
                            if not still:
                                continue
                            name = '%sfix%d' % (sid, rnd)
                            st = dict(name=name, base=f['version'], still=still, at=time.time())
                            if spend(run, cfg, name):
                                st.update(stage='go', text=self.round_text(sid, f, rnd))
                            else:
                                st.update(stage='bound')
                            write(rf, st)
                        if st['stage'] == 'go':
                            todo.append((s, st))
                    if not todo:
                        break
                    recs.update(self.again(rnd, todo, res, elected))
            except Exception as e:                  # a round that cannot be made (no home for its judges, a lost lock) ends the rounds, not the stage
                self.failed('a round after the fix stage', e)
            self.settle_fix(res, elected)
        except Exception as e:
            self.failed('the settlement after the fix stage', e)
        return recs

    def again(self, rnd, todo, res, elected):
        """One more round of the fix stage for these shots, [(shot, the round's state)], as sched.stage_fix makes the
        first: a fix session on the delivered version with the round's review, the lock, the rule checks, the blind
        vote, and the look at what won. A shot's record changes only when its round version is kept."""
        ns, cfg, run = self.ns, self.cfg, self.run
        made = []
        for s, st in todo:
            sid = s['id']
            pre = ns['locked'](st['base'], sid)
            if not pre['valid']:
                self.log('round', rnd, 'of', sid, ': the lock of', st['base'], 'is not valid any more: no round')
                continue
            rv = run / 'reviews' / ('%s.r%d.md' % (sid, rnd))
            rv.write_text(st['text'])
            d = ns['session'](st['name'], ns['scene']() + ns['role']('FIX.md', SID=sid, LSID=sid.lower(), FIX_MIN=cfg['fix_min'], MIDF=(1 + s['frames']) // 2,
                                                                     HANDLE=ns['handle_of'](s), FIX_KEEP=cfg['fix_keep']), 'fix ' + sid,
                              files=ns['lock_files'](sid, ns['shot_modules'](st['base'], sid)) + [(rv, 'REVIEW.md')] +
                              [(p, 'proof/' + p.name) for p in sorted((Path(pre['dir']) / 'check').glob('*'))
                               if p.suffix in ('.png', '.jpg') and not p.name.startswith('small_')] +
                              self.of_take('proof_files', [], pre['dir']))
            ns['prod'](st['name'], d, cfg['fix_min'])
            made.append((s, st, pre))
        import flow
        repairs = flow.Repairs(ns)
        authors = {st['name']: (s, st, pre) for s, st, pre in made}
        changed = set()

        def handed_in(name):
            s, st, pre = authors[name]
            sid = s['id']
            mods = ns['shot_modules'](name, sid)
            before = {p.name: p.read_bytes() for p in ns['shot_modules'](st['base'], sid)}
            if ns['author'](name, sid) and mods and any(before.get(p.name) != p.read_bytes() for p in mods):
                repairs.submit(name, sid, mods, s['size'], pre, elected[sid])
                changed.add(name)
            else:
                self.round_ends(res, sid, st, rnd, 'no change delivered')

        recs = flow.receive(ns, list(authors), handed_in, repairs)
        locks = [row for name, row in authors.items() if name in changed]
        repairs.wait(['lock_' + st['name'] for _, st, _ in locks])
        if ns.get('COMPOSE'):
            ns['COMPOSE'].locks([(s['id'], st['name'], st['base']) for s, st, _ in locks])
        seats, posts = {}, {}
        for s, st, pre in locks:
            sid = s['id']
            post = ns['locked'](st['name'], sid)
            first = ns['locked'](elected[sid]['name'], sid)
            if not post['valid']:
                self.round_ends(res, sid, st, rnd, 'rejected: ' + post.get('why', '?'))
                continue
            added = ns['new_failures'](pre['check'], post['check']) or (first['valid'] and ns['new_failures'](first['check'], post['check']))
            if added:
                self.round_ends(res, sid, st, rnd, 'rejected: newly failed rules %s' % added)
                continue
            n0 = ((pre['check'] or {}).get('visible') or {}).get('pieces_ge_64px') or 0
            n1 = ((post['check'] or {}).get('visible') or {}).get('pieces_ge_64px') or 0
            if n0 and n1 < cfg['fix_keep'] * n0:
                self.round_ends(res, sid, st, rnd, 'rejected: fewer things in the frame (%d visible pieces, before %d)' % (n1, n0))
                continue
            posts[sid] = (st, pre, post)
        if ns.get('TIME'):
            ns['TIME'].ready([(sid, post) for sid, (_, _, post) in posts.items()])
        for sid, (st, pre, post) in posts.items():
            seats[sid] = ns['compare']('fj%d' % rnd, sid, pre, post, ['f1', 'f2', 'f3'] + self.of_take('more_keys', [], pre, post), 'FIXJ.md', 'better_schema.json')
        got = ns['judged']([x[:5] for v in seats.values() for x in v], minutes=cfg['judge_min']) if seats else {}
        verdict = {sid: ns['fix_verdict']([(got.get(x[0]), x[5]) for x in v]) for sid, v in seats.items()}
        worse = self.second([(sid, posts[sid][1], posts[sid][2]) for sid, v in verdict.items() if v[0]])
        for sid, (taken, words, v) in verdict.items():
            st, pre, post = posts[sid]
            if ns.get('TIME'):
                ns['TIME'].records(res['shots'][sid], [pre, post])
                if ns['TIME'].prefer(pre, post) is pre:
                    taken, words = False, 'rejected: lost a phase of the process'
            votes = dict(before=v[0], after=v[1], tie=v[2], **ns.get('silent', lambda *a: {})(got, seats[sid]))
            if votes.get('silent'):
                ns['tell_silent']('round %d of the fix of shot %s' % (rnd, sid), votes)
            if taken and sid in worse:
                taken, words = False, worse[sid]
            if taken:
                f = res['shots'][sid]
                f.update(version=st['name'], fixed=True, fix_round=rnd, fix_proof=post['proof'], blend=post['blend'], dir=post['dir'],
                         fix='accepted (round %d)' % rnd)
                d0, d1 = (pre['check'] or {}).get('dof') or {}, (post['check'] or {}).get('dof') or {}
                if (d0.get('use'), d0.get('fstop')) != (d1.get('use'), d1.get('fstop')):
                    f['protect'] = ['aperture']     # as after the first fix: the finish leaves the depth of field alone
                ns['daily']('6-fix-' + sid, Path(post['dir']) / 'check')
                self.of_take('daily', None, run, sid, post['dir'])
            self.round_ends(res, sid, st, rnd, words, votes)
        return recs

    def of_take(self, name, default, *a):
        """What the fix stage adds for one long unbroken shot (take.py, where the install has it: the scheduler
        imports it as `take`), added to a later round too: the sheets of its reel for the author (proof_files), the
        reel for the vote (more_keys), its reel among the dailies (daily). Without that module: `default`."""
        fn = getattr(self.ns.get('take'), name, None)
        return fn(*a) if callable(fn) else default

    def round_ends(self, res, sid, st, rnd, words, votes=None):
        res['shots'][sid].setdefault('closure_rounds', []).append(dict(round=rnd, base=st['base'], version=st['name'], result=words,
                                                                       **({'votes': votes} if votes else {})))
        self.log('shot', sid, 'round', rnd, 'on', st['base'], ':', words, votes or '')

    def settle_fix(self, res, elected):
        """When the fix stage has chosen every version: what became of each note. A note whose shot delivers the
        version it was raised on reached an author and changed nothing; an element that every family still rejects
        in the delivered version stands, with the bound that ended the work on it."""
        run, cfg = self.run, self.cfg
        for sid, f in sorted(res['shots'].items()):
            if not f.get('dir') or sid not in elected:
                continue
            last, first = tag_of(f['dir']), tag_of(elected[sid]['dir'])
            if last != first:
                follow(run, sid, last)
            made = len(f.get('closure_rounds') or [])
            states = [read(p) or {} for p in sorted((run / 'closure' / sid).glob('round*.json'))]
            if any(st.get('stage') == 'bound' for st in states):
                bound = 'the scene had no author session left for another round (closure_sessions %d)' % int(cfg.get('closure_sessions', 2))
            elif made < sum(1 for st in states if st.get('stage') == 'go'):
                bound = 'a round of fixing was started and could not be finished (the log says why)'
            else:
                bound = 'after %d more round(s) of fixing (closure_rounds %d)' % (made, int(cfg.get('closure_rounds', 1)))
            # A check first raised on an accepted fix did not exist at pre-fix triage.
            # Every family still rejects the delivered version, so no end seat overrides it.
            for it in open_items(run, sid):
                if (it['source'] == 'close' and it.get('version') == last and
                        it.get('level') == 'address' and in_window(it)):
                    settle(run, it['id'], 'left', 'closure',
                           'the judges of every family still reject it in the delivered version %s; %s' % (last, bound))
            for it in items(run, sid, 'note'):
                if it['source'] == 'critic' and it.get('version') == 'round1':
                    continue                        # a dispatch to round two never asked for a shot fix
                if last == first:
                    settle(run, it['id'], 'left', 'closure', 'the note reached the author and no fix was kept (%s): the delivered version is the '
                           'one it was raised on' % (f.get('fix') or 'no fix session'))
                elif it.get('after') == 'still' and it.get('after_level') == 'address':
                    settle(run, it['id'], 'left', 'closure', 'the judges of every family still reject it in the delivered version %s; %s' % (last, bound))

    # ------------------------------------------------------------ the finish is looked at
    def finish_file(self, sid, best):
        return self.run / 'closure' / str(sid) / ('finish_%s.json' % best)

    def finish_begin(self, sid, before, best, blend):
        """Start the look at the finish `best` of a shot (before: its record before the look pass; blend: the
        finished file). Every element that the look at the delivered lock judged inside its frames is looked at
        again, on the frame it was judged on: one task renders those frames from the file as it was and from the
        finished file with the same code (kit/closure_frames.py: as the farm will render them), so that what
        differs between two pictures is the finish. Returns the state; stage 'done' when there is nothing to look
        at, or no time for it."""
        import lib
        import pilots
        ns, run, cfg = self.ns, self.run, self.cfg
        f = self.finish_file(sid, best)
        st = read(f)
        if not st:
            tag = tag_of(before['dir'])
            look = read(pilots.state_file(run, sid, tag)) or {}
            recs = (pilots.load(run)['looks'].get(tag) or {}).get('close') or {}
            els = [e for e in look.get('elements') or [] if e.get('frame') and e.get('box') and seats(recs.get(e['k']))
                   and (not e.get('frames') or e['frames'][0] <= e['frame'] <= e['frames'][1])]
            keys = ('k', 'kind', 'named', 'what', 'says', 'source', 'share', 'frame', 'box')
            frames = {int(i) for e in els for i in (e.get('burst_frames') or [e['frame']])}
            st = dict(stage='rendering' if els else 'done', sid=sid, tag=tag, finish=best, strip=str(Path(before['dir']) / 'check' / 'strip.png'),
                      elements=[{k: e.get(k) for k in keys + (('burst_frames',) if e.get('burst_frames') else ())} for e in els],
                      skipped=sorted(e['k'] for e in look.get('elements') or [] if e not in els), worse=[], at=time.time(),
                      render='closer_%s_%s' % (tag, best) if els else None, render_frames=sorted(frames),
                      asis=str(before['blend']), blend=str(blend))
            if els and float(cfg.get('closure_wait_min', 10)) <= 0:     # no minutes: nothing is rendered and nobody is asked
                st.update(stage='done', render=None, why='closure_wait_min is 0: the finish was not looked at')
            write(f, st)
        elif st['stage'] == 'done':
            if st.get('tag') != tag_of(before['dir']):
                raise lib.QuestionChanged('saved finish refers to a different version: ' + sid)
            finish_count(run, cfg, st)              # the answers this decision counted are still answers to its questions; nothing is counted anew
        if st['stage'] == 'rendering':              # the state was written first: a restart hands out the same task
            src, fin = Path(st['asis']), Path(st['blend'])
            size = next((s.get('size') for s in ns['read_json'](Path(ns['HAND']) / 'contracts.json')['shots'] if s['id'] == sid), None)
            frames = ','.join(map(str, st['render_frames']))
            if any(e.get('burst_frames') for e in st['elements']):
                frames += ' --bind'
            cmd = 'cd ~/work && mkdir -p out && ' + ' && '.join(
                'blender -b --disable-autoexec %s/%s -t 8 --python-exit-code 1 -P ~/kit/closure_frames.py -- out/%s %d %d %s > out/log_%s.txt 2>&1'
                % (side, p.name, side, ns['RX'], ns['RY'], frames, side) for side, p in (('asis', src), ('finish', fin)))
            minutes = max(10.0, (2 * len(st['render_frames']) * float((cfg.get('budget') or {}).get(size) or 60) + 420) / 60.0)
            ns['code_task'](st['render'], [], cmd, minutes=minutes, excl=True, ro=['%s:asis' % src.parent, '%s:finish' % fin.parent])
            if 'render_until' not in st:
                st['render_until'] = time.time() + 60 * minutes + 120
                write(f, st)
        return st

    def finish_safely(self, sid, best, step):
        """One step of the look at one shot's finish: what it returns, or None when it failed. A changed question
        stops the scene; any other failure is logged and ends the look at this finish, not those of the other shots."""
        try:
            return step()
        except Exception as e:
            self.failed('the look at the finish %s of %s' % (best, sid), e)
            return None

    def frames_of(self, out, st):
        """The frames a render task of a finish look left, checked: {side: folder}. Raises when one is missing or
        is not a whole picture of the film's size."""
        import evidence
        for side in ('asis', 'finish'):
            pinned = any(e.get('burst_frames') for e in st['elements'])
            if pinned:
                hashes = evidence.read(out / 'check' / (side + '.json'))
            for fr in st['render_frames']:
                pic = out / side / ('f%04d.png' % fr)
                evidence.png(pic, (self.ns['RX'], self.ns['RY']))
                if pinned:
                    evidence.require(not pic.is_symlink() and evidence.digest(pic) == hashes[pic.name], pic)
        return dict(asis=str(out / 'asis'), finish=str(out / 'finish'))

    def finish_step(self, sid, best):
        """Move the look at a finish one step on, without waiting. True when it is recorded: `after` and `control`
        (the outcome per element in the finish and in the file as it was, as pilots.outcome), `worse` (the
        sentences), `open` (judges still out when their time was up)."""
        import evidence
        import lib
        import pilots
        run, cfg = self.run, self.cfg
        f = self.finish_file(sid, best)
        st = read(f)
        if not st or st['stage'] == 'done':
            return True
        if st['stage'] == 'rendering':
            ended = (lib.C.Q / 'done' / (st['render'] + '.json')).exists()
            if not ended and time.time() < st.get('render_until', 0):
                return False
            got = evidence.admit(lib.C.S / st['render'], lambda out: self.frames_of(out, st)) if ended else None
            if not got:                             # no pictures, no look: every element is told as not verified
                st.update(stage='done', why='the frames of the finish and of the file as it was were not rendered' + ('' if ended else ' within their time'))
                write(f, st)
                return True
            st.update(stage='asking', pictures=got)
            write(f, st)
        if st['stage'] == 'asking':                 # the state was written first: a restart cuts and asks the same again
            for e in st['elements']:
                e['judges'] = []
                try:
                    for side, field, _ in SIDES:
                        e[field] = str(f.with_name('finish_%s_%s%s.png' % (best, e['k'], '' if side == 'finish' else '_asis')))
                        ff, folder = getattr(lib, 'FF', 'ffmpeg'), Path(st['pictures'][side])
                        if e.get('burst_frames'):
                            frames = {i: folder / ('f%04d.png' % i) for i in e['burst_frames']}
                            pilots.burst(ff, frames, e[field], e['box'])
                        else:
                            pilots.crop(ff, folder / ('f%04d.png' % e['frame']), e[field], e['box'])
                    for side, _, prefix in SIDES:
                        for model in pilots.families(cfg):
                            for j in range(int(cfg.get('pilot_close_judges', 3))):
                                name = '%s_%s_%s_%s_%s%d' % (prefix, st['tag'], best, e['k'], model, j)
                                pilots.asker()(name, pilots.question(e), finish_pictures(st, e, side), 'close_schema.json',
                                               minutes=cfg.get('judge_min', 6), model=model)
                                if not pilots.unasked(name):
                                    e['judges'].append(dict(name=name, family=model, side=side))
                except lib.QuestionChanged:
                    raise
                except Exception as x:              # no home to spare, a picture that cannot be cut: this element is not judged
                    e['error'] = repr(x)[:300]
            st.update(stage='asked', asked_at=st.get('asked_at') or time.time())
            write(f, st)
            return False
        after, control, worse, waiting = finish_count(run, cfg, st)
        if waiting and time.time() < st['asked_at'] + 60 * float(cfg.get('closure_wait_min', 10)):
            return False
        st.update(stage='done', after=after, control=control, worse=worse, open=waiting)
        write(f, st)
        return True

    def finish(self, fx, res):
        """The look pass has chosen (res: its record; fx: the record of the fix stage). A finish changes the exposure,
        the balance of the lights, the depth of field and the lens layer: what a judge of a cut-out sees. Each
        element of the shot's close look is looked at in the finish and, rendered alike, in the file as it was
        (finish_begin). A finish in which an element passes fewer judges than in the file as it was is not kept:
        the file goes to the farm as it is. What nobody judged is told as not verified. Returns res, changed in
        place for such a shot. The named targets are not measured again under the finish: it moves no object, but a
        target that is seen through light (a reflection, a glow) can cross its threshold with the exposure, and
        that is not checked here."""
        try:
            if self.mode() != 'act':
                return res
            live = []
            for sid, f in sorted(res['shots'].items()):
                if f.get('look') and (fx['shots'].get(sid) or {}).get('dir'):
                    if self.finish_safely(sid, f['look'], lambda: self.finish_begin(sid, fx['shots'][sid], f['look'], f['blend'])['stage'] == 'done') is False:
                        live.append(sid)
            while live:                             # each look has its own bounds: the render task's minutes, then closure_wait_min for its judges
                live = [s for s in live if self.finish_safely(s, res['shots'][s]['look'], lambda: self.finish_step(s, res['shots'][s]['look'])) is False]
                if live:
                    time.sleep(5)
            for sid, f in sorted(res['shots'].items()):
                if not f.get('look') or not (fx['shots'].get(sid) or {}).get('dir'):
                    continue
                sf = self.finish_file(sid, f['look'])
                st = read(sf)
                if not st or st.get('stage') != 'done':        # the look could not be made (the log says why): the finish stays, and that is said
                    res['look'][sid]['closure'] = dict(looked=[], skipped=[], worse=[], error='the look at the finish could not be made')
                    self.ns['daily']('6-look-' + sid, Path(f['blend']).parent / 'check', 'mid_small.jpg')
                    continue
                looked = [e['k'] for e in st['elements'] if seats((st.get('after') or {}).get(e['k'])) and seats((st.get('control') or {}).get(e['k']))]
                missing = [e['k'] for e in st['elements'] if e['k'] not in looked]
                note = dict(looked=looked, skipped=sorted(st['skipped'] + missing), worse=st['worse'])
                if missing:
                    self.log('shot', sid, 'finish', f['look'], 'not verified:', missing, st.get('why') or '')
                if st['worse']:
                    self.log('shot', sid, 'the finish', f['look'], 'is not kept:', '; '.join(st['worse']))
                    res['shots'][sid] = dict(fx['shots'][sid])
                    res['look'][sid].update(winner='asis', refused=f['look'])
                else:
                    if not st.get('kept'):          # said once: the ledger gets what the look at the kept finish found and what it could not judge
                        st['kept'] = True
                        write(sf, st)
                    finish_items(self.run, st)
                    self.ns['daily']('6-look-' + sid, Path(f['blend']).parent / 'check', 'mid_small.jpg')
                res['look'][sid]['closure'] = note
        except Exception as e:
            self.failed('the look at the finishes', e)
        return res

    # ------------------------------------------------------------ the end of the scene
    def before_farm(self):
        """Save the findings that should survive a farm redo, before farm checks run."""
        if self.mode() == 'off':
            return
        f = self.run / 'closure' / 'before_farm.json'
        with ledger(self.run) as d:
            if not f.exists():
                write(f, d)

    def end(self, fx):
        """After the film of the scene: nothing stays open (close_scene). fx: the last record of the shots' versions."""
        try:
            if self.mode() == 'off':
                return None
            versions = {sid: f['dir'] for sid, f in ((fx or {}).get('shots') or {}).items() if f.get('dir')}
            out = close_scene(self.run, self.cfg, versions, self.ns['SCENE_LINE'], log=self.log)
            self.log('the scene ends with', out['tally'], '; spent', out['spent'], '; left', [(x['id'], x['why']) for x in out['left']])
            return out
        except Exception as e:
            self.failed('the settlement at the end of the scene', e)
            return None
