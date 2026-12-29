"""Grade the roof passage and blend the full-precision sky around the eclipse."""

from functools import lru_cache

import cv2
import numpy as np

from film.color import grade

LUMA = np.array([0.2126, 0.7152, 0.0722])
VIOLET = 0.45


@lru_cache(maxsize=1)
def _sky_tables():
    # The totality look has 256 knots. Interpolate the rounded values before
    # applying the violet correction and saturation matrix to the 16-bit sky.
    lift, warm, sat = 0.006, -0.008, 0.93
    x = np.linspace(0.0, 1.0, 256)

    def bell(p, q):  # 0 at black and at white, peak of 1 at p / (p + q)
        return (x * (p + q) / p) ** p * ((1 - x) * (p + q) / q) ** q

    base = x + 0.008 * bell(1, 2) - 0.006 * bell(2, 1) + lift * bell(2, 4)
    split = (0.010 + warm) * bell(2, 2) - 0.010 * bell(2, 6)
    y = np.stack([base + split, base, base - split], axis=-1)

    lut = np.rint(y * 65535).astype(np.uint16)[None]  # 1x256x3 for cv2.LUT
    matrix = sat * np.eye(3) + (1 - sat) * LUMA  # mix towards luma

    lower = np.arange(65536) // 257
    upper = np.minimum(lower + 1, 255)
    mix = (np.arange(65536) % 257) / 257
    values = np.rint(lut[0, lower] * (1 - mix[:, None]) + lut[0, upper] * mix[:, None]).astype("u2")
    return values, matrix


def grade16(rgb):
    tables, matrix = _sky_tables()
    g = cv2.merge([tables[rgb[:, :, c], c] for c in range(3)])
    r, gr, b = cv2.split(g)
    exc = cv2.subtract(cv2.min(r, b), gr)
    r = cv2.addWeighted(r, 1.0, exc, -VIOLET, 0)
    gr = cv2.addWeighted(gr, 1.0, exc, float(VIOLET * LUMA[0] / LUMA[1]), 0)
    return cv2.transform(cv2.merge((r, gr, b)), matrix)


def centre(a):
    green = a[:, 1720:2120, 1]
    ys, xs = np.nonzero(green > 0.6 * float(green.max()))
    if not xs.size:
        raise ValueError("Could not locate the eclipse")
    return xs.mean() + 1720.0, ys.mean()


def polish(rgb, f):
    if f < 2937 or f > 3059:
        return np.ascontiguousarray(rgb)
    L = 257.0  # one 8-bit code on the 16-bit scale
    H, W = rgb.shape[:2]

    def ss(a, b, v):
        t = np.clip((v - a) / (b - a), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    x = np.array(rgb, dtype=np.float32, order="C")

    # 1) cabin trim: bright neutral ceiling only, eclipse column protected, zero from F2992
    s = 1.0 - float(ss(2970.0, 2992.0, float(f)))
    if s > 0.0:
        gx = np.arange(W, dtype=np.float32)[None, :] - 0.5 * W
        for y in range(0, H, 270):
            p = x[y : y + 270]
            r, g, b = p[..., 0], p[..., 1], p[..., 2]
            hi = np.maximum(np.maximum(r, g), b)
            lo = np.minimum(np.minimum(r, g), b)
            lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 65535.0
            sat = (hi - lo) / np.maximum(hi, 1.0)
            gy = np.arange(y, y + p.shape[0], dtype=np.float32)[:, None]
            dy = np.maximum(np.maximum(1080.0 - gy, gy - 1320.0), 0.0)
            m = s * ss(420.0, 860.0, np.sqrt(gx * gx + dy * dy))
            m = m * ss(0.06, 0.45, lum) * (1.0 - ss(0.45, 0.70, sat))
            warm = m * np.maximum(r - b, 0.0)
            k = 1.0 - 0.24 * m
            p[..., 0] = (r - 0.35 * warm) * k
            p[..., 1] = (g - 0.10 * warm) * k
            p[..., 2] = b * k

    # 2) smooth sky target at 1/8 size: colour and flatness mask, no time term
    q = cv2.resize(x, (W // 8, H // 8), interpolation=cv2.INTER_AREA) / L
    r, g, b = q[..., 0], q[..., 1], q[..., 2]
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    k3 = np.ones((3, 3), np.uint8)
    rough = (cv2.dilate(q, k3) - cv2.erode(q, k3)).max(axis=2)
    sky = ss(0.42, 0.56, (b - r) / np.maximum(b, 1.0)) * ss(24.0, 36.0, b)
    sky = sky * (1.0 - ss(46.0, 66.0, lum)) * (1.0 - ss(5.0, 10.0, rough))
    # keep a clear margin around the corona, aircraft and cabin edges
    e = cv2.erode(sky, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    e = cv2.GaussianBlur(e, (5, 5), 1.0)
    t, c = q.copy(), np.zeros_like(e)
    for sig in (3.0, 7.0, 14.0):
        den = cv2.GaussianBlur(e, (0, 0), sig)
        low = cv2.GaussianBlur(q * e[..., None], (0, 0), sig)
        low = low / np.maximum(den, 1e-3)[..., None]
        dev = np.abs(low - q).max(axis=2)
        w = e * ss(0.60, 0.92, den) * (1.0 - ss(2.0, 4.0, dev))
        w = np.minimum(cv2.GaussianBlur(w, (0, 0), 2.0), e)
        t += w[..., None] * (low - t)
        c = np.maximum(c, w)
    t = cv2.resize(t * L, (W, H), interpolation=cv2.INTER_CUBIC)
    c = cv2.resize(c, (W, H), interpolation=cv2.INTER_LINEAR)

    # 3) limited blend plus static +-1 code dither, identical pattern every frame
    rs = np.random.RandomState(1973)
    n = (rs.rand(540, 960, 3) + rs.rand(540, 960, 3) - 1.0).astype(np.float32) * L
    n = np.tile(n, (1, 4, 1))
    for y in range(0, H, 540):
        p = x[y : y + 540]
        d = t[y : y + 540] - p
        w = c[y : y + 540] * (1.0 - ss(2.5 * L, 5.0 * L, np.abs(d).max(axis=2)))
        p += w[..., None] * (d + n)
    del t, c
    x += 0.5
    np.clip(x, 0.0, 65535.0, out=x)
    return np.ascontiguousarray(x.astype(np.uint16))


def adjust(rgb, f, cx, cy):
    # Neutral, sun-centred gain. Identity through F2995 and from F3016 on.
    f = int(f)
    if f <= 2995 or f >= 3016:
        return rgb.copy()

    # Reference strip luma (0-255) for F2995..F3016: sides at sun height, bottom 200 px.
    side = (
        41.40,
        41.78,
        42.17,
        42.48,
        42.69,
        42.70,
        42.42,
        41.77,
        40.71,
        39.12,
        36.90,
        34.21,
        31.56,
        28.78,
        26.32,
        24.50,
        23.27,
        22.93,
        22.98,
        23.02,
        23.05,
        23.05,
    )
    low = (
        34.40,
        34.87,
        35.47,
        36.17,
        36.91,
        37.59,
        38.09,
        38.25,
        37.90,
        36.96,
        35.24,
        33.09,
        31.03,
        29.75,
        29.61,
        30.52,
        31.67,
        32.36,
        32.69,
        32.84,
        32.91,
        32.94,
    )

    # One ease over the camera move takes each strip from its F2995 to its F3016 level.
    i = f - 2995
    u = i / 21.0
    s = u * u * (3.0 - 2.0 * u)
    a = float(np.log((side[0] + (side[-1] - side[0]) * s) / side[i]))
    b = float(np.log((low[0] + (low[-1] - low[0]) * s) / low[i]))

    h, w = rgb.shape[:2]
    dx2 = (np.arange(w, dtype=np.float32) - float(cx)) ** 2
    dy = np.arange(h, dtype=np.float32) - float(cy)
    r2 = dx2[None, :] + (dy * dy)[:, None]

    # Radial weight: exactly 0 within 200 px of the sun, about 0.985 at the side strips.
    t = np.maximum(np.sqrt(r2) - 200.0, 0.0) / 1000.0
    wr = 1.0 - np.exp(-t * t * t)

    # Direction weight: 1 beside and above the sun, easing to 0 straight below it.
    k = dx2[None, :] / np.maximum(r2, 1.0)
    k *= k
    k[dy <= 0] = 1.0

    # Same gain on R, G and B, so hue ratios are unchanged.
    gain = np.exp(wr * (b + (a - b) * k))
    out = rgb.astype(np.float32)
    out *= gain[..., None]
    np.rint(out, out=out)
    np.clip(out, 0, 65535, out=out)
    return out.astype(np.uint16)


def finish(composite_rgb, plate, f, cx, cy):
    """Final dither pass for F2984..3015. Returns full-range RGB uint16."""
    f = int(f)
    if f < 2984 or f > 3015:
        return plate.astype(np.uint16)

    h, w = plate.shape[:2]
    t = composite_rgb.astype(np.float32)
    o = plate.astype(np.float32)

    # Triangular noise in (-1, 1), seeded by frame number only. One uniform is
    # shared by R, G, B and one is per channel, to break up luma and hue steps.
    # 2x2 px cells line up with HD pixels, so a 2:1 downscale does not average
    # the noise away.
    rng = np.random.RandomState(f)
    ch, cw = (h + 1) // 2, (w + 1) // 2
    n = rng.random_sample((ch, cw, 1)) + rng.random_sample((ch, cw, 3)) - 1.0
    n = n.astype(np.float32).repeat(2, axis=0).repeat(2, axis=1)[:h, :w]

    # Peak is one 8-bit code (257 of 65535); smaller near black so it never
    # clips there and the mean level is unchanged.
    n *= np.minimum(t, 257.0)

    # Weight: 0 up to 200 px from the eclipse, 1 from 360 px, smooth between.
    dy = np.arange(h, dtype=np.float32)[:, None] - np.float32(cy)
    dx = np.arange(w, dtype=np.float32)[None, :] - np.float32(cx)
    r = np.sqrt(dx * dx + dy * dy)
    s = np.clip((r - 200.0) / 160.0, 0.0, 1.0)
    m = (s * s * s * (s * (6.0 * s - 15.0) + 10.0))[..., None]

    out = np.rint(np.clip(o + m * (t + n - o), 0.0, 65535.0)).astype(np.uint16)
    core = r <= 200.0
    out[core] = plate[core]
    return out


def composite(raw, precise, frame):
    normal = grade(raw, frame)
    if not 2984 <= frame <= 3015:
        return polish(normal, frame)

    # Keep the centre from the 8-bit render and its transfer curve. The
    # 16-bit render supplies the faint gradients well away from the disc.
    if precise is None:
        raise ValueError(f"Missing high-precision sky for frame {frame}")
    cx, cy = centre(normal)
    nx, ny = centre(precise)
    if abs(nx - cx) >= 1.5 or abs(ny - cy) >= 1.5:
        raise ValueError(f"Sky and eclipse disagree at frame {frame}")
    return finish(adjust(grade16(precise), frame, cx, cy), normal, frame, cx, cy)
