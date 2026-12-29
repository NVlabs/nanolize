# Sources and credits

The [project license](../LICENSE) covers the code. Fonts, meshes, scientific data and third-party artwork retain the terms and credits below.

## Included with the source

- The scenes, lighting, movements, captions, procedural sound and edit are the film's production sources. The aircraft name and F-WTSS markings are drawn in code for the historical reconstruction. Their appearance implies no sponsorship.
- **Inter** — Copyright 2016 The Inter Project Authors. See the [included SIL Open Font License 1.1](../assets/fonts/Inter/LICENSE.txt) and [Inter 4.1 release](https://github.com/rsms/inter/releases/tag/v4.1). The Regular, Medium and SemiBold files are from the release's static TTF set. The two modified files used by F.S5 add 41 font units to nonzero advance widths. They retain the OFL. The exact SHA-256 values for Medium-open and Regular-open are `8d6c7599ed0cf60c5e1a6eaa5fb78182418d7d3dd7b0b59f1d9bd0eb248616f7` and `9268df04e4f7e88612e308c6bed4950ce27a45fc9a507406573dfc6ff1085007`.
- **Courier Prime Bold** — Copyright 2015 The Courier Prime Project Authors. See the [included SIL Open Font License 1.1](../assets/archive/files/fonts/courierprime-license.txt) and [font source](https://github.com/google/fonts/tree/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl/courierprime).
- **Operator head mesh** — `scenes/F/operator_head.npz` is a cropped adaptation of the MakeHuman base mesh and young adult male shape, released under CC0 by the MakeHuman project (Data Collection AB, Joel Palmius, Jonas Hauquier, Manuel Bastioni) and shared by `F.S1` and `A.S3`. See [scenes/F/operator_head.md](../scenes/F/operator_head.md) for mesh extraction details and license links.
- `assets/foam/` contains numeric mesh arrays from the generated camera pads. `captions/layers/` contains the original rasterized alpha layers. The code that generates both is included.

## Music

The original recording is licensed separately and is excluded from this distribution. No right to use or redistribute it is granted here. The default soundtrack uses the synthesized effects alone.

For the scored mix, holders of the matching recording can set `C2V_SCORE` to the absolute path of the MP3 without tags, lyrics or cover art. The mixer checks its size (7,481,280 bytes) and SHA-256 (`d2d02eb2e8293ef997bea4c988f4b08374770bef738f4c902b60d0f3b122a4ef`) before decoding. A mismatched file stops the build.

## External inputs

Run `./run_all.sh fetch` to install the 47 public inputs. [inputs.json](../assets/inputs.json) gives the destination, byte count, SHA-256 and source URL for each. The 43 environment, surface and elevation files are indexed by [material name](../assets/index.json). The archive and motion manifests record the additional credits and download links.

| Provider | Files | Use and terms |
|---|---:|---|
| [Poly Haven](https://polyhaven.com/license) | 25 | HDR skies and surface maps under CC0. |
| [ambientCG](https://docs.ambientcg.com/license/) | 17 | Surface maps under CC0, selected from 11 source archives by file size and SHA-256. |
| [NASA Earth Observatory](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/topography-bathymetry-maps/) | 1 | The elevation grid for the land contours in D. The downloader checks the [8K PNG from the Apollo 11 branch](https://github.com/NVlabs/nanolize/blob/6b9b2b102f9b664ad3478812ff5ce257cb2e2b85/assets/space/earth_topo_8k.png). If it is unavailable, it checks the original TIFF, resamples it to 8192 × 4096 with Lanczos and checks the PNG. PNG compression differences can alter the file hash. See the [GEBCO_08 documentation](https://www.gebco.net/data_and_products/gridded_bathymetry_data/documents/gebco_08.pdf#page=10) for the underlying data terms. Review those terms separately before redistribution. |
| [Library of Congress](https://www.loc.gov/item/gm72000353/) | 1 | U.S. Central Intelligence Agency, *Africa*, 2-72, 500192. Library of Congress, Geography and Map Division, gm72000353. K uses the full TIFF of this U.S. government map. |
| [NASA Goddard Space Flight Center](https://eclipse.gsfc.nasa.gov/SEpath/SEpath1951/SE1973Jun30Tpath.html) | 1 | Eclipse Predictions by Fred Espenak, NASA's GSFC. K reads the path table for 30 June 1973. |
| [CMU Graphics Lab Motion Capture Database](https://mocap.cs.cmu.edu/) | 2 | BVH recordings for A.S2, subject 23 trial 03 and subject 77 trial 01. See below. |

### Motion capture

The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.

The two recordings use the BVH conversion by Bruce Hahne. See the [CMU FAQ](https://mocap.cs.cmu.edu/faqs.php), [conversion terms](https://github.com/una-dinosauria/cmu-mocap/blob/master/READMEFIRST.txt) and [clip manifest](../assets/mocap/MANIFEST.json). Retain this acknowledgment with results. Do not resell motion data as a standalone product. The motion files and baked actions are excluded from Git. Confirm current terms at the source before redistributing the recordings.

### Tools

Blender, FFmpeg, Python, NumPy, Pillow, PyAV, FreeType, Cairo, SciPy and OpenCV are external software. The optional HTML caption rasterizer uses a Chromium browser selected by `C2V_BROWSER`. The film build uses the bundled caption layers. This repository does not bundle their executables. [SHA256SUMS](../SHA256SUMS) covers every tracked source and asset except the checksum file itself. It does not confer any license.

## Film elements

- The chart detail in `film/map/africa.png` is a grayscale crop of the same U.S. federal map listed in the input manifest. See the [map source, path credit and pixel check](../film/map/CHART.md). The pencil, ink, occlusions and the two arrows are generated by the chart code.
- The roof, tracking camera, sunlight and condensation passes are built from the production scene generators. Their scripts and the film's own artwork follow the same use conditions as the rest of this project.
- The sound of the pass and pressure wave is synthesized from envelopes, filtered noise and timed transients. The optional mix uses the separately supplied score.
- The title pass uses the included Inter Medium font with tabular figures. The original font licenses and asset manifests remain part of this distribution.
