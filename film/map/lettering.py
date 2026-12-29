"""Build the original pencil mask, handwritten speed labels and red arrows."""

import hashlib
from pathlib import Path
from typing import NamedTuple

import cv2
import numpy as np

from .sheet import hand, smooth

SCALE = 20  # samples per millimetre
OFFSET = np.array([95, 75])
CROP_ORIGIN = (3060, 6280)
SCAN_SHA256 = "011190a43fc65b48b01cc2be0587ce886806aa4e088e328580a7c4e2c6e4af4d"


class Artwork(NamedTuple):
    original: np.ndarray
    ink: np.ndarray
    arrows: np.ndarray
    scan: np.ndarray


def sample(layer, x, y):
    return cv2.remap(
        layer,
        (OFFSET[0] + x).astype(np.float32) * SCALE,
        (OFFSET[1] - y).astype(np.float32) * SCALE,
        cv2.INTER_LINEAR,
    )


def lines(layer, strokes, thickness):
    # Keep four bits of subpixel precision when drawing the curves.
    paths = [np.round((OFFSET + q * [1, -1]) * SCALE * 16).astype(np.int32) for q in strokes]
    cv2.polylines(layer, paths, False, 255, round(thickness * SCALE), cv2.LINE_AA, 4)


def label(layer, text, ends, y, size, seed):
    """Fit the glyphs between two positions while retaining the pen's individual skew."""
    paths = []
    length = 0
    for i, ch in enumerate(text):
        if ch == " ":
            length += 0.38
            continue
        strokes = hand(ch, [0, 0], 0, 1, seed * 31 + i)
        for p in strokes:
            p[:, 0] -= 0.14 * p[:, 1]
            p[:, 1] = p[:, 1] * 0.92 + np.round(p[:, 1] * 2) * 0.04
            if ch == "-":
                p[:, 0] *= 1.39
        x = np.vstack(strokes)[:, 0]
        lo, hi = np.min(x), np.max(x)
        for p in strokes:
            p[:, 0] += length - lo
            paths.append(p)
        length += hi - lo + (0.19 if ch in ",1" else 0.265)
    length -= 0.265
    for p in paths:
        p[:, 1] *= size
        p[:, 0] = p[:, 0] * (ends[1] - ends[0]) / length + ends[0] + 0.54 * p[:, 1]
        p[:, 1] += y
    lines(layer, paths, 0.78)


def build_artwork():
    data = Path(__file__).with_name("africa.png").read_bytes()
    if hashlib.sha256(data).hexdigest() != SCAN_SHA256:
        raise ValueError("The map detail does not match the 1972 scan")
    scan = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
    if scan is None or scan.shape != (910, 1980) or scan.dtype != np.uint8:
        raise ValueError("Expected a 1980 x 910 grayscale map detail")

    original = np.zeros((115 * SCALE, 215 * SCALE), np.uint8)
    ink = np.zeros_like(original)
    arrows = np.zeros_like(original)
    for text, x, y, seed in [
        ("SHADOW 2,165 - 2,550 km/h", 0, 0, 13),
        ("001  2,041 km/h", 28.4, -10.4, 14),
    ]:
        lines(original, hand(text, [x, y], 0, 6.2, seed), 0.58)

    for i, (name, number) in enumerate(
        [("MOON'S SHADOW", "2,165-2,550 km/h"), ("CONCORDE 001", "2,041 km/h")]
    ):
        y = (45, -2.7)[i]
        label(ink, name, (-49 - i * 5, 3 - i * 6), y, 9, 40 + i)
        label(ink, number, (34 - i * 5, 99 - i * 25), y, 9.3, 18 + i)
        a, b, cy = 8 - i * 4, 30 - i * 7, y + 4.1
        curve = smooth([[a, cy - 0.2], [a + 6, cy + 0.09], [b - 5, cy + 0.14 * (-1) ** i], [b, cy]])
        lines(arrows, [curve], 1.03)
        outer = np.array([[b - 7.5, cy + 3.61], [b + 0.15, cy], [b - 7.6, cy - 3.0]])
        inner = np.array([[b - 6.7, cy + 2.71], [b - 4.7, cy], [b - 6.65, cy - 2.35]])
        lines(arrows, [outer, inner], 0.91)
    return Artwork(original, ink, arrows, scan)
