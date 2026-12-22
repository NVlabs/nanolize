# Source images and credits

Run these commands from the checkout root with Python 3. They use only the standard library.

```bash
python3 tools/materials.py --fetch   # download and verify missing images
python3 tools/materials.py           # check every source image offline
```

Both scenes together use 29 images totaling 218,861,529 bytes. They share one roughness map.
The script downloads 25 images and checks the four Earth layers in this directory.
Allow extra space for temporary ZIP files. With an external directory, `--fetch` also
copies the included maps there as needed.

| Scene ID | Images | Contents |
| --- | ---: | --- |
| `elev_a` | 21 | Two 4K skies and 19 surface maps for the sea platform |
| `elev_b` | 9 | Five surface maps and four Earth layers for the orbital station |
| `elev` | 29 | Both scenes, the default selection |

To prepare just the orbital station, run `python3 tools/materials.py elev_b --fetch`.

To store the images elsewhere, set `FILMS_MATERIALS` to an absolute directory before the
download and keep it set during the build. The [index](index.json) lists source URLs,
file sizes and SHA-256 digests. If a local file differs, move it aside before retrying.

## Sources

- The surface maps and two skies come from [Poly Haven](https://polyhaven.com/license)
  and [ambientCG](https://docs.ambientcg.com/license/). Both publish their assets under
  [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The index links each set
  to its publisher. The downloader selects the required maps from the ambientCG 2K JPG archives.
- The orbital station uses four processed maps from NASA Earth Observatory. They are included
  at their original production resolution of 8192 × 4096 to preserve the precise pixel values.
  See the [NASA media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/)
  and retain source acknowledgments when sharing the images.

| File | Source and processing |
| --- | --- |
| `earth_clouds_8k.jpg` | [Blue Marble 2002](https://science.nasa.gov/earth/earth-observatory/the-blue-marble-true-color-global-imagery-at-1km-resolution/), cloud composite by Reto Stöckli, NASA Earth Observatory. Grayscale JPEG from an archived copy of NASA's TIFF. |
| `earth_night_8k.jpg` | [Black Marble 2016](https://science.nasa.gov/earth/earth-observatory/earth-at-night/maps/), NASA Earth Observatory, Joshua Stevens and Suomi NPP VIIRS data from Miguel Román, NASA GSFC. Downsampled RGB image. |
| `earth_topo_8k.png` | [Topography](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/topography-bathymetry-maps/) by Jesse Allen, NASA Earth Observatory, based on GEBCO_08. Downsampled grayscale elevation. |
| `earth_water_8k.png` | [Bathymetry](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/topography-bathymetry-maps/) by Jesse Allen, NASA Earth Observatory, based on GEBCO_08. A threshold applied to the grayscale bathymetry gives the ocean mask. |

The elevation and ocean layers derive from the GEBCO_08 Grid produced by the British
Oceanographic Data Centre. See the [GEBCO terms of use](https://www.gebco.net/data-products/gridded-bathymetry/terms-of-use).
These derivatives are for visualization only. Do not use them for navigation or safety at sea.
No endorsement by NASA, GEBCO, IHO or IOC is implied.
