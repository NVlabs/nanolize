"""Print the roof crew, operator, hand and titles through the AVC optical intermediate."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
# AVC splice starts, last context frames and the regions used by the final print.
REELS = (
    (168, 582, ((279, 361),)),
    (1939, 2278, ((1939, 2049), (2134, 2278))),
    (4487, 4778, ((4487, 4778),)),
)


def in_print(f):
    return any(a <= f <= b for _, _, cuts in REELS for a, b in cuts)


def extract(video, start, end, cuts, destination):
    size = 3840 * 2160 * 3
    command = [
        os.environ.get("FFMPEG", "ffmpeg"), "-nostdin", "-loglevel", "error",
        "-xerror", "-threads", "5", "-i", str(video), "-an", "-filter_threads", "2",
        "-vf", "scale=iw:ih:in_color_matrix=bt709:out_range=full:flags=accurate_rnd,format=rgb24",
        "-fps_mode", "passthrough", "-f", "rawvideo", "-",
    ]
    count = 0
    with subprocess.Popen(command, stdout=subprocess.PIPE) as child:
        f = start
        while True:
            data = child.stdout.read(size)
            if not data:
                break
            if len(data) != size:
                raise RuntimeError(f"Short AVC picture at {f}")
            if any(a <= f <= b for a, b in cuts):
                img = np.frombuffer(data, np.uint8).reshape(2160, 3840, 3)
                file = destination / f"{f:06d}.png"
                if not cv2.imwrite(str(file), cv2.cvtColor(img, cv2.COLOR_RGB2BGR),
                                   [cv2.IMWRITE_PNG_COMPRESSION, 2]):
                    raise IOError(file)
                count += 1
            f += 1
        if child.wait() or f != end + 1 or count != sum(b - a + 1 for a, b in cuts):
            raise RuntimeError("Incomplete AVC intermediate")


def print_reels(work, sections=None):
    sys.path.insert(0, str(ROOT / "tools"))
    import ending
    import master

    cv2.setNumThreads(1)
    dest = work / "optical"
    dest.mkdir(parents=True, exist_ok=True)
    ff = os.environ.get("C2V_AVC", os.environ.get("FFMPEG", "ffmpeg"))
    for index, (first, last, cuts) in enumerate(REELS):
        if sections is not None and index not in sections:
            continue
        with tempfile.TemporaryDirectory(dir=dest) as folder:
            temporary = Path(folder)
            video = temporary / "optical.mp4"
            if first == 4487:
                if not ending.pil_features.check("raqm"):
                    raise RuntimeError("Install Pillow with libraqm for the Inter title numerals")
                ending.generate_ending_pngs(temporary / "cards")
                ending.encode_ending_video(ff, temporary / "cards", video)
            else:
                # Do not let the image demuxer advance past a missing first frame.
                for f in range(first, last + 1):
                    picture = work / "base/seq" / f"{f:06d}.png"
                    if not picture.is_file():
                        raise FileNotFoundError(picture)
                subprocess.run([
                    ff, "-nostdin", "-v", "error", "-xerror", "-framerate", "24",
                    "-start_number", str(first), "-start_number_range", "1",
                    "-threads", "6", "-i",
                    str(work / "base/seq/%06d.png"), "-frames:v", str(last - first + 1),
                    "-vf", master.picture_filter(), "-c:v", "libx264", "-preset", "medium",
                    "-threads:v", "16", "-crf", "16", "-pix_fmt", "yuv420p", *master.TAGS,
                    str(video),
                ], check=True)
            extract(video, first, last, cuts, dest)
        print(f"Printed optical inserts for {first}–{last}", flush=True)
