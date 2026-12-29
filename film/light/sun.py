"""Track the lunar limb and the tail light, then shift the eclipse in the sky."""

import cv2
import numpy as np


FRAMES = range(3740, 3931)
PATCH = np.s_[900:1620, 1200:1968]
WIDTH, HEIGHT = 768, 720
X, Y = np.meshgrid(np.arange(WIDTH, dtype=np.float32), np.arange(HEIGHT, dtype=np.float32))


def locate(rgb, seed):
    """Fit a circle to outward luma edges and find the point light's centroid."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0.95)
    angles = np.linspace(0, 2 * np.pi, 192, endpoint=False)
    rays = np.stack([np.cos(angles), np.sin(angles)], axis=-1).astype(np.float32)
    design = np.column_stack([rays, np.ones(len(rays))])
    center = np.array(seed, dtype=np.float32)
    radius = 61.9
    for width in (24, 7, 3, 3):
        distances = np.arange(-width, width + 0.1, 0.25, dtype=np.float32) + radius
        points = center + rays[:, None, :] * distances[None, :, None]
        values = cv2.remap(blurred, points, None, cv2.INTER_LINEAR)
        gradient = values[:, 4:] - values[:, :-4]
        peaks = distances[2 + gradient.argmax(1)]
        strong = gradient.max(1) > 4
        mask = strong
        for _ in range(3):
            if np.count_nonzero(mask) < 3:
                raise ValueError("too few limb edges to track the eclipse")
            fit = np.linalg.lstsq(design[mask], peaks[mask], rcond=None)[0]
            residual = np.abs(design @ fit - peaks)
            mask = strong & (residual < max(0.65, 3 * np.median(residual)))
        center += fit[:2]
        radius = float(fit[2])

    light = gray[458:585, 433:510]
    py, px = np.unravel_index(light.argmax(), light.shape)
    yy, xx = np.indices(light.shape)
    weights = np.maximum(light - 0.45 * light.max(), 0) * ((xx - px)**2 + (yy - py)**2 < 25)
    if light.max() <= 135 or abs(radius - 62) >= 2:
        raise ValueError("expected a bright tail light and a 62 px lunar radius in H.S5")
    tx = 433 + np.average(xx, weights=weights)
    ty = 458 + np.average(yy, weights=weights)
    return np.array([*center, radius, tx, ty])


def smooth(value, start, end):
    t = np.clip((value - start) / (end - start), 0, 1)
    return t * t * (3 - 2 * t)


def offset(i):
    return np.array([-58.0, -35.0]) * smooth(1 - i / 192, 0, 1)


# Fit a polynomial on a coarse grid in clear sky from this same exposure.
GRID = (48, 45)
GX, GY = cv2.resize(X, GRID), cv2.resize(Y, GRID)
BASIS = np.stack([
    ((GX - 374) / 340)**i * ((GY - 365) / 325)**j
    for i in range(3) for j in range(6 - i)
], axis=-1)


def sky_fit(image, distance, clear):
    pick = (distance > 217) & (clear > 0.999)
    valid = cv2.resize(pick.astype(np.float32), GRID, interpolation=cv2.INTER_AREA) > 0.99
    valid[:, 44:] = False
    colors = cv2.resize(image, GRID, interpolation=cv2.INTER_AREA)[valid]
    basis = BASIS[valid]
    keep = np.ones(len(colors), bool)
    for _ in range(3):
        fit = np.linalg.lstsq(basis[keep], colors[keep], rcond=None)[0]
        keep = np.max(abs(colors - basis @ fit), axis=1) < 1.8
    return cv2.resize(BASIS @ fit, (WIDTH, HEIGHT), interpolation=cv2.INTER_CUBIC)


def composite(base, track, i):
    x, y, _, tx, ty = track.tolist()
    dx, dy = offset(i)
    shift = np.float32([[1, 0, dx], [0, 1, dy]])

    def move(array, mode=cv2.INTER_CUBIC):
        return cv2.warpAffine(array, shift, (WIDTH, HEIGHT), flags=mode)

    distance = cv2.magnitude(X - x, Y - y)
    u, v = X - tx, Y - ty
    edge = np.maximum.reduce((-u, -v - 0.795 * u, v + 0.32 * u))
    engines = 203 - (0.8 * u - 0.6 * v)
    keep = smooth(edge, 5.5, 9.5) * smooth(engines, 1, 15)
    cone = np.maximum(-u, -v - 0.833 * u)
    clear = smooth(cone, 6, 16) * smooth(engines, 0, 12)

    image = base.astype(np.float32) / 257
    sky = sky_fit(image, distance, clear)
    grain = image[:, :145] - cv2.GaussianBlur(image[:, :145], (13, 13), 2.7)
    bare = sky + np.tile(grain, (1, 6, 1))[:, :WIDTH]
    sky_under_halo = sky * smooth(distance, 62, 99)[..., None]

    # Extend the outer halo beneath the tail along the solar rays.
    h = ty - y + 0.833 * (tx - x) - 12
    k = np.minimum(1, h / np.maximum(1, (Y - y) + 0.833 * (X - x)))
    rim = cv2.remap(cv2.GaussianBlur(image - sky, (13, 13), 2.4),
                    x + (X - x) * k, y + (Y - y) * k, cv2.INTER_LINEAR)
    fall = np.exp(-distance * (1 - k) / 20)
    beam = smooth(cone, 6, 16)[..., None]
    glow = np.maximum(rim, 0) * fall[..., None] * smooth(distance, 207, 151)[..., None]
    outer = smooth(distance, 224, 153)
    subject = move(((image - sky_under_halo) * beam + glow * (1 - beam)) * outer[..., None],
                   cv2.INTER_LANCZOS4)
    transmission = move(outer * clear)
    target = (subject + sky * move(outer * clear * smooth(distance, 62, 99))[..., None]
              + bare * (1 - transmission)[..., None])

    # Lock the cone, light and engines to the graded plate as the shift eases out.
    alpha = np.maximum(outer, move(outer)) * keep * smooth(192 - i, 0, 8)
    cone_core = (u >= 0) & (v >= -0.78 * u) & (v <= -0.34 * u)
    guard = cone_core | (u * u + v * v <= 6.25) | (0.8 * u - 0.6 * v >= 204)
    alpha[guard] = 0
    result = base + (target.clip(0, 255) * 257 - base) * alpha[..., None]
    return np.rint(result).clip(0, 65535).astype(np.uint16)


def reposition(raw, graded, frame):
    """Measure the raw plate and blend once in graded RGB48."""
    i = frame - FRAMES.start
    seed = (410 + 21 * i / 248, 400 - 155 * i / 248)
    # Preserve the five-decimal precision of the original motion measurements.
    track = np.array([float(f"{v:.5f}") for v in locate(raw[PATCH], seed)])
    result = composite(graded[PATCH], track, i)
    expected = track[:2] + offset(i)
    measured = locate(((result.astype(np.uint32) + 128) // 257).astype(np.uint8), expected)
    if (np.linalg.norm(measured[:2] - expected) >= 0.35
            or abs(measured[2] - track[2]) >= 0.25
            or np.linalg.norm(measured[3:] - track[3:]) >= 0.15):
        raise ValueError(f"eclipse or tail light misaligned at frame {frame}")
    graded[PATCH] = result
