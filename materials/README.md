# Source images and credits

Run these commands from the checkout root with Python 3. They use only the standard library.

```bash
python3 tools/materials.py --fetch   # download and verify missing images
python3 tools/materials.py           # check every source image offline
```

The projection booth uses 21 images totaling 63,774,696 bytes. These supply the plaster,
wood, fabric, metal and wear on the projection equipment and room surfaces. The optional
scene ID is `booth`. Allow extra space for the temporary ZIP files.

To store the images elsewhere, set `FILMS_MATERIALS` to an absolute directory before the
download and keep it set during the build. The [index](index.json) lists source URLs,
file sizes and SHA-256 digests. If a local file differs, move it aside before retrying.

## Sources

- The surface maps come from [Poly Haven](https://polyhaven.com/license)
  and [ambientCG](https://docs.ambientcg.com/license/). Both publish their assets under
  [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The index links each set
  to its publisher. The downloader selects the required maps from the ambientCG 2K JPG archives.
