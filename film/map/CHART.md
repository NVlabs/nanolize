# The navigator’s chart

K.S1 occupies film frames 1773–1883 at 24 fps. The edit uses the first 111
frames of the 112-frame Blender shot. Run from the repository root with the
same Python environment as the film grade. The compositor uses NumPy and
OpenCV. The reference versions are NumPy 1.26.4 and OpenCV 4.8.0.

```sh
python -m unittest film.map.test_chart
python -m film.map --work out --frames 1773,1819,1883
python -m film.map --work out
```

The commands expect the base run to write to `out/base`. The input sequence
is `out/base/seq/%06d.png`, ungraded RGB8 at 3840 × 2160. Each
`out/map/%06d.png` is a finished RGB48 frame with the same film number.
The renderer recomputes each requested frame and applies the film grade
once. The default is one frame at a time. Use `--workers N` to process
several frames concurrently.

## Paper and props

`scenes/K/base.py` renders the folded map, moving shadow, pencil, watch,
dividers and lamp. The compositor projects the pen strokes onto the same
sheet. The original drawing defines the mask for restoring the print.
The lamp adjustment uses the local illumination and a feathered falloff.
The lettering and both arrows follow the moving focus.
The compositor checks that visible samples on the watch, divider hinge,
divider point and pencil tip retain their graded pixel values.

## Sources and rights

- **Map** — U.S. Central Intelligence Agency, *Africa*, 2-72, 500192.
  Library of Congress, Geography and Map Division, gm72000353. U.S.
  public domain, federal work. The Blender scene uses the full
  `africa-1972` scan listed in `assets/archive/MANIFEST.json`.
  `africa.png` is its grayscale detail for restoring the print under the pencil.
- **Eclipse path** — Eclipse Predictions by Fred Espenak, NASA’s GSFC.
  The original scene uses the 30 June 1973 path table, `gsfc-path`.
  Free reproduction with acknowledgment.
- **Typewritten date** — Courier Prime Bold, copyright 2015 The Courier Prime
  Project Authors. The font and its SIL Open Font License 1.1 are included
  in `assets/archive/files/fonts/` as `CourierPrime-Bold.ttf` and
  `courierprime-license.txt`. The stopwatch uses Blender’s built-in type.
- **Navigator’s hand** — The pen strokes and sheet geometry in `sheet.py`
  come from the K.S1 scene, with extra glyphs for the speed labels.
  The lettering and arrowheads are generated in code.

### Verify the scan detail

The following check uses the original, checksum-verified uncompressed RGB
TIFF. Its offsets apply only to that file. The crop coordinates are
zero-based and exclude the right and bottom edges.

```python
import hashlib
from pathlib import Path

import cv2
import numpy as np

from film.map.lettering import build_artwork

path = Path("out/base/assets/archive/files/maps/ct002515.tif")
digest = hashlib.sha256()
with path.open("rb") as stream:
    for block in iter(lambda: stream.read(1 << 20), b""):
        digest.update(block)
assert digest.hexdigest() == "5a60d90f3a38f126e3910b2d8fc21d8c8ce0c29f4eb2e3f099745e8391167431"
scan = np.memmap(path, dtype=np.uint8, mode="r", offset=27814, shape=(17109, 13462, 3))
detail = cv2.cvtColor(scan[6280:7190, 3060:5040], cv2.COLOR_RGB2GRAY)
np.testing.assert_array_equal(detail, build_artwork().scan)
```
