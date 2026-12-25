# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A route through a ground that a simulation, every builder and a sound program share.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import course
    C = course.Course({"seed": 3, "route": [{"straight": 120}, {"right": 70, "radius": 60}, {"crest": 1.5, "over": 40},
                                             {"left": 110, "radius": 25, "grade": 0.05}, {"straight": 200}]})
    C.length                       # metres, measured in plan along the centre line
    C.at(s)                        # pos, tan, left, up, curv, grade at arc length s (arrays in, arrays out)
    s, d = C.locate(xy)            # arc length and signed distance to the left of the centre line
    C.height(xy), C.normal(xy)     # the ground under any point, on the route and beside it
    C.kind(xy), C.kinds            # integer kind per point and the list of names
    C.grip(xy), C.water(xy)        # a friction factor; depth of standing water in metres
    C.under(xy)                    # height, kind, grip, water, s, d in one pass (a simulation's call)
    course.save(C, "out/course.json"); C = course.load("out/course.json")
    C.relief_report(), C.vertical_report(speed)    # what a wheel meets by wavelength; where the route goes light or presses
    course.mesh(C, near=30)        # (Blender) the ground in pieces, with attributes s, d, kind and UVs in metres
    course.water_mesh(C); course.detail_maps(C, path, s0, s1)      # a mirror where water stands; what the mesh leaves out

The description is a plain dict (kit/cards/course.md goes through it key by key); the same description gives the
same ground on every machine, because everything a query does is plain arithmetic on tables that are themselves
built by plain arithmetic from the seed (no library function whose last bit depends on the machine is used).

How the ground is made, so that one function serves a point of contact and a horizon:
  the centre line   straights, bends with transition curves (curvature changes linearly along them, so it is
                    continuous), or a spline through points; sampled every 0.25 m and held as cubic pieces. `s` is
                    the distance in plan, as a surveyor's chainage is.
  the level line    grades joined by vertical curves, crests and dips, or a list of grade changes with their lengths;
                    continuous slope and curvature.
  the road          width, crown and crossfall (each may change along s), banking in bends, kinds of surface along
                    and across.
  beside it         strips a person names (verge, ditch, bank, drop, kerb, path, water), then an apron in which the
                    made ground meets the land (a cutting where the land is higher, a fill where it is lower).
  the land          a base that passes under the route (so the land climbs where the route climbs and can rise to
                    one side), hills at three scales that fade towards the route, flat where asked.
  roughness         a random field with the spectrum of ISO 8608 (displacement density falls with the square of the
                    spatial frequency; classes A to H), scaled per kind, down to wavelengths of a few centimetres.
                    It is part of the function: the height is the same number at any query size and any mesh.
  relief            asked for wave by wave: bands of wavelengths with their RMS, the same across the road, left and
                    right on their own, or at the edges, over the whole route or a stretch or a patch (a washboard);
                    ruts along the route. Sums of sines of s, kept as cubic pieces every few centimetres.
  single features   patch, pothole, hump, ridge, drain, root, ruts, rails, cover, hollow, ford, an edge that breaks
                    up: each a small shape in (s, d) or in the world, added on top, with its outline for whoever
                    dresses it; water stands in those that are told to hold it, no higher than their rim.
  a mesh            carries no wave shorter than twice its grid (height(xy, cut=...)); the rest is a detail map.

Only numpy is imported here; Blender only inside mesh().
"""
import json
import math
from collections import namedtuple

import numpy as np

STEP = 0.25                 # metres between the samples of the centre line
DA = 0.02                   # metres between the samples of a cross-section beside the road
TAB = 512                   # the lattice of random numbers repeats after this many cells (of each octave, turned and shifted)
N0 = 0.1                    # cycles per metre: the reference spatial frequency of ISO 8608
ISO = dict(A=16e-6, B=64e-6, C=256e-6, D=1024e-6, E=4096e-6, F=16384e-6, G=65536e-6, H=262144e-6)   # Gd(n0) in m^3, the middle of each class
ROUGH_CELLS = (16.0, 8.0, 4.0, 2.0, 1.0, 0.5, 0.25, 0.125, 0.0625)   # metres: the octaves of the roughness
LONG = 5                    # the first five of them are the long waves; the rest carry a kind's own waviness
KCAL = 17.1                 # variance of an octave = KCAL * Gd(n0) * n0^2 * cell (set from the measured spectrum, see the tests)
CROWN_R = 0.3               # metres: the crown is rounded over this half-width
CHUNK = 8192                # points handled at a time: the temporaries stay in the processor's cache

# name: friction factor dry, wet; roughness class; waviness (the exponent of the spectrum; 2 is the standard's)
KINDS = dict(
    asphalt=(0.85, 0.60, 'B', 2.0), concrete=(0.85, 0.65, 'B', 2.0), patch=(0.80, 0.55, 'C', 2.0),
    paving=(0.60, 0.40, 'D', 1.5), gravel=(0.60, 0.50, 'D', 1.5), dirt=(0.65, 0.45, 'E', 2.0),
    mud=(0.45, 0.25, 'E', 2.0), sand=(0.40, 0.40, 'E', 2.0), grass=(0.45, 0.25, 'E', 2.0),
    forest=(0.45, 0.30, 'F', 1.5), rock=(0.70, 0.45, 'G', 2.0), snow=(0.25, 0.20, 'C', 2.0),
    ice=(0.10, 0.06, 'B', 2.0), water=(0.30, 0.30, 'E', 2.0), wood=(0.55, 0.25, 'C', 2.0),
    metal=(0.50, 0.20, 'A', 2.0))
# a strip beside the road: kind, rise per metre of its width (negative falls away), depth of its hollow, and the
# class of its short waves (a strip is made ground: graded, so smoother than the land of the same kind)
STRIPS = dict(verge=('grass', -0.04, 0.0, 'D'), shoulder=('gravel', -0.04, 0.0, 'D'), ditch=('grass', 0.0, 0.35, 'D'),
              bank=('grass', 0.5, 0.0, 'D'), drop=('grass', -0.67, 0.0, 'E'), kerb=('concrete', 0.0, 0.0, 'B'),
              path=('gravel', -0.02, 0.0, 'D'), water=('mud', 0.0, 1.0, 'E'), strip=('grass', 0.0, 0.0, 'D'))
# a single feature: shape, size along and across in metres (None: the road's width), rise, soft edge
FEATURES = dict(patch=('box', 2.0, 1.5, 0.008, 0.04), pothole=('bowl', 0.6, 0.5, -0.05, 0.0),
                hump=('ridge', 3.7, None, 0.075, 0.3), ridge=('ridge', 0.3, None, 0.03, 0.2),
                drain=('ridge', 0.25, None, -0.03, 0.1), root=('ridge', 0.12, 1.6, 0.04, 0.3),
                ruts=('ruts', None, 0.35, -0.03, 1.0), rails=('rails', 0.07, None, 0.012, 0.1),
                hollow=('hollow', 8.0, 8.0, -0.25, 0.0), ford=('hollow', 6.0, 14.0, -0.3, 0.0),
                cover=('disc', 0.6, 0.6, -0.012, 0.02), edge=('bite', None, 0.35, -0.04, 0.06))
TOP = ('name', 'seed', 'start', 'heading', 'route', 'points', 'profile', 'width', 'crown', 'camber', 'bank', 'surface',
       'along', 'across', 'sides', 'ground', 'kinds', 'features', 'water', 'wet', 'runout', 'vertical', 'ease',
       'relief', 'grades', 'paving')
# the keys of a feature that only some shapes read (the rest are read by all): key, the shapes that read it. A key
# that a feature does not read would change nothing, quietly: it is refused.
FEATURE_KEYS = (('to', ('ruts', 'bite')), ('track', ('ruts',)), ('gauge', ('rails',)), ('at', ('hollow',)),
                ('d', ('box', 'bowl', 'ridge', 'ruts', 'rails', 'hollow', 'disc')),
                ('water', ('box', 'bowl', 'ridge', 'ruts', 'hollow', 'disc')), ('edge', ('box', 'ridge', 'ruts', 'rails', 'disc', 'bite')),
                ('turn', ('box', 'bowl', 'ridge', 'rails', 'hollow', 'disc')), ('surface', ('box', 'bowl', 'ridge', 'ruts', 'hollow', 'disc')),
                ('rough', ('box', 'bowl', 'ridge', 'disc')), ('rim', ('bowl',)), ('floor', ('bowl',)), ('width', ('ruts',)),
                ('side', ('bite',)), ('ease', ('bite',)), ('line', ('bite',)))
RELIEF = ('waves', 'ruts', 'gain', 'rms', 'across', 'from', 'to', 'ease', 'd', 'soft', 'blend', 'reach', 'depth', 'width',
          'wander', 'uneven', 'water')
NS = 32                     # sines in one band of relief (a power of two: their wavelengths come from square roots alone)
GRAV = 9.81
GROUND = ('kind', 'hills', 'scale', 'rough', 'cross', 'fall', 'ease', 'blend', 'far', 'flat')

At = namedtuple('At', 'pos tan left up curv grade')
Line = namedtuple('Line', 's d pos curv')
Speed = namedtuple('Speed', 's v t')
Under = namedtuple('Under', 'height kind grip water s d')
Vertical = namedtuple('Vertical', 's grade curv v accel notes')


# ------------------------------------------------------------------ plain arithmetic that every machine does alike
def _rand(seed, n, salt=0):
    """n numbers in [0, 1) by integer arithmetic alone: the same on every machine and every numpy."""
    k = np.uint64((int(seed) * 0x9E3779B97F4A7C15 + int(salt) * 0xD1B54A32D192ED03 + 0x632BE59BD9B4E019) & ((1 << 64) - 1))
    x = np.arange(1, n + 1, dtype=np.uint64) * np.uint64(0x9E3779B97F4A7C15) + k
    x ^= x >> np.uint64(30)
    x *= np.uint64(0xBF58476D1CE4E5B9)
    x ^= x >> np.uint64(27)
    x *= np.uint64(0x94D049BB133111EB)
    x ^= x >> np.uint64(31)
    return (x >> np.uint64(11)).astype(np.float64) / 9007199254740992.0


def _cs(a):
    """Cosine and sine by plain arithmetic (a library's last bit differs between machines; this does not)."""
    a = np.asarray(a, dtype=np.float64)
    k = np.rint(a * 0.6366197723675814)
    r = (a - k * 1.5707963267948966) - k * 6.123233995736766e-17
    r2 = r * r
    s = r * (1 + r2 * (-1 / 6 + r2 * (1 / 120 + r2 * (-1 / 5040 + r2 * (1 / 362880 + r2 * (-1 / 39916800 + r2 * (1 / 6227020800 - r2 / 1307674368000)))))))
    c = 1 + r2 * (-1 / 2 + r2 * (1 / 24 + r2 * (-1 / 720 + r2 * (1 / 40320 + r2 * (-1 / 3628800 + r2 * (1 / 479001600 + r2 * (-1 / 87178291200 + r2 / 20922789888000)))))))
    k = k.astype(np.int64) & 3
    return (np.where(k == 0, c, np.where(k == 1, -s, np.where(k == 2, -c, s))),
            np.where(k == 0, s, np.where(k == 1, c, np.where(k == 2, -s, -c))))


def _smooth(a, n):
    """A running mean over 2n+1 samples, twice: a step becomes an S-shaped ramp whose slope is continuous."""
    a = np.asarray(a, dtype=np.float64)
    if n < 1 or len(a) < 2:
        return a.copy()
    for _ in range(2):
        p = np.concatenate([np.full(n, a[0]), a, np.full(n, a[-1])])
        c = np.concatenate([[0.0], np.cumsum(p)])
        a = (c[2 * n + 1:] - c[:-2 * n - 1]) / (2 * n + 1)
    return a


def _step(u):
    """0 below 0, 1 above 1, a smooth S between."""
    u = np.minimum(np.maximum(u, 0.0), 1.0)
    return u * u * (3.0 - 2.0 * u)


def _ramp(u):
    """The integral of that S: 0 before 0, u - 1/2 beyond 1. A grade that changes over a length follows it."""
    b = np.minimum(np.maximum(u, 0.0), 1.0)
    return b * b * b * (1.0 - 0.5 * b) + np.maximum(u - 1.0, 0.0)


def _slope(v, h):
    """The slope of samples h apart, from the neighbours on both sides."""
    g = np.empty(len(v))
    g[1:-1] = (v[2:] - v[:-2]) / (2.0 * h)
    g[0], g[-1] = (v[1] - v[0]) / h, (v[-1] - v[-2]) / h
    return g


def _waves(s, l0, l1, seed, salt, slot=2):
    """A band of relief of unit RMS along s: NS sines whose wavelengths are spread evenly in the logarithm from l0
    to l1 metres, each with its own phase -> the values and their slopes per metre. (One wavelength: one sine.)
    slot 1, 2, 3: the wavelengths sit a quarter, a half, three quarters of the way through their steps, so that
    two bands over the same range (left and right) share no wavelength and do not go up and down together."""
    ns = NS if l1 > l0 * 1.0001 else 1
    ratio = l1 / l0
    for _ in range(5):                          # the 32nd root by square roots: the same on every machine
        ratio = math.sqrt(ratio)
    lam = l0
    for _ in range(slot if ns > 1 else 0):
        lam *= math.sqrt(math.sqrt(ratio))
    ph = _rand(seed, ns, salt)
    amp = math.sqrt(2.0 / ns)
    v, g = np.zeros(len(s)), np.zeros(len(s))
    for k in range(ns):
        w = 2.0 * math.pi / lam
        c, sn = _cs(w * s + ph[k] * (2.0 * math.pi))
        v += amp * sn
        g += (amp * w) * c
        lam *= ratio
    return v, g


def _fold(rows, weights):
    """The sum of rows[k] * weights[k], added in order: the same on every machine."""
    out = rows[0] * weights[0]
    for k in range(1, len(weights)):
        out += rows[k] * weights[k]
    return out


def _spline(t, y):
    """Second derivatives at the knots of the natural cubic spline through (t, y); y may have several columns."""
    t, y = np.asarray(t, float), np.asarray(y, float)
    n, m = len(t), np.zeros_like(y)
    if n < 3:
        return m
    h = np.diff(t)
    hh = h if y.ndim == 1 else h[:, None]
    d = (y[1:] - y[:-1]) / hh
    r = 6 * (d[1:] - d[:-1])
    b = 2 * (h[:-1] + h[1:])
    cp = np.zeros(n - 2)
    for i in range(n - 2):                      # the list of points is short: a plain loop
        low = h[i] if i else 0.0
        den = b[i] - (low * cp[i - 1] if i else 0.0)
        cp[i] = h[i + 1] / den
        r[i] = (r[i] - (low * r[i - 1] if i else 0.0)) / den
    for i in range(n - 4, -1, -1):
        r[i] = r[i] - cp[i] * r[i + 1]
    m[1:-1] = r
    return m


def _spline_at(t, y, m, u):
    """Value, first and second derivative of that spline at u."""
    i = np.clip(np.searchsorted(t, u, 'right') - 1, 0, len(t) - 2)
    h = t[i + 1] - t[i]
    a, b = (t[i + 1] - u) / h, (u - t[i]) / h
    if y.ndim > 1:
        h, a, b = h[:, None], a[:, None], b[:, None]
    val = a * y[i] + b * y[i + 1] + ((a * a * a - a) * m[i] + (b * b * b - b) * m[i + 1]) * h * h / 6
    d1 = (y[i + 1] - y[i]) / h - (3 * a * a - 1) / 6 * h * m[i] + (3 * b * b - 1) / 6 * h * m[i + 1]
    return val, d1, a * m[i] + b * m[i + 1]


def _xy(xy):
    a = np.asarray(xy, dtype=np.float64)
    if a.ndim < 1 or a.shape[-1] not in (2, 3):
        raise ValueError('course: points are given as (..., 2) or (..., 3) arrays of x, y[, z]; got shape %s' % (a.shape,))
    return np.ascontiguousarray(a[..., 0]).ravel(), np.ascontiguousarray(a[..., 1]).ravel(), a.shape[:-1]


def _num(v, where, low=None, high=None):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
        raise ValueError('course: %s must be a number, not %r' % (where, v))
    if (low is not None and v < low) or (high is not None and v > high):
        room = 'be at least %g' % low if high is None else 'be at most %g' % high if low is None else 'lie between %g and %g' % (low, high)
        raise ValueError('course: %s is %r; it must %s' % (where, v, room))
    return float(v)


def _keys(d, known, where):
    if not isinstance(d, dict):
        raise ValueError('course: %s must be an object with keys, not %r' % (where, d))
    for k in d:
        if k not in known:
            raise ValueError("course: unknown key '%s' in %s (known: %s)" % (k, where, ', '.join(known)))


# ------------------------------------------------------------------ the centre line from what a person wrote
def _line_pieces(route, heading):
    """Straights, bends, crests and dips -> the line sampled at even steps, the grade asked for and the bumps."""
    if not isinstance(route, list) or not route:
        raise ValueError("course: 'route' must be a list of pieces such as {\"straight\": 120} or {\"left\": 70, \"radius\": 60}")
    segs, pieces, bumps = [], [], []
    s, grade = 0.0, 0.0
    for i, p in enumerate(route):
        w = 'route[%d]' % i
        _keys(p, ('straight', 'left', 'right', 'radius', 'ease', 'grade', 'crest', 'dip', 'over', 'width', 'surface', 'name'), w)
        turn = [k for k in ('straight', 'left', 'right') if k in p]
        if len(turn) > 1:
            raise ValueError("course: %s has both '%s' and '%s'; a piece is one straight or one bend" % (w, turn[0], turn[1]))
        if not turn:
            if 'crest' not in p and 'dip' not in p:
                raise ValueError("course: %s needs 'straight', 'left', 'right', 'crest' or 'dip'" % w)
            if 'over' not in p:
                raise ValueError("course: %s: a crest or dip on its own needs 'over' (its length in metres)" % w)
            length = _num(p['over'], w + '.over', 1.0)
            segs.append((length, 0.0, 0.0))
        elif turn[0] == 'straight':
            length = _num(p['straight'], w + '.straight', 0.5)
            segs.append((length, 0.0, 0.0))
        else:
            if 'radius' not in p:
                raise ValueError("course: %s: a bend needs 'radius' (metres) beside '%s' (degrees)" % (w, turn[0]))
            ang = _num(p[turn[0]], '%s.%s' % (w, turn[0]), 0.5, 350.0) * math.pi / 180.0
            rad = _num(p['radius'], w + '.radius', 2.0)
            ease = _num(p['ease'], w + '.ease', 0.0) if 'ease' in p else min(0.5 * rad * ang, 0.7 * rad)
            if ease > rad * ang:
                raise ValueError("course: %s.ease is %g m; a bend of %g m radius through %g degrees has room for %.1f m at most"
                                 % (w, ease, rad, p[turn[0]], rad * ang))
            k = (1.0 if turn[0] == 'left' else -1.0) / rad
            arc = rad * ang - ease
            if ease > 0:
                segs.append((ease, 0.0, k))
            if arc > 1e-9:
                segs.append((arc, k, k))
            if ease > 0:
                segs.append((ease, k, 0.0))
            length = arc + 2 * ease
        if 'grade' in p:
            grade = _num(p['grade'], w + '.grade', -0.35, 0.35)
        for key, sign in (('crest', 1.0), ('dip', -1.0)):
            if key in p:
                over = min(_num(p.get('over', length), w + '.over', 1.0), length)
                mid = s + length / 2
                bumps.append((mid - over / 2, mid + over / 2, sign * _num(p[key], '%s.%s' % (w, key), 0.0, 30.0)))
        pieces.append(dict(i=i, s0=s, s1=s + length, grade=grade, what=turn[0] if turn else ('crest' if 'crest' in p else 'dip'),
                           name=p.get('name'), width=p.get('width'), surface=p.get('surface'),
                           radius=p.get('radius'), angle=p.get(turn[0]) if turn and turn[0] != 'straight' else None))
        s += length
    length = s
    n = max(2, int(math.ceil(length / STEP)))
    ds = length / n
    sa = np.cumsum([0.0] + [g[0] for g in segs])                 # where each stretch of curvature starts
    k0 = np.array([g[1] for g in segs])
    dk = np.array([(g[2] - g[1]) / g[0] for g in segs])
    th0 = np.concatenate([[0.0], np.cumsum([(g[1] + g[2]) * 0.5 * g[0] for g in segs])])

    def theta(u):
        j = np.clip(np.searchsorted(sa, u, 'right') - 1, 0, len(segs) - 1)
        t = u - sa[j]
        return th0[j] + t * (k0[j] + 0.5 * dk[j] * t), k0[j] + dk[j] * t

    lat = np.arange(n + 1) * ds
    th, k = theta(lat)
    tx, ty = _cs(heading + th)
    # positions: four-point Gauss-Legendre over every step, with the exact heading at the nodes
    x, y = np.zeros(n + 1), np.zeros(n + 1)
    ax, ay = np.zeros(n), np.zeros(n)
    for node, wgt in ((-0.8611363115940526, 0.3478548451374538), (-0.3399810435848563, 0.6521451548625461),
                      (0.3399810435848563, 0.6521451548625461), (0.8611363115940526, 0.3478548451374538)):
        c, sn = _cs(heading + theta(lat[:-1] + ds * (0.5 + 0.5 * node))[0])
        ax += wgt * c
        ay += wgt * sn
    x[1:], y[1:] = np.cumsum(ax * (ds / 2)), np.cumsum(ay * (ds / 2))
    gt = np.array([p['grade'] for p in pieces])[np.clip(np.searchsorted([p['s0'] for p in pieces], lat, 'right') - 1, 0, len(pieces) - 1)]
    return dict(length=length, n=n, ds=ds, x=x, y=y, tx=tx, ty=ty, k=k, gt=gt, bumps=bumps, pieces=pieces)


def _line_points(points):
    """A smooth line through control points (a natural cubic spline: its curvature is continuous), at even steps of true length."""
    if not isinstance(points, list) or len(points) < 2:
        raise ValueError("course: 'points' must be a list of at least two [x, y] or [x, y, z]")
    dim = len(points[0]) if isinstance(points[0], list) else 0
    if dim not in (2, 3) or any(not isinstance(q, list) or len(q) != dim for q in points):
        raise ValueError("course: every entry of 'points' must be [x, y] or every entry [x, y, z]")
    p = np.array([[_num(v, 'points[%d]' % i) for v in q] for i, q in enumerate(points)])
    chord = np.sqrt((np.diff(p[:, 0])) ** 2 + (np.diff(p[:, 1])) ** 2)
    if chord.min() < 0.5:
        raise ValueError("course: points[%d] and points[%d] are %.2f m apart; give points at least half a metre apart"
                         % (int(chord.argmin()), int(chord.argmin()) + 1, chord.min()))
    t = np.concatenate([[0.0], np.cumsum(chord)])
    xy = p[:, :2]
    m = _spline(t, xy)
    u = np.linspace(0.0, t[-1], max(64, int(math.ceil(t[-1] / 0.02))) + 1)
    d1 = _spline_at(t, xy, m, u)[1]
    sp = np.sqrt(d1[:, 0] ** 2 + d1[:, 1] ** 2)
    arc = np.concatenate([[0.0], np.cumsum((sp[1:] + sp[:-1]) * 0.5 * np.diff(u))])
    length = float(arc[-1])
    n = max(2, int(math.ceil(length / STEP)))
    ds = length / n
    lat = np.arange(n + 1) * ds
    ui = np.interp(lat, arc, u)
    val, d1, d2 = _spline_at(t, xy, m, ui)
    sp = np.sqrt(d1[:, 0] ** 2 + d1[:, 1] ** 2)
    out = dict(length=length, n=n, ds=ds, x=val[:, 0].copy(), y=val[:, 1].copy(), tx=d1[:, 0] / sp, ty=d1[:, 1] / sp,
               k=(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / (sp * sp * sp), gt=np.zeros(n + 1), bumps=[],
               pieces=[dict(i=0, s0=0.0, s1=length, grade=0.0, what='points', name=None, width=None, surface=None, radius=None, angle=None)])
    if dim == 3:
        mz = _spline(t, p[:, 2])
        zv, z1, _ = _spline_at(t, p[:, 2], mz, ui)
        out['z'], out['g'] = zv, z1 / sp
    return out


def _check(spec):
    _keys(spec, TOP, 'the course')
    if ('route' in spec) == ('points' in spec):
        raise ValueError("course: give the line either as 'route' (a list of pieces) or as 'points' (control points), one of the two")
    if 'points' in spec:
        for k in ('start', 'heading'):
            if k in spec:
                raise ValueError("course: '%s' goes with 'route'; a line through 'points' starts at its first point" % k)
    _keys(spec.get('ground', {}), GROUND, "'ground'")
    if not isinstance(spec.get('paving', {}), dict):
        raise ValueError("course: 'paving' must be an object: what the paving of this road was made from (kind, width, seed, calls); "
                         "the course carries it as it is written, so that one file holds the history of the surface")


class Course:
    """One ground, from one description. See the head of this file and kit/cards/course.md."""

    def __init__(self, spec):
        if isinstance(spec, Course):
            spec = spec.spec
        try:
            self.spec = json.loads(json.dumps(spec))
        except (TypeError, ValueError) as e:
            raise ValueError('course: the description must be plain data that JSON can hold (%s)' % e)
        _check(self.spec)
        self.seed = int(_num(self.spec.get('seed', 1), "'seed'", 0, 2 ** 31))
        self.name = str(self.spec.get('name', 'course'))
        self._kinds_table()
        self._route()
        self._noise_setup()
        self._along()
        self._sides()
        self._index()
        self._land()
        self._rt = None
        self._lap()
        self._feats()
        self._relief()
        self._pools()

    def paving(self):
        """The 'paving' block of the description as it was written (None: none): the paving's own business."""
        return self.spec.get('paving')

    def _lap(self):
        """A route whose end comes back onto its own start is refused: road and run-out of the one would be made a
        second time over the other (two meshes in one place, and two answers to the question which s a point has)."""
        k = min(int(round(30.0 / self._ds)) + int(round(-self._s[0] / self._ds)), self._m // 3)
        if k < 2:
            return
        a, b = np.arange(0, k), np.arange(self._m - k, self._m)
        dx, dy = self._x[b][None, :] - self._x[a][:, None], self._y[b][None, :] - self._y[a][:, None]
        same = self._tx[a][:, None] * self._tx[b][None, :] + self._ty[a][:, None] * self._ty[b][None, :] > 0.7
        on = (dx * dx + dy * dy < (self._al[a, 0][:, None] + self._al[b, 0][None, :]) ** 2) & same
        if on.any():
            i, j = np.argwhere(on)[0]
            raise ValueError("course: the route comes back onto its own start, heading the same way (s = %.0f m lies on s = %.0f m): a closed lap. "
                             "A course is an open route: the ground there would be made twice, one over the other. End the route before it "
                             "meets its start, with room for the run-outs of both ends ('runout', %.0f m each), or set 'runout' to 0 and "
                             "leave more than a road's width" % (self._s[b[j]], self._s[a[i]], -self._s[0]))

    # -------------------------------------------------------------- building
    def _kinds_table(self):
        table = {k: dict(grip=v[0], wet=v[1], rough=v[2], wavy=v[3]) for k, v in KINDS.items()}
        if not isinstance(self.spec.get('kinds') or {}, dict):
            raise ValueError("course: 'kinds' must be an object: {name: {grip, wet, rough, wavy}}")
        self._ratio = {}
        for name, more in (self.spec.get('kinds') or {}).items():
            _keys(more, ('grip', 'wet', 'rough', 'wavy'), "kinds.%s" % name)
            table.setdefault(name, dict(grip=0.6, wet=0.4, rough='D', wavy=2.0)).update(more)
        self.kinds = list(table)
        self._grip = np.zeros((len(table), 2))
        self._amp = np.zeros((len(table), 2))               # the roughness of each kind: long waves, short waves
        for i, (name, v) in enumerate(table.items()):
            w = "kinds.%s" % name
            self._grip[i] = _num(v['grip'], w + '.grip', 0.0, 2.0), _num(v['wet'], w + '.wet', 0.0, 2.0)
            g = v['rough']
            if isinstance(g, str):
                if g not in ISO:
                    raise ValueError("course: %s.rough is %r; it is a class A to H of ISO 8608 or Gd(n0) in m^3" % (w, g))
                g = ISO[g]
            g = _num(g, w + '.rough', 0.0, 1.0)
            half = int(round((_num(v['wavy'], w + '.wavy', 1.0, 3.0) - 2.0) * 2))    # the exponent in steps of one half
            if abs((v['wavy'] - 2.0) * 2 - half) > 1e-9:
                raise ValueError("course: %s.wavy is %r; give 1, 1.5, 2, 2.5 or 3" % (w, v['wavy']))
            short = 1.0
            for _ in range(abs(half)):                      # (n / n0) ^ ((2 - w) / 2) at one cycle per metre, by square roots only
                short *= math.sqrt(math.sqrt(10.0))
            self._amp[i] = math.sqrt(g / ISO['A']), math.sqrt(g / ISO['A']) * (short if half < 0 else 1.0 / short)
            self._ratio[i] = short if half < 0 else 1.0 / short

    def kind_index(self, name, where='a kind'):
        if name not in self.kinds:
            raise ValueError("course: %s names the kind %r; known kinds: %s (add one under 'kinds')" % (where, name, ', '.join(self.kinds)))
        return self.kinds.index(name)

    def _route(self):
        sp = self.spec
        if 'points' in sp:
            line = _line_points(sp['points'])
            origin = (0.0, 0.0, 0.0)
        else:
            st = sp.get('start', [0.0, 0.0, 0.0])
            if not isinstance(st, list) or len(st) not in (2, 3):
                raise ValueError("course: 'start' must be [x, y] or [x, y, z]")
            origin = tuple(_num(v, "'start'") for v in st) + ((0.0,) if len(st) == 2 else ())
            line = _line_pieces(sp['route'], _num(sp.get('heading', 0.0), "'heading'", -360, 360) * math.pi / 180.0)
        n, ds = line['n'], line['ds']
        k0 = int(round(_num(sp.get('runout', 40.0), "'runout'", 0.0, 500.0) / ds))
        ar = np.arange(k0, 0, -1) * ds
        af = np.arange(1, k0 + 1) * ds

        def pad(a, slope0=0.0, slope1=0.0, flat=None):
            if flat is not None:
                return np.concatenate([np.full(k0, flat), a, np.full(k0, flat)])
            return np.concatenate([a[0] - ar * slope0, a, a[-1] + af * slope1])
        tx, ty = line['tx'], line['ty']
        self._x = pad(line['x'], tx[0], tx[-1]) + origin[0]
        self._y = pad(line['y'], ty[0], ty[-1]) + origin[1]
        self._tx, self._ty = pad(tx), pad(ty)
        self._k = pad(line['k'], flat=0.0)
        self.length, self._ds, self._m, self._k0 = float(line['length']), ds, n + 1 + 2 * k0, k0
        self._s0 = -k0 * ds
        self._s = self._s0 + np.arange(self._m) * ds
        self.pieces = line['pieces']
        # the level line
        if 'profile' in sp:
            if 'z' in line or 'grades' in sp or any(p['grade'] for p in line['pieces']) or line['bumps']:
                raise ValueError("course: 'profile' gives the level line; do not also give grades, crests, dips or z in the points")
            pr = sp['profile']
            if not isinstance(pr, list) or len(pr) < 2 or any(not isinstance(q, list) or len(q) != 2 for q in pr):
                raise ValueError("course: 'profile' must be a list of [s, z] with at least two entries")
            ps = np.array([[_num(q[0], 'profile[%d][0]' % i), _num(q[1], 'profile[%d][1]' % i)] for i, q in enumerate(pr)])
            if np.any(np.diff(ps[:, 0]) <= 0):
                raise ValueError("course: the distances in 'profile' must increase")
            mz = _spline(ps[:, 0], ps[:, 1])
            sc = np.clip(self._s, ps[0, 0], ps[-1, 0])
            z, g, _ = _spline_at(ps[:, 0], ps[:, 1], mz, sc)
            z = z + g * (self._s - sc)
        elif 'z' in line:
            if 'grades' in sp:
                raise ValueError("course: the points carry z, which gives the level line; do not also give 'grades'")
            z, g = pad(line['z'], line['g'][0], line['g'][-1]), pad(line['g'])
        elif 'grades' in sp:
            if any(p['grade'] for p in line['pieces']) or line['bumps']:
                raise ValueError("course: 'grades' gives the level line; do not also give grades, crests or dips in the route")
            z, g = self._grades(sp['grades'])
            z = z - z[k0] + origin[2]
        else:
            vert = _num(sp.get('vertical', 40.0), "'vertical'", 0.0, 500.0)
            g = _smooth(pad(line['gt']), int(round(vert / 4 / ds)))
            z = np.concatenate([[0.0], np.cumsum((g[1:] + g[:-1]) * (ds / 2))])
            for a, b, h in line['bumps']:                   # 64 u^3 (1 - u)^3: a bump that starts and ends with no slope and no curvature
                u = np.clip((self._s - a) / (b - a), 0.0, 1.0)
                z = z + h * 64 * (u * (1 - u)) ** 2 * u * (1 - u)
                g = g + h * 192 * (u * (1 - u)) ** 2 * (1 - 2 * u) / (b - a)
            z = z - z[k0] + origin[2]
        self._z, self._g = z, g

        def cubic(p, q):                                    # Hermite pieces: value p and slope per step q at both ends
            return np.stack([p[:-1], q[:-1], 3 * (p[1:] - p[:-1]) - 2 * q[:-1] - q[1:], 2 * (p[:-1] - p[1:]) + q[:-1] + q[1:]], axis=1)
        self._cxy = np.ascontiguousarray(np.concatenate([cubic(self._x, self._tx * ds), cubic(self._y, self._ty * ds)], axis=1))
        self._cz = np.ascontiguousarray(cubic(self._z, self._g * ds))

    def _grades(self, rows):
        """The level line from a list of [s, length, new grade]: from s the grade passes to the new one over that
        length as a smooth S, so the height's second derivative is continuous and at most 1.5 * change / length."""
        if not isinstance(rows, list) or not rows or any(not isinstance(r, list) or len(r) != 3 for r in rows):
            raise ValueError("course: 'grades' must be a list of [s, length, new grade], such as [[0, 0, 0.02], [300, 60, -0.03]]")
        z, g, was = np.zeros(self._m), np.zeros(self._m), 0.0
        for i, r in enumerate(rows):
            a, w, to = _num(r[0], 'grades[%d][0]' % i), _num(r[1], 'grades[%d][1]' % i, 0.0, 5000.0), _num(r[2], 'grades[%d][2]' % i, -1.0, 1.0)
            if w < 1.0:
                if i or w:
                    raise ValueError("course: grades[%d] changes the grade over %g m; give at least 1 m (only the first entry may have "
                                     "length 0: the grade the route starts with)" % (i, w))
                z, g = z + to * self._s, g + to
            else:
                u = (self._s - a) / w
                z, g = z + (to - was) * w * _ramp(u), g + (to - was) * _step(u)
            was = to
        return z, g

    def _noise_setup(self):
        g = self.spec.get('ground', {})
        scale = _num(g.get('scale', 250.0), 'ground.scale', 20.0, 5000.0)
        cells = np.array([scale, scale / 3.0, scale / 9.0] + list(ROUGH_CELLS))
        j = len(cells)
        cs, sn = _cs(_rand(self.seed, j, 11) * (2 * math.pi))
        self._cells = cells[:, None]
        self._nax, self._nay, self._nbx, self._nby = ((v / cells)[:, None] for v in (cs, sn, -sn, cs))
        # every octave has its own turn and shift; the large whole number keeps the lattice coordinates positive
        # (so that cutting off the fraction is the floor) and is a multiple of the table's period
        self._nox, self._noy = ((_rand(self.seed, j, k) * TAB + 1048576.0)[:, None] for k in (12, 13))
        t = (2.0 * _rand(self.seed, TAB * TAB, 14) - 1.0).reshape(TAB, TAB)
        t = np.concatenate([t, t[:1]], axis=0)
        self._tab = np.ascontiguousarray(np.concatenate([t, t[:, :1]], axis=1)).ravel()     # one more row and column: the wrap
        hills = _num(g.get('hills', 6.0), 'ground.hills', 0.0, 500.0)
        self._wh = [0.5 * hills, 0.2 * hills, 0.08 * hills]
        w = np.sqrt(KCAL * ISO['A'] * N0 * N0 * np.array(ROUGH_CELLS))          # for class A; a kind scales it
        self._wl, self._ws = [float(v) for v in w[:LONG]], [float(v) for v in w[LONG:]]

    def _noise(self, x, y, a=0, b=None):
        """Octaves a to b of the random field at the points: (b - a, n), each within -1 .. 1. Plain arithmetic only."""
        u = self._nax[a:b] * x + self._nay[a:b] * y + self._nox[a:b]
        v = self._nbx[a:b] * x + self._nby[a:b] * y + self._noy[a:b]
        iu, iv = u.astype(np.int64), v.astype(np.int64)
        u -= iu
        v -= iv
        iu &= TAB - 1
        iv &= TAB - 1
        iv *= TAB + 1
        iu += iv
        u *= u * (3.0 - 2.0 * u)
        v *= v * (3.0 - 2.0 * v)
        t = self._tab
        p, q = t.take(iu), t.take(iu + (TAB + 1))
        p += u * (t.take(iu + 1) - p)
        q += u * (t.take(iu + (TAB + 2)) - q)
        p += v * (q - p)
        return p

    def _along(self):
        sp, m, s, ds = self.spec, self._m, self._s, self._ds
        ease = int(round(_num(sp.get('ease', 12.0), "'ease'", 0.0, 200.0) / 4 / ds))
        w = sp.get('width', 5.5)
        if isinstance(w, list):
            if len(w) < 1 or any(not isinstance(q, list) or len(q) != 2 for q in w):
                raise ValueError("course: 'width' must be a number or a list of [s, width]")
            if any(_num(b[0], "'width'") <= _num(a[0], "'width'") for a, b in zip(w, w[1:])):
                raise ValueError("course: the distances in 'width' must increase")
            wt = np.interp(s, [_num(q[0], "'width'") for q in w], [_num(q[1], "'width'", 0.3, 200.0) for q in w])
        else:
            wt = np.full(m, _num(w, "'width'", 0.3, 200.0))
        for p in self.pieces:
            if p['width'] is not None:
                wt[s >= p['s0']] = _num(p['width'], 'route[%d].width' % p['i'], 0.3, 200.0)
        hw = _smooth(wt, ease) * 0.5

        def vary(key, default, low, high):                  # a number, or [[s, value], ...]: it passes from one to the next
            v = sp.get(key, default)
            if not isinstance(v, list):
                return _num(v, "'%s'" % key, low, high)
            if len(v) < 1 or any(not isinstance(q, list) or len(q) != 2 for q in v):
                raise ValueError("course: '%s' must be a number or a list of [s, value]" % key)
            return _smooth(np.interp(s, [_num(q[0], "'%s'" % key) for q in v], [_num(q[1], "'%s'" % key, low, high) for q in v]), ease)
        crown = vary('crown', 0.025, 0.0, 0.2)
        bank = sp.get('bank', 0.05)
        if isinstance(bank, dict):
            _keys(bank, ('max', 'full_at'), "'bank'")
            full, bank = _num(bank.get('full_at', 60.0), 'bank.full_at', 2.0), _num(bank.get('max', 0.05), 'bank.max', 0.0, 0.5)
        else:
            full, bank = 60.0, _num(bank, "'bank'", 0.0, 0.5)
        tilt = vary('camber', 0.0, -0.2, 0.2) - bank * np.clip(self._k * full, -1.0, 1.0)
        # the kind of the road along the line: stretches (from, to, kind, softness of their two ends), later ones on top
        base = self.kind_index(sp.get('surface', 'asphalt'), "'surface'")
        bands = [(p['s0'], p['s1'], self.kind_index(p['surface'], 'route[%d].surface' % p['i']), 0.0) for p in self.pieces if p['surface'] is not None]
        for i, b in enumerate(sp.get('along') or []):
            w = 'along[%d]' % i
            _keys(b, ('from', 'to', 'kind', 'soft', 'every', 'length'), w)
            if 'kind' not in b:
                raise ValueError("course: %s needs 'kind'" % w)
            kd = self.kind_index(b['kind'], w + '.kind')
            a, e = _num(b.get('from', s[0]), w + '.from'), _num(b.get('to', s[-1]), w + '.to')
            if e <= a:
                raise ValueError("course: %s runs from %g to %g; 'to' must be beyond 'from'" % (w, a, e))
            so = _num(b.get('soft', 0.0), w + '.soft', 0.0, 50.0)
            if 'every' not in b:
                bands.append((a, e, kd, so))
                continue
            ev = _num(b['every'], w + '.every', 1.0)       # by rule: stretches at seeded places, about `every` metres apart
            ln = b.get('length', [0.1 * ev, 0.3 * ev])
            if not isinstance(ln, list) or len(ln) != 2:
                raise ValueError("course: %s.length must be [shortest, longest] in metres" % w)
            l0, l1 = _num(ln[0], w + '.length', 0.1), _num(ln[1], w + '.length', 0.1)
            r = _rand(self.seed, 2 * (int((e - a) / ev) + 2), 20 + i)
            pos = a
            for j in range(len(r) // 2):
                pos += ev * (0.4 + 1.2 * r[2 * j])
                one = l0 + (l1 - l0) * r[2 * j + 1]
                if pos + one > e:
                    break
                bands.append((float(pos), float(pos + one), kd, so))
                pos += one
        cuts = sorted({float(c) for b in bands for c in b[:2]})
        kk = np.full(len(cuts) + 1, base, dtype=np.int64)
        for j in range(1, len(cuts)):
            mid = 0.5 * (cuts[j - 1] + cuts[j])
            for a, e, kd, so in bands:
                if a <= mid < e:
                    kk[j] = kd
        self._kb, self._kk, self.bands = np.array(cuts), kk, bands
        ak = kk[np.searchsorted(self._kb, s, 'right')]
        soft = np.zeros(m)
        for a, e, kd, so in bands:
            if so:
                near = (np.abs(s - a) < 2 * so) | (np.abs(s - e) < 2 * so)
                soft[near] = np.maximum(soft[near], so)
        self._soft = soft if soft.any() else None
        n1 = max(1, int(round(0.5 / ds)))
        self._al = np.ascontiguousarray(np.stack([hw, tilt, np.maximum(crown - np.abs(tilt), 0.0),
                                                  _smooth(self._amp[ak, 0], n1), _smooth(self._amp[ak, 1], n1), self._k], axis=1))
        self._tb = np.ascontiguousarray(np.concatenate([self._cz, self._al[:-1], self._al[1:] - self._al[:-1]], axis=1))
        self._across, self._across_amp = [], []
        for i, b in enumerate(sp.get('across') or []):
            w = 'across[%d]' % i
            _keys(b, ('d', 'kind', 'from', 'to', 'rough'), w)
            if 'kind' not in b or not isinstance(b.get('d'), list) or len(b['d']) != 2:
                raise ValueError("course: %s needs 'kind' and 'd': [from, to] in metres left of the centre line" % w)
            self._across.append((_num(b['d'][0], w + '.d'), _num(b['d'][1], w + '.d'), _num(b.get('from', -1e18), w + '.from'),
                                 _num(b.get('to', 1e18), w + '.to'), self.kind_index(b['kind'], w + '.kind')))
            if b.get('rough', True) not in (True, False):
                raise ValueError("course: %s.rough is true (the band is as rough as its kind) or false (a name and a grip only: paint)" % w)
            if b.get('rough', True):
                self._across_amp.append(self._across[-1][:4] + tuple(float(v) for v in self._amp[self._across[-1][4]]))
            if self._across[-1][0] >= self._across[-1][1] or self._across[-1][2] >= self._across[-1][3]:
                raise ValueError("course: %s: 'd' is [from, to] with to beyond from (metres left of the centre line), and so are 'from' and 'to' along the route" % w)

    def _strip(self, st, where):
        """One strip beside the road -> (width, kind, rise, depth, water level under its inner edge or None, roughness)."""
        if not isinstance(st, dict):
            raise ValueError("course: %s must be an object such as {\"verge\": 1.2} or {\"ditch\": 1.5, \"depth\": 0.4}" % where)
        word = [k for k in st if k in STRIPS]
        if len(word) != 1:
            raise ValueError("course: %s must name one strip (%s) with its width in metres" % (where, ', '.join(STRIPS)))
        word = word[0]
        _keys(st, (word, 'kind', 'rise', 'fall', 'depth', 'level', 'rough'), where)
        kind, slope, depth, rough = STRIPS[word]
        width = _num(st[word], '%s.%s' % (where, word), 0.04, 200.0)
        rise = 0.12 if word == 'kerb' else slope * width
        if 'rise' in st:
            rise = _num(st['rise'], where + '.rise', -100.0, 100.0)
        if 'fall' in st:
            rise = -_num(st['fall'], where + '.fall', -100.0, 100.0)
        depth = _num(st.get('depth', depth), where + '.depth', 0.0, 50.0)
        level = _num(st.get('level', 0.3), where + '.level', 0.0, 50.0) if word == 'water' or 'level' in st else None
        rough = st.get('rough', rough)
        if rough not in ISO:
            raise ValueError("course: %s.rough is %r; it is a class A to H of ISO 8608" % (where, rough))
        return width, self.kind_index(st.get('kind', kind), where + '.kind'), rise, depth, level, math.sqrt(ISO[rough] / ISO['A'])

    def _sides(self):
        sp, s = self.spec, self._s
        default = [{'verge': 1.5}]
        sides = sp.get('sides', {})
        if isinstance(sides, dict) and ('from' in sides or 'to' in sides):
            sides = [sides]                                 # one set for a stretch: outside it the usual strips, as in a list
        sets = sides if isinstance(sides, list) else [sides]
        rows, spans = [], []
        base = {'left': default, 'right': default}             # a side that a set does not name stays as the set for the whole route has it
        for i, one in enumerate([{}] + sets if isinstance(sides, list) else sets):
            w = 'sides[%d]' % (i - 1) if isinstance(sides, list) else "'sides'"
            _keys(one, ('left', 'right', 'both', 'from', 'to', 'ease'), w)
            named = {}
            for side in ('left', 'right'):
                strips = named[side] = one.get(side, one.get('both', base[side]))
                if not isinstance(strips, list):
                    raise ValueError("course: %s.%s must be a list of strips, outwards from the road's edge" % (w, side))
                rows.append([self._strip(st, '%s.%s[%d]' % (w, side, j)) for j, st in enumerate(strips)])
            if 'from' not in one and 'to' not in one:
                base = named
            spans.append((_num(one.get('from', -1e18), w + '.from'), _num(one.get('to', 1e18), w + '.to'),
                          _num(one.get('ease', 3.0), w + '.ease', 0.5, 100.0)))
            if spans[-1][0] >= spans[-1][1]:
                raise ValueError("course: %s.to must be beyond its 'from'" % w)
        widest = max([sum(st[0] for st in r) for r in rows] + [0.0])
        k = int(math.ceil(widest / DA)) + 3
        a = np.arange(k) * DA
        self._pk = np.zeros((len(rows), k), dtype=np.int64)
        prof = np.zeros((len(rows), k, 4))                    # level, amplitude of long and of short waves, water level
        self._fw, self._pend = np.zeros(len(rows)), np.zeros(len(rows))
        land = self.kind_index(sp.get('ground', {}).get('kind', 'grass'), 'ground.kind')
        self._land_kind = land
        for r, strips in enumerate(rows):
            lev, kind, wat = np.zeros(k), np.full(k, land, dtype=np.int64), np.full(k, -1e9)
            short = np.full(k, self._amp[land, 1])
            a0, l0 = 0.0, 0.0
            for width, kd, rise, depth, level, amp in strips:
                t = np.clip((a - a0) / width, 0.0, 1.0)
                on = (a >= a0) & (a < a0 + width)
                lev = np.where(a >= a0, l0 + rise * t - depth * 4 * t * (1 - t), lev)
                kind[on] = kd
                short[on] = amp
                if level is not None:
                    wat[on] = l0 - level
                a0, l0 = a0 + width, l0 + rise
            lev = _smooth(lev, 3)
            prof[r, :, 0] = lev - lev[0]
            prof[r, :, 1], prof[r, :, 2] = _smooth(self._amp[kind, 0], 8), _smooth(short, 8)
            prof[r, :, 3] = wat
            self._pk[r], self._fw[r], self._pend[r] = kind, a0, prof[r, -1, 0]
        self._pk, self._pn, self._pmax = self._pk.ravel(), k, (k - 2) * DA
        step = np.zeros_like(prof)                           # each sample with the change to the next: one read gives both
        step[:, :-1, :3] = prof[:, 1:, :3] - prof[:, :-1, :3]
        self._pt = np.ascontiguousarray(np.concatenate([prof, step], axis=2).reshape(-1, 8))
        self._strip_water = bool((prof[:, :, 3] > -1e8).any())
        # which set holds where; where one gives way to the next their shapes pass into each other over `ease` metres
        sa = np.zeros(self._m, dtype=np.int64)
        for i, (a0, a1, _) in enumerate(spans):
            sa[(s >= a0) & (s < a1)] = i
        self._sa = sa * 2
        self._sw = None
        if (sa != sa[0]).any():
            w = np.stack([_smooth((sa == i).astype(np.float64), max(1, int(round(e / 4 / self._ds)))) for i, (_, _, e) in enumerate(spans)], axis=1)
            w = np.where(w < 1e-6, 0.0, w)
            w = w / w.sum(axis=1)[:, None]
            mixed = (w > 0.0).sum(axis=1) > 1
            self._sw, self._smix = np.ascontiguousarray(w), mixed | np.concatenate([mixed[1:], [False]])
        self._reach0 = float(self._al[:, 0].max() + widest)   # the made ground ends here at the latest; the apron follows

    def _index(self):
        """Grids that tell, for any point near the route, from which samples of the centre line to search for the
        nearest place: one for the nearest stretch, and up to three more where other stretches pass within reach as
        well (the other leg of a hairpin, a loop back). A stretch, for a cell, is a run of samples whose normals
        pass through it; each run leads to one nearest place."""
        g = self.spec.get('ground', {})
        self._blend = _num(g.get('blend', 8.0), 'ground.blend', 0.5, 200.0)
        self._reach = self._reach0 + 2.5 * self._blend + 2.0
        reach, ds, m = self._reach, self._ds, self._m
        x0, x1, y0, y1 = self._x.min() - reach, self._x.max() + reach, self._y.min() - reach, self._y.max() + reach
        cell = min(max(1.0, math.sqrt((x1 - x0) * (y1 - y0) / 4e6)), 4.0)
        nx, ny = int(math.ceil((x1 - x0) / cell)) + 1, int(math.ceil((y1 - y0) / cell)) + 1
        off = np.arange(-reach, reach + cell / 4, cell / 2)
        # at the outside of a bend the normals fan out: more of them there, so that no cell within reach is skipped
        rep = np.minimum(np.ceil(ds * (1.0 + np.abs(self._k) * reach) / (0.5 * cell)), 16.0).astype(np.int64)
        tot = int(rep.sum())
        qf = np.repeat(np.arange(m, dtype=np.float64), rep) + (np.arange(tot) - np.repeat(np.cumsum(rep) - rep, rep)) / np.repeat(rep, rep)
        a = self.at(self._s0 + np.minimum(qf, m - 1.0) * ds)
        hn = np.sqrt(a.tan[:, 0] * a.tan[:, 0] + a.tan[:, 1] * a.tan[:, 1])
        tx, ty = a.tan[:, 0] / hn, a.tan[:, 1] / hn
        ok = (a.curv[:, None] * off[None, :] < 0.95).ravel()    # beyond the centre of a bend a normal no longer leads to the nearest place
        px = (a.pos[:, 0, None] - off[None, :] * ty[:, None]).ravel()[ok]
        py = (a.pos[:, 1, None] + off[None, :] * tx[:, None]).ravel()[ok]
        num = np.repeat(np.minimum(np.floor(qf), m - 1.0), len(off))[ok]
        far = np.tile(np.abs(off), tot)[ok]
        ox, oy = np.meshgrid(off, off)                          # the two ends reach round: every cell within reach of an end point
        ox, oy = ox.ravel(), oy.ravel()
        od = np.sqrt(ox * ox + oy * oy)
        keep = od <= reach
        for e in (0, m - 1):
            px, py = np.concatenate([px, self._x[e] + ox[keep]]), np.concatenate([py, self._y[e] + oy[keep]])
            num = np.concatenate([num, np.full(int(keep.sum()), float(e))])
            far = np.concatenate([far, od[keep] + 1e-3])
        key = np.floor((py - y0) / cell).astype(np.int64) * nx + np.floor((px - x0) / cell).astype(np.int64)
        o = np.lexsort((num, key))
        key, num, far = key[o], num[o], far[o]
        new = np.ones(len(key), dtype=bool)
        new[1:] = (key[1:] != key[:-1]) | (num[1:] - num[:-1] > 12.0)   # 3 m of route with no normal through the cell: another stretch
        run = np.cumsum(new)
        o = np.lexsort((far, run))                              # the nearest sample of each run stands for it
        o = o[np.concatenate([[True], run[o][1:] != run[o][:-1]])]
        key, num, far = key[o], num[o], far[o]
        o = np.lexsort((far, key))                              # and the runs of each cell in order of nearness
        key, num = key[o], num[o]
        pos = np.arange(len(key))
        rank = pos - np.maximum.accumulate(np.where(np.concatenate([[True], key[1:] != key[:-1]]), pos, 0))
        grids = []
        for r in range(4):
            sel = rank == r
            if not sel.any():
                break
            grids.append(np.full(ny * nx, -1.0))
            grids[-1][key[sel]] = num[sel]
        self.crowded = int((rank == 4).sum())                   # cells within reach of more stretches than are blended
        self._gq2 = grids[1:] or None
        grid = grids[0].reshape(ny, nx)
        for _ in range(4):                                      # a hole the sweep left is filled from its neighbours
            hole = grid < 0
            if not hole.any():
                break
            best = np.full(grid.shape, -1.0)
            for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                sh = np.full(grid.shape, -1.0)
                ys, yd = (slice(dy, None), slice(0, ny - dy)) if dy >= 0 else (slice(0, ny + dy), slice(-dy, None))
                xs, xd = (slice(dx, None), slice(0, nx - dx)) if dx >= 0 else (slice(0, nx + dx), slice(-dx, None))
                sh[yd, xd] = grid[ys, xs]
                best = np.maximum(best, sh)
            grid = np.where(hole, best, grid)
        self._gq, self._gx0, self._gy0, self._ginv, self._gnx, self._gny = grid.ravel(), x0, y0, 1.0 / cell, nx, ny
        self._coarse = np.arange(0, self._m, max(1, int(round(2.0 / ds))))      # for points far from the route: samples two metres apart

    def _guess(self, x, y):
        """-> the sample to start from for each point (-1 where the route does not shape the ground), and its cell."""
        fx, fy = (x - self._gx0) * self._ginv, (y - self._gy0) * self._ginv
        ok = (fx >= 0.0) & (fx < self._gnx) & (fy >= 0.0) & (fy < self._gny)
        if ok.all():
            key = fy.astype(np.int64) * self._gnx + fx.astype(np.int64)
            return self._gq.take(key), key
        key = np.where(ok, fy.astype(np.int64) * self._gnx + fx.astype(np.int64), 0)
        return np.where(ok, self._gq.take(key), -1.0), key

    def _newton(self, x, y, q, turns):
        """Steps of Newton's method towards the nearest point of the centre line, from the places q (in samples):
        -> the place after the last step, the signed distance to the left at the place before it, how far that
        place is from being the foot (zero when settled), and the vector from it to the point."""
        cxy, last, top = self._cxy, self._m - 2, self._m - 1.0
        for it in range(turns):
            i = np.minimum(q.astype(np.int64), last)
            t = q - i
            c = cxy[i]
            t3 = 3.0 * t
            rx = x - (c[:, 0] + t * (c[:, 1] + t * (c[:, 2] + t * c[:, 3])))
            ry = y - (c[:, 4] + t * (c[:, 5] + t * (c[:, 6] + t * c[:, 7])))
            dx = c[:, 1] + t * (2.0 * c[:, 2] + t3 * c[:, 3])
            dy = c[:, 5] + t * (2.0 * c[:, 6] + t3 * c[:, 7])
            n2 = dx * dx + dy * dy
            f = rx * dx + ry * dy
            # near the centre of a bend the distance hardly changes along the line: the step is kept from running away
            qn = np.minimum(np.maximum(q + f / np.maximum(n2 - rx * (2.0 * c[:, 2] + 2.0 * t3 * c[:, 3]) - ry * (2.0 * c[:, 6] + 2.0 * t3 * c[:, 7]), 0.2 * n2), 0.0), top)
            if it < turns - 1:
                q = qn
        return qn, (ry * dx - rx * dy) / np.sqrt(n2), f, rx, ry

    def _foot(self, x, y, q):
        """The nearest point of the centre line, from a sample to start from: -> its place in samples (a fraction),
        the signed distance to the left, and whether the search has not settled (deep inside a bend, where the
        whole bend is about equally near)."""
        top = self._m - 1.0
        i = np.minimum(q.astype(np.int64), self._m - 2)
        c = self._cxy[i]
        rx, ry, dx, dy = x - c[:, 0], y - c[:, 4], c[:, 1], c[:, 5]     # the first step, from a whole sample, needs no powers
        n2 = dx * dx + dy * dy
        q = np.minimum(np.maximum(i + (rx * dx + ry * dy) / np.maximum(n2 - 2.0 * (rx * c[:, 2] + ry * c[:, 6]), 0.2 * n2), 0.0), top)
        qn, d, f, rx, ry = self._newton(x, y, q, 3)
        loose = (np.abs(f) > 2e-4) & (qn > 0.0) & (qn < top)
        if loose.any():                                         # a few points need more steps (the choice is each point's own:
            ix = np.flatnonzero(loose)                          # the answer does not depend on what else was asked)
            qn[ix], d[ix], f[ix], rx[ix], ry[ix] = self._newton(x[ix], y[ix], qn[ix], 6)
            loose = (np.abs(f) > 2e-4) & (qn > 0.0) & (qn < top)
        odd = (qn <= 0.0) | (qn >= top) | loose                 # past an end, or still not settled:
        if odd.any():                                           # the whole distance counts, on the side the point lies
            d = np.where(odd, np.copysign(np.sqrt(rx * rx + ry * ry), d), d)
        return qn, d, loose

    def _land(self):
        """The base of the land on a coarse grid: it passes under the route, may rise to one side, and says how near the route is."""
        g = self.spec.get('ground', {})
        far = self._far = _num(g.get('far', 400.0), 'ground.far', 0.0, 20000.0)
        x0, x1, y0, y1 = self._x.min() - far, self._x.max() + far, self._y.min() - far, self._y.max() + far
        cell = min(max(4.0, max(x1 - x0, y1 - y0) / 256.0), 64.0)
        nx, ny = int(math.ceil((x1 - x0) / cell)) + 1, int(math.ceil((y1 - y0) / cell)) + 1
        gx, gy = np.meshgrid(x0 + np.arange(nx) * cell, y0 + np.arange(ny) * cell)
        gx, gy = gx.ravel(), gy.ravel()
        fall = g.get('fall', [0.0, 0.0])
        if not isinstance(fall, list) or len(fall) != 2:
            raise ValueError("course: ground.fall must be [gx, gy]: the rise of the land per metre towards +x and towards +y")
        fx, fy = _num(fall[0], 'ground.fall', -2.0, 2.0), _num(fall[1], 'ground.fall', -2.0, 2.0)
        cross = _num(g.get('cross', 0.0), 'ground.cross', -2.0, 2.0)
        ease = _num(g.get('ease', 20.0), 'ground.ease', 1.0, 2000.0)
        st = max(1, int(round(cell / 2 / self._ds)))
        ii = np.arange(0, self._m, st)
        px, py, pnx, pny = self._x[ii], self._y[ii], -self._ty[ii], self._tx[ii]
        res = self._z[ii] - (fx * px + fy * py)
        base, dist = np.zeros(gx.size), np.zeros(gx.size)
        per = max(1, int(3e6 / len(ii)))
        for a in range(0, gx.size, per):
            dx, dy = gx[a:a + per, None] - px[None, :], gy[a:a + per, None] - py[None, :]
            r2 = dx * dx + dy * dy
            w = r2 + 4.0
            w = 1.0 / (w * np.sqrt(w))
            t = dx * pnx + dy * pny
            val = res + cross * t / np.sqrt(1.0 + (t / 150.0) * (t / 150.0)) if cross else res + 0.0 * t
            base[a:a + per] = (w * val).sum(axis=1) / w.sum(axis=1)
            dist[a:a + per] = r2.min(axis=1)
        fade = dist / (dist + ease * ease)
        for i, f in enumerate(g.get('flat') or []):
            w = 'ground.flat[%d]' % i
            _keys(f, ('at', 's', 'd', 'radius'), w)
            cx, cy = self._place(f, w)
            rr = _num(f.get('radius', 30.0), w + '.radius', 1.0)
            hole = 1.0 - np.clip(((gx - cx) * (gx - cx) + (gy - cy) * (gy - cy)) / (rr * rr), 0.0, 1.0)
            fade = fade * (1.0 - hole * hole)
        if max(abs(x0), abs(x1), abs(y0), abs(y1)) > 40000.0:
            raise ValueError("course: the ground reaches %.0f km from the origin; keep the route and ground.far within 40 km of it"
                             % (max(abs(x0), abs(x1), abs(y0), abs(y1)) / 1000.0))
        self._bx0, self._by0, self._binv, self._bnx, self._bny = x0, y0, 1.0 / cell, nx, ny
        self._fall = (fx, fy)
        self._bco = np.ascontiguousarray(np.concatenate([self._quad(base.reshape(ny, nx)), self._quad(fade.reshape(ny, nx))], axis=1))
        lk = self._land_kind
        self._land_amp = (float(self._amp[lk, 0]), float(self._amp[lk, 1]))
        rough = g.get('rough')
        if rough is not None:
            if rough not in ISO:
                raise ValueError("course: ground.rough is %r; it is a class A to H of ISO 8608" % (rough,))
            f = math.sqrt(ISO[rough] / ISO['A'])
            # (the short waves keep the kind's own share, also where the kind itself was set to no roughness at all)
            self._land_amp = (f, f * (self._land_amp[1] / self._land_amp[0] if self._land_amp[0] > 0 else self._ratio[lk]))
        w = self.spec.get('water', {})
        _keys(w, ('level',), "'water'")
        self._sea = _num(w['level'], 'water.level') if 'level' in w else None
        self._wetness = _num(self.spec.get('wet', 0.0), "'wet'", 0.0, 1.0)

    @staticmethod
    def _quad(v):
        """A grid of values -> for every node the nine coefficients of the smooth surface around it (quadratic B-spline)."""
        p = np.pad(v, 1, mode='edge')
        rows = []
        for j in (0, 1, 2):                                 # along x first: value, slope and bend of each of three rows
            a, b, c = p[j:j + v.shape[0], :-2], p[j:j + v.shape[0], 1:-1], p[j:j + v.shape[0], 2:]
            rows.append((0.125 * (a + c) + 0.75 * b, 0.5 * (c - a), 0.5 * (a + c) - b))
        out = []
        for k in ((lambda a, b, c: 0.125 * (a + c) + 0.75 * b), (lambda a, b, c: 0.5 * (c - a)), (lambda a, b, c: 0.5 * (a + c) - b)):
            for n in (0, 1, 2):
                out.append(k(rows[0][n], rows[1][n], rows[2][n]).ravel())
        return np.stack(out, axis=1)

    def _base(self, x, y):
        """The base of the land and the share of the hills at the points (smooth everywhere)."""
        u = np.minimum(np.maximum((x - self._bx0) * self._binv, 0.0), self._bnx - 1.0)
        v = np.minimum(np.maximum((y - self._by0) * self._binv, 0.0), self._bny - 1.0)
        i, j = np.rint(u), np.rint(v)
        u -= i
        v -= j
        c = self._bco[j.astype(np.int64) * self._bnx + i.astype(np.int64)]
        base = (c[:, 0] + u * (c[:, 1] + u * c[:, 2])) + v * ((c[:, 3] + u * (c[:, 4] + u * c[:, 5])) + v * (c[:, 6] + u * (c[:, 7] + u * c[:, 8])))
        fade = (c[:, 9] + u * (c[:, 10] + u * c[:, 11])) + v * ((c[:, 12] + u * (c[:, 13] + u * c[:, 14])) + v * (c[:, 15] + u * (c[:, 16] + u * c[:, 17])))
        if self._fall[0] or self._fall[1]:
            base = base + self._fall[0] * x + self._fall[1] * y
        return base, fade

    def _place(self, f, where):
        """World x, y of something given by 'at': [x, y] or by 's' and 'd'."""
        if 'at' in f:
            if not isinstance(f['at'], list) or len(f['at']) < 2:
                raise ValueError("course: %s.at must be [x, y]" % where)
            return _num(f['at'][0], where + '.at'), _num(f['at'][1], where + '.at')
        if 's' not in f:
            raise ValueError("course: %s needs a place: 's' (metres along the route) and 'd', or 'at': [x, y]" % where)
        p = self._beside(np.array(_num(f['s'], where + '.s')), np.array(_num(f.get('d', 0.0), where + '.d')))
        return float(p[0]), float(p[1])

    def _feats(self):
        """Single features: each becomes one or more small shapes in (s, d), a round hollow in the world, or an edge
        that breaks up over a stretch; each is listed with its outline, polygons in (s, d), for whoever dresses it."""
        self._shapes, self._hollows, self._listed, self._bites, self._fruts = [], [], [], [], []
        self._own = False
        self._rutlines = []                                  # where each rut runs: s, its middle d, half its width (see ruts())
        span = []                                            # for each small shape: the stretch of the route it can touch
        mark = np.zeros(self._m, dtype=bool)
        for i, f in enumerate(self.spec.get('features') or []):
            w = 'features[%d]' % i
            _keys(f, ('kind', 's', 'd', 'to', 'at', 'size', 'rise', 'depth', 'edge', 'turn', 'surface', 'water', 'gauge', 'track', 'name',
                      'rough', 'rim', 'floor', 'side', 'ease', 'line', 'width'), w)
            word = f.get('kind')
            if word not in FEATURES:
                raise ValueError("course: %s.kind is %r; known features: %s" % (w, word, ', '.join(FEATURES)))
            shape, la, lb, rise, edge = FEATURES[word]
            for key, shapes in FEATURE_KEYS:
                if key in f and shape not in shapes:
                    raise ValueError("course: %s.%s: a feature of kind %r reads no '%s' (it would change nothing); that key belongs to %s"
                                     % (w, key, word, key, ', '.join(k for k, v in FEATURES.items() if v[0] in shapes)))
            varied = shape == 'ruts' and ('water' in f or 'width' in f or isinstance(f.get('depth'), list))
            line = None
            if 'line' in f:                                  # the edge as it was measured or made elsewhere: [[s, metres eaten], ...]
                line = f['line']
                if (not isinstance(line, list) or len(line) < 2 or any(not isinstance(p, list) or len(p) != 2 for p in line)
                        or any(q[0] <= p[0] for p, q in zip(line, line[1:]))):
                    raise ValueError("course: %s.line must be [[s, metres eaten from the edge], ...] with s increasing" % w)
                line = [(_num(p[0], w + '.line'), _num(p[1], w + '.line', 0.0, 50.0)) for p in line]
                if max(v for _, v in line) <= 0.0 or 's' in f or 'to' in f or 'size' in f:
                    raise ValueError("course: %s.line says where the edge is eaten and how far: it must eat somewhere, and 's', 'to' and "
                                     "'size' are then left out" % w)
            s0 = _num(f['s'], w + '.s') if 's' in f else line[0][0] if line else None
            d0 = _num(f.get('d', 0.0), w + '.d')
            if 'size' in f:
                sz = f['size'] if isinstance(f['size'], list) else [f['size'], f['size']]
                if len(sz) != 2:
                    raise ValueError("course: %s.size must be [along, across] in metres" % w)
                la, lb = _num(sz[0], w + '.size', 0.01, 5000.0), _num(sz[1], w + '.size', 0.01, 5000.0)
            if 'rise' in f:
                rise = _num(f['rise'], w + '.rise', -50.0, 50.0)
            if 'depth' in f and not varied:
                rise = -_num(f['depth'], w + '.depth', -50.0, 50.0)
            edge = _num(f.get('edge', edge), w + '.edge', 0.0, 50.0)
            turn = _num(f.get('turn', 25.0 if word == 'root' else 0.0), w + '.turn', -180.0, 180.0) * math.pi / 180.0
            cs, sn = (float(v) for v in _cs(turn))           # (our own cosine: a library's differs in the last bit between machines)
            surf = self.kind_index(f['surface'], w + '.surface') if 'surface' in f else (
                self.kind_index('patch') if word == 'patch' else self.kind_index('metal') if word == 'cover' else -1)
            water = _num(f['water'], w + '.water', 0.0, 50.0) if 'water' in f else (0.15 if word == 'ford' else None)
            own = None                                       # its own short waves, where it says how rough it is itself
            if 'rough' in f or word == 'cover':              # (an iron lid is flat)
                g = f.get('rough', 0)
                if g != 0 and g not in ISO:
                    raise ValueError("course: %s.rough is %r; it is a class A to H of ISO 8608, or 0 for none" % (w, g))
                own = math.sqrt(ISO[g] / ISO['A']) if g != 0 else 0.0
            ex = dict(own=own)
            if word == 'pothole' and ('rim' in f or 'floor' in f):      # a flat broken floor inside a rim that is not round
                rim = _num(f.get('rim', 0.25), w + '.rim', 0.0, 0.6)
                r = 2.0 * _rand(self.seed, 10, 300 + i) - 1.0
                tot = float(np.sqrt(r[:5] * r[:5] + r[5:] * r[5:]).sum()) + 1e-9
                shape, ex = 'pit', dict(own=own, floor=_num(f.get('floor', 0.6), w + '.floor', 0.0, 0.95),
                                        lobes=[(float(r[k]) * rim / tot, float(r[5 + k]) * rim / tot) for k in range(5)])
            entry = dict(f, kind=word, size=[la, lb], rise=rise)
            first = len(self._shapes)
            if shape == 'hollow':
                cx, cy = self._place(f, w)
                if s0 is not None:                           # it lies along the route where it is placed by s
                    tan = self.at(s0).tan
                    hn = math.sqrt(float(tan[0]) * float(tan[0]) + float(tan[1]) * float(tan[1]))
                    cs, sn = cs * float(tan[0]) / hn - sn * float(tan[1]) / hn, sn * float(tan[0]) / hn + cs * float(tan[1]) / hn
                self._hollows.append(dict(x=cx, y=cy, la=la, lb=lb, c=cs, sn=sn, w=w, owner=entry,
                                          rise=rise, water=water, level=None, surface=surf, entry=entry))
                entry['at'] = [cx, cy]
            else:
                if s0 is None:
                    raise ValueError("course: %s needs 's' (metres along the route)" % w)
                width = 2.0 * float(np.interp(s0, self._s, self._al[:, 0]))
                if shape == 'bite':                          # the road's edge breaks up from s to `to`: see _relief
                    to = line[-1][0] if line else _num(f.get('to', s0 + 20.0), w + '.to')
                    side = f.get('side', 'both')
                    if to <= s0 or side not in ('left', 'right', 'both'):
                        raise ValueError("course: %s runs from 's' to a 'to' beyond it, on side 'left', 'right' or 'both'" % w)
                    if line:
                        lb = max(v for _, v in line)
                    self._bites.append(dict(s0=s0, s1=to, signs=[v for v, k in ((1.0, 'left'), (-1.0, 'right')) if side in (k, 'both')],
                                            bite=lb, depth=-rise, wall=max(edge, 0.01), salt=400 + i, entry=entry, line=line,
                                            ease=_num(f.get('ease', 2.0), w + '.ease', 0.1, 100.0)))
                    entry['size'] = [to - s0, lb]
                    lo, hi = 1e18, -1e18
                elif shape == 'ruts':
                    to = _num(f.get('to', s0 + 30.0), w + '.to')
                    if to <= s0:
                        raise ValueError("course: %s runs from %g to %g; 'to' must be beyond 's'" % (w, s0, to))
                    track = _num(f.get('track', 1.5), w + '.track', 0.2, 20.0)
                    entry['size'] = [to - s0, lb]
                    if varied:                               # depth or width change along it, or water stands in it: a rut pair of
                        self._fruts.append(dict(             # the table (see _relief), which knows both
                            w=w, entry=entry, e={'from': s0, 'to': to, 'ease': max(edge, 0.2), 'depth': f.get('depth', -rise),
                                                 'width': f.get('width', lb), 'uneven': 0.0, 'wander': 0.0, 'water': f.get('water', 0.0),
                                                 'ruts': [d0 + 0.5 * track, d0 - 0.5 * track]}))
                        lo, hi = 1e18, -1e18
                    else:
                        for side in (-0.5, 0.5):             # a rut is a long ridge turned upside down, lying along the route
                            self._shapes.append(('ridge', 0.5 * (s0 + to), d0 + side * track, 0.5 * lb, 0.5 * (to - s0), 0.0, 1.0, rise, max(edge, 0.2), surf, None))
                            self._rutlines.append((np.array([s0, to]), np.full(2, d0 + side * track), np.full(2, 0.5 * lb)))
                        lo, hi = s0, to
                elif shape == 'rails':
                    gauge = _num(f.get('gauge', 1.435), w + '.gauge', 0.2, 5.0)
                    entry['size'] = [la, lb or width]
                    for side in (-0.5, 0.5):                 # each rail: a head that stands a little proud and a groove beside it
                        for da, half, r in ((side * gauge, 0.5 * la, rise), (side * gauge - math.copysign(0.065, side), 0.03, -0.04)):
                            self._shapes.append(('ridge', s0 + da * cs, d0 + da * sn, half, 0.5 * (lb or width) + 1.0, cs, sn, r, edge,
                                                 self.kind_index('metal') if r > 0 else -1, None))
                    lo, hi = s0 - gauge - 0.5 * (lb or width) - 2, s0 + gauge + 0.5 * (lb or width) + 2
                else:
                    lb = lb or width
                    entry['size'] = [la, lb]
                    self._shapes.append((shape, s0, d0, 0.5 * la, 0.5 * lb, cs, sn, rise, edge, surf, ex if (own is not None or shape == 'pit') else None))
                    self._own = self._own or own is not None
                    if water is not None:                    # water stands in it, as far as the ground round it lets it
                        cx, cy = self._place(f, w)
                        tan = self.at(s0).tan
                        hn = math.sqrt(float(tan[0]) * float(tan[0]) + float(tan[1]) * float(tan[1]))
                        grow = 1.5 if shape == 'box' else 1.7 if shape == 'pit' else 1.1
                        self._hollows.append(dict(x=cx, y=cy, la=la * grow, lb=lb * grow, c=cs * float(tan[0]) / hn - sn * float(tan[1]) / hn,
                                                  sn=sn * float(tan[0]) / hn + cs * float(tan[1]) / hn, rise=0.0, water=water, level=None,
                                                  surface=-1, entry=None, w=w, owner=entry))
                    ext = 0.5 * math.sqrt(la * la + lb * lb) * (1.6 if shape == 'pit' else 1.0) + edge
                    lo, hi = s0 - ext, s0 + ext
                mark[(self._s >= lo - 1) & (self._s <= hi + 1)] = True
                span += [(lo - 1.0, hi + 1.0)] * (len(self._shapes) - first)
                p = self._beside(np.array(s0), np.array(d0))
                entry['at'] = [float(p[0]), float(p[1])]
            entry['outline'] = [self._outline(sh) for sh in self._shapes[first:]]
            self._listed.append(entry)
        self._mark = mark if self._shapes else None
        self._span = (np.array([a for a, b in span]), np.array([b for a, b in span]))
        self._wet_any = False

    @staticmethod
    def _outline(sh):
        """The outline of one small shape as a polygon in (s, d): where its height or its kind ends."""
        shape, s0, d0, ha, hb, cs, sn, rise, edge, surf, ex = sh
        if shape in ('box', 'ridge'):
            u, v = np.array([-1.0, 1.0, 1.0, -1.0]), np.array([-1.0, -1.0, 1.0, 1.0])
        else:
            u, v = _cs(np.arange(48) * (2 * math.pi / 48))
            if shape == 'pit':                               # the rim wanders in and out with the direction
                ck, sk, wob = u, v, 0.0
                for a, b in ex['lobes']:
                    ck, sk = ck * u - sk * v, sk * u + ck * v
                    wob = wob + a * ck + b * sk
                u, v = u * (1.0 + wob), v * (1.0 + wob)
        return [[float(s0 + a * ha * cs - b * hb * sn), float(d0 + a * ha * sn + b * hb * cs)] for a, b in zip(u, v)]

    def _relief(self):
        """Relief by wavelength, ripples, ruts along the route and edges that break up: all are functions of s
        with a simple shape across, so they are worked out once, every few centimetres along s, and kept as cubic
        pieces (value and slope continuous); a query reads one row of the table and weighs its columns by d."""
        ents = self.spec.get('relief') or []
        self._rterms, self._rbands = [], []
        if not isinstance(ents, list):
            raise ValueError("course: 'relief' must be a list of bands of waves, ruts and gains")
        self._rruts = []
        if not ents and not self._bites and not self._fruts:
            return
        shortest = [0.5] if self._bites else [2.0]
        for i, e in enumerate(ents):
            w = 'relief[%d]' % i
            _keys(e, RELIEF, w)
            if sum(k in e for k in ('waves', 'ruts', 'gain')) != 1:
                raise ValueError("course: %s must be one of 'waves': [shortest, longest] with 'rms', 'ruts' with 'depth', or 'gain'" % w)
            if 'waves' in e:
                wv = e['waves']
                if not isinstance(wv, list) or len(wv) != 2 or _num(wv[0], w + '.waves', 0.02, 5000.0) > _num(wv[1], w + '.waves', 0.02, 5000.0):
                    raise ValueError("course: %s.waves must be [shortest, longest] wavelength in metres" % w)
                shortest.append(float(wv[0]))
        dr = min(max(min(shortest) / 12.0, 0.005), 0.1)
        n = int(math.ceil((self._s[-1] - self._s[0]) / dr)) + 2
        sg = self._s[0] + np.arange(n) * dr

        def stretch(e, w, ease=10.0):                        # 1 inside from..to, 0 outside, with eased ends -> or None for the whole route
            if 'from' not in e and 'to' not in e:
                return None
            ez = _num(e.get('ease', ease), w + '.ease', 0.05, 1000.0)
            f = np.ones(n)
            if 'from' in e:
                f = f * _step((sg - _num(e['from'], w + '.from')) / ez)
            if 'to' in e:
                f = f * _step((_num(e['to'], w + '.to') - sg) / ez)
            return f
        gain = np.ones(n)
        for i, e in enumerate(ents):                         # rougher and quieter parts: they scale the bands of the whole route
            if 'gain' in e:
                f = stretch(e, 'relief[%d]' % i)
                gain = gain * (1.0 + (_num(e['gain'], 'relief[%d].gain' % i, 0.0, 20.0) - 1.0) * (1.0 if f is None else f))
        cols = []

        def along(v, w, lo, hi):                             # a number, or [[s, value], ...]: one value for every row of the table
            if not isinstance(v, list):
                return None, _num(v, w, lo, hi)
            if len(v) < 2 or any(not isinstance(p, list) or len(p) != 2 for p in v) or any(q[0] <= p[0] for p, q in zip(v, v[1:])):
                raise ValueError("course: %s must be a number or [[s, value], ...] with s increasing" % w)
            return np.interp(sg, [_num(p[0], w) for p in v], [_num(p[1], w, lo, hi) for p in v]), None

        def column(v, g=None):
            cols.append((v, _slope(v, dr) if g is None else g))
            return len(cols) - 1

        def band(l0, l1, rms, f, salt, slot=2):
            v, g = _waves(sg, l0, l1, self.seed, salt, slot)
            return column(rms * f * v, rms * (f * g + _slope(f, dr) * v))
        for i, e in enumerate(ents):
            w = 'relief[%d]' % i
            f = stretch(e, w)
            if 'waves' in e:
                l0, l1 = float(e['waves'][0]), float(e['waves'][1])
                rms = _num(e.get('rms', 0.001), w + '.rms', 0.0, 1.0)
                how = e.get('across', 'same')
                if how not in ('same', 'sides', 'edges'):
                    raise ValueError("course: %s.across is %r; it is 'same' (one wave across the width), 'sides' (left and right "
                                     "their own, blended at the centre) or 'edges' (only towards the two edges)" % (w, how))
                f = gain if f is None else f
                win = None
                if 'd' in e:
                    if not isinstance(e['d'], list) or len(e['d']) != 2:
                        raise ValueError("course: %s.d must be [from, to] in metres left of the centre line" % w)
                    win = (_num(e['d'][0], w + '.d'), _num(e['d'][1], w + '.d'), _num(e.get('soft', 0.3), w + '.soft', 0.01, 50.0))
                term = dict(how=how, l0=l0, l1=l1, win=win, a=band(l0, l1, rms, f, 500 + 2 * i, 2 if how == 'same' else 1))
                if how != 'same':
                    term['b'] = band(l0, l1, rms, f, 501 + 2 * i, 3)
                term['blend'] = _num(e.get('blend', 1.0), w + '.blend', 0.05, 100.0)
                term['reach'] = _num(e.get('reach', 0.6), w + '.reach', 0.05, 100.0)
                self._rterms.append(term)
                self._rbands.append(dict(waves=[l0, l1], rms=rms, across=how, term=len(self._rterms) - 1, **{k: e[k] for k in ('from', 'to', 'd') if k in e}))
        for i, (e, w, f, entry) in enumerate([(e, 'relief[%d]' % i, None, None) for i, e in enumerate(ents)] + [(r['e'], r['w'], 0, r['entry']) for r in self._fruts]):
            if 'ruts' in e and 'waves' not in e and 'gain' not in e:
                f = stretch(e, w) if f is None else stretch(e, w, 1.0)
                off = e['ruts']
                if isinstance(off, list):
                    off = [_num(v, w + '.ruts') for v in off]
                else:
                    off = [0.5 * _num(off, w + '.ruts', 0.1, 100.0), -0.5 * _num(off, w + '.ruts', 0.1, 100.0)]
                dv, depth = along(e.get('depth', 0.01), w + '.depth', 0.0, 1.0)
                wv, wide = along(e.get('width', 0.7), w + '.width', 0.05, 20.0)
                un, wd = _num(e.get('uneven', 0.3), w + '.uneven', 0.0, 1.0), _num(e.get('wander', 0.08), w + '.wander', 0.0, 5.0)
                salt = 500 + 2 * i if entry is None else 700 + 2 * i
                u = _waves(sg, 12.0, 60.0, self.seed, salt)[0]
                v = _waves(sg, 20.0, 80.0, self.seed, salt + 1)[0]
                deep = (depth if dv is None else dv) * (1.0 + un * u / np.sqrt(1.0 + u * u)) * (1.0 if f is None else f)      # deeper here, shallower there, never a ridge
                term = dict(how='ruts', off=off, half=None if wide is None else 0.5 * wide, hc=None if wv is None else column(0.5 * wv),
                            a=column(deep), b=column(wd * v / np.sqrt(1.0 + v * v)), water=None)
                if e.get('water'):                           # water stands in them where the route is level; from 0.4 % it has run off
                    still = _step(1.0 - np.abs(np.interp(sg, self._s, self._g)) / 0.004)
                    term['water'] = column(_num(e['water'], w + '.water', 0.0, 1.0) * still * (1.0 if f is None else f))
                self._rterms.append(term)
                # listed with the features: where each rut lies (its outline in s, d), and after _pools what water it holds
                a0, a1 = float(e.get('from', self._s[0])), float(e.get('to', self._s[-1]))
                ss = np.arange(max(a0, float(self._s[0])), min(a1, float(self._s[-1])) + 0.25, 0.5)
                mid, hf = np.interp(ss, sg, cols[term['b']][0]), (np.full(len(ss), term['half']) if wv is None else np.interp(ss, sg, cols[term['hc']][0]))
                outline = [[[float(p), float(q)] for p, q in zip(ss, o + mid + hf)] + [[float(p), float(q)] for p, q in zip(ss[::-1], (o + mid - hf)[::-1])]
                           for o in off]
                if entry is None:
                    at = self._beside(np.array(0.5 * (ss[0] + ss[-1])), np.array(0.5 * (off[0] + off[-1])))
                    entry = dict(e, kind='ruts', relief=i, s=float(ss[0]), to=float(ss[-1]), at=[float(at[0]), float(at[1])],
                                 size=[float(ss[-1] - ss[0]), 2.0 * float(hf.max())], rise=-float(np.interp(ss, sg, cols[term['a']][0]).max()))
                    self._listed.append(entry)
                entry['outline'] = outline
                self._rutlines += [(ss, o + mid, hf) for o in off] if len(ss) else []
                self._rruts.append(dict(w=w, entry=entry, asked=float(e.get('water') or 0.0), s=ss, mid=[o + mid for o in off]))
        for b in self._bites:                                # how far the edge is eaten at each s: 0 .. 1 of the widest bite
            f = _step((sg - b['s0']) / b['ease']) * _step((b['s1'] - sg) / b['ease'])
            if b['line']:                                    # as given: eaten so far at each s, counted in parts of the widest bite
                c = column(np.interp(sg, [p for p, _ in b['line']], [v for _, v in b['line']], left=0.0, right=0.0) / b['bite'])
            else:
                u = _waves(sg, 0.6, 4.0, self.seed, b['salt'])[0]
                c = column(f * _step(0.5 + 0.9 * u))
            # (a bite of the broken edge is as deep as it is wide; an edge given as a line drops by its depth wherever it is eaten)
            self._rterms.append(dict(how='bite', a=c, signs=b['signs'], bite=b['bite'], depth=b['depth'], wall=b['wall'],
                                     full=b['bite'] / b['wall'] if b['line'] else None))
            ss = np.arange(b['s0'], b['s1'] + 0.05, 0.1)
            eat = np.interp(ss, sg, cols[c][0]) * b['bite']
            half = np.interp(ss, self._s, self._al[:, 0])
            b['entry']['outline'] = [[[float(p), float(g * q)] for p, q in zip(ss, half - eat)] + [[float(p), float(g * q)] for p, q in zip(ss[::-1], half[::-1])]
                                     for g in b['signs']]
        nc = len(cols)
        v, g = np.stack([c[0] for c in cols], axis=1), np.stack([c[1] for c in cols], axis=1) * dr
        self._rt = np.ascontiguousarray(np.concatenate([v[:-1], g[:-1], 3 * (v[1:] - v[:-1]) - 2 * g[:-1] - g[1:],
                                                        2 * (v[:-1] - v[1:]) + g[:-1] + g[1:]], axis=1))
        self._r0, self._rinv, self._rnc, self._rn = float(sg[0]), 1.0 / dr, nc, n - 1

    def _relief_at(self, s, d, hw, cut=None, only=None, cross=None):
        """Metres that the relief of the description adds at (s, d), where the road is hw wide to either side
        (with cut: without the waves a mesh of that spacing cannot carry; only: one entry alone), and the level of
        the water that stands in ruts, counted from the surface without relief at the point (None: no rut holds
        any; cross: the road's tilt and crown there, for the level is flat across a rut and the fall across the
        road lets water out over the lower rim). The relief ends half a metre beyond the road's edge."""
        j = (s - self._r0) * self._rinv
        i = np.minimum(j.astype(np.int64), self._rn - 1)
        t = (j - i)[:, None]
        nc = self._rnc
        c = self._rt[i]
        v = c[:, :nc] + t * (c[:, nc:2 * nc] + t * (c[:, 2 * nc:3 * nc] + t * c[:, 3 * nc:]))
        out, wet = np.zeros(s.size), None
        terms = self._rterms if only is None else [self._rterms[only]]
        for m in [m for m in terms if 'l0' in m] + [m for m in terms if 'l0' not in m]:      # the waves first: ruts ask how they lie
            how = m['how']
            if how == 'ruts':
                deep, waves = v[:, m['a']], out.copy()
                half = m['half'] if m['hc'] is None else v[:, m['hc']]
                for off in m['off']:
                    u = (d - off - v[:, m['b']]) / half
                    p = np.maximum(1.0 - u * u, 0.0)
                    out -= deep * p * p
                    if m['water'] is not None and cross is not None:
                        wet = np.full(s.size, -1e9) if wet is None else wet
                        mid = off + v[:, m['b']]

                        def fall(x):                            # the made surface across the road, counted from the centre line
                            return cross[0] * x - cross[1] * (np.sqrt(x * x + CROWN_R * CROWN_R) - CROWN_R)
                        # as deep as asked over the rut's deepest line, but no higher than 2 mm under its lower rim, which the waves move
                        top = np.minimum(fall(mid) - deep + v[:, m['water']], np.minimum(fall(mid - half), fall(mid + half)) - 0.002 + waves)
                        # beyond the rim the level falls away, 2 mm in every centimetre: where the surface dips under the level
                        # at the rim the water laps a little over it and ends on the ground, not in a wall at the outline
                        over = np.maximum(np.abs(d - mid) - half, 0.0)
                        wet = np.where(v[:, m['water']] > 1e-5, np.maximum(wet, top - 0.2 * over - fall(d)), wet)
                continue
            if how == 'bite':
                eat = v[:, m['a']]
                deep = eat if m['full'] is None else np.minimum(eat * m['full'], 1.0)
                for g in m['signs']:
                    out -= m['depth'] * deep * _step((g * d - (hw - m['bite'] * eat)) / m['wall'])
                continue
            if how == 'same':
                one = v[:, m['a']]
            elif how == 'sides':
                one = v[:, m['b']] + _step(0.5 + d * (0.5 / m['blend'])) * (v[:, m['a']] - v[:, m['b']])
            else:
                one = (_step((d - (hw - m['reach'])) / m['reach']) * v[:, m['a']]
                       + _step((-d - (hw - m['reach'])) / m['reach']) * v[:, m['b']])
            if m['win'] is not None:
                d0, d1, soft = m['win']
                one = one * (_step((d - d0) / soft) * _step((d1 - d) / soft))
            if cut is not None:                                 # (a band is thinned as the mesh loses its shortest waves)
                one = one * np.minimum(np.maximum((m['l1'] - 1.5 * cut) / (m['l1'] - m['l0'] + 1e-9), 0.0), 1.0)
            out += one
        return out * _step(1.0 - (np.abs(d) - hw) * 2.0), wet

    def _pools(self):
        """Where water stands in a hollow: no higher than its rim lets it; and the outline of each hollow in (s, d)."""
        c, sn = _cs(np.arange(48) * (2 * math.pi / 48))
        dry = []                                                # the places that ask for water and cannot hold any
        for h in self._hollows:
            u, v = 0.5 * h['la'] * c, 0.5 * h['lb'] * sn
            ring = np.stack([h['x'] + u * h['c'] - v * h['sn'], h['y'] + u * h['sn'] + v * h['c']], axis=1)
            if h['water'] is not None:
                # the water finds the lowest place of the rim: the rim is walked in steps of 2 cm at most (48 points
                # miss a drain or a cut that crosses it), and the 48 points of the outline are among them
                n = 48 * min(max(int(math.ceil(math.pi * max(h['la'], h['lb']) / 0.02 / 48)), 1), 400)
                cn, snn = _cs(np.arange(n) * (2 * math.pi / n))
                un, vn = 0.5 * h['la'] * cn, 0.5 * h['lb'] * snn
                rim = np.stack([h['x'] + un * h['c'] - vn * h['sn'], h['y'] + un * h['sn'] + vn * h['c']], axis=1)
                floor = float(self.height(np.array([h['x'], h['y']])))
                h['level'] = min(floor + h['water'], float(self.height(rim).min()) - 0.002)
                if h['water'] > 0.0 and 'water' in h['owner'] and h['level'] - floor < 0.001:
                    brim = h['level'] + 0.002 - floor
                    dry.append('%s.water (the lowest place of its rim lies %.0f mm %s its middle)' % (h['w'], 1e3 * abs(brim), 'under' if brim < 0.0 else 'over'))
                h['owner']['level'], h['owner']['holds'] = h['level'], max(h['level'] - floor, 0.0)
            entry = h.pop('entry')
            if entry is not None:
                rs, rd = self.locate(ring)
                entry['outline'] = [[[float(a), float(b)] for a, b in zip(rs, rd)]]
        if dry:                                                 # all of them in one sentence: a description is repaired in one go
            raise ValueError("course: %s: no water can stand there: the ground falls away across it (a grade, a crown, a camber). Make it "
                             "deeper than that fall, put it where the ground is level, or leave 'water' out" % ', '.join(dry))
        self._wet_any = (self._sea is not None or self._strip_water or any(h['level'] is not None for h in self._hollows)
                         or any(m.get('water') is not None for m in self._rterms))
        for r in self._rruts:                                # the ruts: the deepest water along their lines, and how much of them is wet
            if r['asked'] > 0.0:
                deep = np.concatenate([self.water(self._beside(r['s'], mid)) for mid in r['mid']])
                r['entry']['holds'], r['entry']['wet_part'] = float(deep.max()), float((deep > 0.001).mean())
                if deep.max() < 0.001:
                    raise ValueError("course: %s.water: no water can stand in these ruts: where the route is level enough (under 0.4 %% "
                                     "along) the road falls further across one rut than the rut is deep, so it runs out over the lower "
                                     "rim. Make them deeper or narrower, or leave 'water' out" % r['w'])

    # -------------------------------------------------------------- the ground under points
    def _made(self, q, dn, full, jit):
        """What the route makes of the ground at points whose nearest place on it is q, dn to the left:
        -> metres beyond the road's edge, the width of the strips there, the made level, how much of the ground
        beside the road the route still holds inside a bend (None: all of it), the roughness of the made ground (long
        waves, short waves), and for full the kind and the level of water in the strips."""
        i = np.minimum(q.astype(np.int64), self._m - 2)
        t = q - i
        tb = self._tb[i]
        a = tb[:, 4:10] + t[:, None] * tb[:, 10:16]
        hw = a[:, 0]
        ad = np.abs(dn)
        out = ad - hw                                           # metres beyond the road's edge
        dm = np.copysign(np.minimum(ad, hw), dn)                # across the road, and no further than its edge
        z0 = (tb[:, 0] + t * (tb[:, 1] + t * (tb[:, 2] + t * tb[:, 3]))) + a[:, 1] * dm - a[:, 2] * (np.sqrt(dm * dm + CROWN_R * CROWN_R) - CROWN_R)
        row = self._sa[i] + (dn < 0.0)
        u = np.minimum(np.maximum(out, 0.0), self._pmax) * (1.0 / DA)
        k = u.astype(np.int64)
        u -= k
        k += row * self._pn
        p = self._pt[k]
        lev, short, fw = p[:, 0] + u * p[:, 4], p[:, 2] + u * p[:, 6], self._fw[row]
        if self._sw is not None:                                # one set of strips gives way to another somewhere
            mx = np.flatnonzero(self._smix[i])
            if mx.size:
                lev[mx], short[mx], fw[mx] = self._mixed(i[mx], t[mx], u[mx], k[mx] - row[mx] * self._pn, dn[mx] < 0.0)
        z = z0 + lev
        fade = None
        kd = a[:, 5] * dn                                       # 1 at the centre of a bend, where the whole bend is equally near:
        if kd.max() > 0.3:                                      # well before it the route lets go of the ground beside it
            e = np.minimum(np.maximum((0.75 - kd) / np.maximum(0.75 - np.maximum(np.abs(a[:, 5]) * hw, 0.3), 0.05), 0.0), 1.0)
            fade = np.where(out > 0.0, e * e * (3.0 - 2.0 * e), 1.0)
        e = np.minimum(np.maximum(out, 0.0) * (1.0 / 0.3), 1.0)  # the road's short waves pass into the strip's over 0.3 m
        al, ash = a[:, 3], a[:, 4] + e * (short - a[:, 4])
        if self._across_amp:                                    # a band across the road is as rough as its kind: its waves come
            s = self._s0 + q * self._ds                         # in over 0.1 m at its sides and over 0.3 m at its ends
            for lo, hi, a0, a1, bl, bs in self._across_amp:
                wb = _step((dn - lo) * 10.0 + 0.5) * _step((hi - dn) * 10.0 + 0.5) * _step((s - a0) * (1.0 / 0.3) + 0.5) * _step((a1 - s) * (1.0 / 0.3) + 0.5)
                # its long waves come in over a metre from its sides and two from its ends: the band lies on the road's own
                # body, and a narrow one (a row of setts, a painted line's width) only feels different, it does not heave
                wg = _step(dn - lo) * _step(hi - dn) * _step((s - a0) * 0.5) * _step((a1 - s) * 0.5)
                al, ash = al + wg * (bl - al), ash + wb * (bs - ash)
        if not full:
            return out, fw, z, fade, al, ash, None, None
        s = self._s0 + q * self._ds
        on = out <= 0.0
        kind = np.where(on, self._kk[np.searchsorted(self._kb, s if jit is None else s + self._soft[i] * jit, 'right')],
                        np.where(out < fw, self._pk[k], self._land_kind))
        for lo, hi, a0, a1, kd in self._across:
            kind = np.where(on & (dn >= lo) & (dn <= hi) & (s >= a0) & (s < a1), kd, kind)
        wl = np.where((out > 0.0) & (out < fw) & (p[:, 3] > -1e8), z0 + p[:, 3], -1e9)
        return out, fw, z, fade, al, ash, kind, wl

    def _mixed(self, i, t, u, k, right):
        """Where one set of strips gives way to the next: the level, the short waves and the width of the strips as
        the weighted mean of the sets that meet there (so a ditch closes and a bank rises over some metres)."""
        lev, short, fw = np.zeros(i.size), np.zeros(i.size), np.zeros(i.size)
        for r in range(self._sw.shape[1]):
            w = self._sw[i, r] + t * (self._sw[i + 1, r] - self._sw[i, r])
            if not w.any():
                continue
            row = 2 * r + right
            p = self._pt[k + row * self._pn]
            lev += w * (p[:, 0] + u * p[:, 4])
            short += w * (p[:, 2] + u * p[:, 6])
            fw += w * self._fw[row]
        return lev, short, fw

    def _claim(self, q, dn, out, fw):
        """How firmly a stretch of the route holds the ground at points beside it when the road or the strips of
        another stretch reach there too (two legs of a hairpin whose ditches overlap): without end on its road,
        falling to nothing at the outer edge of its strips and, inside a bend, where it begins to let go of the
        ground beside it. The stretches share such ground by these weights; they are squared, so the join has no
        crease, and the result does not depend on which stretch the search found first."""
        i = np.minimum(q.astype(np.int64), self._m - 2)
        t = q - i
        tb = self._tb[i]
        hw, cv = tb[:, 4] + t * tb[:, 10], tb[:, 9] + t * tb[:, 15]
        room = np.maximum(0.75 - np.maximum(np.abs(cv) * hw, 0.3), 0.05)        # (as _made lets go: from 0.75 - room on)
        hold = np.minimum(np.maximum((0.75 - room - cv * dn) / (0.6 * room), 0.0), 1.0)
        m = np.maximum(fw - out, 0.0) / np.maximum(out, 1e-9) * hold
        return np.where(out <= 0.0, 1e30, m * m)

    def _weigh(self, out, fw, z, fade, land):
        """The weight with which the made ground replaces the land: 1 on the road and its strips, falling to 0 over
        the apron, which is wider where the made level and the land lie further apart (a cutting, a fill)."""
        w = 1.0 - (out - fw) / np.minimum(self._blend + 1.5 * np.abs(z - land), 2.5 * self._blend)
        w = np.minimum(np.maximum(w, 0.0), 1.0)
        w = w * w * (3.0 - 2.0 * w)
        return w if fade is None else w * fade

    def _ground(self, x, y, mode, cut=None):
        """One chunk of points. mode 0: the made level (no roughness, no single features); 1: the height; 2: height,
        kind, level of standing water, s, d; 3: kind, s, d without any height (a course with no water).
        cut (metres, one per point): the height without the waves shorter than that, for a mesh that cannot carry them.
        -> h, kind, water level, s, d (None for what the mode leaves out)."""
        n = x.size
        keep = None
        if cut is not None:                                     # an octave is whole where its cells are `cut` wide, gone at half of that
            keep = np.minimum(np.maximum(self._cells / (0.5 * cut[None, :]) - 1.0, 0.0), 1.0)
        full, lev = mode >= 2, mode != 3
        rut = None                                              # the level of the water in ruts, where there is any
        la, ls = self._land_amp
        rough = self._noise(x, y, 3, None) if mode in (1, 2) else None      # the nine octaves of the roughness
        jit = None
        if full and self._soft is not None:                     # a soft border between two kinds wanders with two of them
            j = rough[3:6] if rough is not None else self._noise(x, y, 6, 9)
            jit = j[0] + 0.5 * j[2]
        q0, key = self._guess(x, y)
        near = q0 >= 0.0
        some = bool(near.any())
        every = some and bool(near.all())
        if some:
            ix = None if every else np.flatnonzero(near)
            xn, yn, q0n = (x, y, q0) if every else (x[ix], y[ix], q0[ix])
            jn = jit if every or jit is None else jit[ix]
            q, dn, _ = self._foot(xn, yn, q0n)
            out, fw, z, fade, alm, asm, kn, wn = self._made(q, dn, full, jn)
        land = None
        if lev and not (every and fade is None and not (out > fw).any()):
            base, share = self._base(x, y)                      # (the land is not asked where every point lies on the road or its strips)
            land = base + share * _fold(self._noise(x, y, 0, 3) if keep is None else self._noise(x, y, 0, 3) * keep[:3], self._wh)
        h, al, ash = land, None, None
        kind = s = d = wl = None
        if full:
            kind, s, d = np.full(n, self._land_kind, dtype=np.int64), np.full(n, np.nan), np.full(n, np.nan)
            wl = np.full(n, -1e9 if self._sea is None else self._sea)
        if some:
            w, hn, aln, asn = None, z, alm, asm
            if land is not None:
                ln = land if every else land[ix]
                w = self._weigh(out, fw, z, fade, ln)
                hn = z + (1.0 - w) * (ln - z)
                aln, asn = alm + (1.0 - w) * (la - alm), asm + (1.0 - w) * (ls - asm)
            if self._gq2 is not None:                           # other stretches of the route pass near as well: all shape the ground
                cells = key if every else key[ix]
                up = np.flatnonzero((self._gq2[0].take(cells) >= 0.0) & (out > 0.0))
                if up.size:
                    xu, yu, cu, ju = xn[up], yn[up], cells[up], (None if jn is None else jn[up])
                    qu, du = q[up], dn[up]
                    if lev:                                     # strips of two stretches that overlap: see _claim
                        cp = self._claim(qu, du, out[up], fw[up])
                        co, ch, cal, cas = np.zeros(up.size), cp * hn[up], cp * aln[up], cp * asn[up]
                    if w is not None:
                        lu, wu = ln[up], w[up]
                        f = wu / (1.0 - wu + 1e-12)             # the stretch that is surest of its ground has the most say
                        fs, hs, als, ass = f.copy(), f * (hn[up] - lu), f * (aln[up] - la), f * (asn[up] - ls)
                    if full:
                        ku, wlu, rank = kn[up], wn[up], out[up] - fw[up]
                    seen = [qu.copy()]
                    for gq in self._gq2:
                        q2 = gq.take(cu)
                        sub = np.flatnonzero(q2 >= 0.0)
                        if not sub.size:
                            break
                        qb, db, dup = self._foot(xu[sub], yu[sub], q2[sub])
                        for prev in seen:                       # a search that has not settled, or has ended where another did,
                            dup = dup | (np.abs(qb - prev[sub]) < 2.0)      # is no stretch of its own: it gets no say
                        seen.append(np.full(up.size, -1e9))
                        seen[-1][sub] = qb
                        ob, fwb, zb, fdb, alb, asb, kb, wnb = self._made(qb, db, full, None if ju is None else ju[sub])
                        if w is not None:
                            lb = lu[sub]
                            wb = np.where(dup, 0.0, self._weigh(ob, fwb, zb, fdb, lb))
                            fb = wb / (1.0 - wb + 1e-12)
                            fs[sub] += fb
                            fb *= wb
                            hs[sub] += fb * (zb - lb)
                            als[sub] += fb * (alb - la)
                            ass[sub] += fb * (asb - ls)
                        if lev:
                            cb = np.where(dup, 0.0, self._claim(qb, db, ob, fwb))
                            co[sub] += cb
                            ch[sub] += cb * zb
                            cal[sub] += cb * alb
                            cas[sub] += cb * asb
                        if full:                                # the kind is that of the stretch the point lies deepest in
                            rb = np.where(dup, 1e9, ob - fwb)
                            better = rb < rank[sub]
                            ku[sub], rank[sub] = np.where(better, kb, ku[sub]), np.where(better, rb, rank[sub])
                            wlu[sub] = np.maximum(wlu[sub], np.where(dup, -1e9, wnb))
                        nearer = ~dup & (np.abs(db) < np.abs(du[sub]))
                        qu[sub], du[sub] = np.where(nearer, qb, qu[sub]), np.where(nearer, db, du[sub])
                    if w is not None:
                        mix = np.flatnonzero(wu < 1.0)          # (where the first stretch has made the ground outright it stays)
                        if mix.size:
                            fm, tg = fs[mix] + 1e-30, up[mix]
                            hn[tg], aln[tg], asn[tg] = lu[mix] + hs[mix] / fm, la + als[mix] / fm, ls + ass[mix] / fm
                    if lev:
                        both = np.flatnonzero(co > 0.0)         # another stretch's road or strips reach here: its claim and this one's
                        if both.size:
                            tot, tg = cp[both] + co[both], up[both]
                            hn[tg], aln[tg], asn[tg] = ch[both] / tot, cal[both] / tot, cas[both] / tot
                    q[up], dn[up] = qu, du
                    if full:
                        kn[up], wn[up] = ku, wlu
            sn = self._s0 + q * self._ds
            if mode and self._mark is not None:                 # the small shapes of single features
                hit = np.flatnonzero(self._mark[np.rint(q).astype(np.int64)])
                if hit.size:
                    dh, kd, own = self._shape_sum(sn[hit], dn[hit])
                    if lev:
                        hn[hit] += dh
                    if full:
                        kn[hit] = np.where(kd >= 0, kd, kn[hit])
                    if own is not None and rough is not None:   # a repair has its own short waves, not the old road's
                        asn[hit] += own[0] * (own[1] - asn[hit])
            if rough is not None and self._rt is not None:      # relief by wavelength, ripples, ruts, broken edges: on the road
                ii = np.minimum(q.astype(np.int64), self._m - 2)
                hw = self._al[ii, 0] + (q - ii) * (self._al[ii + 1, 0] - self._al[ii, 0])
                on = np.flatnonzero(np.abs(dn) - hw < 0.5)
                if on.size:
                    cn = None if cut is None else (cut if every else cut[ix])[on]
                    io, to = ii[on], (q - ii)[on]
                    cross = (self._al[io, 1] + to * (self._al[io + 1, 1] - self._al[io, 1]), self._al[io, 2] + to * (self._al[io + 1, 2] - self._al[io, 2])) if full else None
                    add, wet = self._relief_at(sn[on], dn[on], hw[on], cn, cross=cross)
                    if full and wet is not None:                # (its level is lifted with the road's long waves below)
                        rut = np.full(n, -1e9) if rut is None else rut
                        rut[on if every else ix[on]] = np.where(wet > -1e8, hn[on] + wet, -1e9)
                    hn[on] += add
            if every:
                h, al, ash = hn, aln, asn
                if full:
                    kind, s, d, wl = kn, sn, dn, np.maximum(wl, wn)
            else:
                if lev:
                    h[ix] = hn
                al, ash = np.full(n, la), np.full(n, ls)
                al[ix], ash[ix] = aln, asn
                if full:
                    kind[ix], s[ix], d[ix], wl[ix] = kn, sn, dn, np.maximum(wl[ix], wn)
        if rough is not None:
            if keep is not None:
                rough = rough * keep[3:]
            rl, rs = _fold(rough, self._wl), _fold(rough[LONG:], self._ws)
            h = h + (la * rl + ls * rs if al is None else al * rl + ash * rs)
            if rut is not None:                                 # keep the rut separate until the hollow has lowered its bed
                rut = np.where(rut > -1e8, rut + (la if al is None else al) * rl, -1e9)
        if mode:
            for hol in self._hollows:
                ex, ey = x - hol['x'], y - hol['y']
                ea, eb = (ex * hol['c'] + ey * hol['sn']) / (0.5 * hol['la']), (ey * hol['c'] - ex * hol['sn']) / (0.5 * hol['lb'])
                r2 = ea * ea + eb * eb
                m = r2 < 1.0
                if m.any():
                    if lev and hol['rise']:
                        delta = hol['rise'] * np.where(m, (1.0 - r2) * (1.0 - r2), 0.0)
                        h = h + delta
                        if rut is not None:
                            rut += delta                        # as for a pothole, the rut follows the surface it cuts
                    if full and hol['surface'] >= 0:
                        kind = np.where(m, hol['surface'], kind)
                    if full and hol['level'] is not None:
                        wl = np.where(m, np.maximum(wl, hol['level']), wl)
        if rut is not None:
            wl = np.maximum(wl, rut)
        return (h if lev else None), kind, wl, s, d             # (asked for the kind alone, a chunk gives no height, wherever its points lie)

    def _shape_sum(self, s, d):
        """The height that the small shapes add at (s, d), the kind they set (-1: none), and, where a shape has
        short waves of its own, how far they replace the road's there and what they are (else None)."""
        dh, kd = np.zeros(s.size), np.full(s.size, -1, dtype=np.int64)
        wm, sm = (np.zeros(s.size), np.zeros(s.size)) if self._own else (None, None)
        lo, hi = self._span
        s_all, d_all, order = s, d, np.argsort(s, kind='stable')
        ss = s[order]
        act = np.flatnonzero((lo <= ss[-1]) & (hi >= ss[0]))            # (hundreds of shapes on a route: each point meets a few,
        ia, ib = np.searchsorted(ss, lo[act], 'left'), np.searchsorted(ss, hi[act], 'right')       # and each shape only the points
        for k, a, b in zip(act.tolist(), ia.tolist(), ib.tolist()):                                 # of its own stretch, in the order given)
            if b <= a:
                continue
            shape, s0, d0, ha, hb, cs, sn, rise, edge, surf, ex = self._shapes[k]
            sel = None if b - a == s_all.size else order[a:b]
            s, d = (s_all, d_all) if sel is None else (s_all[sel], d_all[sel])
            ds, dd = s - s0, d - d0
            u, v = (ds * cs + dd * sn) / ha, (-ds * sn + dd * cs) / hb
            if shape == 'box':
                m = _step((1.0 - np.abs(u)) * ha / max(edge, 1e-3)) * _step((1.0 - np.abs(v)) * hb / max(edge, 1e-3))
            elif shape == 'bowl':
                m = np.minimum(np.maximum(1.0 - (u * u + v * v), 0.0), 1.0)
                m = m * m
            elif shape == 'disc':                               # a flat lid with a narrow wall round it
                m = _step((1.0 - np.sqrt(u * u + v * v)) * ha / max(edge, 1e-3))
            elif shape == 'pit':                                # a flat floor, a steep wall, a rim that wanders with the direction
                r = np.sqrt(u * u + v * v + 1e-12)
                c1, s1 = u / r, v / r
                ck, sk, wob = c1, s1, 0.0
                for a, b in ex['lobes']:                        # the direction's harmonics 2 to 6, by the addition theorems
                    ck, sk = ck * c1 - sk * s1, sk * c1 + ck * s1
                    wob = wob + a * ck + b * sk
                m = _step((1.0 - r / (1.0 + wob)) / (1.0 - ex['floor']))
            else:                                               # ridge: a rounded profile across its short side, fading at its ends
                m = np.minimum(np.maximum(1.0 - u * u, 0.0), 1.0)
                m = m * m * _step((1.0 - np.abs(v)) * hb / max(edge, 1e-3))
            if sel is None:
                dh += rise * m
                if surf >= 0:
                    kd = np.where(m > 0.5, surf, kd)
                if ex is not None and ex['own'] is not None:
                    sm = np.where(m > wm, ex['own'], sm)
                    wm = np.maximum(wm, m)
            else:
                dh[sel] += rise * m
                if surf >= 0:
                    kd[sel] = np.where(m > 0.5, surf, kd[sel])
                if ex is not None and ex['own'] is not None:
                    sm[sel] = np.where(m > wm[sel], ex['own'], sm[sel])
                    wm[sel] = np.maximum(wm[sel], m)
        return dh, kd, (None if wm is None else (wm, sm))

    def _run(self, xy, mode, cut=None):
        x, y, shape = _xy(xy)
        if cut is not None:
            cut = np.broadcast_to(np.asarray(cut, dtype=np.float64).ravel(), x.shape) if np.ndim(cut) else np.full(x.shape, float(cut))
            cut = np.maximum(cut, 1e-6)
        if x.size <= CHUNK:
            return self._ground(x, y, mode, cut) + (shape,)
        parts = [self._ground(x[a:a + CHUNK], y[a:a + CHUNK], mode, None if cut is None else cut[a:a + CHUNK]) for a in range(0, x.size, CHUNK)]
        return tuple(None if parts[0][k] is None else np.concatenate([p[k] for p in parts]) for k in range(5)) + (shape,)
    # -------------------------------------------------------------- the calls
    def at(self, s):
        """Position, tangent, left, up (unit vectors), curvature (1/m, positive to the left) and grade at arc length s.
        The position is on the level line: the made surface of the centre line without roughness and single features."""
        s = np.asarray(s, dtype=np.float64)
        q = np.clip((s.ravel() - self._s0) / self._ds, 0.0, self._m - 1.0)
        i = np.minimum(q.astype(np.int64), self._m - 2)
        t = q - i
        c, cz = self._cxy[i], self._cz[i]
        x = c[:, 0] + t * (c[:, 1] + t * (c[:, 2] + t * c[:, 3]))
        y = c[:, 4] + t * (c[:, 5] + t * (c[:, 6] + t * c[:, 7]))
        z = cz[:, 0] + t * (cz[:, 1] + t * (cz[:, 2] + t * cz[:, 3]))
        dx = c[:, 1] + t * (2 * c[:, 2] + 3 * t * c[:, 3])
        dy = c[:, 5] + t * (2 * c[:, 6] + 3 * t * c[:, 7])
        dz = cz[:, 1] + t * (2 * cz[:, 2] + 3 * t * cz[:, 3])
        n = np.sqrt(dx * dx + dy * dy)
        tx, ty, grade = dx / n, dy / n, dz / n
        tilt = self._al[i, 1] + t * (self._al[i + 1, 1] - self._al[i, 1])
        tan = np.stack([tx, ty, grade], axis=1) / np.sqrt(1 + grade * grade)[:, None]
        left = np.stack([-ty, tx, tilt], axis=1)
        left = left - (left * tan).sum(axis=1)[:, None] * tan
        left = left / np.sqrt((left * left).sum(axis=1))[:, None]
        up = np.cross(tan, left)
        # the curvature of the line itself (its pieces are cubics: within a piece it changes evenly, and where two
        # pieces meet it may step a little; the bends of the description, sampled, are in self._k)
        curv = (dx * (2 * c[:, 6] + 6 * t * c[:, 7]) - dy * (2 * c[:, 2] + 6 * t * c[:, 3])) / (n * n * n)
        sh = s.shape
        return At(np.stack([x, y, z], axis=1).reshape(sh + (3,)), tan.reshape(sh + (3,)), left.reshape(sh + (3,)), up.reshape(sh + (3,)),
                  curv.reshape(sh), grade.reshape(sh))

    def locate(self, xy):
        """-> s, d: arc length of the nearest point of the centre line and the signed distance to its left (any point, near or far)."""
        x, y, shape = _xy(xy)
        s, d = np.empty(x.size), np.empty(x.size)
        cx, cy = self._x[self._coarse], self._y[self._coarse]
        for a in range(0, x.size, 4 * CHUNK):
            xa, ya = x[a:a + 4 * CHUNK], y[a:a + 4 * CHUNK]
            q0, key = self._guess(xa, ya)
            far = np.flatnonzero(q0 < 0.0)
            q = q0.copy()
            per = max(1, int(2e6 / len(cx)))
            for b in range(0, far.size, per):                   # no grid out there: the nearest of the samples two metres apart
                f = far[b:b + per]
                q[f] = self._coarse[((xa[f, None] - cx[None, :]) ** 2 + (ya[f, None] - cy[None, :]) ** 2).argmin(axis=1)]
            q, dd, _ = self._foot(xa, ya, q)
            if self._gq2 is not None:
                for gq in self._gq2:                            # several stretches pass near: the nearest one counts
                    two = np.flatnonzero((q0 >= 0.0) & (gq.take(key) >= 0.0))
                    if not two.size:
                        break
                    qb, db, _ = self._foot(xa[two], ya[two], gq.take(key[two]))
                    nearer = np.abs(db) < np.abs(dd[two])
                    q[two], dd[two] = np.where(nearer, qb, q[two]), np.where(nearer, db, dd[two])
            s[a:a + 4 * CHUNK], d[a:a + 4 * CHUNK] = self._s0 + q * self._ds, dd
        return s.reshape(shape), d.reshape(shape)

    def height(self, xy, level=False, cut=None):
        """Metres: the ground under each point. level=True gives the made surface without roughness, relief and single
        features. cut (metres, a number or one per point) leaves out the waves shorter than that: what a mesh whose
        points lie cut / 2 apart can carry without breaking its shadows (the rest belongs in a detail map)."""
        r = self._run(xy, 0 if level else 1, None if level else cut)
        return r[0].reshape(r[5])

    def kind(self, xy):
        """The integer kind of surface under each point; names in C.kinds. `water` where more than a centimetre stands."""
        if not self._wet_any:
            r = self._run(xy, 3)
            return r[1].reshape(r[5])
        r = self._run(xy, 2)
        return np.where(r[2] - r[0] > 0.01, self.kinds.index('water'), r[1]).reshape(r[5])

    def water(self, xy):
        """Metres of standing water over each point (0 where none)."""
        r = self._run(xy, 2)
        return np.maximum(r[2] - r[0], 0.0).reshape(r[5])

    def grip(self, xy, wet=None):
        """A friction factor under each point: the kind's dry value, less where it is wet (wet: 0 dry .. 1 soaked) or under water."""
        return self.under(xy, wet).grip

    def under(self, xy, wet=None):
        """Height, kind, grip, water, s and d under each point in one pass (s and d are NaN far from the route)."""
        h, kind, wl, s, d, shape = self._run(xy, 2)
        water = np.maximum(wl - h, 0.0)
        wet = self._wetness if wet is None else float(wet)
        g = self._grip[kind]
        grip = g[:, 0] + np.maximum(wet, np.minimum(water * 200.0, 1.0)) * (g[:, 1] - g[:, 0])
        grip = grip * (1.0 - 0.5 * np.minimum(np.maximum((water - 0.005) * 100.0, 0.0), 1.0))    # deep enough to float on: half of what is left
        kind = np.where(water > 0.01, self.kinds.index('water'), kind)
        return Under(h.reshape(shape), kind.reshape(shape), grip.reshape(shape), water.reshape(shape), s.reshape(shape), d.reshape(shape))

    def normal(self, xy, step=0.05, cut=None):
        """Unit normals of the ground, from heights `step` metres either side (`step` may be an array, one per point);
        with cut, of the ground without the waves shorter than that (see height)."""
        x, y, shape = _xy(xy)
        step = np.broadcast_to(np.asarray(step, dtype=np.float64).ravel(), x.shape) if np.ndim(step) else np.full(x.shape, float(step))
        p = np.stack([np.concatenate([x + step, x - step, x, x]), np.concatenate([y, y, y + step, y - step])], axis=1)
        h = self.height(p, cut=None if cut is None else np.tile(np.broadcast_to(np.asarray(cut, dtype=np.float64).ravel(), x.shape), 4)).reshape(4, -1)
        nx, ny = (h[1] - h[0]) / (2 * step), (h[3] - h[2]) / (2 * step)
        n = np.stack([nx, ny, np.ones_like(nx)], axis=1)
        return (n / np.sqrt((n * n).sum(axis=1))[:, None]).reshape(shape + (3,))

    def offset(self, s, d, level=False):
        """World points d metres to the left of the centre line at s, on the ground (level=True: on the made surface)."""
        xy = self._beside(s, d)
        return np.concatenate([xy, self.height(xy, level)[..., None]], axis=-1)

    def _beside(self, s, d):
        s, d = np.broadcast_arrays(np.asarray(s, dtype=np.float64), np.asarray(d, dtype=np.float64))
        a = self.at(s)
        return a.pos[..., :2] + d[..., None] * np.stack([-a.tan[..., 1], a.tan[..., 0]], axis=-1) / np.sqrt(a.tan[..., 0] ** 2 + a.tan[..., 1] ** 2)[..., None]

    def profile(self, s0, s1, d=0.0, step=0.05, level=False):
        """-> s, z: the height along the line d metres left of the centre line from s0 to s1, every `step` metres."""
        s = s0 + np.arange(int(math.floor((s1 - s0) / step + 1e-9)) + 1) * step
        return s, self.offset(s, d, level)[:, 2]

    def runs(self, d=0.0, step=0.25, s0=0.0, s1=None):
        """The kinds of surface along the line d metres left of the centre line, as a list of (from, to, name) in
        metres along the route ("gravel from 412 to 440"): what a sound program or a simulation's log reads."""
        end = self.length if s1 is None else float(s1)
        if step <= 0 or end < s0:
            raise ValueError('course: runs() needs step > 0 and s1 >= s0')
        s = np.arange(s0, end, step)                        # the samples of [s0, end): the last run closes at the end itself
        s = s[s < end]
        if not s.size:
            return []
        k = self.kind(self._beside(s, d))
        cut = np.flatnonzero(k[1:] != k[:-1]) + 1
        a = np.concatenate([[0], cut])
        b = np.concatenate([cut, [len(s)]])
        return [(float(s[i]), float(s[j]) if j < len(s) else end, self.kinds[int(k[i])]) for i, j in zip(a, b)]

    def features(self, kind=None):
        """The single features with their places: the entries of the description, with 'at' [x, y], 'size', 'rise' and
        'outline' filled in: a list of polygons in (s, d), where the feature's height or kind ends, for whoever dresses it."""
        return [dict(f) for f in self._listed if kind is None or f['kind'] == kind]

    def ruts(self, s):
        """Where the ruts run at s (metres along the route, a number or an array): one (d, half) for every rut of the
        description, a feature's or the relief's: its middle line in metres left of the centre line and half its
        width, NaN where that rut does not run. For whoever draws wear or wet into them."""
        s = np.asarray(s, dtype=np.float64)
        out = []
        for a, mid, half in self._rutlines:
            there = (s >= a[0]) & (s <= a[-1])
            out.append((np.where(there, np.interp(s, a, mid), np.nan), np.where(there, np.interp(s, a, half), np.nan)))
        return out

    def relief_report(self, d=None, s0=0.0, s1=None, step=0.05, bands=None):
        """What rolls along the route meets this, measured on the ground itself along lines d metres left of the
        centre line (default: a quarter of the narrowest width to either side, where wheels run): a dict with, per
        line, the RMS of the change of height over 1 m and over 10 m (`over_1m`, `over_10m`), the RMS height in bands
        of wavelength (`bands`: [shortest, longest, [RMS per line]], everything together) and, for each band of waves
        the description asks for, what was asked and the RMS of that band by itself along each line, inside its own
        stretch (`asked`, with `found`). Heights count from the made level (grade, crown and banking taken off), metres."""
        s1 = self.length if s1 is None else float(s1)
        if d is None:
            d = [0.5 * float(self._al[:, 0].min()), -0.5 * float(self._al[:, 0].min())]
        d = [float(v) for v in np.atleast_1d(d)]
        n = int(math.floor((s1 - s0) / step + 1e-9)) + 1
        if n * step < 25.0:
            raise ValueError('course: relief_report needs at least 25 m of route (it has %.1f m)' % (n * step))
        s = s0 + np.arange(n) * step
        lam = (n * step) / np.maximum(np.arange(n // 2 + 1), 1e-9)
        rows = [[float(a), float(b), []] for a, b in ([[20, 80], [10, 20], [5, 10], [2.5, 5], [1.25, 2.5], [0.5, 1.25], [0.1, 0.5]] if bands is None else bands)]
        out = dict(d=d, s0=float(s0), s1=s1, step=step, over_1m=[], over_10m=[], bands=rows,
                   asked=[dict({k: v for k, v in b.items() if k != 'term'}, found=[]) for b in self._rbands])
        hw = np.interp(s, self._s, self._al[:, 0])
        for dd in d:
            p = self._beside(s, np.full(n, dd))
            z = self.height(p) - self.height(p, level=True)
            for key, k in (('over_1m', int(round(1.0 / step))), ('over_10m', int(round(10.0 / step)))):
                out[key].append(float(np.sqrt(np.mean((z[k:] - z[:-k]) ** 2))))
            z = z - np.polyval(np.polyfit(s - s[0], z, 1), s - s[0])
            pw = np.abs(np.fft.rfft(z)) ** 2 * (2.0 / (n * n))          # the share of the variance in each wavelength
            pw[0] = 0.0
            for a, b, found in rows:
                found.append(float(np.sqrt(pw[(lam >= a) & (lam < b)].sum())))
            for b, mine in zip(out['asked'], self._rbands):         # each band of the description by itself, inside its own stretch
                on = (s >= b.get('from', -1e18)) & (s <= b.get('to', 1e18))
                one = self._relief_at(s[on], np.full(int(on.sum()), dd), hw[on], only=mine['term'])[0] if on.any() else np.zeros(1)
                b['found'].append(float(np.sqrt(np.mean(one * one))))
        return out

    def vertical_report(self, speed=None, step=1.0, s0=0.0, s1=None):
        """The level line as something moving along it feels it, before anything is built: -> s, grade, curv (the
        second derivative of the height along s, 1/m: negative over a crest), v (m/s) and accel = v * v * curv
        (m/s2: what a point mass is pressed down by, beyond gravity; below -9.81 it leaves the ground), and notes:
        one sentence per crest and per foot where that exceeds a tenth of gravity. speed: a number, (s, v) arrays
        or what C.speed() returns (the default)."""
        s1 = self.length if s1 is None else float(s1)
        s = s0 + np.arange(int(math.floor((s1 - s0) / step + 1e-9)) + 1) * step
        grade, curv = np.interp(s, self._s, self._g), np.interp(s, self._s, _slope(self._g, self._ds))
        speed = self.speed() if speed is None else speed
        v = np.full(len(s), float(speed)) if isinstance(speed, (int, float)) else np.interp(s, np.asarray(speed[0], dtype=float), np.asarray(speed[1], dtype=float))
        acc = v * v * curv
        sign = np.where(np.abs(acc) > 0.1 * GRAV, np.sign(acc), 0.0)
        cut = np.concatenate([[0], np.flatnonzero(sign[1:] != sign[:-1]) + 1, [len(s)]])
        notes = []
        for a, b in zip(cut[:-1], cut[1:]):
            if sign[a]:
                k = a + int(np.abs(acc[a:b]).argmax())
                notes.append(('crest at s = %.0f m (from %.0f to %.0f): %.2f g lighter at %.1f m/s; it leaves the ground above %.1f m/s'
                              % (s[k], s[a], s[b - 1], -acc[k] / GRAV, v[k], math.sqrt(GRAV / -curv[k]))) if acc[k] < 0 else
                             ('foot at s = %.0f m (from %.0f to %.0f): %.2f g heavier at %.1f m/s' % (s[k], s[a], s[b - 1], acc[k] / GRAV, v[k])))
        return Vertical(s, grade, curv, v, acc, notes)

    def frame(self, s, d=0.0, upright=True, level=False):
        """Poses along the route: 4x4 matrices (n of them for arrays) whose x axis points along the route, y to the
        left and z up, placed on the ground d metres left of the centre line. upright=True keeps z vertical (a post,
        a sign, a fence); False lays the pose on the made surface, with its grade and cross-fall (a kerb, a barrier)."""
        s, d = np.broadcast_arrays(np.asarray(s, dtype=np.float64), np.asarray(d, dtype=np.float64))
        shape = s.shape
        s, d = s.ravel(), d.ravel()
        a = self.at(s)
        m = np.zeros((s.size, 4, 4))
        m[:, 3, 3] = 1.0
        if upright:
            n = np.sqrt(a.tan[:, 0] ** 2 + a.tan[:, 1] ** 2)
            m[:, 0, 0], m[:, 1, 0], m[:, 0, 1], m[:, 1, 1], m[:, 2, 2] = a.tan[:, 0] / n, a.tan[:, 1] / n, -a.tan[:, 1] / n, a.tan[:, 0] / n, 1.0
        else:
            m[:, :3, 0], m[:, :3, 1], m[:, :3, 2] = a.tan, a.left, a.up
        m[:, :3, 3] = self.offset(s, d, level)
        return m.reshape(shape + (4, 4))

    def line(self, use=1.0, margin=0.8, step=1.0, centre=2e-4):
        """A smooth line through the bends that uses the road's width, the way someone in a hurry takes them (wide in,
        close to the inside at the apex, wide out): -> Line(s, d, pos, curv), d metres left of the centre line every
        `step` metres. use: 0 stays on the centre line .. 1 uses the whole width less `margin` at each edge. It is the
        path that bends least within those limits (the sum of curvature squared along it); `centre` pulls it back
        to the middle on the straights. (Solved with a library routine: equal between machines to rounding, not to
        the last bit.)"""
        n = max(4, int(round(self.length / step)))
        s = np.linspace(0.0, self.length, n + 1)
        a = self.at(s)
        hn = np.sqrt(a.tan[:, 0] ** 2 + a.tan[:, 1] ** 2)
        px, py, nx, ny = a.pos[:, 0], a.pos[:, 1], -a.tan[:, 1] / hn, a.tan[:, 0] / hn
        lim = np.maximum(np.interp(s, self._s, self._al[:, 0]) - margin, 0.0) * use
        lim[0] = lim[-1] = 0.0
        d, lo = np.zeros(n + 1), 0
        while True:                                         # in windows of 400 points that overlap: a line is a local matter
            hi = min(lo + 400, n)
            sl = slice(lo, hi + 1)
            d[sl] = _least_bend(px[sl], py[sl], nx[sl], ny[sl], lim[sl], centre, d[sl], 2 if lo else 0)
            if hi == n:
                break
            lo = hi - 80
        xy = np.stack([px + d * nx, py + d * ny], axis=1)
        e1, e2, e3 = xy[1:-1] - xy[:-2], xy[2:] - xy[1:-1], xy[2:] - xy[:-2]
        curv = np.zeros(n + 1)                              # of the circle through each three points in a row
        curv[1:-1] = 2.0 * (e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) / np.sqrt((e1 * e1).sum(axis=1) * (e2 * e2).sum(axis=1) * (e3 * e3).sum(axis=1))
        return Line(s, d, np.concatenate([xy, self.height(xy, level=True)[:, None]], axis=1), curv)

    def speed(self, grip=None, vmax=30.0, accel=3.0, brake=None, line=None, step=1.0, v0=None, air=False):
        """The speed that bends, crests and grip allow to something that follows the route (or a `line` from C.line)
        on the ground: -> Speed(s, v, t) every `step` metres: v in m/s, t the seconds since s = 0, so `S.t[-1]` is the
        time for the whole route and `np.interp(t, S.t, S.s)` the distance covered in t seconds.
        grip: a friction factor (default: the kinds of surface under the path); vmax: the top speed; accel: the push
        available in m/s^2; brake: the slowing available (default 0.9 of the grip); v0: the speed at the start; air=True
        lets it leave the ground over a crest instead of slowing for it."""
        n = max(2, int(round(self.length / step)))
        s = np.linspace(0.0, self.length, n + 1)
        a = self.at(s)
        if line is None:
            k, xy = a.curv, a.pos[:, :2]
        else:
            k = np.interp(s, line.s, line.curv)
            xy = np.stack([np.interp(s, line.s, line.pos[:, 0]), np.interp(s, line.s, line.pos[:, 1])], axis=1)
        mu = self.grip(xy) if grip is None else np.full(n + 1, float(grip))
        g = 9.81
        e = -np.interp(s, self._s, self._al[:, 1]) * np.sign(k)             # the bank towards the inside of the bend
        v = np.minimum(vmax, np.sqrt(g * np.maximum(mu + e, 0.05) / np.maximum(1.0 - mu * e, 0.2) / np.maximum(np.abs(k), 1e-9)))
        if not air:                                         # over a crest the ground may fall away no faster than gravity pulls
            v = np.minimum(v, np.sqrt(g / np.maximum(-np.gradient(a.grade, s), 1e-9)))
        if vmax <= 0 or (v0 is not None and v0 < 0):
            raise ValueError('course: speed() needs vmax > 0 and v0 >= 0')
        # s counts metres of the centre line in plan; speeding up, slowing down and the clock count the metres of
        # the path itself: longer on a grade, and longer or shorter on a line that leaves the centre line
        if line is None:
            ds = np.diff(s) * np.sqrt(1.0 + (0.5 * (a.grade[1:] + a.grade[:-1])) ** 2)
        else:
            lp = np.concatenate([[0.0], np.cumsum(np.sqrt((np.diff(line.pos, axis=0) ** 2).sum(axis=1)))])
            ds = np.diff(np.interp(s, line.s, lp))
        if v0 is not None:
            v[0] = min(v[0], float(v0))
        for i in range(n - 1, -1, -1):                      # slow down in time: what cornering leaves of the grip can brake
            side = abs(v[i + 1] * v[i + 1] * k[i + 1])          # (a banked bend takes part of the sideways pull and presses harder)
            b = (0.9 * mu[i] * g if brake is None else float(brake)) * (1.0 + side * e[i + 1] / g)
            b = math.sqrt(max(b * b - (side - g * e[i + 1]) * (side - g * e[i + 1]), 0.0)) + g * a.grade[i]
            v[i] = min(v[i], math.sqrt(v[i + 1] * v[i + 1] + 2.0 * max(b, 0.0) * ds[i]))
        for i in range(n):                                  # and speed up no faster than the push and the grip allow
            side = abs(v[i] * v[i] * k[i])
            hold = mu[i] * (g + side * e[i])
            p = min(float(accel), math.sqrt(max(hold * hold - (side - g * e[i]) * (side - g * e[i]), 0.0))) - g * a.grade[i]
            left = v[i] * v[i] + 2.0 * p * ds[i]
            if left <= 0.0 and (left < 0.0 or v[i] == 0.0):      # (no speed is invented where the grip or the push does not carry it on)
                raise ValueError('course: speed(): the grip and the push do not carry it beyond s = %g m (grade %.3f, grip %.2f, '
                                 '%.2f m/s there)' % (s[i], a.grade[i], mu[i], v[i]))
            v[i + 1] = min(v[i + 1], math.sqrt(left))
        t = np.concatenate([[0.0], np.cumsum(ds / (0.5 * (v[1:] + v[:-1])))])
        return Speed(s, v, t)

def _least_bend(px, py, nx, ny, lim, centre, d0, keep):
    """Offsets d along the normals (nx, ny) of the points (px, py), each within +-lim, for which the path bends
    least: the turn at every point, squared, over the length it is spread on. The first `keep` offsets stay as
    given in d0. Gauss-Newton steps; the offsets that would leave the road are held at its edge, and let go again
    if they would rather come back."""
    m = len(px)
    rows = np.arange(m - 2)

    def turns(d):
        x, y = px + d * nx, py + d * ny
        ex, ey = np.diff(x), np.diff(y)
        ln = np.sqrt(ex * ex + ey * ey)
        th = np.arctan2(ex[:-1] * ey[1:] - ey[:-1] * ex[1:], ex[:-1] * ex[1:] + ey[:-1] * ey[1:])
        return th / np.sqrt(0.5 * (ln[:-1] + ln[1:]))

    def cost(d):
        r = turns(d)
        return float((r * r).sum() + centre * (d * d).sum())
    d = np.clip(d0, -lim, lim)
    d[:keep] = d0[:keep]
    fixed = lim <= 0.0
    fixed[:keep] = True
    for _ in range(12):
        r0 = turns(d)
        jac = np.zeros((m - 2, m))                          # each turn depends on three offsets: three trials give all its slopes
        for c in range(3):
            dp = d.copy()
            dp[c::3] += 1e-4
            jac[rows, rows + (c - rows) % 3] = (turns(dp) - r0) / 1e-4
        hm = jac.T @ jac + centre * np.eye(m)
        g = -(jac.T @ (r0 - jac @ d))
        new, held = d.copy(), fixed.copy()
        for _ in range(40):
            free = ~held
            if not free.any():
                break
            new[free] = np.linalg.solve(hm[np.ix_(free, free)], g[free] - hm[np.ix_(free, held)] @ new[held])
            over = free & (np.abs(new) > lim)
            if over.any():
                new[over] = np.clip(new[over], -lim[over], lim[over])
                held |= over
                continue
            back = held & ~fixed & ((hm @ new - g) * np.sign(new) > 1e-12)
            if not back.any():
                break
            held &= ~back
        t, c0 = 1.0, cost(d)
        while t > 0.05 and cost(d + t * (new - d)) > c0:
            t *= 0.5
        if t <= 0.05 or np.abs(new - d).max() * t < 1e-3:
            break
        d = d + t * (new - d)
    return d


def save(course, path):
    """Write the description (of a Course or a plain dict) as JSON."""
    spec = course.spec if isinstance(course, Course) else course
    with open(path, 'w') as f:
        json.dump(spec, f, indent=1)
        f.write('\n')


def load(path):
    """-> Course from a description written by save() or by hand."""
    with open(path) as f:
        return Course(json.load(f))


def along(C, s0, s1, every, side=0.0, out=0.0, upright=True, level=False):
    """Poses for things that stand in a row along the route (posts, signs, a fence run, kerb stones, a barrier):
    yields (s, d, matrix) every `every` metres measured along the row itself, so a row on the outside of a bend
    keeps its spacing. side: metres left of the centre line, or 'left' / 'right' for the road's edge, `out` metres
    beyond it. The matrix is C.frame(s, d): x along the route, y to the left, z up, on the ground."""
    s = s0 + np.arange(int(math.ceil((s1 - s0) / 0.25)) + 1) * ((s1 - s0) / max(1, int(math.ceil((s1 - s0) / 0.25))))
    if isinstance(side, str):
        if side not in ('left', 'right'):
            raise ValueError("course: along(side=...) is a number of metres left of the centre line, 'left' or 'right'")
        dd = (1.0 if side == 'left' else -1.0) * (np.interp(s, C._s, C._al[:, 0]) + out)
    else:
        dd = np.full(len(s), float(side))
    k = np.interp(s, C._s, C._k)
    run = np.concatenate([[0.0], np.cumsum(np.sqrt((np.diff(s) * (1.0 - 0.5 * (k[1:] + k[:-1]) * 0.5 * (dd[1:] + dd[:-1]))) ** 2 + np.diff(dd) ** 2))])
    at = np.arange(int(math.floor(run[-1] / every + 1e-9)) + 1) * every
    ss, ds = np.interp(at, run, s), np.interp(at, run, dd)
    for a, b, m in zip(ss, ds, C.frame(ss, ds, upright, level)):
        yield float(a), float(b), m


# ------------------------------------------------------------------ the ground as pieces of mesh (arrays first, Blender last)
def _zip(fine, coarse, ratio):
    """Triangles between a row of points and a row with `ratio` times fewer: no point of either is left hanging."""
    tris = []
    half = (ratio + 1) // 2
    for j in range(len(coarse) - 1):
        for i in range(ratio):
            tris.append((fine[j * ratio + i], fine[j * ratio + i + 1], coarse[j] if i < half else coarse[j + 1]))
        tris.append((fine[j * ratio + half], coarse[j + 1], coarse[j]))
    return tris


def _rooms(C, s, near):
    """How far from the road's edge the ground may be meshed in rows across the route, at each s and on each side
    (left, right): up to `near`, but no further than where the rows of a bend's inside, or of another stretch of the
    route, would run into each other. Found by asking the course itself where each point belongs."""
    hw = np.interp(s, C._s, C._al[:, 0])
    a = np.linspace(1.0, near, 24)
    out = []
    for sign in (1.0, -1.0):
        ss, dd = np.repeat(s, len(a)), sign * (np.repeat(hw, len(a)) + np.tile(a, len(s)))
        s2, d2 = C.locate(C._beside(ss, dd))
        ok = ((np.abs(s2 - ss) < 0.02) & (np.abs(d2 - dd) < 0.02)).reshape(len(s), len(a))
        bad = np.where(ok.all(axis=1), len(a), np.argmin(ok, axis=1))               # the first reach that no longer belongs to its row
        room = np.where(bad == len(a), near, 0.8 * a[np.maximum(bad - 1, 0)])
        room = np.maximum(np.where(bad == 0, 1.0, room), 1.0)
        tight = np.flatnonzero(bad == 0)                                # not even a metre: how much, then? (the inside of a tight bend)
        if tight.size:
            b = np.array([0.1, 0.2, 0.3, 0.45, 0.6, 0.8])
            ss, dd = np.repeat(s[tight], len(b)), sign * (np.repeat(hw[tight], len(b)) + np.tile(b, len(tight)))
            s2, d2 = C.locate(C._beside(ss, dd))
            ok = ((np.abs(s2 - ss) < 0.02) & (np.abs(d2 - dd) < 0.02)).reshape(len(tight), len(b))
            last = np.where(ok.all(axis=1), len(b), np.argmin(ok, axis=1))
            # not even 0.1 m: inside the tightest bend the rows meet at the centre of the bend, which may lie nearer still
            rad = 1.0 / np.maximum(np.abs(C.at(s[tight]).curv), 1e-9) - hw[tight]
            room[tight] = np.where(last == 0, np.minimum(0.05, np.maximum(0.5 * rad, 0.002)), 0.8 * b[np.maximum(last - 1, 0)])
        i = np.arange(len(s)) * (0.5 * (s[1] - s[0]) if len(s) > 1 else 0.0)        # no sudden narrowing: half a metre per metre at most
        room = np.minimum(np.minimum.accumulate(room - i) + i, (np.minimum.accumulate((room + i)[::-1]) - i[::-1])[::-1])
        out.append(room)
    return out


def _road(C, srow, nc, r, size):
    """One piece of road between the rows srow, nc cells wide: -> s, d, quads, triangles, mesh size per point, and
    the numbers of its first and last row. With r > 1 the inside is a grid r times finer, set in a rim of the usual
    points, so that the pieces round it need not know. size: the grid asked for, to the bit (the difference of
    two rows is not), for the points on the edge must say what the side pieces' points there say."""
    hw = np.interp(srow, C._s, C._al[:, 0])
    nr, fine = len(srow), srow[1] - srow[0]
    u = np.linspace(-1.0, 1.0, nc + 1)

    def quads(g):
        return np.stack([g[:-1, :-1], g[1:, :-1], g[1:, 1:], g[:-1, 1:]], axis=-1).reshape(-1, 4)
    if r < 2 or nr < 4 or nc < 3:
        g = np.arange(nr * (nc + 1)).reshape(nr, nc + 1)
        return (np.repeat(srow, nc + 1), (hw[:, None] * u[None, :]).ravel(), quads(g), np.zeros((0, 3), dtype=np.int64),
                np.full(g.size, size), g[0], g[-1])
    b0, b1 = np.arange(nc + 1), nc + 1 + np.arange(nc + 1)             # the rim: first row, last row, right edge, left edge
    c0 = 2 * (nc + 1) + np.arange(nr - 2)
    c1 = c0[-1] + 1 + np.arange(nr - 2)
    nj, ni = (nr - 3) * r + 1, (nc - 2) * r + 1
    g = c1[-1] + 1 + np.arange(nj * ni).reshape(nj, ni)
    sf = srow[1] + np.arange(nj) * (fine / r)
    uf = -1.0 + 2.0 * (r + np.arange(ni)) / (nc * r)
    hf = np.interp(sf, C._s, C._al[:, 0])
    s = np.concatenate([np.full(nc + 1, srow[0]), np.full(nc + 1, srow[-1]), srow[1:-1], srow[1:-1], np.repeat(sf, ni)])
    d = np.concatenate([hw[0] * u, hw[-1] * u, -hw[1:-1], hw[1:-1], (hf[:, None] * uf[None, :]).ravel()])
    corners = [(b0[0], c0[0], g[0, 0], b0[1]), (b0[nc - 1], g[0, -1], c1[0], b0[nc]),
               (c0[-1], b1[0], b1[1], g[-1, 0]), (g[-1, -1], b1[nc - 1], b1[nc], c1[-1])]
    tris = (_zip(g[0], b0[1:-1], r) + [t[::-1] for t in _zip(g[-1], b1[1:-1], r)]
            + [t[::-1] for t in _zip(g[:, 0], c0, r)] + _zip(g[:, -1], c1, r))
    return (s, d, np.concatenate([quads(g), np.array(corners, dtype=np.int64)]), np.array(tris, dtype=np.int64).reshape(-1, 3),
            np.concatenate([np.full(2 * (nc + 1) + 2 * (nr - 2), size), np.full(nj * ni, size / r)]), b0, b1)


def _miss(C, a, b, grid):
    """How far a mesh of `grid` metres lies from the ground between its points on the road from s = a to b: for each
    row of cells the largest difference between the mean of a cell's four corners and the ground at its middle
    (both without the waves that such a mesh leaves out, so that what is measured is the shape of features and
    bands, not the short roughness) -> the middles of the rows along s, the differences."""
    hw = float(np.interp(np.linspace(a, b, 9), C._s, C._al[:, 0]).max())
    s, d = np.arange(a, b + grid, grid), np.arange(-hw, hw + grid, grid)
    z = C.height(C._beside(np.repeat(s, len(d)), np.tile(d, len(s))), cut=2.0 * grid).reshape(len(s), len(d))
    sm, dm = 0.5 * (s[1:] + s[:-1]), 0.5 * (d[1:] + d[:-1])
    mid = C.height(C._beside(np.repeat(sm, len(dm)), np.tile(dm, len(sm))), cut=2.0 * grid).reshape(len(sm), len(dm))
    return sm, np.abs(0.25 * (z[1:, 1:] + z[1:, :-1] + z[:-1, 1:] + z[:-1, :-1]) - mid).max(axis=1)


def narrow(C, fine=0.1, tol=0.005):
    """Where single features are too narrow for a mesh of `fine` metres: -> [[s0, s1, grid], ...], the stretches of
    road where such a mesh would lie more than `tol` metres from the ground between its points (a rail's groove,
    a pothole's wall, a broken edge), each with the grid (fine / 2, / 5 or / 10) that brings it under `tol`, or the
    finest of them. It is the `detail` that mesh() and pieces() need there (detail='features' asks for it): the
    picture then shows what a simulation, which asks the function, feels."""
    spans = [(float(a) + 0.7, float(b) - 0.7) for a, b in zip(*C._span)] + [(b['s0'] - 0.3, b['s1'] + 0.3) for b in C._bites]
    spans = sorted((max(a, float(C._s[0])), min(b, float(C._s[-1]))) for a, b in spans)
    found = []
    for a, b in spans:
        if b - a < 2 * fine:
            continue
        sm, off = _miss(C, a, b, fine)
        bad = np.flatnonzero(off > tol)
        if not bad.size:
            continue
        for run in np.split(bad, np.flatnonzero(np.diff(bad) > int(round(1.0 / fine))) + 1):     # rows less than a metre apart are one stretch
            u, v = float(sm[run[0]]) - 0.3, float(sm[run[-1]]) + 0.3
            grid = fine
            for k in (2, 5, 10):
                grid = fine / k
                if float(_miss(C, u, v, grid)[1].max()) <= tol:
                    break
            found.append([u, v, grid])
    out = []
    for u, v, grid in sorted(found):
        if out and u <= out[-1][1]:                                     # stretches that touch become one, with the finer grid
            out[-1] = [out[-1][0], max(out[-1][1], v), min(out[-1][2], grid)]
        else:
            out.append([u, v, grid])
    return out


def pieces(C, near=30.0, piece=50.0, fine=0.1, coarse=0.8, s0=None, s1=None, detail=None, whole=False, twins=False):
    """The made ground as arrays, in pieces along the route: a list of dicts with name, part ('road', 'left',
    'right'), zone, co (n, 3), quads, tris, s, d, kind, step (the size of the mesh at each point, for normals).
    Road pieces are grids of `fine` metres; those that a stretch of `detail` ([[s0, s1, grid], ...], grid 0.02 m
    if left out) touches are grids of `grid` metres inside a rim of the usual points. A side piece starts at the
    road's edge with the road's own points, goes on over the strips as a grid of twice `fine`, and then over the
    apron with rows every `coarse` metres, wider apart across the further out, to `near` metres from the edge
    (less inside a bend). Rows of different spacing are joined by triangles that use every point, and neighbours
    share their border points exactly: no gaps. Each point lies on C.height(xy, cut=2 * its step): the waves a
    grid of that spacing cannot carry are left out (they would break shadows and reflections at the grid's size;
    detail_maps() writes them as a picture), `cut` per point is in the dict. whole=True puts every wave into the points.
    twins=True: every piece of road with detail comes a second time at the usual grid (name ..._far, 'twin': True;
    the same rim, so the sides fit either): for detail that is shown only while the camera is near (see mesh())."""
    if near < 4.0 or fine <= 0 or coarse < 2 * fine or piece < coarse:
        raise ValueError('course: pieces() needs near >= 4 m and 2 * fine <= coarse <= piece')
    det = []
    if isinstance(detail, str):
        if detail != 'features':
            raise ValueError("course: detail is a list of [s0, s1] or [s0, s1, grid], or 'features' (wherever a feature is narrower than the grid)")
        detail = narrow(C, fine)
    for i, one in enumerate(detail or []):
        if not isinstance(one, (list, tuple)) or len(one) not in (2, 3):
            raise ValueError('course: detail[%d] must be [s0, s1] or [s0, s1, grid] in metres' % i)
        grid = float(one[2]) if len(one) == 3 else 0.02
        if not 0.002 <= grid <= fine:
            raise ValueError('course: detail[%d]: a grid of %g m; it must lie between 0.002 m and fine (%g m)' % (i, grid, fine))
        det.append((float(one[0]), float(one[1]), max(1, int(round(fine / grid)))))
    mid = 2 * fine
    r2 = max(1, int(round(coarse / mid)))
    ratio = 2 * r2                                                      # fine steps in one row of the apron
    lo, hi = (C._s[0] if s0 is None else float(s0)), (C._s[-1] if s1 is None else float(s1))
    if lo < C._s[0] - 1e-7 or hi > C._s[-1] + 1e-7 or hi <= lo:
        raise ValueError('course: nothing to mesh between s = %g and %g (the route with its runout lies between %g and %g)' % (lo, hi, C._s[0], C._s[-1]))
    first = int(math.ceil(lo / fine - 1e-9))
    count = int(math.floor(hi / fine + 1e-9)) - first
    count -= count % ratio
    if s0 is None and s1 is None:
        if count < ratio:
            raise ValueError('course: nothing to mesh between s = %g and %g' % (lo, hi))
        stations = (first + np.arange(count + 1)) * fine
    else:                                                               # a stretch: all of it, in whole rows of the apron, a little
        count = max(1, int(math.ceil((hi - lo) / (fine * ratio) - 1e-9))) * ratio     # closer than `fine` where it must be
        stations = np.linspace(lo, hi, count + 1)
    per = max(1, int(round(piece / (fine * ratio)))) * ratio            # fine steps in one piece: a whole number of apron rows
    hw_max = float(C._al[:, 0].max())
    nc = max(2, int(math.ceil(2 * hw_max / fine)))
    inner = min(near - 2.0, C._reach0 - hw_max + 0.5)                   # the strips and half a metre more: the close grid
    sti = np.arange(1, int(math.ceil(inner / mid)) + 1) * mid           # stations across, from the road's edge outwards
    sto = [sti[-1] + 1.5 * mid]
    while sto[-1] < near - 1e-9:
        sto.append(min(near, sto[-1] + min(1.25 * (sto[-1] - (sto[-2] if len(sto) > 1 else sti[-1])), 1.25 * mid * r2)))
    if len(sto) > 1 and sto[-1] - sto[-2] < 0.5 * (sto[-2] - (sto[-3] if len(sto) > 2 else sti[-1])):
        sto.pop(-2)
    sto = np.array(sto)
    stepi, stepo = np.full(len(sti), mid), np.maximum(np.diff(np.concatenate([sti[-1:], sto])), mid)
    def least(room):                                                    # the least room within one row of the apron to either side:
        pad = np.concatenate([np.full(r2, room[0]), room, np.full(r2, room[-1])])     # the rows between two rows of the apron take their
        return np.min([pad[k:k + len(room)] for k in range(2 * r2 + 1)], axis=0)       # stations from those two, and must have the room
    if s0 is None and s1 is None:
        rooms = [least(room)[::r2] for room in _rooms(C, stations[::2], near)]
    else:                                                               # the room beside a stretch is that of the whole route there:
        n_all = int(math.ceil((C._s[-1] - C._s[0]) / mid))              # two stretches made apart get the same border where they meet
        s_all = np.linspace(C._s[0], C._s[-1], n_all + 1)
        rooms = [np.interp(stations[::ratio], s_all, least(room)) for room in _rooms(C, s_all, near)]

    ranks = np.arange(1, len(sti) + len(sto) + 1) / float(len(sti) + len(sto))

    def across(st, room, rank):                                         # the stations, drawn together where there is less room:
        r = np.maximum(room[:, None], 1.25)                             # the first metre as it is, the rest into what is left
        to = np.where(st[None, :] <= 1.0, st[None, :], 1.0 + (st[None, :] - 1.0) * ((r - 1.0) / (near - 1.0)))
        to = to * np.minimum(room[:, None] / 1.25, 1.0)
        # with under 2.5 m of room (the inside of a tight bend) they pass into even steps over the room: columns drawn
        # into a sliver are thinner than the bend's own curve between two rows, and their triangles fold over
        even = room[:, None] * rank[None, :]
        return to + np.minimum(np.maximum((2.5 - room[:, None]) * 0.8, 0.0), 1.0) * (even - to)
    cuts = set(range(0, count, per)) | {count}
    for a0, a1, g in det:                                               # a piece ends where a stretch of detail does: only that stretch is dense
        ia, ib = int(np.searchsorted(stations, a0 + 1e-9, 'right')) - 1, int(np.searchsorted(stations, a1 - 1e-9, 'left'))
        cuts.add(min(max(ia - ia % ratio, 0), count))
        cuts.add(min(max(ib + (-ib) % ratio, 0), count))
    cuts = sorted(cuts)
    out = []
    for z, (a, b) in enumerate(zip(cuts[:-1], cuts[1:])):
        srow = stations[a:b + 1]
        hw = np.interp(srow, C._s, C._al[:, 0])
        nr = len(srow)
        r = max([1] + [g for a0, a1, g in det if srow[0] < a1 and srow[-1] > a0])
        for rr, label, twin in [(r, 'road_%03d', False)] + ([(1, 'road_%03d_far', True)] if twins and r > 1 else []):
            ss, dd, quads, tris, step, row0, row1 = _road(C, srow, nc, rr, fine)
            xy = C._beside(ss, dd)
            cut = None if whole else 2.0 * step
            out.append(dict(name=label % z, part='road', zone=z, co=np.concatenate([xy, C.height(xy, cut=cut)[:, None]], axis=1),
                            quads=quads, tris=tris, s=ss, d=dd, kind=C.kind(C._beside(ss, dd * (1.0 - 1e-7))),
                            step=step, cut=cut, rim=dict(first=row0, last=row1), twin=twin, dense=rr > 1,
                            span=[float(srow[0]), float(srow[-1])]))
        mrow, mhw = srow[::2], hw[::2]
        crow, chw = mrow[::r2], mhw[::r2]
        nm, nco = len(mrow), len(crow)
        for si, (side, sign) in enumerate((('left', 1.0), ('right', -1.0))):
            rc = rooms[si][a // ratio: b // ratio + 1]                  # the room at the rows of the apron
            ac, ao = across(sti, rc, ranks[:len(sti)]), across(sto, rc, ranks[len(sti):])
            # Outside a bend a row of the apron is a chord that cuts inside the arc which the finer rows of the close
            # grid follow, by the chord's sagitta. Where another stretch of the route leaves so little room that the
            # columns stand closer than that, the apron starts further out by what is missing (the room is 0.8 of
            # what there is: it has the margin). From the row's own place alone, so two pieces agree on their border.
            run = crow[1] - crow[0]
            bend = np.max([-sign * C.at(np.clip(crow + k * run, C._s[0], C._s[-1])).curv for k in (-1.0, 0.0, 1.0)], axis=0)
            bend = np.maximum(bend, 0.0)                    # 1/m where this side is the outside, 0 where it is not
            sag = (1.0 + bend * (chw + ao[:, 0])) * bend * run * run / 8.0
            ao = ao + np.maximum(2.0 * sag - (ao[:, 0] - ac[:, -1]), 0.0)[:, None]
            f = np.arange(nm) / r2                                      # a row between two of them lies between their stations: so the
            j0 = np.minimum(f.astype(np.int64), nco - 2)                # triangles that join the close grid to the apron never fold
            t = (f - j0)[:, None]                                       # where the room changes along the route
            ai = (1.0 - t) * ac[j0] + t * ac[j0 + 1]
            ss2 = np.concatenate([srow, np.repeat(mrow, len(sti)), np.repeat(crow, len(sto))])
            dd2 = np.concatenate([sign * hw, (sign * (mhw[:, None] + ai)).ravel(), (sign * (chw[:, None] + ao)).ravel()])
            xy2 = C._beside(ss2, dd2)
            gi = nr + np.arange(nm * len(sti)).reshape(nm, len(sti))
            go = nr + nm * len(sti) + np.arange(nco * len(sto)).reshape(nco, len(sto))
            q2 = np.concatenate([np.stack([gg[:-1, :-1], gg[1:, :-1], gg[1:, 1:], gg[:-1, 1:]], axis=-1).reshape(-1, 4) for gg in (gi, go)])
            t2 = np.array(_zip(np.arange(nr), gi[:, 0], 2) + _zip(gi[:, -1], go[:, 0], r2), dtype=np.int64).reshape(-1, 3)
            if sign < 0:                                     # on the right the stations run the other way: turn the faces up again
                q2, t2 = q2[:, ::-1], t2[:, ::-1]
            step2 = np.concatenate([np.full(nr, fine), np.tile(stepi, nm), np.tile(stepo, nco)])
            cut2 = None if whole else 2.0 * step2
            out.append(dict(name='%s_%03d' % (side, z), part=side, zone=z, co=np.concatenate([xy2, C.height(xy2, cut=cut2)[:, None]], axis=1),
                            quads=q2, tris=t2, s=ss2, d=dd2, kind=C.kind(C._beside(ss2, dd2 + sign * 1e-6)),
                            step=step2, cut=cut2,
                            rim=dict(outer=go[:, -1], first=np.concatenate([[0], gi[0], go[0]]), last=np.concatenate([[nr - 1], gi[-1], go[-1]]))))
    return out


def _inside(px, py, poly):
    """Which points lie inside the closed polygon (n, 2)? (A ray to the right crosses its edges an odd number of times.)"""
    x0, y0 = poly[:, 0], poly[:, 1]
    x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
    odd = np.zeros(len(px), dtype=bool)
    for a in range(0, len(px), 2000):
        qx, qy = px[a:a + 2000, None], py[a:a + 2000, None]
        cut = ((y0[None, :] > qy) != (y1[None, :] > qy)) & (qx < x0[None, :] + (qy - y0[None, :]) * (x1 - x0)[None, :] / (y1 - y0 + 1e-300)[None, :])
        odd[a:a + 2000] = cut.sum(axis=1) % 2 == 1
    return odd


def _land_pieces(C, parts, far, land=2.0, whole=False):
    """(Blender, for its triangulation) The land round the made ground, in the rectangle that reaches `far` metres
    beyond the route on every side: points on grids that double their spacing with distance, joined to the outer
    points of the made pieces without a gap."""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    roads = [p for p in parts if p['part'] == 'road']
    lefts = [p for p in parts if p['part'] == 'left']
    rights = [p for p in parts if p['part'] == 'right']
    ring = []                                               # the rim of the made ground, once round: (piece, its point numbers)
    for i, p in enumerate(lefts):
        ring.append((p, p['rim']['outer'][1 if i else 0:]))
    ring += [(lefts[-1], lefts[-1]['rim']['last'][::-1][1:]), (roads[-1], roads[-1]['rim']['last'][::-1][1:-1]), (rights[-1], rights[-1]['rim']['last'])]
    for p in rights[::-1]:
        ring.append((p, p['rim']['outer'][::-1][1:]))
    ring += [(rights[0], rights[0]['rim']['first'][::-1][1:]), (roads[0], roads[0]['rim']['first'][1:-1]), (lefts[0], lefts[0]['rim']['first'][:-1])]
    rco = np.concatenate([p['co'][i] for p, i in ring])
    rstep = np.concatenate([p['step'][i] for p, i in ring])
    nr = len(rco)
    # where the made ground ends, to either side and at both ends
    es = np.concatenate([p['s'][p['rim']['outer']][1 if i else 0:] for i, p in enumerate(lefts)])
    el = np.concatenate([p['d'][p['rim']['outer']][1 if i else 0:] for i, p in enumerate(lefts)])
    er = -np.concatenate([p['d'][p['rim']['outer']][1 if i else 0:] for i, p in enumerate(rights)])
    ends = []
    for sv, sign in ((es[0], -1.0), (es[-1], 1.0)):
        a = C.at(sv)
        hn = math.sqrt(a.tan[0] ** 2 + a.tan[1] ** 2)
        ends.append((sv, sign, a.pos[0], a.pos[1], a.tan[0] / hn, a.tan[1] / hn))

    def gap(xy):                                            # metres from the made ground (negative inside it), and the nearest s
        s, d = C.locate(xy)
        edge = np.where(d >= 0, np.interp(s, es, el), np.interp(s, es, er))
        g = np.abs(d) - edge
        for sv, sign, ex, ey, tx, ty in ends:
            t = sign * ((xy[:, 0] - ex) * tx + (xy[:, 1] - ey) * ty)
            lat = np.abs(-(xy[:, 0] - ex) * ty + (xy[:, 1] - ey) * tx) - edge
            # (the plane through an end reaches across the whole map: where the route comes back past its own end,
            # a point beside the returning leg is not beyond that end, and no land point may be put on the road there)
            past = (t > 0.0) & (sign * (s - sv) >= -1e-7)
            g = np.where(past, np.where(lat < 0.0, t, np.sqrt(t * t + lat * lat)), g)
        return g, s, np.abs(d)
    x0, x1, y0, y1 = C._x.min(), C._x.max(), C._y.min(), C._y.max()
    near = float(max(el.max(), er.max()))
    pts, steps = [], []
    lo, k = 0.6 * land, 0
    while lo < 1.5 * far:
        cell = land * 2 ** k
        hi = lo + 6 * cell
        m = min(near + hi + cell, far)
        gx, gy = np.meshgrid(np.arange(math.ceil((x0 - m) / cell), math.floor((x1 + m) / cell) + 1) * cell,
                             np.arange(math.ceil((y0 - m) / cell), math.floor((y1 + m) / cell) + 1) * cell)
        xy = np.stack([gx.ravel(), gy.ravel()], axis=1)
        g = gap(xy)[0]
        keep = (g >= lo) & (g < hi)
        pts.append(xy[keep])
        steps.append(np.full(int(keep.sum()), 0.5 * cell))
        lo, k = hi, k + 1
    pts = np.concatenate(pts)
    allxy = np.concatenate([rco[:, :2], pts])
    mid = allxy.mean(axis=0)
    res = delaunay_2d_cdt([Vector(v) for v in (allxy - mid).tolist()], [(i, (i + 1) % nr) for i in range(nr)], [], 0, 1e-6)
    back = np.array([o[0] if len(o) else -1 for o in res[3]], dtype=np.int64)
    if (back < 0).any() or len(res[0]) != len(allxy):
        raise RuntimeError('course: the rim of the made ground crosses itself (%d points in, %d out); two stretches of the route '
                           'lie too close for near=%g' % (len(allxy), len(res[0]), near))
    tri = back[np.array(res[2], dtype=np.int64).reshape(-1, 3)]
    a, b, c = allxy[tri[:, 0]], allxy[tri[:, 1]], allxy[tri[:, 2]]
    flip = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]) < 0
    tri[flip] = tri[flip][:, ::-1]
    cen = (a + b + c) / 3.0
    drop = np.zeros(len(tri), dtype=bool)
    rim3 = (tri < nr).all(axis=1)                           # triangles between rim points only: inside the made ground, or in a bay of its rim
    drop[rim3] = _inside(cen[rim3, 0], cen[rim3, 1], rco[:, :2])
    drop |= gap(cen)[0] < -0.02                             # and no triangle of the land may lie over the made ground, whatever its corners
    sc = C.locate(cen)[0]
    tri, sc = tri[~drop], sc[~drop]
    step = np.concatenate([rstep, np.concatenate(steps)])
    cut = None if whole else np.concatenate([np.concatenate([p['cut'][i] for p, i in ring]), 4.0 * np.concatenate(steps)])
    co = np.concatenate([rco, np.concatenate([pts, C.height(pts, cut=None if whole else cut[nr:])[:, None]], axis=1)])
    s, d = C.locate(co)
    kind = C.kind(co)
    kind[:nr] = C.kind(co[:nr, :2] + 1e-6 * (co[:nr, :2] - C.at(s[:nr]).pos[:, :2]))     # the rim counts as what lies outside it
    starts = np.array([p['s'][0] for p in roads])
    zone = np.clip(np.searchsorted(starts, sc, 'right') - 1, 0, len(roads) - 1)
    out = []
    for z in range(len(roads)):
        t = tri[zone == z]
        if not len(t):
            continue
        used, inv = np.unique(t, return_inverse=True)
        out.append(dict(name='land_%03d' % z, part='land', zone=z, co=co[used], quads=np.zeros((0, 4), dtype=np.int64),
                        tris=inv.reshape(-1, 3), s=s[used], d=d[used], kind=kind[used], step=step[used],
                        cut=None if whole else cut[used]))
    return out


def mesh(C, near=30.0, far=None, piece=50.0, fine=0.1, coarse=0.8, name='COURSE', collection=None, s0=None, s1=None, land=True,
         detail=None, whole=False):
    """(Blender) The ground as objects NAME_road_000, NAME_left_000, NAME_right_000, NAME_land_000 ... in pieces of
    `piece` metres along the route: the road as a grid of `fine` metres, the strips and the apron beside it out to
    `near` metres, and the land beyond in the rectangle that reaches `far` metres past the route on every side
    (default: ground.far of the description), coarser with distance. Every object has point attributes s, d (metres) and kind (integer; the names are in its
    custom property "kinds"), a UV map in metres (road and sides: u along, v to the left; land: world x, y), smooth
    shading with the ground's own normals, and every vertex lies on C.height(xy, cut=twice the grid's spacing there):
    the pieces meet without a gap and carry no wave shorter than their grid can (whole=True: every wave, as a
    simulation feels it; then shadows break up at the grid's size). With s0 or s1 only that stretch is made,
    without land. Every object has ob["part"] ('road', 'left', 'right', 'land') and one material slot for each kind
    of ground among its faces (ob["slots"]: their kinds; the materials NAME_<kind> are empty until someone fills
    them). detail: [[s0, s1, grid], ...] or 'features' (see pieces()), or, for a camera that travels, a window that
    goes with it: {"path": [[frame, s], ...], "ahead": 40, "behind": 10, "grid": 0.02}: the road the camera passes is
    made twice, fine and usual, and the fine piece is rendered only in the frames in which the camera is less than
    `behind` metres past it or `ahead` metres before it (hide_render is keyed; ob["window"] is 'near' or 'far').
    Returns the objects."""
    import bpy
    coll = collection or bpy.context.scene.collection
    win = None
    if isinstance(detail, dict):
        win, detail = _window(detail)
    parts = pieces(C, near=near, piece=piece, fine=fine, coarse=coarse, s0=s0, s1=s1, detail=detail, whole=whole, twins=win is not None)
    if land and s0 is None and s1 is None:
        far = C._far if far is None else float(far)
        if far > near + 4.0:
            parts += _land_pieces(C, parts, far, whole=whole)
    objs = []
    for p in parts:
        me = bpy.data.meshes.new('%s_%s' % (name, p['name']))
        nv, nq, nt = len(p['co']), len(p['quads']), len(p['tris'])
        me.vertices.add(nv)
        co = np.array(p['co'], dtype=np.float32)            # what the file holds: single precision. Far from the origin that
        at = co.astype(np.float64)                          # moves a point sideways by millimetres, and on rough or steep
        co[:, 2] = C.height(at, cut=p['cut'])               # ground the height with it: so the height is asked where it now is
        me.vertices.foreach_set('co', np.ascontiguousarray(co).ravel())
        loops = np.concatenate([p['quads'].ravel(), p['tris'].ravel()]).astype(np.int32)
        me.loops.add(len(loops))
        me.loops.foreach_set('vertex_index', loops)
        me.polygons.add(nq + nt)
        me.polygons.foreach_set('loop_start', np.concatenate([np.arange(nq) * 4, nq * 4 + np.arange(nt) * 3]).astype(np.int32))
        me.polygons.foreach_set('loop_total', np.concatenate([np.full(nq, 4), np.full(nt, 3)]).astype(np.int32))
        me.polygons.foreach_set('use_smooth', np.ones(nq + nt, dtype=bool))
        me.update(calc_edges=True)
        me.attributes.new('s', 'FLOAT', 'POINT').data.foreach_set('value', p['s'].astype(np.float32))
        me.attributes.new('d', 'FLOAT', 'POINT').data.foreach_set('value', p['d'].astype(np.float32))
        me.attributes.new('kind', 'INT', 'POINT').data.foreach_set('value', p['kind'].astype(np.int32))
        uv = np.stack([p['co'][:, 0], p['co'][:, 1]], axis=1) if p['part'] == 'land' else np.stack([p['s'], p['d']], axis=1)
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv[loops].astype(np.float32).ravel())
        me.normals_split_custom_set_from_vertices(C.normal(at, step=p['step'], cut=p['cut']).tolist())
        ob = bpy.data.objects.new(me.name, me)
        ob['kinds'], ob['zone'], ob['part'] = list(C.kinds), int(p['zone']), p['part']
        faces = np.concatenate([at[p['quads']].mean(axis=1), at[p['tris']].mean(axis=1)])
        _slots(ob, C, C.kind(faces[:, :2]), name)
        coll.objects.link(ob)
        objs.append(ob)
        if 'span' in p:
            ob['span'] = p['span']
        if win and (p.get('dense') or p.get('twin')):
            _shown(ob, win, p['span'], 'far' if p['twin'] else 'near')
    return objs


def _window(detail):
    """The window of fine ground that goes with a camera: -> the frames, where the camera is along the route in
    each, how far the window reaches before and behind it; and the stretch of the route that it passes over."""
    _keys(detail, ('path', 'ahead', 'behind', 'grid'), 'detail')
    path = detail.get('path')
    if (not isinstance(path, (list, tuple)) or not path or any(not isinstance(q, (list, tuple)) or len(q) != 2 for q in path)
            or any(b[0] <= a[0] for a, b in zip(path, path[1:]))):
        raise ValueError("course: detail.path must be [[frame, s], ...] with the frames increasing: where along the route the camera is")
    ahead, behind = float(detail.get('ahead', 40.0)), float(detail.get('behind', 10.0))
    frames = np.arange(int(path[0][0]), int(path[-1][0]) + 1)
    s = np.interp(frames, [float(q[0]) for q in path], [float(q[1]) for q in path])
    return (dict(frames=frames, s=s, ahead=ahead, behind=behind),
            [[float(s.min()) - behind, float(s.max()) + ahead, float(detail.get('grid', 0.02))]])


def _shown(ob, win, span, which):
    """Key the object's hide_render (and hide_viewport) over the frames of the window: a 'near' piece is shown while
    the camera is close to its stretch of the route, its 'far' twin in all the other frames."""
    close = (win['s'] + win['ahead'] > span[0]) & (win['s'] - win['behind'] < span[1])
    hide = ~close if which == 'near' else close
    ob['window'] = which
    last = None
    for f, h in zip(win['frames'].tolist(), hide.tolist()):
        if h != last:
            ob.hide_render = ob.hide_viewport = bool(h)
            ob.keyframe_insert('hide_render', frame=f)
            ob.keyframe_insert('hide_viewport', frame=f)
            last = h


def _curves(ob):
    """The F-curves of an object's own slot of its action, or None where it has none."""
    ad = ob.animation_data
    if ad is None or ad.action is None:
        return None
    slot = getattr(ad, 'action_slot', None)
    if slot is None or not hasattr(ad.action, 'layers'):
        return ad.action.fcurves
    for layer in ad.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(slot)
            if bag is not None:
                return bag.fcurves
    return None


def window(objects, detail):
    """Key the window of fine road again, from a camera's path that is known only now. mesh() keys it when the
    ground is built; where the motion of a scene is data, that is the motion the ground's builder had, and the
    one that was taken may be tens of metres ahead of it or behind it at a frame: the camera then rides over the
    coarse twin. Call this in the shot's setup, after the camera has its final keys.

    objects   the course's objects (what mesh() returned, or all of bpy.data.objects: others are left alone)
    detail    {"path": [[frame, s], ...], "ahead": 40, "behind": 10}, as for mesh()

    Only road that was made fine can be shown fine. Returns {'keyed': the pieces keyed again, 'frames': the frames
    of the path, 'coarse': the frames in which no fine piece lies under the window} and prints one line."""
    win, _ = _window(detail)
    fine, n = np.zeros(len(win['frames']), bool), 0
    for ob in objects:
        if ob is None or 'window' not in ob.keys() or 'span' not in ob.keys():
            continue
        which, span = str(ob['window']), [float(v) for v in ob['span']]
        curves = _curves(ob)
        for fc in [fc for fc in (curves or ()) if fc.data_path in ('hide_render', 'hide_viewport')]:
            curves.remove(fc)
        _shown(ob, win, span, which)
        if which == 'near':
            fine |= (win['s'] + win['ahead'] > span[0]) & (win['s'] - win['behind'] < span[1])
        n += 1
    coarse = int((~fine).sum()) if n else len(fine)
    print('COURSE window: %d pieces keyed again for frames %d to %d%s' % (
        n, int(win['frames'][0]), int(win['frames'][-1]),
        '' if not coarse else '; in %d of these frames the camera is over road that was not made fine (the ground was built for '
        'another path: its builder makes the stretch longer, or the picture has the usual grid there)' % coarse))
    return dict(keyed=n, frames=int(len(fine)), coarse=coarse)


def _slots(ob, C, kind, name):
    """One material slot for every kind of ground among the object's faces (kind: one per face), in the order of
    C.kinds; ob['slots'] names the kinds in that order. The materials NAME_<kind> are empty (no nodes) and shared by
    all the pieces: whoever paves, plants or wets fills them or puts its own into the slot, and leaves the others'."""
    import bpy
    used = np.unique(kind)
    for k in used:
        label = '%s_%s' % (name, C.kinds[int(k)])
        ob.data.materials.append(bpy.data.materials.get(label) or bpy.data.materials.new(label))
    ob.data.polygons.foreach_set('material_index', np.searchsorted(used, kind).astype(np.int32))
    ob['slots'] = [C.kinds[int(k)] for k in used]


def _png(path, a):
    """Write an array as a PNG: (h, w, 3) uint8 as colour, (h, w) uint16 as sixteen-bit grey."""
    import struct
    import zlib
    h, w = a.shape[:2]
    deep = a.dtype == np.uint16
    body = a.astype('>u2').reshape(h, -1).view(np.uint8) if deep else a.reshape(h, -1)
    raw = np.concatenate([np.zeros((h, 1), dtype=np.uint8), body], axis=1).tobytes()

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 16 if deep else 8, 0 if deep else 2, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def detail_maps(C, path, s0, s1, d0=None, d1=None, texel=0.01, cut=0.2):
    """The waves a mesh leaves out, as pictures for a material: the height of the ground less its height without
    the waves shorter than `cut` metres (a mesh of `fine` metres leaves out those under 2 * fine), over the strip
    from s0 to s1 and d0 to d1 (default: the road's width), one texel per `texel` metres. Writes path + '_disp.png'
    (sixteen-bit grey; mid grey is no change, white is +amp metres, black -amp) and path + '_normal.png' (a
    tangent-space normal map: red along s, green to the left). The pictures fit the UV map of the meshes:
    u = (s - s0) / (s1 - s0), v = (d - d0) / (d1 - d0). -> a dict with the two paths, texel (metres per texel),
    size (texels along, across), s0, s1, d0, d1, amp and rms (metres)."""
    hw = float(C._al[:, 0].max())
    d0, d1 = (-hw if d0 is None else float(d0)), (hw if d1 is None else float(d1))
    ns, nd = int(round((s1 - s0) / texel)), int(round((d1 - d0) / texel))
    if ns < 2 or nd < 2 or ns * nd > 64000000:
        raise ValueError('course: detail_maps would be %d x %d texels; give a stretch and a texel that make 2 x 2 to 64 million' % (ns, nd))
    ss, dd = s0 + (np.arange(ns) + 0.5) * texel, d0 + (np.arange(nd) + 0.5) * texel
    h = np.empty((nd, ns))
    for j in range(nd):                                     # a row along s at a time: the memory stays small
        xy = C._beside(ss, np.full(ns, dd[j]))
        h[j] = C.height(xy) - C.height(xy, cut=cut)
    amp = max(float(np.abs(h).max()), 1e-6)
    _png(path + '_disp.png', np.rint((h[::-1] / amp * 0.5 + 0.5) * 65535.0).astype(np.uint16))
    gs, gd = np.gradient(h, texel, axis=1), np.gradient(h, texel, axis=0)
    n = np.stack([-gs, -gd, np.ones_like(h)], axis=2)
    n /= np.sqrt((n * n).sum(axis=2))[:, :, None]
    _png(path + '_normal.png', np.rint((n[::-1] * 0.5 + 0.5) * 255.0).astype(np.uint8))
    return dict(disp=path + '_disp.png', normal=path + '_normal.png', texel=texel, size=[ns, nd], s0=float(s0), s1=float(s1), d0=d0, d1=d1,
                amp=amp, rms=float(np.sqrt(np.mean(h * h))), cut=cut)


def ponds(C, along=0.25, across=0.1, reach=None, least=0.002):
    """Every place on and beside the route where water stands (C.water > 0), as flat pieces of mesh: a list of
    dicts with name, level (metres, the highest of its surface), depth (the deepest water in it), co (n, 3), quads,
    s, d and outline (a polygon in (s, d) round the water, found on the ground itself) with outline_xy. A pond's
    points lie at the water's level; round its edge they lie 2 mm under the ground (never above it), so the ground
    itself cuts the mirror where the water ends. Water nowhere deeper than `least` metres is a film: the material's
    business, no pond. The ground
    is asked every `along` metres along and `across` metres across, out to `reach` metres from the centre line
    (default: the strips). Near a feature that holds water, refine both axes to at most 2.5 cm so a small
    pothole between two coarse rows still has a surface."""
    reach = C._reach0 + 1.0 if reach is None else float(reach)
    srow = np.arange(C._s[0], C._s[-1] + 0.5 * along, along)
    drow = np.arange(-reach, reach + 0.5 * across, across)
    pools = [h for h in C._hollows if h['level'] is not None]
    if pools:
        ss, dd = C.locate(np.array([(h['x'], h['y']) for h in pools]))
        radius = np.array([0.5 * math.hypot(h['la'], h['lb']) for h in pools])

        def refine(axis, step, centres):
            n = int(math.ceil(step / 0.025))
            if n <= 1:
                return axis
            use = np.zeros(len(axis) - 1, bool)
            for mid, r in zip(centres, radius):
                use |= (axis[:-1] <= mid + r) & (axis[1:] >= mid - r)
            extra = axis[:-1][use, None] + np.arange(1, n) * (step / n)
            return np.sort(np.concatenate([axis, extra.ravel()]))
        srow, drow = refine(srow, along, ss), refine(drow, across, dd)
    ns, nd = len(srow), len(drow)
    wat, lev, gnd = np.zeros((ns, nd)), np.full((ns, nd), -1e9), np.zeros((ns, nd))
    for a in range(0, ns, 64):
        ss, dd = np.meshgrid(srow[a:a + 64], drow, indexing='ij')
        u = C.under(C._beside(ss.ravel(), dd.ravel()))
        ok = (np.abs(u.s - ss.ravel()) < 0.05) & (np.abs(u.d - dd.ravel()) < 0.05) & (u.water > 0.0)   # (not what belongs to another stretch)
        wat[a:a + 64], lev[a:a + 64] = np.where(ok, u.water, 0.0).reshape(-1, nd), np.where(ok, u.height + u.water, -1e9).reshape(-1, nd)
        gnd[a:a + 64] = u.height.reshape(-1, nd)
    wet = wat > 0.0
    cell = wet[:-1, :-1] | wet[1:, :-1] | wet[:-1, 1:] | wet[1:, 1:]            # a cell with a wet corner carries water
    label, parent = np.full(cell.shape, -1, dtype=np.int64), []

    def root(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k
    for i in np.flatnonzero(cell.any(axis=1)):              # runs of wet cells across, joined to the runs of the row before
        row = np.concatenate([[False], cell[i], [False]])
        for a, b in zip(np.flatnonzero(row[1:] & ~row[:-1]), np.flatnonzero(~row[1:] & row[:-1])):
            k = len(parent)
            parent.append(k)
            if i:
                for other in np.unique(label[i - 1, a:b][label[i - 1, a:b] >= 0]):
                    parent[root(int(other))] = root(k)
            label[i, a:b] = k
    out = []
    ci, cj = np.nonzero(label >= 0)
    if not len(ci):
        return out
    which = np.array([root(k) for k in range(len(parent))], dtype=np.int64)[label[ci, cj]]
    order = np.argsort(which, kind='stable')
    ci, cj, which = ci[order], cj[order], which[order]
    cuts = np.concatenate([[0], np.flatnonzero(which[1:] != which[:-1]) + 1, [len(which)]])
    for a, b in zip(cuts[:-1], cuts[1:]):
        ii, jj = ci[a:b], cj[a:b]
        i0, j0 = int(ii.min()), int(jj.min())
        li, lj = ii - i0, jj - j0                           # the pond in a window of its own
        box = (int(li.max()) + 2, int(lj.max()) + 2)
        w, z = wat[i0:i0 + box[0], j0:j0 + box[1]], lev[i0:i0 + box[0], j0:j0 + box[1]]
        corner = np.zeros(box, dtype=bool)
        for di, dj in ((0, 0), (1, 0), (0, 1), (1, 1)):
            corner[li + di, lj + dj] = True
        deepest = float(w[corner].max())
        if deepest <= least:                                # (nowhere deeper than `least`: no pond)
            continue
        vi, vj = np.nonzero(corner)
        num = np.full(box, -1, dtype=np.int64)
        num[vi, vj] = np.arange(len(vi))
        zz = z[vi, vj].copy()
        dry = np.flatnonzero(zz < -1e8)                     # a dry corner takes the level of the water next to it, but stays
        for di in (-1, 0, 1):                               # under the ground there: the ground cuts the mirror, not the mesh's rim
            for dj in (-1, 0, 1):
                zz[dry] = np.maximum(zz[dry], z[np.clip(vi[dry] + di, 0, box[0] - 1), np.clip(vj[dry] + dj, 0, box[1] - 1)])
        zz[dry] = np.minimum(zz[dry], gnd[i0 + vi[dry], j0 + vj[dry]] - 0.002)
        ps, pd = srow[i0 + vi], drow[j0 + vj]
        quads = np.stack([num[li, lj], num[li + 1, lj], num[li + 1, lj + 1], num[li, lj + 1]], axis=1)
        rows = np.unique(ii)                                # the outline: along one side of the water and back along the other
        lo, hi = np.array([jj[ii == i].min() for i in rows]), np.array([jj[ii == i].max() + 1 for i in rows])
        edge = []
        for q0, q1 in ((lo, lo + 1), (hi, hi - 1)):         # between a dry point and a wet one: halve until the edge is found
            e0, e1 = drow[q0], drow[q1]
            for _ in range(10):
                mid = 0.5 * (e0 + e1)
                on = C.water(C._beside(srow[rows], mid)) > 0.0
                e0, e1 = np.where(on, e0, mid), np.where(on, mid, e1)
            edge.append(0.5 * (e0 + e1))
        poly = np.concatenate([np.stack([srow[rows], edge[0]], axis=1), np.stack([srow[rows], edge[1]], axis=1)[::-1]])
        out.append(dict(name='pond_%02d' % len(out), level=float(zz.max()), depth=deepest, co=np.concatenate([C._beside(ps, pd), zz[:, None]], axis=1),
                        quads=quads, s=ps, d=pd, outline=poly.tolist(), outline_xy=C._beside(poly[:, 0], poly[:, 1]).tolist()))
    return out


def water_mesh(C, name='WATER', collection=None, along=0.25, across=0.1, reach=None, least=0.002):
    """(Blender) A flat object NAME_pond_00 ... for every place where water stands on or beside the route (see
    ponds()), with attributes s and d, a UV map in metres and the custom properties level and outline (x, y pairs);
    and NAME_sea over the land where the description has a water level for the whole ground. The builder gives them
    the water's material: a real mirror, cut by the ground where the water ends. Returns the objects."""
    import bpy
    coll = collection or bpy.context.scene.collection
    parts = ponds(C, along=along, across=across, reach=reach, least=least)
    if C._sea is not None:
        far = C._far
        x0, x1, y0, y1 = C._x.min() - far, C._x.max() + far, C._y.min() - far, C._y.max() + far
        co = np.array([[x0, y0, C._sea], [x1, y0, C._sea], [x1, y1, C._sea], [x0, y1, C._sea]])
        parts.append(dict(name='sea', level=float(C._sea), co=co, quads=np.array([[0, 1, 2, 3]]), s=co[:, 0], d=co[:, 1], outline_xy=co[:, :2].tolist()))
    objs = []
    for p in parts:
        me = bpy.data.meshes.new('%s_%s' % (name, p['name']))
        me.from_pydata(p['co'].tolist(), [], p['quads'].tolist())
        me.update()
        me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), dtype=bool))
        me.attributes.new('s', 'FLOAT', 'POINT').data.foreach_set('value', np.asarray(p['s'], dtype=np.float32))
        me.attributes.new('d', 'FLOAT', 'POINT').data.foreach_set('value', np.asarray(p['d'], dtype=np.float32))
        me.attributes.new('kind', 'INT', 'POINT').data.foreach_set('value', np.full(len(p['co']), C.kinds.index('water'), dtype=np.int32))
        uv = np.stack([p['s'], p['d']], axis=1)[p['quads'].ravel()]
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.astype(np.float32).ravel())
        ob = bpy.data.objects.new(me.name, me)
        ob['level'], ob['outline'] = float(p['level']), [float(v) for q in p['outline_xy'] for v in q]
        ob['kinds'], ob['part'] = list(C.kinds), 'water'
        _slots(ob, C, np.full(len(me.polygons), C.kinds.index('water')), name)
        coll.objects.link(ob)
        objs.append(ob)
    return objs


# ------------------------------------------------------------------ a map picture, without Blender
FONT = {'0': '0E11131519110E', '1': '040C040404040E', '2': '0E11010204081F', '3': '1F02040201110E', '4': '02060A121F0202',
        '5': '1F101E0101110E', '6': '0608101E11110E', '7': '1F010204080808', '8': '0E11110E11110E', '9': '0E11110F01020C',
        'A': '0E1111111F1111', 'B': '1E11111E11111E', 'C': '0E11101010110E', 'D': '1C12111111121C', 'E': '1F10101E10101F',
        'F': '1F10101E101010', 'G': '0E11101711110F', 'H': '1111111F111111', 'I': '0E04040404040E', 'J': '0702020202120C',
        'K': '11121418141211', 'L': '1010101010101F', 'M': '111B1515111111', 'N': '11111915131111', 'O': '0E11111111110E',
        'P': '1E11111E101010', 'Q': '0E11111115120D', 'R': '1E11111E141211', 'S': '0F10100E01011E', 'T': '1F040404040404',
        'U': '1111111111110E', 'V': '11111111110A04', 'W': '1111111515150A', 'X': '11110A040A1111', 'Y': '1111110A040404',
        'Z': '1F01020408101F', ' ': '00000000000000', '.': '00000000000C0C', '-': '0000001F000000', '+': '0004041F040400',
        '%': '18190204081303', '/': '00010204081000', ':': '000C0C000C0C00', '(': '02040808080402', ')': '08040202020408',
        ',': '000000000C0408', '=': '00001F001F0000', '_': '0000000000001F'}
TINT = dict(asphalt=(92, 92, 98), concrete=(172, 172, 166), patch=(62, 62, 68), paving=(142, 122, 112), gravel=(176, 162, 136),
            dirt=(152, 116, 82), mud=(106, 82, 58), sand=(216, 202, 152), grass=(122, 160, 92), forest=(72, 112, 72),
            rock=(136, 136, 130), snow=(240, 240, 245), ice=(202, 226, 240), water=(72, 122, 182), wood=(152, 112, 72), metal=(122, 132, 142))


class Canvas:
    """A small picture to draw lines and capital letters on, saved as PNG with the standard library alone."""

    def __init__(self, w, h, bg=(255, 255, 255)):
        self.a = np.empty((h, w, 3), dtype=np.uint8)
        self.a[:] = bg

    def line(self, x, y, colour, width=1):
        x, y = np.asarray(x, dtype=np.float64), np.asarray(y, dtype=np.float64)
        if len(x) < 2:
            return
        n = np.maximum(np.ceil(np.maximum(np.abs(np.diff(x)), np.abs(np.diff(y))) * 1.5), 1).astype(np.int64)
        seg = np.repeat(np.arange(len(n)), n)
        t = (np.arange(len(seg)) - np.repeat(np.cumsum(n) - n, n)) / np.repeat(n, n)
        px, py = x[seg] + t * (x[seg + 1] - x[seg]), y[seg] + t * (y[seg + 1] - y[seg])
        r = (width - 1) / 2.0
        k = int(math.ceil(r))
        for oy in range(-k, k + 1):
            for ox in range(-k, k + 1):
                if ox * ox + oy * oy <= r * r + 0.3:
                    ix, iy = np.rint(px).astype(np.int64) + ox, np.rint(py).astype(np.int64) + oy
                    ok = (ix >= 0) & (ix < self.a.shape[1]) & (iy >= 0) & (iy < self.a.shape[0])
                    self.a[iy[ok], ix[ok]] = colour

    def rect(self, x0, y0, x1, y1, colour):
        self.a[max(int(y0), 0):max(int(y1), 0), max(int(x0), 0):max(int(x1), 0)] = colour

    def text(self, x, y, words, colour=(0, 0, 0), size=2, halo=None):
        x, y = int(round(x)), int(round(y))
        for ch in str(words).upper():
            rows = FONT.get(ch, FONT['-'])
            for r in range(7):
                bits = int(rows[2 * r:2 * r + 2], 16)
                for c in range(5):
                    if bits & (16 >> c):
                        if halo is not None:
                            self.rect(x + c * size - 1, y + r * size - 1, x + (c + 1) * size + 1, y + (r + 1) * size + 1, halo)
            for r in range(7):
                bits = int(rows[2 * r:2 * r + 2], 16)
                for c in range(5):
                    if bits & (16 >> c):
                        self.rect(x + c * size, y + r * size, x + (c + 1) * size, y + (r + 1) * size, colour)
            x += 6 * size

    def save(self, path):
        import struct
        import zlib
        h, w = self.a.shape[:2]
        raw = np.concatenate([np.zeros((h, 1), dtype=np.uint8), self.a.reshape(h, w * 3)], axis=1).tobytes()

        def chunk(tag, data):
            return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
        with open(path, 'wb') as f:
            f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                    + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def _nice(span, about=8):
    """A round step (1, 2 or 5 times a power of ten) that divides `span` into about `about` parts."""
    raw = span / about
    p = 10.0 ** math.floor(math.log10(max(raw, 1e-9)))
    return p * min((1.0, 2.0, 5.0, 10.0), key=lambda m: abs(m * p - raw))


def map(C, path, size=(1800, 1240), margin=40.0):
    """Write a map of the course as a PNG: the plan (kinds of surface as colours, the relief shaded, distances
    every 50 or 100 m, bends with their radius, single features by name) and below it the long section (the level
    line, grades in per cent, kinds along the route, features). No Blender."""
    w, h = size
    cv = Canvas(w, h, (250, 250, 248))
    top, sec = 46, int(h * 0.27)
    ph = h - top - sec - 30
    x0, x1, y0, y1 = C._x.min() - margin, C._x.max() + margin, C._y.min() - margin, C._y.max() + margin
    sc = min((w - 20) / (x1 - x0), ph / (y1 - y0))
    cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)

    def to(x, y):
        return w / 2 + (np.asarray(x) - cx) * sc, top + ph / 2 - (np.asarray(y) - cy) * sc
    placed = []

    def label(x, y, words, colour, halo=None):              # a name, moved down while it would lie on an earlier one
        for _ in range(8):
            if not any(abs(y - q) < 17 and x < p + pw + 6 and p < x + 12 * len(words) + 6 for p, q, pw in placed):
                break
            y += 17
        placed.append((x, y, 12 * len(words)))
        cv.text(x, y, words, colour, 2, halo=halo)
    ix, iy = np.meshgrid(np.arange(w), np.arange(top, top + ph))
    wx, wy = cx + (ix - w / 2) / sc, cy - (iy - top - ph / 2) / sc
    xy = np.stack([wx.ravel(), wy.ravel()], axis=1)
    kind = C.kind(xy).reshape(ph, w)
    z = C.height(xy, level=True).reshape(ph, w)
    gy, gx = np.gradient(z, 1.0 / sc)
    shade = np.clip(0.82 + 1.6 * (-gx * 0.7 + gy * 0.7), 0.45, 1.25)       # light from the north-west (the picture's rows run south)
    tint = np.array([TINT.get(k, (150, 150, 150)) for k in C.kinds], dtype=np.float64)
    cv.a[top:top + ph] = np.clip(tint[kind] * shade[:, :, None], 0, 255).astype(np.uint8)
    zstep = _nice(max(float(z.max() - z.min()), 1.0), 10)                  # contour lines of the made level
    band = np.floor(z / zstep)
    edge = np.zeros(z.shape, dtype=bool)
    edge[:-1, :] |= band[:-1, :] != band[1:, :]
    edge[:, :-1] |= band[:, :-1] != band[:, 1:]
    cv.a[top:top + ph][edge] = (cv.a[top:top + ph][edge] * 0.72).astype(np.uint8)
    cv.text(12, 12, '%s   %.0f M   WIDTH %.1f M   Z %.1f TO %.1f M   CONTOURS %g M' % (C.name, C.length, 2 * float(C._al[:, 0].mean()), C._z.min(), C._z.max(), zstep), (20, 20, 20), 3)
    tick = 100.0 if C.length > 700 else 50.0
    for sv in np.arange(0.0, C.length + 1e-6, tick):
        a = C.at(sv)
        hwv = float(np.interp(sv, C._s, C._al[:, 0]))
        n = np.array([-a.tan[1], a.tan[0]]) / math.hypot(a.tan[0], a.tan[1])
        px, py = to(a.pos[0] + n[0] * np.array([-hwv - 3, hwv + 3]), a.pos[1] + n[1] * np.array([-hwv - 3, hwv + 3]))
        cv.line(px, py, (255, 255, 255), 2)
        label(px[1] + 4, py[1] - 6, '%d' % sv, (255, 255, 255), (30, 30, 30))
    for p in C.pieces:
        if p.get('radius'):
            a = C.at(0.5 * (p['s0'] + p['s1']))
            px, py = to(a.pos[0], a.pos[1])
            label(float(px) - 14, float(py) + 10, 'R%g' % p['radius'], (255, 240, 150), (30, 30, 30))
    for f in C.features():
        px, py = to(f['at'][0], f['at'][1])
        cv.rect(float(px) - 4, float(py) - 4, float(px) + 4, float(py) + 4, (220, 40, 40))
        label(float(px) + 8, float(py) - 6, str(f.get('name') or f['kind']), (255, 255, 255), (120, 20, 20))
    bar = _nice((x1 - x0) / 4, 1)
    cv.rect(20, top + ph - 26, 20 + bar * sc, top + ph - 20, (255, 255, 255))
    cv.text(20, top + ph - 16, '%g M' % bar, (255, 255, 255), 2, halo=(30, 30, 30))
    cv.text(w - 60, top + 10, 'N', (255, 255, 255), 3, halo=(30, 30, 30))
    cv.line([w - 52, w - 52], [top + 70, top + 36], (255, 255, 255), 3)
    # the long section
    sy0, sy1, sx0, sx1 = top + ph + 34, h - 44, 70, w - 20
    s = np.linspace(0.0, C.length, sx1 - sx0 + 1)
    a = C.at(s)
    zl = a.pos[:, 2]
    zr = C.height(a.pos[:, :2])
    zlo, zhi = min(zl.min(), zr.min()), max(zl.max(), zr.max())
    pad = max(0.6, 0.08 * (zhi - zlo))
    zlo, zhi = zlo - pad, zhi + pad

    def sx(v):
        return sx0 + np.asarray(v) / C.length * (sx1 - sx0)

    def sy(v):
        return sy1 - (np.asarray(v) - zlo) / (zhi - zlo) * (sy1 - sy0)
    cv.rect(sx0, sy0, sx1, sy1, (255, 255, 255))
    zs = _nice(zhi - zlo, 5)
    for zv in np.arange(math.ceil(zlo / zs) * zs, zhi, zs):
        cv.line([sx0, sx1], [sy(zv), sy(zv)], (225, 225, 225), 1)
        cv.text(8, float(sy(zv)) - 6, '%g' % zv, (60, 60, 60), 2)
    for sv in np.arange(0.0, C.length + 1e-6, tick):
        cv.line([sx(sv), sx(sv)], [sy0, sy1], (225, 225, 225), 1)
        cv.text(float(sx(sv)) - 10, sy1 + 22, '%d' % sv, (60, 60, 60), 2)
    kk = C.kind(a.pos[:, :2])
    for i in range(len(s)):
        cv.a[sy1 + 2:sy1 + 14, sx0 + i] = TINT.get(C.kinds[kk[i]], (150, 150, 150))
    cv.line(sx(s), sy(zr), (150, 150, 150), 1)
    cv.line(sx(s), sy(zl), (30, 30, 30), 2)
    for p in C.pieces:
        mid = 0.5 * (p['s0'] + p['s1'])
        gr = float(C.at(mid).grade)
        if p['s1'] - p['s0'] > C.length / 30:
            cv.text(float(sx(mid)) - 16, sy0 + 4, '%+.1f%%' % (100 * gr), (0, 90, 160), 2)
        if p.get('radius'):
            cv.text(float(sx(mid)) - 12, sy0 + 22, 'R%g' % p['radius'], (150, 90, 0), 2)
        cv.line([sx(p['s0']), sx(p['s0'])], [sy0, sy0 + 10], (120, 120, 120), 1)
    for f in C.features():
        if 's' in f:
            cv.line([sx(f['s']), sx(f['s'])], [sy0 + 40, sy1], (220, 40, 40), 1)
            label(float(sx(f['s'])) + 3, sy0 + 42, str(f.get('name') or f['kind']), (180, 30, 30))
    cv.text(sx0, top + ph + 12, 'LONG SECTION: LEVEL LINE (BLACK), GROUND ON THE CENTRE LINE (GREY), GRADE IN PER CENT, HEIGHTS %.0f TIMES THE LENGTHS'
            % (((sy1 - sy0) / (zhi - zlo)) / ((sx1 - sx0) / C.length)), (40, 40, 40), 2)
    cv.save(path)
    return path
