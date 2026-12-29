N = 120

# Keys: (frame, value, speed per frame), joined by cubic Hermite curves.
DOLLY = (
    (1, -1.55, 0),
    (24, -0.909, 0.0379),
    (48, -0.237, 0.0165),  # glide in, shedding speed
    (70, -0.05, 0.0045),
    (102, 0.094, 0.0045),  # even crawl: inner lip ~f81, outer lip ~f101
    (146, 0.55, 0),
)  # drift clear and settle


def track(f, keys):
    f = min(max(f, keys[0][0]), keys[-1][0])
    for (a, p, u), (b, q, v) in zip(keys, keys[1:]):
        if f <= b:
            h, t = b - a, (f - a) / (b - a)
            s = t * t * (3 - 2 * t)
            return p * (1 - s) + q * s + h * t * (1 - t) * (u * (1 - t) - v * t)


CLEAR, SETTLE = 58, 106
RETIME = (
    (1, 1.0, 1.5),
    (CLEAR, 102.0, 1.62),
    (SETTLE, 146.0, 0.0),
)
PUSH = ((CLEAR, 0.0, 0.0), (SETTLE, 1.0, 0.0))


def pose(f):
    t = track(f, RETIME)
    u = track(f, PUSH)
    dolly = track(t, DOLLY)
    lens = 42.0 ** (1.0 - u) * 740.0**u
    tilt = track(t, ((6, 3.0, 0), (102, 0.0, 0)))
    return dolly, lens, tilt


EXIT = CLEAR
CLOSE = SETTLE
