# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A cleared pack of one-shot effects for sound "follow". See docs/FOLEY.md.

The author writes synthesis and names takes. The kit, after the program exits, puts the recordings on the
same events at the same channel energies. The control and its replacement are measured before the mix.
"""
import hashlib
import json
import shutil
import wave
from pathlib import Path

import numpy as np

if __package__:                                 # the scheduler admits the pack
    from . import soundcheck as sc
    from .archive import archive
else:                                           # the sound task reads it from its kit
    import soundcheck as sc
    from archive import archive


def catalogue(folder, most):
    """Check the whole pack before starting any seats. No downloads or other files from this directory."""
    manifest = folder / 'MANIFEST.json'
    if not manifest.is_file() or manifest.is_symlink():
        raise ValueError('expected a regular MANIFEST.json')
    pinned = sc.sha(manifest)
    items = archive.read(manifest)['items']
    if not items:
        raise ValueError('no effects in MANIFEST.json')
    for row in items:
        if row.get('kind') != 'sound' or row.get('class') != 'CC0':
            raise ValueError('%s: only CC0 sound may enter' % row.get('id'))
        for name in ('id', 'file', 'what', 'source_url', 'licence', 'licence_quote', 'verified'):
            if not isinstance(row.get(name), str) or not row[name].strip():
                raise ValueError('missing %s for %s' % (name, row.get('id')))
        p = Path(row['file'])
        if p.is_absolute() or '..' in p.parts or p.suffix.lower() != '.wav':
            raise ValueError('%s: expected a relative WAV path' % row['id'])
    errors, _ = archive.problems(manifest, release=True)
    if errors:
        raise ValueError(', '.join(errors[:4]))
    if sum(x['bytes'] for x in items) > most:
        raise ValueError('choose a smaller pack, at most %d bytes in all' % most)
    if len({x['sha256'] for x in items}) != len(items):
        raise ValueError('the same recording has two ids')
    index, grains = [], set()
    for row in items:
        try:
            q, info = sc.read_wav(folder / row['file'])
        except (wave.Error, EOFError) as e:
            raise ValueError('%s: unreadable WAV' % row['id']) from e
        if q is None or info['channels'] != 1 or info['rate'] != sc.RATE or not q.any():
            raise ValueError('%s: expected non-silent 48 kHz 16-bit mono PCM' % row['id'])
        grain = hashlib.sha256(q).digest()
        if grain in grains:
            raise ValueError('the same PCM samples have two ids')
        grains.add(grain)
        index.append(dict(id=row['id'], what=row['what'], samples=len(q)))
    if sc.sha(manifest) != pinned:
        raise ValueError('MANIFEST.json changed during the check')
    return dict(sha256=pinned, index=index)


def freeze(folder, dst, expected):
    """Only the admitted files travel. Their hashes and licence evidence join the frozen sound inputs."""
    dst.mkdir()
    manifest = dst / 'MANIFEST.json'
    shutil.copyfile(folder / manifest.name, manifest)
    if sc.sha(manifest) != expected:
        raise ValueError('sound_library MANIFEST.json changed since the start')
    for row in archive.read(manifest)['items']:
        src, target = folder / row['file'], dst / row['file']
        if src.is_symlink() or folder.resolve() not in src.resolve().parents:
            raise ValueError('%s: path left the pack' % row['id'])
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, target)
        if sc.sha(target) != row['sha256']:
            raise ValueError('%s: recording changed since the start' % row['id'])


def measure(q, windows, first, events):
    """Only the replaced intervals. Report the attack energy and the six bands of the regular sound check."""
    # Detect attacks before masking. Cutting through an earlier sound at the event can invent an onset.
    starts = sc.find_onsets(np.square(q, dtype=float).sum(axis=1) / sc.FULL**2)
    hits = sc.match(events, starts, first)
    changed = {a for a, b in windows}
    lags = [int(starts[j]) - events[i] for i, j in hits.items() if events[i] in changed]
    x = np.zeros(q.shape)
    early = 0
    for a, b in windows:
        x[a:b] = q[a:b] / sc.FULL
        early += (x[a:min(a + first, b)] ** 2).sum()
    power = (x ** 2).sum(axis=1)
    return dict(rms_db=sc.r2(sc.pdb(power.sum() / (2 * sum(b - a for a, b in windows)))),
                attack_share=sc.r2(early / power.sum(), 4), matched=len(lags),
                worst_ms=sc.r2(1000 * max(lags, key=abs) / sc.RATE) if lags else None,
                bands=[band['share'] for band in sc.band_rows(sc.Sound(x))])


def replace(path, row, events, pic, items, used):
    """One ID (or null to keep synthesis) per event on this track. No guesses at missing or repeated grains."""
    ids = row['foley']
    mine = [e for e in events if e['kind'] in (row.get('from') or [])]
    if row.get('kind') != 'events' or not mine or not isinstance(ids, list) or len(ids) != len(mine):
        raise ValueError('%s needs one foley id or null per event, in time order' % row['name'])
    q, info = sc.read_wav(path)
    if q is None or len(q) != pic['pairs'] or info['rate'] != sc.RATE or info['channels'] not in (1, 2):
        raise ValueError('%s: bad control stem' % path.name)
    q = sc.stereo(q)
    result = q.copy()
    starts = [round(sc.RATE * e['t']) for e in mine] + [len(q)]
    windows, edits = [], []
    for i, key in enumerate(ids):
        if key is None:
            edits.append(None)
            continue
        if not isinstance(key, str) or key not in items or key in used:
            raise ValueError('%s: unknown or repeated foley id %r' % (row['name'], key))
        item, src = items[key]
        if sc.sha(src) != item['sha256']:
            raise ValueError('foley recording changed: ' + key)
        clip, _ = sc.read_wav(src)
        a, b = starts[i:i + 2]
        if len(clip) > b - a or (i and starts[i - 1] == a):
            raise ValueError('%s does not fit its own event interval' % key)
        # The authored control carries strength, distance and pan. Hold those fixed per event, per channel.
        energy = (q[a:b].astype(float) ** 2).sum(axis=0)
        if not energy.any():
            raise ValueError('%s has a silent control' % key)
        gain = np.sqrt(energy / (clip.astype(float) ** 2).sum())
        hit = np.rint(clip * gain)
        if hit.max() > 32767 or hit.min() < -32768 or not hit.any():
            raise ValueError('%s cannot match the control in 16 bits, adjust the control level' % key)
        result[a:b] = 0
        result[a:a + len(hit)] = hit
        windows.append((a, b))
        used[key] = item
        edits.append(dict(id=key, event=mine[i].get('id'), pair=a, end=b, gains=gain.tolist()))
    if not windows:
        return None
    row['foley'] = edits
    row['peak_db'] = sc.r2(sc.adb(np.abs(result.astype(float)).max() / sc.FULL))
    first = round(sc.RATE * pic['window_ms'] / 1000)
    report = dict(file=row['file'], count=len(windows), control_sha256=sc.sha(path),
                  synthesis=measure(q, windows, first, starts[:-1]), recording=measure(result, windows, first, starts[:-1]))
    sc.write_ints(path, result)
    return report


def place(out, inp, pic):
    """After each run of the handed-in program, before the comparison of bytes and the independent check."""
    files = sc.payload(out)                         # reject links before writing anything
    meta = sc.read_json(out / 'SOUND.json')
    errors = []
    rows = sc.track_rows(meta or {}, out, lambda s: None, errors.append)
    if errors or not rows:
        raise ValueError(', '.join(errors) or 'no tracks')
    if set(files) != {'ambience.wav', 'SOUND.json'} | {r['file'] for r in rows}:
        raise ValueError('the sound is missing a file or has an unlisted stem')
    if any('foley' in t for t in meta['tracks']):
        control, info = sc.read_wav(out / 'ambience.wav')
        if info['rate'] != sc.RATE or not np.array_equal(control, sc.mix_again(out)):
            raise ValueError('the control mix is not the sum of its tracks')
    bank = inp / 'foley'
    manifest = bank / 'MANIFEST.json'
    if sc.sha(manifest) != pic['foley']['sha256']:
        raise ValueError('foley manifest changed')
    items = {x['id']: (x, bank / x['file']) for x in archive.read(manifest)['items']}
    events = [e for e in sc.read_events(inp / 'events.jsonl') if 0 <= e['t'] < pic['seconds']]
    used, pairs = {}, []
    for t, row in zip(meta['tracks'], rows):
        if 'foley' in t:
            row['foley'] = t['foley']
            pair = replace(out / row['file'], row, events, pic, items, used)
            if pair:
                t.update(foley=row['foley'], peak_db=row['peak_db'])
                pairs.append(pair)
    meta['foley'] = dict(sources=used, comparisons=pairs)
    (out / 'SOUND.json').write_text(json.dumps(meta, indent=1, allow_nan=False) + '\n')
    if pairs:
        sc.mix_again(out, dst=out / 'ambience.wav')


def lines(meta, window):
    """For the judge, omit source names and tracks of other settings."""
    live = {t['file'] for t in meta['tracks'] if sc.belongs(t, meta.get('settings'))}
    rows = []
    edges = ', '.join(str(hz) for hz in [band[1] for band in sc.BANDS] + [sc.BANDS[-1][2]])
    for pair in meta['foley']['comparisons']:
        if pair['file'] in live:
            a, b = pair['recording'], pair['synthesis']
            rows.append('Stem %s on %d scheduled events, matched channel energies before mixing. Take then control. '
                        'RMS %s vs %s dBFS. Starts within %g ms %s vs %s, worst signed lag among matches %s vs %s ms. '
                        'Energy share in the first %g ms %s vs %s. Band shares (%s Hz) %s vs %s. '
                        'Compare the attacks and tails. These readings cannot establish naturalness.' %
                        (pair['file'], pair['count'], a['rms_db'], b['rms_db'], window, a['matched'], b['matched'],
                         a['worst_ms'], b['worst_ms'], window, a['attack_share'], b['attack_share'], edges, a['bands'], b['bands']))
    return rows
