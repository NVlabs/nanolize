"""Apply the film grade with the host Python interpreter, once per frame."""

from pathlib import Path
import sys

import cv2
import numpy as np

from film.color import grade
from . import FIRST, LAST


def finish(scratch, frame):
    if not FIRST <= frame <= LAST:
        raise ValueError(f"frame {frame} is outside the wing shot")
    cv2.setNumThreads(2)
    source = scratch / "raw.png"
    image = cv2.imread(str(source), cv2.IMREAD_UNCHANGED)
    if image is None or image.shape != (2160, 3840, 3) or image.dtype != np.uint8:
        raise ValueError(f"expected a 3840 x 2160 RGB8 render at frame {frame}")
    rgb = grade(cv2.cvtColor(image, cv2.COLOR_BGR2RGB), frame)
    if rgb.shape != image.shape or rgb.dtype != np.uint16:
        raise ValueError(f"invalid 16-bit grade at frame {frame}")
    if not 8 < rgb.mean() / 257 < 150 or rgb.std() / 257 <= 8:
        raise ValueError(f"unexpected brightness or contrast at frame {frame}")
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    staged = scratch / "graded.png"
    if not cv2.imwrite(str(staged), bgr, [cv2.IMWRITE_PNG_COMPRESSION, 1]):
        raise OSError(f"could not write frame {frame}")
    if not np.array_equal(bgr, cv2.imread(str(staged), cv2.IMREAD_UNCHANGED)):
        raise OSError(f"failed PNG round trip at frame {frame}")
    staged.replace(scratch.parent / "wing" / f"{frame:06d}.png")
    source.unlink()


if __name__ == "__main__":
    finish(Path(sys.argv[1]), int(sys.argv[2]))
