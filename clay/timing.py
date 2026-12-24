"""All times refer to the 24 fps source. Integrate each half-cosine ramp.
Each slowdown delays the following section by an exact integer number of frames."""

import math, bisect

fps = 24
# shot, original start frame (zero-based), ramp in/out frames, hold frames, rate
zones = [
    ("chassis", 484, 24, 216, 0.125),
    ("water", 573, 12, 100, 0.125),
    ("shift", 639, 14, 86, 0.2),
    ("suspension", 730, 16, 64, 0.25),
]
keys = [(0.0, 0.0, 1.0), (20.0, 20.0, 1.0)]
extra = 0
cuts = [(0, "cockpit")]


def put(frame, source, v):
    keys.append((frame / fps, source / fps, v))


def ramp(k, src, r, a, b):
    # Subdivide the integral to keep the Hermite time spline monotone in speed.
    for j in range(1, 7):
        x = j / 6
        put(
            k + x * r,
            src + r * (a * x + (b - a) * (0.5 * x - math.sin(math.pi * x) / (2 * math.pi))),
            a + (b - a) * (0.5 - 0.5 * math.cos(math.pi * x)),
        )
    return k + r, src + r * (a + b) / 2


for cut, (name, start, r, h, slow) in zip((480, 570, 627, 684), zones):
    cuts.append((cut + extra, name))
    k = start + extra
    s = start
    put(k, s, 1.0)
    k, s = ramp(k, s, r, 1.0, slow)
    k += h
    s += h * slow
    put(k, s, slow)
    k, s = ramp(k, s, r, slow, 1.0)
    extra = round(k - s)
    assert abs(k - s - extra) < 1.0e-7
cuts.append((830 + extra, "camera"))
put(830 + extra, 830, 1.0)
count = 960 + extra
duration = count / fps
cuts.append((count, "end"))
put(count, 960, 1.0)
times = [x[0] for x in keys]


def segment(t):
    i = max(0, min(len(keys) - 2, bisect.bisect_right(times, t) - 1))
    a, x, v = keys[i]
    b, y, w = keys[i + 1]
    h = b - a
    return x, y, v, w, h, (t - a) / h


def at(t):
    x, y, v, w, h, u = segment(t)
    if v == w:
        return x + u * h * v
    return x + (y - x) * (3 - 2 * u) * u * u + h * u * (1 - u) * (v * (1 - u) - w * u)


def speed(t):
    x, y, v, w, h, u = segment(t)
    if v == w:
        return v
    return v + (6 * (y - x) / h - 4 * v - 2 * w) * u + (3 * (v + w) - 6 * (y - x) / h) * u * u


def when(sec):
    lo, hi = 0.0, duration
    for _ in range(50):
        mid = (lo + hi) / 2
        if at(mid) < sec:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def sample(i):
    j = bisect.bisect_right([x[0] for x in cuts], i) - 1
    a, key = cuts[j]
    b = cuts[j + 1][0]
    t = i / fps
    return key, (i - a) / (b - a - 1), min(960.0, round(1 + 24 * at(t), 9)), t


if __name__ == "__main__":
    print(cuts, count, duration, at(duration))
    for sec in [21, 24.40863, 27.34526, 31.16, 37.67]:
        t = when(sec)
        print(sec, t, t * 24, sample(round(t * 24)))
    rates = [speed(i / 2400) for i in range(100 * count + 1)]
    print(min(rates), max(rates))
    assert max(rates) < 1 + 1e-8 and min(rates) >= 0.125 - 1e-8
