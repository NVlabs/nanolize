START = 1355
LOCK = 1392


def progress(i):
    # Integrate a smooth acceleration, cruise, then brake to the sensor.
    # Unit rate at the splice. The only retimed variable is the observer's pose.
    if i <= START:
        return (i - 1278) / 129.0
    if i >= LOCK:
        return 1.0
    d = LOCK - START
    t = (i - START) / d
    a = 0.34
    b = 0.28
    v = ((1407 - START) / d - a * 0.5) / (1 - (a + b) * 0.5)

    def integ(x):
        return x * x * x * (1.0 - 0.5 * x)

    if t < a:
        r = t + (v - 1.0) * a * integ(t / a)
    elif t < 1 - b:
        r = 0.5 * (1 - v) * a + v * t
    else:
        r = (1407 - START) / d - v * b * integ((1.0 - t) / b)
    return ((START - 1278) + d * r) / 129.0


def blend(i, start, end):
    t = min(1.0, max(0.0, (i - start) / (end - start)))
    return t * t * t * (10 + t * (-15 + 6 * t))
