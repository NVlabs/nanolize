# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What the skin of the shared hand carries at close range, computed as three small maps (numpy only).

A correct skeleton with smooth skin reads as a mannequin. The maps add what a real hand shows at arm's length:
tendons and veins on the back, folds across the knuckles, the creases of the fingers and of the palm, nails
with a plate, a groove, a half-moon and a free edge, and colour that is not even (redder knuckles and
fingertips, paler palm, bluish veins, mottling). Everything is placed from the hand's own joints, so it sits
where anatomy puts it; `seed` changes the course of the veins and the mottling, so two people do not share a
hand. The fine furrows of the skin (a third of a millimetre) are left to the material, which makes them in 3D.

    maps = skin.bake(hand, res=1024, seed=0, tone=(0.80, 0.60, 0.47))
    maps["height"]   res x res, metres (positive = raised)
    maps["color"]    res x res x 3, sRGB 0..1
    maps["mask"]     res x res x 3: nail plate, fold or crease, palm side
    maps["uv"]       one (u, v) per face corner, the layout the maps are drawn in
"""
import numpy as np

FINGERS = ("index", "middle", "ring", "little")
DIGITS = ("thumb",) + FINGERS


def layout(h):
    """Face-corner UVs of the hand, laid out again for these maps: the islands of the source atlas (back, palm,
    nails, ...) are each scaled to the size they have on the skin and packed into the square, so that a texel
    is the same size everywhere."""
    if getattr(h, "_closeup_uv", None) is not None:
        return h._closeup_uv
    uv = h.loop_uv
    nf = len(h.face_len)
    start = np.concatenate([[0], np.cumsum(h.face_len)])
    par = list(range(nf))
    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    edge = {}
    for f in range(nf):
        idx = h.loop_vert[start[f]:start[f + 1]]
        fu = uv[start[f]:start[f + 1]]
        n = len(idx)
        for i in range(n):
            a, b = int(idx[i]), int(idx[(i + 1) % n])
            key = (min(a, b), max(a, b))
            ua, ub = (fu[i], fu[(i + 1) % n]) if a < b else (fu[(i + 1) % n], fu[i])
            if key in edge:
                g, va, vb = edge[key]
                if np.abs(va - ua).max() < 1e-6 and np.abs(vb - ub).max() < 1e-6:
                    par[find(f)] = find(g)
            else:
                edge[key] = (f, ua, ub)
    V = h.V / h.scale
    groups = {}
    for f in range(nf):
        groups.setdefault(find(f), []).append(f)
    boxes, out = [], np.zeros_like(uv)
    for faces in groups.values():
        loops = np.concatenate([np.arange(start[f], start[f + 1]) for f in faces])
        a_uv = a_3d = 0.0
        for f in faces:
            fu = uv[start[f]:start[f + 1]]
            fv = V[h.loop_vert[start[f]:start[f + 1]]]
            for j in range(1, len(fu) - 1):
                a_uv += 0.5 * abs(float(np.cross(fu[j] - fu[0], fu[j + 1] - fu[0])))
                a_3d += 0.5 * float(np.linalg.norm(np.cross(fv[j] - fv[0], fv[j + 1] - fv[0])))
        if a_uv < 1e-12:                                   # the fan that closes the cut: no room needed
            continue
        k = np.sqrt(a_3d / a_uv)
        lo = uv[loops].min(axis=0)
        size = (uv[loops].max(axis=0) - lo) * k
        boxes.append((size, loops, lo, k))
    margin = 0.0025
    boxes.sort(key=lambda t: -t[0][1])
    widest = max(b[0][0] for b in boxes) + margin
    best = None
    for width in (widest, widest * 1.2, widest * 1.5, widest * 2.0):   # try a few shelf widths, keep the tightest
        x = y = row = 0.0
        spots = []
        for size, loops, lo, k in boxes:
            if x + size[0] + margin > width and x > 0:
                x, y, row = 0.0, y + row + margin, 0.0
            spots.append((x, y))
            x += size[0] + margin
            row = max(row, size[1])
        extent = max(width, y + row)
        if best is None or extent < best[0]:
            best = (extent, spots)
    extent, spots = best
    for (size, loops, lo, k), (x, y) in zip(boxes, spots):
        out[loops] = (uv[loops] - lo) * k + np.array([x, y])
    out = out / extent * 0.98 + 0.01
    done = np.zeros(len(uv), dtype=bool)
    for _, loops, _, _ in boxes:
        done[loops] = True
    out[~done] = 0.002
    h._closeup_uv = out
    return out


def _noise(P, freq, seed, octaves=3):
    """Smooth pseudo-noise in about -1..1: sums of sines in random directions (cheap, seamless in 3D)."""
    rng = np.random.default_rng(seed)
    out = np.zeros(len(P))
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        for _ in range(6):
            d = rng.normal(size=3)
            d /= np.linalg.norm(d)
            out += amp * np.sin(P @ d * (2 * np.pi * freq * (2 ** o)) * rng.uniform(0.7, 1.3) + rng.uniform(0, 2 * np.pi))
        tot += amp * 6
        amp *= 0.5
    return out / tot * 2.4


def _seg(P, a, b):
    """Distance of points (n x 2) to the segment a-b and the position along it (0..1)."""
    ab = b - a
    t = np.clip(((P - a) @ ab) / max(1e-12, ab @ ab), 0.0, 1.0)
    return np.linalg.norm(P - (a + np.outer(t, ab)), axis=1), t


def _line(P, pts):
    """Distance to a polyline and the position along it (0..1 over the whole line)."""
    pts = np.asarray(pts, dtype=float)
    best, where = np.full(len(P), 1e9), np.zeros(len(P))
    n = len(pts) - 1
    for i in range(n):
        d, t = _seg(P, pts[i], pts[i + 1])
        m = d < best
        best[m], where[m] = d[m], (i + t[m]) / n
    return best, where


def _smooth(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _curve(pts, n=14):
    """A smooth curve through a few points (Catmull-Rom), as a polyline."""
    pts = np.asarray(pts, dtype=float)
    p = np.concatenate([pts[:1], pts, pts[-1:]])
    out = []
    for i in range(1, len(p) - 2):
        for u in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * ((2 * p[i]) + (-p[i - 1] + p[i + 1]) * u + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * u * u
                              + (-p[i - 1] + 3 * p[i] - 3 * p[i + 1] + p[i + 2]) * u ** 3))
    out.append(pts[-1])
    return np.array(out)


def raster(h, res):
    """For every texel of the layout: which point of the rest skin it shows. Returns (covered mask,
    rest position res x res x 3, dominant bone res x res)."""
    uv = layout(h) * res
    V = h.V / h.scale
    P = np.zeros((res, res, 3), dtype=np.float32)
    B = np.full((res, res), -1, dtype=np.int16)
    k = 0
    for n in h.face_len:
        idx = h.loop_vert[k:k + n]
        fuv = uv[k:k + n]
        k += n
        for j in range(1, n - 1):
            tri = (0, j, j + 1)
            a, b, c = fuv[tri[0]], fuv[tri[1]], fuv[tri[2]]
            x0, x1 = int(np.floor(min(a[0], b[0], c[0]))) - 1, int(np.ceil(max(a[0], b[0], c[0]))) + 1
            y0, y1 = int(np.floor(min(a[1], b[1], c[1]))) - 1, int(np.ceil(max(a[1], b[1], c[1]))) + 1
            x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, res), min(y1, res)
            if x1 <= x0 or y1 <= y0:
                continue
            det = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(det) < 1e-9:
                continue
            xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
            w0 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / det
            w1 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / det
            w2 = 1.0 - w0 - w1
            m = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
            if not m.any():
                continue
            vi = [idx[t] for t in tri]
            pos = w0[..., None] * V[vi[0]] + w1[..., None] * V[vi[1]] + w2[..., None] * V[vi[2]]
            top = np.argmax(np.stack([w0, w1, w2]), axis=0)
            bone = np.array([h.region[v] for v in vi])[top]
            sub = P[y0:y1, x0:x1]
            sub[m] = pos[m]
            subb = B[y0:y1, x0:x1]
            subb[m] = bone[m]
    return B >= 0, P, B


def _pad(arr, covered, rounds=6):
    """Spread the values a few texels beyond the islands, so that filtering does not pull in empty texels."""
    a = arr.astype(np.float32).copy()
    c = covered.copy()
    for _ in range(rounds):
        acc = np.zeros_like(a)
        cnt = np.zeros(c.shape, dtype=np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            sc = np.roll(c, (dy, dx), axis=(0, 1))
            sa = np.roll(a, (dy, dx), axis=(0, 1))
            acc += sa * (sc[..., None] if a.ndim == 3 else sc)
            cnt += sc
        new = (~c) & (cnt > 0)
        if a.ndim == 3:
            a[new] = acc[new] / cnt[new][:, None]
        else:
            a[new] = acc[new] / cnt[new]
        c = c | new
    return a


def bake(h, res=1024, seed=0, tone=(0.80, 0.60, 0.47), detail=1.0):
    covered, Pm, Bm = raster(h, res)
    P = Pm[covered].astype(float)                       # asset metres, left-hand frame
    bone = Bm[covered].astype(int)
    ix, s = h.ix, h.scale
    H_, T_ = h.head / s, h.tail / s
    XY = P[:, :2]
    n = len(P)
    rng = np.random.default_rng(seed)
    height = np.zeros(n)
    fold = np.zeros(n)                                   # folds and creases (for colour and roughness)
    red = np.zeros(n)
    vein = np.zeros(n)

    # ---- which side of the hand, per texel
    back = np.zeros(n)
    for b, i in ix.items():
        m = bone == i
        if not m.any():
            continue
        if b in ("forearm", "hand") or b.endswith(".0"):
            mid = 0.5 * (H_[i] + T_[i])
            back[m] = _smooth((P[m] - mid)[:, 2], -0.004, 0.004)
        else:
            up = (P[m] - H_[i]) @ h.n[b]
            back[m] = _smooth(up, -0.3 * h.radius.get(b, 0.008 * s) / s, 0.3 * h.radius.get(b, 0.008 * s) / s)
    palm = 1.0 - back
    in_hand = np.isin(bone, [ix["hand"], ix["forearm"], ix["thumb.1"]] + [ix[f + ".0"] for f in FINGERS]
                      + [ix[f + ".1"] for f in FINGERS])
    K = {f: H_[ix[f + ".1"]] for f in FINGERS}

    # ---- back of the hand: tendons to the knuckles, veins between them
    for f in FINGERS:
        k = K[f][:2]
        conv = np.array([0.014, 0.50 * k[1] - 0.002])
        line = _curve([conv, 0.5 * (conv + k) + np.array([0.0, 0.10 * k[1]]), k - np.array([0.006, 0.0])])
        d, t = _line(XY, line)
        ridge = np.exp(-(d / 0.0026) ** 2) * np.sin(np.pi * np.clip(t, 0, 1)) ** 0.9
        height += 0.00024 * ridge * back * in_hand
    order = [K[f][:2] for f in FINGERS]
    veins = []
    wob = lambda: rng.uniform(-0.0035, 0.0035)
    for a, b in zip(order[:-1], order[1:]):
        start = 0.5 * (a + b) - np.array([0.010 + wob(), 0.0])
        mid = np.array([0.058 + wob(), 0.55 * start[1] + 0.25 * (a[1] + b[1]) * 0.5 + wob()])
        low = np.array([0.036 + wob(), 0.40 * start[1] + wob()])
        veins.append(_curve([start, 0.5 * (start + mid) + np.array([0, wob()]), mid, low]))
    join = np.array([0.030 + wob(), 0.012 + wob()])
    veins.append(_curve([veins[1][-1], join, np.array([0.006, 0.010 + wob()])]))
    veins.append(_curve([veins[0][-1], np.array([0.022, -0.006 + wob()]), np.array([0.004, -0.008 + wob()])]))
    veins.append(_curve([veins[2][-1], 0.5 * (veins[2][-1] + join) + np.array([0, wob()]), join]))
    for line in veins:
        d, t = _line(XY, line)
        v = np.exp(-(d / 0.0015) ** 2) * back * in_hand
        vein = np.maximum(vein, v)
    height += 0.00030 * vein
    # a few fine veins run on over the wrist and the forearm stub
    for y0 in (-0.012, 0.004, 0.016):
        line = _curve([np.array([0.008, y0 + wob()]), np.array([-0.03, y0 * 1.2 + wob()]), np.array([-0.08, y0 * 1.5 + wob()])])
        d, t = _line(XY, line)
        v = 0.6 * np.exp(-(d / 0.0016) ** 2) * back * (bone == ix["forearm"])
        vein = np.maximum(vein, v)
        height += 0.00018 * v

    # ---- knuckles: folds across the back of the joint, creases on the palm side
    for dg in DIGITS:
        for j, depth_b, depth_p, reach in ((2, 0.00018, 0.00034, 0.0075), (3, 0.00012, 0.00028, 0.0055)):
            b = dg + ".%d" % j
            m = np.isin(bone, [ix[dg + ".%d" % q] for q in (1, 2, 3)])
            if not m.any():
                continue
            rel = P[m] - H_[ix[b]]
            u, v = rel @ h.d[b], rel @ h.s[b]
            r = np.sqrt(u * u + (0.33 * v) ** 2)
            nz = _noise(P[m], 160.0, seed + 11 + j, 2)
            # short lines across the digit, of unequal spacing, length and depth: skin that is spare over a
            # straight joint lies in folds across it (rings around the joint read as the grain of wood)
            lines = (0.5 + 0.5 * np.cos(2 * np.pi * (u + 0.0005 * nz) / 0.0019)) ** 3
            lines *= np.clip(0.55 + 0.9 * _noise(P[m], 70.0, seed + 31 + j, 2), 0.0, 1.0)
            env = np.exp(-(u / (0.6 * reach)) ** 2) * _smooth(np.abs(v), 0.011, 0.005)
            fb = lines * env * back[m] ** 3                  # folds lie on the back of a joint, not on its sides
            cr = (np.exp(-(u / 0.00045) ** 2) + 0.55 * np.exp(-((u - 0.0016) / 0.0004) ** 2) * (j == 2)) * palm[m]
            cr *= _smooth(np.abs(v), 0.010, 0.006)
            height[m] -= depth_b * fb + depth_p * cr
            fold[m] = np.maximum(fold[m], np.maximum(fb * 0.5, cr))
            red[m] += 0.35 * np.exp(-(r / (reach * 1.3)) ** 2) * back[m]
        if dg != "thumb":                                 # the crease where the finger leaves the palm
            b = dg + ".1"
            m = np.isin(bone, [ix[dg + ".1"], ix[dg + ".0"]])
            rel = P[m] - (H_[ix[b]] + h.d[b] * 0.55 * np.linalg.norm(T_[ix[b]] - H_[ix[b]]))
            u, v = rel @ h.d[b], rel @ h.s[b]
            cr = np.exp(-(u / 0.0005) ** 2) * palm[m] * _smooth(np.abs(v), 0.010, 0.006)
            height[m] -= 0.00028 * cr
            fold[m] = np.maximum(fold[m], cr)
            # the big knuckle on the back: a soft dome with a few folds and some red
            rel = P[m] - H_[ix[b]]
            r = np.sqrt((rel @ h.d[b]) ** 2 + (0.6 * (rel @ h.s[b])) ** 2)
            dome = np.exp(-(r / 0.0085) ** 2) * back[m]
            nz = _noise(P[m], 220.0, seed + 5, 2)
            height[m] += 0.00030 * dome - 0.00008 * dome * (0.5 + 0.5 * np.cos(2 * np.pi * (rel @ h.d[b] + 0.0006 * nz) / 0.0023)) ** 2
            red[m] += 0.30 * dome

    # ---- palm: the three big creases and finer lines
    ki, km, kr, kl = (K[f][:2] for f in FINGERS)
    sgn = 1.0 if kl[1] > ki[1] else -1.0                 # +1 for the asset's left hand: little finger at +Y
    creases = [
        (_curve([kl + np.array([-0.010, 0.010 * sgn]), kr + np.array([-0.017, 0.002 * sgn]), km + np.array([-0.014, 0.0]),
                 0.5 * (km + ki) + np.array([-0.004, 0.0])]), 0.00036, 0.00055),
        (_curve([ki + np.array([-0.016, -0.011 * sgn]), km + np.array([-0.028, -0.002 * sgn]), kr + np.array([-0.038, 0.004 * sgn]),
                 kl + np.array([-0.040, 0.004 * sgn])]), 0.00032, 0.00055),
        (_curve([ki + np.array([-0.018, -0.010 * sgn]), np.array([0.058, -0.010 * sgn]), np.array([0.036, -0.004 * sgn]),
                 np.array([0.010, -0.006 * sgn])]), 0.00038, 0.0006),
    ]
    for line, depth, width in creases:
        d, t = _line(XY, line)
        cr = np.exp(-(d / width) ** 2) * palm * in_hand * np.sin(np.pi * np.clip(t, 0.02, 0.98)) ** 0.35
        height -= depth * cr
        fold = np.maximum(fold, cr)
    fine_lines = np.abs(_noise(P, 55.0, seed + 3, 3))
    height -= 0.00003 * _smooth(fine_lines, 0.12, 0.0) * palm * in_hand * (bone != ix["forearm"])
    red += 0.22 * palm * in_hand * (0.5 + 0.5 * _noise(P, 16.0, seed + 9, 2))

    # ---- nails
    plate = np.zeros(n)
    nail_col = np.zeros((n, 3))
    for dg in DIGITS:
        b = dg + ".3"
        m = bone == ix[b]
        if not m.any():
            continue
        tipv = np.where(h.region == ix[b])[0]
        Vt = h.V[tipv] / s - H_[ix[b]]
        L3 = np.linalg.norm(T_[ix[b]] - H_[ix[b]])
        a_t = Vt @ h.d[b] / L3
        halfw = 0.5 * np.ptp(Vt[(a_t > 0.4) & (a_t < 0.8)] @ h.s[b])
        up_t, endmax = Vt @ h.n[b], a_t.max()
        # the middle and the half thickness of the fingertip at each place along the bone: the bone does not run
        # through the middle of the tip (least of all in the thumb), and the nail lies on the back of the
        # section it is on, not where the whole segment is highest
        grid = np.linspace(0.3, endmax, 10)
        mid_g, half_g = [], []
        for g in grid:
            w = np.abs(a_t - g) < 0.14
            lo_, hi_ = (up_t[w].min(), up_t[w].max()) if w.sum() >= 4 else (up_t.min(), up_t.max())
            mid_g.append(0.5 * (lo_ + hi_))
            half_g.append(max(0.5 * (hi_ - lo_), 0.001))
        rel = P[m] - H_[ix[b]]
        x = (rel @ h.s[b]) / (0.78 * halfw)
        # the plate starts 0.44 of the last bone from the joint and ends short of the tip: a trimmed nail lies
        # on the back of the fingertip and does not wrap over its end
        along = (rel @ h.d[b]) / L3
        y = (along - 0.44) / (endmax - 0.10 - 0.44)
        z = ((rel @ h.n[b]) - np.interp(along, grid, mid_g)) / np.interp(along, grid, half_g)
        rr = np.abs(x) ** 4 + (np.abs(y - 0.52) / 0.50) ** 4
        top = _smooth(z, 0.40, 0.62)
        pl = _smooth(rr, 1.0, 0.86) * top
        groove = np.exp(-((rr - 1.02) / 0.10) ** 2) * top * _smooth(y, 1.0, 0.85)
        ridges = 0.5 + 0.5 * np.sin(x * 34.0 + rng.uniform(0, 6.28))
        hm = height[m]
        hm = hm * (1.0 - pl) + pl * (0.00016 + 0.000012 * ridges)
        hm -= 0.00022 * groove
        height[m] = hm
        plate[m] = pl
        fold[m] = np.maximum(fold[m] * (1 - pl), 0.7 * groove)
        moon = _smooth(y, 0.20, 0.08) * _smooth(np.abs(x), 0.9, 0.5)
        edge = _smooth(y, 0.87, 0.93)
        nail_col[m, 0], nail_col[m, 1], nail_col[m, 2] = moon, edge, 1.0
        red[m] += 0.30 * _smooth(y, -1.2, 0.6) * (1 - pl)        # fingertips are redder
    red += 0.18 * _noise(P, 24.0, seed + 1, 3) + 0.10 * _noise(P, 70.0, seed + 2, 2)
    red = np.clip(red, 0.0, 1.0)

    # ---- colour
    base = np.array(tone, dtype=float)
    lum = 0.2126 * base[0] + 0.7152 * base[1] + 0.0722 * base[2]
    k = min(1.0, max(0.0, (0.62 - lum) / 0.40))          # darker skin: the palm is paler by more
    palm_c = np.clip(base * (1.04 + 0.55 * k) + np.array([0.035, 0.010, 0.005]), 0, 1)
    red_c = np.clip(base * np.array([1.04, 0.80, 0.76]) + np.array([0.03, 0.0, 0.0]), 0, 1)
    vein_c = np.clip(base * np.array([0.80, 0.90, 0.95]), 0, 1)
    col = base[None, :] * back[:, None] + palm_c[None, :] * palm[:, None]
    col = col * (1 - 0.55 * red[:, None]) + red_c[None, :] * 0.55 * red[:, None]
    col = col * (1 - 0.35 * vein[:, None]) + vein_c[None, :] * 0.35 * vein[:, None]
    col *= (1.0 - 0.22 * fold)[:, None]
    col *= (1.0 + 0.045 * _noise(P, 330.0, seed + 4, 2))[:, None]             # fine unevenness
    bed = np.clip(base * np.array([1.00, 0.86, 0.84]) + np.array([0.08, 0.045, 0.05]), 0, 1)
    pale = np.array([0.90, 0.85, 0.80])
    nc = bed[None, :] * (1 - nail_col[:, 1:2]) + pale[None, :] * 0.93 * nail_col[:, 1:2]
    nc = nc * (1 - 0.5 * nail_col[:, 0:1]) + pale[None, :] * 0.5 * nail_col[:, 0:1]
    col = col * (1 - plate[:, None]) + nc * plate[:, None]
    col = np.clip(col, 0.0, 1.0)

    out_h = np.zeros((res, res), dtype=np.float32)
    out_c = np.zeros((res, res, 3), dtype=np.float32)
    out_m = np.zeros((res, res, 3), dtype=np.float32)
    out_h[covered] = height * detail
    out_c[covered] = col
    out_m[covered] = np.stack([plate, np.clip(fold, 0, 1), palm], axis=1)
    return dict(height=_pad(out_h, covered), color=_pad(out_c, covered), mask=_pad(out_m, covered),
                uv=layout(h), covered=float(covered.mean()),
                stats=dict(relief_mm=float(np.ptp(height) * 1e3), nail_texels=int((plate > 0.5).sum()),
                           vein_texels=int((vein > 0.5).sum()), fold_texels=int((fold > 0.5).sum())))
