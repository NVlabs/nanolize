"""Reprint the speed annotations on the moving, illuminated chart."""

import cv2
import numpy as np

from . import HEIGHT, WIDTH
from .camera import ALONG, ORIGIN, UP, coordinates, to_pixel
from .lettering import Artwork, CROP_ORIGIN, sample
from .sheet import P0, YW0


def ease(q):
    a = np.clip(q, 0, 1)
    return a * a * (3 - 2 * a)


def blur(image, radius):
    return cv2.GaussianBlur(image, (0, 0), 2 * radius)


def fill(image, mask):
    """Recover the lighting underneath the pencil from nearby unmasked paper."""
    small = cv2.resize(image, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    valid = 1 - cv2.resize(mask, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    weight = blur(valid, 5.2)
    color = blur(small * valid[:, :, None], 5.2)
    # Blend in a wider neighbourhood where several strokes meet.
    low = np.maximum(0.031 - weight, 0)[:, :, None]
    if low.max() > 0:
        color += (
            low
            * blur(small * valid[:, :, None], 12)
            / np.maximum(0.000001, blur(valid, 12)[:, :, None])
        )
        weight += low[:, :, 0]
    color = color / weight[:, :, None]
    return image + (cv2.resize(color, (image.shape[1], image.shape[0])) - image) * mask[:, :, None]


def restore_print(image, art, x, y, sigma, grain):
    """Remove the base lettering and restore the chart's lines under the same light."""
    base_ink = sample(art.original, x, y)
    radius = 2 * round(4 + sigma * 1.46)
    diameter = 2 * radius + 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (diameter, diameter))
    mask = blur(cv2.dilate(base_ink, kernel).astype(np.float32) / 255, 1.55 + sigma * 0.28)

    # 0.0614 mm per scan pixel. Sample at pixel centres.
    sx = P0[0] + (ORIGIN[0] + x * ALONG[0] + y * UP[0]) / 0.0614 - CROP_ORIGIN[0] - 0.5
    sy = P0[1] - (ORIGIN[1] + x * ALONG[1] + y * UP[1]) / 0.0614 - CROP_ORIGIN[1] - 0.5
    texture = cv2.remap(
        art.scan,
        sx.astype(np.float32),
        sy.astype(np.float32),
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )
    density = (blur(texture.astype(np.float32), sigma) - 180) * 0.224
    print_layer = density[:, :, None] * np.array([0.73, 0.9, 1.12], np.float32)
    paper = fill(image - print_layer, mask) + print_layer
    paper += (grain * mask * 1.44)[:, :, None]
    return paper


def relight(paper, x, y, visibility):
    """Feather the lamp over the writing and retain the local shadow detail."""
    lamp = 1 - ease((((x - 15) / 129) ** 2 + ((y - 24) / 70) ** 2 - 0.13) / 1.03)
    lamp *= ease((99 + 0.18 * y - x) / 19) * ease((y + 20) / 21)
    lamp *= visibility * (0.87 + 0.13 * ease((x + 28) / 81))
    avg = blur(cv2.resize(paper, (WIDTH // 16, HEIGHT // 16), interpolation=cv2.INTER_AREA), 1.5)
    light = np.maximum((np.array([153, 182, 209], np.float32) - avg) * 0.71, 0)
    detail = paper[:, :, 1] - cv2.resize(avg[:, :, 1], (WIDTH, HEIGHT))
    paper += lamp[:, :, None] * (cv2.resize(light, (WIDTH, HEIGHT)) + 0.68 * detail[:, :, None])


def draw(frame, bgr, art: Artwork):
    """Composite on the graded BGR16 frame in floating-point 0–255 units."""
    post = ease((frame - 1854) / 31)
    rack = ease((frame - 1777) / 33)
    visibility = ease((frame - 1778) / 28) * (1 - 0.58 * post)
    sigma = 0.89 + 4.4 * (1 - rack) + 1.62 * post
    x, y = coordinates(frame)
    grain = np.random.default_rng(frame + 7).standard_normal((HEIGHT, WIDTH), dtype=np.float32)
    paper = restore_print(bgr.astype(np.float32) / 257, art, x, y, sigma, grain)
    relight(paper, x, y, visibility)

    # The focus leaves the watch, settles on the speeds, then moves to the dividers.
    for layer, color in ((art.ink, [27, 19, 21]), (art.arrows, [32, 26, 103])):
        alpha = sample(layer, x, y).astype(np.float32) / 255
        alpha = blur(alpha, sigma)
        alpha += (
            (blur(alpha, sigma + 1.6) - alpha)
            * ease((frame - 1826) / 42)
            * ease((36 - x) / 80)
            * 0.77
        )
        alpha *= 0.64 + 0.215 * rack - 0.13 * post + grain * 0.019
        paper += (np.array(color, np.float32) - paper) * alpha[:, :, None]
    return np.clip(paper * 257 + 0.5, 0, 65535).astype(np.uint16)


def prop_samples(frame):
    """Project the watch, divider hinge and point, and the pencil tip on its rotated shelf."""
    angle = np.deg2rad(-2)
    c, s = np.cos(angle), np.sin(angle)
    pencil = np.array([[c, -s], [s, c]]) @ [-35, YW0 * 1000 - 22]
    for name, xy, z in (
        ("watch", [-112, -68], 13),
        ("hinge", [78, 52], 7),
        ("point", [36, -52], 1.5),
        ("pencil", pencil, -3.1),
    ):
        x, y = to_pixel(frame, xy, z).astype(int)
        if 0 <= x < WIDTH and 0 <= y < HEIGHT:
            yield name, np.s_[max(0, y - 8) : y + 9, max(0, x - 8) : x + 9]


def check_composite(frame, before, after):
    """Fail if an annotation has crossed a foreground prop or is missing."""
    if after.dtype != np.uint16 or after.shape != (HEIGHT, WIDTH, 3):
        raise ValueError(f"Frame {frame} is not a 3840 x 2160 RGB48 image")
    for name, region in prop_samples(frame):
        if not np.array_equal(before[region], after[region]):
            raise ValueError(f"Frame {frame} changed protected pixels on the {name}")
    if cv2.absdiff(before, after).max() <= 1000:
        raise ValueError(f"Frame {frame} is missing its chart annotations")
