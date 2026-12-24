"""Final wire pass, with a soft shoulder in the distance and cyan working light on the wires."""

import cv2 as cv, numpy as np
from functools import lru_cache


@lru_cache(2)
def luts(h):
    y = (np.arange(h, dtype="f") + 0.5) / h

    def curve(lo, hi):
        a = np.clip((y - lo) / (hi - lo), 0, 1)
        return a * a * (3 - 2 * a)

    sky = (1 - curve(0.29, 0.46))[:, None]
    net = (curve(0.27, 0.47) * (1 - curve(0.646, 0.78)))[:, None]
    dash = (curve(0.53, 0.62) * (1 - curve(0.70, 0.8)))[:, None]
    x = np.arange(256)[None, :]
    a = np.interp(x, [0, 7, 18, 35, 60, 90, 123, 178, 255], [1, 10, 20, 35, 58, 84, 117, 172, 245])
    haze = np.interp(x, [0, 25, 47, 80, 110, 160, 255], [0, 0, -2, -8, -13, -21, -23])
    glint = np.interp(x, [0, 25, 58, 85, 120, 170, 255], [0, 1, 5, 10, 16, 17, 7])
    kick = np.interp(x, [0, 28, 60, 112, 180, 255], [0, 0, 4, 9, 11, 0])
    return np.clip(a + sky * haze + net * glint + dash * kick, 0, 255).round().astype("uint8")


def finish(im):
    h, w = im.shape[:2]
    table = luts(h)
    out = table[np.arange(h)[:, None, None], im]
    # Keep fast distant lattice transitions below the Nyquist limit of the split view.
    soft = cv.GaussianBlur(out, (5, 5), 1.05 * w / 1920)
    return cv.addWeighted(out, 0.80, soft, 0.20, 0)
