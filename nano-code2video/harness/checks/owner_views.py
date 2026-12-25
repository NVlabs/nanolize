# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Keep the original evidence for a finding, in the coordinates of its lock.

Both locks must have passed sched.locked. Frames here are individual samples. A box is
[left, top, right, bottom] in pixels of the source still, excluding the right and bottom.
Never use a new subject crop as the location of the old one.
"""
import re
from pathlib import Path

import evidence
import lib
import pilots
from ask import size_of
from evidence import require


def _proof(lock, name):
    """Return only a known proof of this lock. A seat's answer cannot name a path."""
    check, n = lock['check'], lock['frames']
    proofs = check['proofs']
    mid = (n + 1) // 2
    size = proofs.get('proof_f%03d.png' % mid, {}).get('size')
    if name == 'mid_small.jpg':
        frames = [mid]
    elif name == 'strip.png':
        frames = proofs.get(name, {}).get('frames')
    elif name in ('reel/sheet.jpg', 'reel/pair.jpg'):
        sheet = (lock.get('reel') or {}).get(Path(name).stem) or {}
        frames, size = sheet.get('frames'), sheet.get('size')
        if name == 'reel/pair.jpg' and frames:
            frames = [mid] + frames
    else:
        match = re.fullmatch(r'(?:proof|small)_f([0-9]{3,})\.png', str(name))
        require(match and name in proofs, 'not a still in the lock')
        frames, size = [int(match[1])], proofs[name].get('size')
    require(isinstance(frames, list) and frames and all(type(f) is int and 1 <= f <= n for f in frames),
            'missing or invalid proof frames')
    require(isinstance(size, list) and len(size) == 2 and all(type(d) is int and d > 0 for d in size),
            'missing or invalid proof size')
    ck = Path(lock['dir']) / 'check'
    path = ck / name
    require(not ck.is_symlink() and not path.parent.is_symlink() and not path.is_symlink() and path.is_file(),
            'missing proof or link in place of it: ' + name)
    return path, list(frames), list(size)


def _area(box, size):
    require(isinstance(box, list) and len(box) == 4 and all(type(v) is int for v in box)
            and 0 <= box[0] < box[2] <= size[0] and 0 <= box[1] < box[3] <= size[1], 'invalid pixel box')
    return list(box)


def _close(run, it, lock):
    sid, tag = lock['check']['shot'], lock['name']
    require(all(re.fullmatch(r'[A-Za-z0-9_-]+', t) for t in (sid, tag)), 'invalid close look')
    state = pilots.read(pilots.state_file(run, sid, tag)) or {}
    require(state.get('file') == lock['check']['blend_sha256'] and it.get('version', tag) == tag,
            'no close look on this lock')
    key = it['id'].split(':', 2)[-1]
    rows = [e for e in state.get('elements', []) if e['k'] == key]
    require(len(rows) == 1, 'no unique close look for this finding')
    e = rows[0]
    f = e.get('frame')
    require(type(f) is int and f == it.get('looked_at', f), 'no matching close frame')
    # An extra render of part of a frame can differ in size and coverage from a lock proof.
    found = ((state.get('probe_result') or {}).get('elements') or {}).get(key) or {}
    require(not found.get('picture'), 'the close look used a separate render')
    px = e.get('pixels')
    if px is None and f == (lock['frames'] + 1) // 2 and e.get('picture') == str(Path(lock['dir']) / 'check/crop_s.png'):
        return 'proof_f%03d.png' % f, lock['check']['proofs']['crop_s.png']['box']
    require(isinstance(px, list) and len(px) == 4 and all(type(v) is int for v in px), 'no exact close crop')
    x, y, w, h = px
    return 'proof_f%03d.png' % f, [x, y, x + w, y + h]


def locate(run, it, lock, view):
    """Freeze the named view. A close look keeps its own cut. An explicit box on a note
    names fractions of the whole still, even when the reviewer chose a crop or thumbnail.
    Pixel counts belong only to the exact box that the identity pass counted."""
    check, n = lock['check'], lock['frames']
    require(it.get('shot', check['shot']) == check['shot'], 'finding on another shot')
    source, box = view, None
    if it.get('source') == 'close':
        view, box = _close(run, it, lock)
        source = view
    elif re.fullmatch(r'crop_[clrsb]\.png', str(view)):
        box = check['proofs'].get(view, {}).get('box')
        require(box is not None, 'missing crop coordinates')
        source = 'proof_f%03d.png' % ((n + 1) // 2)
    elif it.get('box') is not None and view == 'mid_small.jpg':
        source = 'proof_f%03d.png' % ((n + 1) // 2)
    _, frames, size = _proof(lock, source)
    if it.get('frames') is not None:
        window = pilots._window(it['frames'], n)
        require(window and any(window[0] <= f <= window[1] for f in frames), 'no sample in the requested interval')
    if it.get('box') is not None and it.get('source') != 'close':
        require(pilots._box(it['box']) and len(frames) == 1, 'a box needs one still and four fractions')
        box = [round(v * d) for v, d in zip(it['box'], size * 2)]
    counts = (check.get('visible') or {}).get('crops') or {}
    pixels = counts.get(view, {}) if check['proofs'].get(view, {}).get('box') == box else {}
    place = dict(shot=check['shot'], view=view, source=source, frames=frames, size=size, pixels=dict(pixels))
    if box is not None:
        place['box'] = _area(box, size)
    if it.get('source') == 'close' and 'strip.png' in check['proofs']:
        # The close judges also saw the strip. Contact can slip between stills.
        place['strip'] = locate(run, {}, lock, 'strip.png')
    return place


def picture(place, lock, dest):
    """On either admitted lock return the same view, re-cutting the same pixels to dest
    (a PNG outside the lock) where needed. Missing coverage raises ValueError."""
    src, frames, size = _proof(lock, place['source'])
    require(lock['check']['shot'] == place['shot'] and frames == place['frames'] and size == place['size'],
            'the shot, samples or size changed')
    if 'box' not in place:
        return src
    x, y, r, b = _area(place['box'], size)
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [lib.FF, '-nostdin', '-v', 'error', '-threads', '1', '-i', str(src), '-vf',
           'crop=%d:%d:%d:%d' % (r - x, b - y, x, y), '-frames:v', '1', '-threads', '1', str(dest)]
    require(evidence.derive(cmd, (r - x, b - y)), 'cannot cut the original box on these frames')
    return dest


def _pair(folder, place, original, trial):
    views = [('', place)]
    if 'strip' in place:
        views.append(('_STRIP', place['strip']))
    pics, changed = [], False
    for tag, view in views:
        paths = [picture(view, lock, folder / name) for lock, name in ((original, 'original.png'), (trial, 'trial.png'))]
        a, b = (p.read_bytes() for p in paths)
        require(size_of(a) and size_of(a) == size_of(b), 'the two views have no matching size')
        if 'box' not in view:        # evidence.derive already decoded and checked each cut
            require(lib.decodes_image(a) and lib.decodes_image(b), 'a view cannot be decoded')
        changed |= a != b
        pics.extend((p, label + tag + p.suffix) for p, label in zip(paths, ('ORIGINAL', 'TRIAL')))
    require(changed, 'identical views give no evidence of a cure')
    return pics


def checks(folder, rnd, points, before, after, jprompt, ask):
    """Ask the original seats one question per point in a single batch. Every seat must
    see a cure for the record to say cured. Record missing evidence without a vote."""
    schema = 'owner_check_schema.json'
    jobs, results, sent, pairs = [], {}, {}, {}
    for point in points:
        sid, n, place = point['shot'], point['n'], point.get('place')
        row = results[point['id']] = dict(outcome='unverified', reason='no review seat', votes=[])
        if not point['seats']:
            continue
        try:
            require(place and place['shot'] == sid and sid in before and sid in after, 'no matching pair of locks')
            key = lib.fingerprint(place)
            if key not in pairs:
                pairs[key] = _pair(Path(folder) / ('check%d' % rnd) / ('point%d' % n), place, before[sid], after[sid])
            pics = pairs[key]
        except (OSError, ValueError) as exc:
            row['reason'] = str(exc)
            continue
        frames = place['frames']
        samples = ('frame ' if len(frames) == 1 else 'frames ') + ', '.join(map(str, frames))
        if 'box' in place:
            samples += ' at box %s in pixels from the top left' % place['box']
        if 'strip' in place:
            samples += '. The next two pictures are the original and trial strips at frames ' + ', '.join(map(str, place['strip']['frames']))
        prompt = jprompt('OWNER_CHECK.md', SAMPLES=samples, QUESTION=point['question'])
        for i, seat in enumerate(point['seats']):
            # One checklist can describe the same problem in three fields.
            witness = (key, prompt, seat['name'], seat['model'])
            if witness not in sent:
                sent[witness] = 'ownercheck%d_%d_%d' % (rnd, n, i)
                jobs.append((sent[witness], prompt, pics, schema, seat['model']))
            row['votes'].append(dict(seat=seat['name'], model=seat['model'], name=sent[witness]))
    answers = ask(jobs) if jobs else {}
    form = evidence.read(lib.JUDGE / schema)
    order = ('cured', 'still there', 'unverified', 'worse')
    for row in results.values():
        verdicts = []
        for vote in row['votes']:
            ans = answers.get(vote['name'])
            vote['answer'] = ans if lib.valid_answer(ans, form) else None
            verdicts.append(vote['answer'] or dict(outcome='unverified', reason='no valid answer from ' + vote['name']))
        if verdicts:
            worst = max(verdicts, key=lambda v: order.index(v['outcome']))
            row.update(outcome=worst['outcome'], reason=worst['reason'])
    return results
