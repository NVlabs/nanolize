"""Resolve the camera's projected image and the optional cockpit mesh grade."""

from pathlib import Path
import sys

import cv2 as cv
import numpy as np

from path_lock import blend

cv.setNumThreads(1)


def read(path, mode=cv.IMREAD_COLOR):
    pixels = cv.imread(str(path), mode)
    if pixels is None:
        raise FileNotFoundError(path)
    return pixels


def write(dst, image):
    if not cv.imwrite(str(dst), image, [cv.IMWRITE_PNG_COMPRESSION, 2]):
        raise OSError(f"Cannot write {dst}")


def plate(path, width):
    return cv.resize(read(path), (width, width * 9 // 16), interpolation=cv.INTER_AREA)


def over(bg, fg, weight=1.0):
    return bg + (fg[:, :, :3].astype("f") - bg) * (fg[:, :, 3:4].astype("f") * (weight / 255.0))


def monitor(stage, index, source, opacity, dst):
    stage = Path(stage)
    i = int(index)
    base = read(stage / "base.png").astype("f")
    height, width = base.shape[:2]
    render = over(base, read(stage / "feed.png", cv.IMREAD_UNCHANGED))
    if float(opacity) > 0:
        render = over(render, read(stage / "rig.png", cv.IMREAD_UNCHANGED), float(opacity))
    if i > 1363:
        src = plate(source, width)
        points = np.load(stage / "screen.npy", allow_pickle=False).astype("f")
        corners = np.float32([[0, 0], [width, 0], [width, height], [0, height]]) - 0.5
        transform = cv.getPerspectiveTransform(corners, points)
        texture = cv.warpPerspective(
            src, transform, (width, height), flags=cv.INTER_CUBIC, borderMode=cv.BORDER_REPLICATE
        )
        mask = cv.warpPerspective(
            np.full((height, width), 255, np.uint8), transform, (width, height), flags=cv.INTER_LINEAR
        )
        native = base + (texture.astype("f") - base) * (mask[:, :, None].astype("f") / 255.0)
        margin = round(16 * width / 1920) * 2 + 1
        inside = cv.erode(mask, np.ones((margin, margin), np.uint8))
        inside = cv.GaussianBlur(inside, (7, 7), 1.5).astype("f")[:, :, None] / 255.0
        strength = blend(i, 1363, 1388)
        reg = blend(i, 1376, 1390)
        render += (native - render) * (reg + (strength - reg) * inside)
        if i >= 1387:
            delta = np.linalg.norm(points - corners, axis=1).max() * 1920 / width
            if delta < 1.25:
                render += (src - render) * (1.0 - blend(delta, 0, 1.25))
    write(dst, np.rint(render).clip(0, 255).astype("uint8"))


if __name__ == "__main__":
    action, *args = sys.argv[1:]
    if action == "mesh":
        from grade import finish

        write(args[0], finish(read(args[0])))
    elif action == "plate":
        write(args[2], plate(args[0], int(args[1])))
    elif action == "monitor":
        monitor(*args)
    else:
        raise ValueError(action)
