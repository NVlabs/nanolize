# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The measure (kit/photostats.py) is quiet on photographs and speaks on pictures made without a lens or a sensor.

THE RECORD OF ITS VALIDATION (CPU jobs outside this tree, on material that is not in it: the photographs of three
reference packs, told from the other pictures of the packs by eye on contact sheets, 96, 84 and 75 of them, here A,
B and C; and the delivered frames of the two earlier films that packs B and C were made for, one frame per shot, 48
and 41 shots). The share of pictures that get a sentence, by rule: outside / together / either.

  The rules as shipped (WORK 960, MARGIN 3.0 widened below FULL 48 photographs, MIN_REF 16, ALPHA .05,
  the four numbers of RENDER_SIDE). Per pack and size 200 draws: n photographs of the pack are the reference, up
  to 20 of the others are held out, the frames of the pack's film are measured against the same reference; and
  three sets of k = 3, 4, 5 held-out photographs, and of frames of different shots, are measured together.
              held-out photographs      frames of the film        sets of 3 / 4 / 5 photographs | of frames
    A  n=16    2.5 /  0.0 /  2.5                                   4.8  4.5  5.7
       n=20    2.5 /  3.5 /  5.4                                   2.7  5.0  5.2
       n=24    2.6 /  3.7 /  5.6                                   6.2  7.0  5.3
       n=32    2.3 /  3.0 /  4.4                                   3.5  4.7  3.7
       n=48    3.2 /  3.7 /  5.4                                   4.2  2.7  6.3
       n=64    2.2 /  4.5 /  5.7                                   2.8  4.2  5.2
    B  n=16    3.3 /  0.0 /  3.3         3.6 /  0.0 /  3.6         3.3  4.3  3.3 | 12.3 22.3 28.0
       n=20    4.4 /  4.0 /  7.6         4.3 / 20.9 / 22.9         2.5  5.7  5.3 |  8.2 29.7 33.7
       n=24    4.3 /  2.6 /  6.5         4.4 / 16.4 / 18.5         6.8  5.8  5.7 | 18.3 33.2 34.0
       n=32    4.6 /  2.9 /  6.9         3.8 / 13.3 / 15.0         3.2  4.8  4.2 | 10.0 30.8 32.8
       n=48    5.6 /  3.6 /  8.6         3.4 / 24.7 / 25.0         4.3  3.3  5.2 | 12.8 22.2 40.5
       n=56    4.7 /  2.4 /  6.8         2.4 / 21.8 / 21.9         2.2  3.5  4.3 | 10.2 29.0 44.0
    C  n=16    5.3 /  0.0 /  5.3        11.4 /  0.0 / 11.4         3.8  3.2  4.2 | 48.2 58.2 69.3
       n=20    5.0 /  5.0 /  7.8        12.1 / 56.6 / 59.2         3.0  4.7  4.0 | 41.2 77.0 82.7
       n=24    4.3 /  3.5 /  6.1        12.4 / 44.7 / 47.8         4.2  5.3  5.7 | 56.7 79.3 86.0
       n=32    5.1 /  2.5 /  6.2        14.4 / 38.8 / 43.2         4.2  5.2  3.5 | 42.0 76.5 84.8
       n=48    5.5 /  3.5 /  8.1        16.7 / 42.9 / 47.1         4.3  2.7  3.7 | 52.8 73.8 88.2
       n=50    5.5 /  3.5 /  8.1        16.6 / 41.4 / 45.7         2.7  5.2  3.5 | 50.2 77.0 81.7
    (with twelve photographs nothing is said of any picture: MIN_REF; the "together" rule needs nineteen)
  So: a sentence on 2.5 to 8.6 % of photographs the rules had not seen, on 15 to 25 % of the frames of film B and on
  43 to 59 % of those of film C from twenty photographs on; a set sentence for 2 to 7 % of sets of photographs, for
  8 to 44 % of sets of frames of film B and for 41 to 88 % of those of film C.
  Why a small reference is treated differently. With the plain reach of the "outside" rule
                a sentence fell on 22 to 34 % of held-out photographs at n = 8, on 18 to 27 % at n = 12, on 11 to
                19 % at n = 16 and on 7 to 10 % at n = 32, and as often on photographs as on the frames of film B:
                a few photographs do not show what photographs span. With the reach widened by (48/n)^1.5 it fell
                on 1 to 7 % at n = 12 to 32. The set rule spoke on 6 to 14 % of sets of four and five photographs
                at n = 8 and 12 and on 2 to 8 % from n = 16 on: hence no sentence at all below sixteen photographs.
  An earlier count with 20 draws a pack, two thirds as the reference: photographs 5.6, 5.4 and 6.2 %,
                frames 21.9 and 43.3 %; each picture against all the others: photographs 3.1, 6.0 and 8.0 %, frames
                25.0 and 36.6 %; the scenes of the two films as they were made (all shots of a scene together): a
                set sentence for 6 of 10 scenes of film B and 7 of 11 of film C, any sentence for 7 and 10.
  The photographs of one pack against the reference of another: a sentence on 16 to 18 % of the
                photographs and 15 % of the sets. The reference must be the film's own pack.
  What was tried before and dropped: one rule with a small margin
                (photographs 9 to 14 %, frames 12 % and 38 %), a score on both sides of every number (it told
                nothing), other lists of numbers for the "together" rule (the four were chosen among eight lists).

What these figures do not show. The photographs were told from drawings, charts and frames of films by one reader.
The list of four numbers was chosen on the same two films whose frames are counted above, so the shares of frames
are flattering; the shares of photographs do not depend on the list. Both films were made by this harness: other
renderers may lie elsewhere. Most single frames of a film get no sentence: no sentence is no pass.

WHAT THIS TEST REPRODUCES, on the small pack of tests/data/real (twenty-four photographs of twenty-four places, a
strip, a drawing) and on pictures it makes itself as a renderer without lens or sensor would (boxes with flat faces
on a floor and a wall that are perfect gradients, saved as the photographs are): the photographs measured one
against the others and in held-out draws get next to no sentence; with a reference of sixteen the widened reach
speaks on fewer photographs than the plain one; fifteen photographs say nothing; every made picture gets sentences,
with a place in the frame, and at least four of the six the sentence of the four numbers taken together; the same pictures with what a camera gives (a burnt-out window, less pure colour, a soft
lens, grain) get next to none; four made pictures together get a set sentence and sets of four photographs seldom
do; and the command says the same as the library, as a session would call it.
"""
import itertools
import json
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit'))
import photostats as ps  # noqa: E402

IMG = tree / 'tests' / 'data' / 'real' / 'pack' / 'img'
tmp = Path(tempfile.mkdtemp(prefix='real_measure-'))
os.environ['TMPDIR'] = str(tmp)                     # where the command keeps the numbers of a folder for its next call
W, H = 576, 432                                     # the size of the pack's photographs
WALLS = ((.80, .78, .70), (.55, .62, .70), (.72, .60, .50), (.60, .70, .58))
FLOORS = ((.50, .42, .34), (.38, .38, .42), (.58, .52, .40), (.34, .40, .36))
COLOURS = ((.95, .10, .08), (.08, .30, .95), (.98, .80, .05), (.05, .75, .25), (.90, .15, .70), (.95, .50, .05))


def made(seed, lens=False):
    """A room with boxes as a renderer without a lens or a sensor draws it: a wall and a floor that are perfect
    gradients, boxes with flat faces in pure colours, every edge one pixel wide, no grain, nothing near white.
    lens: the same room as a camera would give it: a window that burns out, colours less pure, a soft lens that
    darkens toward the corners, grain. Both are exposed as the pack's photographs are (the same middle tone)."""
    rnd = np.random.RandomState(seed)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    horizon = 150 + 22 * (seed % 4)
    wall, floor = np.array(WALLS[seed % 4], np.float32), np.array(FLOORS[seed % 4], np.float32)
    a = np.where((y < horizon)[..., None], wall * (.55 + .35 * x / W)[..., None], floor * (.30 + .55 * (y - horizon) / (H - horizon))[..., None])
    for _ in range(6):
        bw, bh = rnd.randint(45, 110), rnd.randint(55, 135)
        x0, y1 = rnd.randint(20, W - bw - 60), rnd.randint(horizon + 30, H - 10)
        c = np.array(COLOURS[rnd.randint(len(COLOURS))], np.float32)
        a[max(0, y1 - bh):y1, x0:x0 + bw] = c * .85
        a[max(0, y1 - bh):y1, x0 + bw:x0 + bw + bw // 3] = c * .5
    luma = np.array([.2126, .7152, .0722], np.float32)
    if lens:
        a[25:70, 70:170] = 2.0
        grey = (a @ luma)[..., None]
        a = grey + .6 * (a - grey)
        for _ in range(3):
            q = np.pad(a, ((1, 1), (1, 1), (0, 0)), mode='edge')
            a = (q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:] + 4 * q[1:-1, 1:-1]) / 8
        r2 = ((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2
        a = a * (1 - .12 * r2)[..., None] + .02
    a = a * (TONE / float(np.median(a @ luma)))
    if lens:
        a = a + rnd.normal(0, .02, a.shape) * (1.2 - np.clip(a, 0, 1))
    return np.clip(a, 0, 1).astype(np.float32)


def save(rgb, out):
    """As the photographs of the small pack were saved (the same encoder, the same quality)."""
    h, w = rgb.shape[:2]
    data = b'P6\n%d %d\n255\n' % (w, h) + (np.clip(rgb, 0, 1) * 255 + .5).astype(np.uint8).tobytes()
    p = subprocess.run([ps.ffmpeg(), '-nostdin', '-v', 'error', '-y', '-f', 'image2pipe', '-c:v', 'ppm', '-i', '-', '-map_metadata', '-1', '-q:v', '5', str(out)],
                       input=data, capture_output=True)
    assert p.returncode == 0 and Path(out).is_file(), p.stderr[-300:]
    return Path(out)


def cli(*args):
    p = subprocess.run([sys.executable, '-B', str(tree / 'kit' / 'photostats.py')] + [str(a) for a in args], capture_output=True, text=True, timeout=600,
                       env=dict(os.environ, OPENBLAS_NUM_THREADS='1'))
    return p.returncode, p.stdout, p.stderr


def names_of(found):
    return sorted(f['name'] or 'together' for f in found)


def without(i_out):
    return ps.of_rows([r for i, r in enumerate(rows) if i not in i_out])


photos = sorted(IMG.glob('photo_*.jpg'))
N = len(photos)
assert N == 24 and len(list(IMG.iterdir())) == 26, sorted(p.name for p in IMG.iterdir())
rows = [ps.measure(ps.read(p)[0]) for p in photos]
ref = ps.of_rows(rows, [p.name for p in photos])
assert ref['n'] == N and set(ref['values']) == set(ps.NAMES) and len(ps.NAMES) == 38, (ref['n'], len(ps.NAMES))
missing = sorted(k for k, v in ref['values'].items() if sum(x is not None for x in v) < ps.MIN_REF)
# (small photographs do not all have a calm dark area or every hue: such a number is simply not compared)
assert len(missing) <= 8 and not (set(ps.RENDER_SIDE) | {'edge_width', 'flat_share', 'clean_share', 'grain_floor', 'pure_colour'}) & set(missing), missing
assert ps.MIN_REF == 16 and ps.widen(48) == ps.widen(96) == 1.0 and ps.widen(24) == 2 ** 1.5 and ps.widen(12) == 8.0
TONE = float(np.median(ps.column(ref, 'midtone')))  # the middle tone the pack's photographs were exposed to
assert .3 < TONE < .6, TONE

# 1. photographs the rules have not seen: each against the twenty-three others, and four held out of twenty-four in twenty draws
alone = [ps.findings(rows[i], without({i})) for i in range(N)]
loo = sum(1 for f in alone if f)
rnd, held, spoke, draws = random.Random(5), 0, 0, []
for _ in range(20):
    out = set(rnd.sample(range(N), 4))
    draws.append(out)
    part = without(out)
    for i in out:
        held += 1
        spoke += bool(ps.findings(rows[i], part))
print('photographs, each against the %d others: a sentence on %d of %d %s; four held out of %d, 20 draws: on %d of %d'
      % (N - 1, loo, N, [(photos[i].name, names_of(f)) for i, f in enumerate(alone) if f], N, spoke, held), flush=True)
assert loo <= 3 and spoke <= 10, 'the measure cries wolf on photographs: %d of %d, %d of %d held out' % (loo, N, spoke, held)
# a reference of sixteen: the reach of the "outside" rule is widened; without the widening it speaks on more photographs
wide = plain = seen = 0
for out in draws:
    out = out | set(sorted(set(range(N)) - out)[::5][:4])       # eight held out, sixteen the reference
    part = without(out)
    for i in out:
        seen += 1
        wide += any(f['kind'] == 'outside' for f in ps.findings(rows[i], part))
        full, ps.FULL = ps.FULL, 1
        plain += any(f['kind'] == 'outside' for f in ps.findings(rows[i], part))
        ps.FULL = full
print('a reference of sixteen photographs: an "outside" sentence on %d of %d held-out photographs, on %d without the widening' % (wide, seen, plain), flush=True)
assert wide <= plain and wide <= .06 * seen, (wide, plain, seen)
assert ps.findings(rows[0], ps.of_rows(rows[1:16])) == [] and ps.set_findings(rows[:4], ps.of_rows(rows[4:19])) == [], 'fifteen photographs are a reference'

# 2. pictures made without a lens or a sensor: every one gets a sentence, with the place in the frame
renders = [save(made(s), tmp / ('made_%d.jpg' % s)) for s in range(6)]
soft = [save(made(s, lens=True), tmp / ('lens_%d.jpg' % s)) for s in range(6)]
r_rows = [ps.measure(ps.read(p)[0], places=True) for p in renders]
s_rows = [ps.measure(ps.read(p)[0], places=True) for p in soft]
r_found = [ps.findings(n, ref, places=w) for n, w in r_rows]
s_found = [ps.findings(n, ref, places=w) for n, w in s_rows]
for p, f in zip(renders + soft, r_found + s_found):
    print(p.name, names_of(f), flush=True)
assert all(r_found), 'a picture made without lens or sensor got no sentence: %s' % [names_of(f) for f in r_found]
# (the four numbers taken together: beyond every photograph for most of them; a made picture with little sky-like gradient in it gets the
# sentences about its edges and its colours only)
tog = [[f for f in found if f['kind'] == 'together'] for found in r_found]
assert sum(1 for t in tog if t) >= 4, 'the four numbers taken together speak on %d of 6 made pictures' % sum(1 for t in tog if t)
assert all(f['beyond'] == N and 'than in %d of the %d photographs.' % (N, N) in f['sentence'] for t in tog for f in t), tog
tell = {'edge_razor', 'gradient_share', 'flat_share', 'clean_share', 'grain_floor'}
assert all(tell & set(names_of(f)) for f in r_found), 'the sentences name nothing a lens or a sensor would have changed: %s' % [names_of(f) for f in r_found]
placed = [f['sentence'] for found in r_found for f in found if ' of the frame.' in f['sentence']]
assert placed, 'no sentence says where in the frame'
# ... and what a lens and a sensor give takes those sentences away
before = sum(len(tell & set(names_of(f))) for f in r_found)
after = sum(len(tell & set(names_of(f))) for f in s_found)
assert before >= 6 and after == 0, 'a soft lens and grain leave %d of %d sentences about edges, gradients and grain' % (after, before)
assert sum(1 for f in s_found if f) <= 1, 'the pictures with what a camera gives still get sentences: %s' % [names_of(f) for f in s_found]

# 3. several pictures together: four made pictures lie on the same far side of the photographs, four photographs do not
both = ps.set_findings([n for n, _ in r_rows[:4]], ref)
assert both and all(f['kind'] == 'set' and f['sentence'].startswith('In all 4 pictures ') for f in both), both
sets = sets_spoke = 0
for k, out in enumerate(itertools.combinations(range(N), 4)):
    if k % 53 == 0:                                 # every fifty-third of the 10626 ways to take four photographs out
        sets += 1
        sets_spoke += bool(ps.set_findings([rows[i] for i in out], without(set(out))))
print('four made pictures together: %s; four photographs held out together: a set sentence for %d of %d sets'
      % ([f['name'] + ' ' + f['side'] for f in both], sets_spoke, sets), flush=True)
assert sets == 201 and sets_spoke <= 24, sets_spoke

# 4. the command, as a session calls it: against a folder (its photographs by an index), against the numbers kept
index = dict(version=1, pictures={p.name: dict(photo=p.name.startswith('photo_'), camera='yes' if p.name.startswith('photo_') else 'no', kinds=[], boxes=[])
                                  for p in sorted(IMG.iterdir())})
(tmp / 'index.json').write_text(json.dumps(index))
rc, out, err = cli('--reference', IMG, '--photos', tmp / 'index.json', '--out', tmp / 'REFERENCE.json')
kept = json.loads((tmp / 'REFERENCE.json').read_text())
assert rc == 0 and out.startswith('24 photographs measured, 0 left out') and kept['names'] == [p.name for p in photos] and kept['values'] == ref['values'], (rc, out, err[-300:])
rc, out, err = cli(renders[0], soft[0], photos[0], '--ref', tmp / 'REFERENCE.json', '--json', tmp / 'said.json')
said = json.loads((tmp / 'said.json').read_text())
assert rc == 0 and said['reference']['n'] == N and [Path(r['picture']).name for r in said['pictures']] == [renders[0].name, soft[0].name, photos[0].name], (rc, err[-300:])
assert [f['sentence'] for f in said['pictures'][0]['findings']] == [f['sentence'] for f in r_found[0]] == ps.compare(renders[0], kept)
assert all(('- ' + f['sentence']) in out for f in r_found[0]) and 'against 24 photographs:' in out and 'The 3 pictures together' in out, out
# (the photograph is one of the twenty-four it is measured against: it cannot lie beyond them)
assert said['pictures'][2]['findings'] == [] and '- nothing measured here tells it from the photographs' in out
# a folder without an index: every picture in it counts, the drawing and the strip too (the head of the kit says so)
rc, out, err = cli(renders[0], '--ref', IMG)
assert rc == 0 and 'against 26 photographs:' in out and len(list(tmp.glob('photostats_*.json'))) == 1, (rc, out, err[-300:])
for count, want in ((7, 3), (15, 3), (16, 0)):
    few = tmp / ('few%d' % count)
    few.mkdir()
    for p in photos[:count]:
        (few / p.name).write_bytes(p.read_bytes())
    rc, out, err = cli(renders[0], '--ref', few)
    assert rc == want and (('only %d photographs to compare with (at least 16 are needed): nothing is said' % count) in out) == (want == 3), (count, rc, out, err[-300:])
    rc, out, err = cli('--reference', few, '--out', tmp / 'few.json')
    assert rc == want and out.startswith('%d photographs measured' % count), (rc, out)
rc, out, err = cli(tmp / 'nothing.png', '--ref', tmp / 'REFERENCE.json')
assert rc == 0 and 'cannot read nothing.png' in out, (rc, out)
print('real_measure ok: a sentence on %d of %d photographs against the others and on %d of %d held out; on 6 of 6 made pictures (%d sentences, %d about edges, '
      'gradients and grain, %d with a place) and on %d of 6 after a soft lens and grain; a set sentence for four made pictures and for %d of %d sets of four photographs; '
      'a reference of sixteen: "outside" on %d of %d held-out photographs (%d without the widening)'
      % (loo, N, spoke, held, sum(len(f) for f in r_found), before, len(placed), sum(1 for f in s_found if f), sets_spoke, sets, wide, seen, plain))
