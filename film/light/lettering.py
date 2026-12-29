"""Print the two H.S2 labels on the moving, unlettered RGB8 plate."""

from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

import cv2
import numpy as np

FRAMES = range(3375, 3416)
CAPTIONS = Path(__file__).resolve().parents[2] / "captions"
TILE = np.s_[1728:2048, 128:1152]


def convert(tile, source, target, dtype):
    """Use the same full-range packed RGB conversions as tools/gfxlib.py."""
    command = [
        os.environ.get("FFMPEG", "ffmpeg"), "-v", "error", "-nostdin",
        "-f", "rawvideo", "-pix_fmt", source, "-s", "1024x320", "-i", "-",
        "-filter_threads", "1", "-pix_fmt", target, "-f", "rawvideo", "-",
    ]
    data = subprocess.check_output(command, input=tile.tobytes())
    return np.frombuffer(data, dtype=dtype).reshape(tile.shape)


@lru_cache(maxsize=1)
def layer(number):
    """Read the existing artwork and both print rectangles in tile coordinates."""
    layout = json.loads((CAPTIONS / "H.S2.json").read_text(encoding="utf-8"))
    index = json.loads((CAPTIONS / "index.json").read_text(encoding="utf-8"))
    key = index["H.S2"][str(number)]
    data = (CAPTIONS / "layers" / f"{key}.png").read_bytes()
    if sha256(data).hexdigest() != key:
        raise ValueError(f"caption layer checksum mismatch for H.S2 frame {number}")
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
    if image is None or image.shape != (2160, 3840, 4) or image.dtype != np.uint8:
        raise ValueError("expected a 3840x2160 RGBA8 caption layer")
    tile = cv2.cvtColor(image[TILE], cv2.COLOR_BGRA2RGBA)
    overlay = convert(tile, "rgba", "rgba64le", "<u2").astype(np.float32) / 65535

    # Match tools/captions.py boxes() for the two labels. Their padding overlaps,
    # so print each box in order to preserve the original antialiased edges.
    style = layout["style"]
    pad = max(8.0, 1.5 * style["point_px"] + style["line_px"])
    boxes = []
    for item in layout["items"]:
        pos = item["per"][str(number)]
        x, y = pos["x"], pos["y"]
        left, top = int(x - pad) - 128, int(y - pad) - 1728
        right = int(x + item["w"] + pad) + 1 - 128
        bottom = int(y + item["h"] + pad) + 1 - 1728
        if not (0 <= left < right <= 1024 and 0 <= top < bottom <= 320):
            raise ValueError("H.S2 lettering falls outside the print area")
        boxes.append(np.s_[top:bottom, left:right])
    return overlay, boxes


def print_lines(raw, frame):
    """Delay the fade by 36 frames while keeping the underlying motion."""
    overlay, boxes = layer(max(65, frame - 3309 - 36))
    tile = convert(raw[TILE], "rgb24", "rgb48le", "<u2").astype(np.float32) / 65535
    for box in boxes:
        ink = overlay[box]
        alpha = ink[..., 3:4]
        tile[box] = tile[box] * (1 - alpha) + ink[..., :3] * alpha
    packed = (np.clip(tile, 0, 1) * 65535 + 0.5).astype("<u2")
    raw[TILE] = convert(packed, "rgb48le", "rgb24", np.uint8)
