"""Match the 60 mm K.S1 camera. Distances here are in millimetres."""

import math

import cv2
import numpy as np

from . import FIRST, HEIGHT, WIDTH
from .sheet import hpaper, world

# The sensor spans the image width. The camera moves over 111 intervals.
FOCAL = WIDTH * 60 / 36
AZIMUTH = math.radians(35)
FORWARD = np.array([math.cos(AZIMUTH), math.sin(AZIMUTH)])
RIGHT = np.array([math.sin(AZIMUTH), -math.cos(AZIMUTH)])
DISTANCE, ELEVATION = 375.0, 176.0
SLANT = math.hypot(DISTANCE, ELEVATION)

# Origin, baseline and up direction of the pencil annotations.
ORIGIN = world(17.85, -2.6) * 1000
ANGLE = math.atan2(*(world(17.55, 3.0) - world(18.35, -1.6))[::-1])
ALONG = np.array([math.cos(ANGLE), math.sin(ANGLE)])
UP = np.array([-ALONG[1], ALONG[0]])


def aim(frame):
    step = frame - FIRST
    return np.array([-112, 16]) + RIGHT * (10 + 98 * step / 111) + FORWARD * (-12 + 96 * step / 111)


def ink_height(x, y):
    return hpaper(x * 0.001, y * 0.001) * 1000 + 0.05


def to_pixel(frame, xy, z=None):
    """Project one or more sheet positions, optionally at a prop's height."""
    xy = np.asarray(xy)
    if z is None:
        z = ink_height(*xy.T)
    delta = xy - aim(frame)
    b = delta @ FORWARD
    plane = np.stack([delta @ RIGHT, -(ELEVATION * b + DISTANCE * z) / SLANT], axis=-1)
    depth = SLANT + (DISTANCE * b - ELEVATION * z) / SLANT
    return np.array([WIDTH // 2, HEIGHT // 2]) + FOCAL * plane / np.expand_dims(depth, -1)


def coordinates(frame):
    """Intersect camera rays with the folded paper and return annotation coordinates."""
    a = aim(frame)
    step = 4
    u = (np.arange(WIDTH // step) * step + step / 2 - WIDTH // 2) / FOCAL
    v = ((np.arange(HEIGHT // step) * step + step / 2 - HEIGHT // 2) / FOCAL)[:, None]
    z = 1
    for _ in range(4):
        t = (ELEVATION - z) * SLANT / (ELEVATION + DISTANCE * v)
        s = t * (DISTANCE - ELEVATION * v) / SLANT - DISTANCE
        x = a[0] + s * FORWARD[0] + u * t * RIGHT[0]
        y = a[1] + s * FORWARD[1] + u * t * RIGHT[1]
        z = ink_height(x, y)
    return [
        cv2.resize(
            ((x - ORIGIN[0]) * axis[0] + (y - ORIGIN[1]) * axis[1]).astype(np.float32),
            (WIDTH, HEIGHT),
            interpolation=cv2.INTER_LINEAR,
        )
        for axis in (ALONG, UP)
    ]
