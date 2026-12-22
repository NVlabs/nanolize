# Source images and credits

Run these commands from the checkout root with Python 3. They use only the standard library.

```bash
python3 tools/materials.py --fetch   # download and verify missing images
python3 tools/materials.py           # check every source image offline
```

The 8K star map is the only external image. The script downloads 130,530,278 bytes to
`materials/space/stars_8k.exr`. The optional scene ID is `bhole`. The build requires this
exact map to reproduce the sky behind the accretion disk.

To store the images elsewhere, set `FILMS_MATERIALS` to an absolute directory before the
download and keep it set during the build. The [index](index.json) lists source URLs,
file sizes and SHA-256 digests. If a local file differs, move it aside before retrying.

## Sources

- The black hole uses [Deep Star Maps 2020](https://science.nasa.gov/svs/deep-star-maps-2020/),
  NASA/Goddard Space Flight Center Scientific Visualization Studio. Gaia DR2 data by ESA/Gaia/DPAC.
  The shader reads the 8K EXR and bends the starlight using tables computed locally.

See the [NASA media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/).
Retain the source acknowledgment when sharing NASA imagery. No endorsement by NASA or ESA is implied.
