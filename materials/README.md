# Source images and credits

Run these commands from the root of the checkout. Python 3 and the standard library are sufficient.

```bash
python3 tools/materials.py booth --fetch    # prepare the projection booth
python3 tools/materials.py booth            # check the files offline
python3 tools/materials.py elev --fetch     # prepare both Space Elevator scenes
python3 tools/materials.py all --fetch      # prepare all films
```

| Scene | Source images | Contents |
| --- | ---: | --- |
| `booth` | 21 | Plaster, wood, fabric and wear maps |
| `bhole` | 1 | 8K star map |
| `elev_a` | 21 | Two 4K skies and 19 surface maps |
| `elev_b` | 9 | Five surface maps and four Earth layers |
| `show_watchmaker`, `ctl_team`, `show_fishmarket` | 0 | These scenes generate their own textures. |

The films share several textures. The complete set uses 405,523,395 bytes across 47 files.
The four processed Earth layers are in this directory. The other 43 files come from the
original publishers. Allow extra space for the temporary ZIP files during download.

Set `FILMS_MATERIALS` to an absolute directory before preparing the images to keep them outside
the checkout. Leave it set for the build. In this mode `--fetch` copies the four included maps
as needed. The [index](index.json) lists each file's size, SHA-256 digest, scene IDs and source.
The script checks every downloaded image before installing it. If a file differs, move it aside
and retry. A valid local copy works offline.

## Sources

- The surface maps and two skies come from [Poly Haven](https://polyhaven.com/license)
  and [ambientCG](https://docs.ambientcg.com/license/). Both publish their assets under
  [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The index links each set
  to its publisher. The downloader selects the required maps from the ambientCG 2K JPG archives.
- The black hole uses [Deep Star Maps 2020](https://science.nasa.gov/svs/deep-star-maps-2020/),
  NASA/Goddard Space Flight Center Scientific Visualization Studio. Gaia DR2 data by ESA/Gaia/DPAC.
  The shader reads the 8K EXR and bends the starlight using tables computed locally.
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
