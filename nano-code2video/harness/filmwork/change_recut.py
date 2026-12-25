# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Choose and account for the changes shown in a revision's advisory film comparison."""
from difflib import SequenceMatcher
from pathlib import Path
from tempfile import TemporaryDirectory

import ask


def differing(f, a, b, played):
    """Search every shared frame number, including any delivered handles the new shot has too.
    clips_of already checked the new receipts where there is a delivery fingerprint. These file
    differences are candidates only. The check below reads the actual pictures on the sheets."""
    numbers = set(range(1, min(a['frames'], b['frames']) + 1))
    handle = b.get('handle', 0)
    if handle:
        for p in played:
            if p['clip'] == a['id']:
                numbers.update(range(max(p['from'], 1 - handle), min(p['to'], b['frames'] + handle) + 1))
    found = set()
    for x in sorted(numbers):
        src, dst = (Path(f['frame_of'](c, x)) for c in (a, b))
        try:
            rec = f['read_json'](dst.with_suffix('.json'), {}) if b.get('delivery') and 1 <= x <= b['frames'] else {}
            if f['evidence'].digest(src) != ((rec or {}).get('sha256') or f['evidence'].digest(dst)):
                found.add(x)
        except OSError:
            found.add(x)                             # unreadable is no proof of agreement
    return found


def sample(before, after, different, n):
    """Align the cuts by shot and local frame. An insertion faces the frame it displaced, or the last
    frame if it comes at the end. Each sheet still reads in order. Save both clocks, from one."""
    def play(parts):
        return [(p['clip'], x) for p in parts for x in range(p['from'], p['to'] + 1)]
    a, b = play(before), play(after)
    cases = {(cid, 'picture'): [] for cid in different if different[cid]}
    pairs = []
    for op, i, end, j, stop in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        width = max(end - i, stop - j)
        for t in range(width):
            x = min(len(a) - 1, i + t * (end - i) // width)
            y = min(len(b) - 1, j + t * (stop - j) // width)
            if op == 'equal':
                cid, f = a[x]
                if f in different.get(cid, ()):
                    cases[cid, 'picture'].append(len(pairs))
            else:
                if end > i:
                    cases.setdefault((a[x][0], 'removed'), []).append(len(pairs))
                if stop > j:
                    cases.setdefault((b[y][0], 'added'), []).append(len(pairs))
            pairs.append((x, y))

    # Reserve a place for each change before filling in the rest of the film. Be explicit about overflow.
    places = sorted({p[len(p) // 2] for p in cases.values() if p})
    if len(places) > n:
        places = [places[int((t + .5) * len(places) / n)] for t in range(n)]
    spare = n - len(places)
    if spare:
        rest = [p for p in range(len(pairs)) if p not in places] or places
        places = sorted(places + [rest[int((t + .5) * len(rest) / spare)] for t in range(spare)])
    samples = []
    for p in places:
        x, y = pairs[p]
        samples.append(dict(delivered=dict(at=x + 1, clip=a[x][0], frame=a[x][1]),
                            revised=dict(at=y + 1, clip=b[y][0], frame=b[y][1])))
    coverage = []
    for (cid, kind), indexes in cases.items():
        tiles = [k for k, p in enumerate(places, 1) if p in indexes]
        coverage.append(dict(clip=cid, kind=kind, tiles=tiles, shown=[], state='not observed',
                             why='sheet unavailable' if tiles else 'sheet full' if indexes else 'outside the common cut'))
    return dict(samples=samples, coverage=coverage)


def distinct(f, a, b):
    """Apply the existing pair tolerance even when automatic ties are switched off."""
    m = ask.difference(a, b)
    return m is not None and m[1] > 0 and not ask.same(m, f['CFG'].get('same_mean', ask.SAME_MEAN), f['CFG'].get('same_peak', ask.SAME_PEAK))


def visible(f, coverage, sheets, w, h):
    """A different file may be a different encoding, or the change may vanish at sheet size.
    Check the actual tiles. Another change elsewhere on the sheet cannot vouch for this one."""
    seen = set()
    with TemporaryDirectory() as tmp:
        a, b = (Path(tmp) / (k + '.png') for k in ('delivered', 'revised'))
        for k in sorted({k for c in coverage for k in c['tiles']}):
            crop = 'crop=%d:%d:%d:%d' % (w, h, (k - 1) % 4 * w, (k - 1) // 4 * h)
            if all(f['evidence'].derive([f['FF'], '-y', '-loglevel', 'error', '-i', str(src), '-vf', crop, str(dst)], (w, h))
                   for src, dst in ((sheets['delivered'], a), (sheets['revised'], b))) and distinct(f, a, b):
                seen.add(k)
    for c in coverage:
        c['shown'] = sorted(seen.intersection(c['tiles']))
        if c['shown']:
            c['state'] = 'visible'
            del c['why']
        elif c['tiles']:
            c['why'] = 'no distinct tile verified'
    return bool(seen)
