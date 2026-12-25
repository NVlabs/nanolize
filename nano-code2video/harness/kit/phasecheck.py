# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One explicit photometric test per process. A seat checks meaning, cause and forbidden events in the pictures."""
import math

import numpy as np


def declarations(shot, length):
    """The phase times are inclusive. Two processes may overlap, two phases of one process may not."""
    def require(ok, words):
        if not ok:
            raise ValueError('%s processes: %s' % (shot['id'], words))

    def words(x):
        return isinstance(x, str) and x.strip()

    def number(x):
        return type(x) in (int, float) and math.isfinite(x)

    def vector(x, n):
        return isinstance(x, list) and len(x) == n and all(number(v) for v in x)

    rows = shot.get('processes', [])
    require(isinstance(rows, list), 'give a list')
    for r in rows:
        require(isinstance(r, dict) and words(r.get('what')) and words(r.get('source')), 'name the process and source')
        for k in ('box', 'key'):
            v = r.get(k)
            require(vector(v, 4) and 0 <= v[0] < v[2] <= 1 and 0 <= v[1] < v[3] <= 1,
                    k + ' needs x0,y0,x1,y1 fractions in order')
        require(number(r.get('threshold_ev')), 'give a threshold_ev in stops')
        require(isinstance(r.get('phases'), list) and r['phases'], 'give a phase table')
        end = 0
        for p in r['phases']:
            require(isinstance(p, dict) and words(p.get('phase')) and words(p.get('never')), 'give phase and never')
            f, a, b = p.get('frames'), p.get('extent'), p.get('brightness')
            require(vector(f, 2) and all(type(t) is int for t in f) and end < f[0] <= f[1] <= length,
                    'phases need ordered, disjoint frame intervals inside the shot')
            end = f[1]
            require(vector(a, 2) and 0 <= a[0] <= a[1] <= 1, 'extent needs a range of fractions')
            require(vector(b, 2) and b[0] <= b[1], 'brightness needs a range in stops')
    return rows


def measure(y, row):
    """Extent is the area meeting the contrast threshold. Brightness is that of the whole box vs its key."""
    def crop(box):
        h, w = y.shape
        x0, y0, x1, y1 = [round(q * n) for q, n in zip(box, (w, h, w, h))]
        return y[y0:y1, x0:x1]

    area, key = crop(row['box']), crop(row['key'])
    if not (area.size and key.size):
        return None
    ref, mean = float(key.mean()), float(area.mean())
    if not ref or not mean:
        return None
    step = row['threshold_ev']
    with np.errstate(divide='ignore'):
        contrast = np.log2(area / ref)
    part = (contrast >= step) if step >= 0 else (contrast <= step)
    return float(part.mean()), math.log2(mean / ref)


def evaluate(phase, samples):
    a, b = phase['frames']
    frames = range(a, b + 1)
    seen = [f for f in frames if samples.get(f) is not None]
    bad = set()
    measured = {}
    for j, k in enumerate(('extent', 'brightness')):
        lo, hi = phase[k]
        values = [samples[f][j] for f in seen]
        measured[k] = [min(values), max(values)] if seen else None
        bad.update(f for f in seen if not lo <= samples[f][j] <= hi)
    return dict(duration=len(frames), observed=len(seen), within=len(seen) - len(bad), measured=measured,
                outside=sorted(bad), program='outside' if bad else 'within' if len(seen) == len(frames) else 'not observed')


class Check:
    def __init__(self, shot):
        self.rows = shot.get('processes', [])
        self.samples = [{} for _ in self.rows]

    def observe(self, f, rgb):
        if not self.rows:
            return
        import camlike
        from qc import temporal
        y = camlike.luminance(temporal.linear(rgb))
        for table, row in zip(self.samples, self.rows):
            table[f] = measure(y, row)

    def finish(self, report, files, out):
        """A row of four frames fits at the scan width. Include both ends and the first excursion with neighbours."""
        if not self.rows:
            return
        import reel
        from qc import qc_media
        ff = qc_media.ffmpeg()
        available = [r['frame'] for r in report['timeline']]
        report['process_timeline'] = self.samples
        results = report['phases'] = []
        for i, (table, row) in enumerate(zip(self.samples, self.rows)):
            for j, phase in enumerate(row['phases']):
                name = 'P%d_%d' % (i + 1, j + 1)
                r = evaluate(phase, table)
                a, b = phase['frames']
                frames = [f for f in available if a <= f <= b]
                chosen = []
                if frames:
                    center = r['outside'][0] if r['outside'] else frames[len(frames) // 2]
                    around = set(range(center - 1, center + 2))
                    chosen = sorted(set(reel.spread(frames, 5)) | around.intersection(frames))
                    r['strip'] = name + '.jpg'
                    reel.make_sheet(out / r['strip'], [files[f] for f in chosen], chosen,
                                    report['coverage']['raster'], min(4, len(chosen)), ff)
                results.append(dict(id=name, frames=[a, b], shown=chosen,
                                    readings=[table[f] for f in chosen], **r))
