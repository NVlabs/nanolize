from bisect import bisect_right
from functools import lru_cache

import cv2
import numpy as np

LAST_FRAME = 4778

# First film frame (one-based) of each look.
CUTS = (
    (1, "lowsun"),       # A.S1-A.S4, L.S1
    (444, "engine"),     # B.S1-B.S2
    (583, "day"),        # B.S3-B.S4
    (721, "ocean"),      # C.S1-C.S4, including the vapour burst
    (1109, "cockpit"),   # D.S1-D.S3
    (1330, "high"),      # E.S1-E.S3
    (1622, "umbra"),     # E.S4, K.S1, E.S5
    (1939, "cabin"),     # F.S1-F.S6
    (2604, "totality"),  # G.S1-G.S5 and the roof passage and flyover
    (3158, "cabin"),     # F.S4 reprise
    (3213, "totality"),  # H.S1
    (3310, "high"),      # H.S2
    (3435, "corona"),    # H.S3
    (3629, "totality"),  # H.S4
    (3740, "egress"),    # H.S5
    (3989, "day"),       # I.S1-I.S2
    (4155, "day_open"),  # I.S3
    (4266, "lowsun"),    # J.S1-J.S2
    (4487, "credits"),
)

# The ocean exterior runs continuously through the vapour event.
INSERTS = ()

# shadow lift, midtone warmth, saturation (never above 1), violet-to-navy shift
LOOKS = {
    "lowsun":   (0.004, -0.002, 1.00, 0.00),
    "engine":   (-0.004, -0.004, 0.95, 0.00),
    "day":      (0.003, 0.002, 1.00, 0.00),
    "day_open": (0.020, 0.002, 1.00, 0.00),
    "ocean":    (0.002, -0.002, 0.94, 0.00),
    "cockpit":  (0.012, -0.002, 0.95, 0.00),
    "high":     (0.004, 0.000, 0.97, 0.00),
    "umbra":    (0.008, -0.002, 0.97, 0.25),
    "cabin":    (0.014, 0.002, 0.98, 0.00),
    "totality": (0.006, -0.008, 0.93, 0.45),
    "corona":   (0.000, -0.010, 1.00, 0.00),
    "egress":   (0.000, -0.006, 0.89, 0.20),
}

LUMA = np.array([0.2126, 0.7152, 0.0722])


def _look(f):
    for first, last, name in INSERTS:
        if first <= f <= last:
            return name
    return CUTS[bisect_right([cut[0] for cut in CUTS], f) - 1][1]


@lru_cache(maxsize=None)
def _tables(lift, warm, sat):
    x = np.linspace(0.0, 1.0, 256)

    def bell(p, q):  # 0 at black and at white, peak of 1 at p / (p + q)
        return (x * (p + q) / p) ** p * ((1 - x) * (p + q) / q) ** q

    base = x + 0.008 * bell(1, 2) - 0.006 * bell(2, 1) + lift * bell(2, 4)
    split = (0.010 + warm) * bell(2, 2) - 0.010 * bell(2, 6)
    y = np.stack([base + split, base, base - split], axis=-1)

    # Guard against crushed or banded tones if a look is retuned later.
    step = np.diff(y, axis=0) * 255
    if step.min() < 0.8 or step.max() > 1.2:
        raise ValueError("look would flatten or stretch tones by more than 20%")

    lut = np.rint(y * 65535).astype(np.uint16)[None]  # 1x256x3 for cv2.LUT
    matrix = sat * np.eye(3) + (1 - sat) * LUMA       # mix towards luma
    return lut, matrix


def grade(rgb, f):
    """uint8 full-range sRGB RGB frame + one-based film frame -> uint16 RGB, 0-65535."""
    f = int(f)
    if not 1 <= f <= LAST_FRAME:
        raise ValueError(f"film frame {f} is outside 1-{LAST_FRAME}")
    if rgb.dtype != np.uint8 or rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError("expected an HxWx3 uint8 RGB frame")
    rgb = np.ascontiguousarray(rgb)

    name = _look(f)
    if name == "credits":
        return rgb.astype(np.uint16) * 257

    lift, warm, sat, violet = LOOKS[name]
    lut, matrix = _tables(lift, warm, sat)
    out = cv2.LUT(rgb, lut)

    if violet:
        # Acts only where red and blue both exceed green, so greys are unaffected.
        r, g, b = cv2.split(out)
        excess = cv2.subtract(cv2.min(r, b), g)  # saturates at 0
        r = cv2.addWeighted(r, 1.0, excess, -violet, 0.0)
        g = cv2.addWeighted(g, 1.0, excess, float(violet * LUMA[0] / LUMA[1]), 0.0)
        out = cv2.merge((r, g, b))

    if sat < 1:
        out = cv2.transform(out, matrix)
    return out
