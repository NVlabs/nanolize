# Sources and credits

This repository contains the production code for **Apollo 11 · The Eagle Has Landed**. The files have different terms. A checksum establishes identity only.

## Included in Git

- The scene programs, animations, generated art, timed text, procedural sound, edit and README frames belong to this reconstruction. Historical markings on spacecraft, equipment and suits are depicted in context. No endorsement by NASA or other organizations is implied. See [NASA's media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/) and [brand guidance](https://www.nasa.gov/nasa-brand-center/).
- [Inter Medium](https://github.com/rsms/inter) is copyright 2016 The Inter Project Authors. [JetBrains Mono Medium](https://www.jetbrains.com/lp/mono/) is copyright 2020 The JetBrains Mono Project Authors. The original font files are accompanied by their SIL Open Font License 1.1 texts for [Inter](../scenes/T/design/fonts/LICENSE.txt) and [JetBrains Mono](../scenes/T/design/fonts/OFL.txt). The title and the seven caption layouts share these fonts.

The original closing card credits Codex and Claude, Blender Cycles, NASA flight records, transcripts and reference photographs, CMU motion capture and the code2video swarm harness. The exact copy is in [texts.json](../scenes/T/design/texts.json). The effects and ambience are synthesized. The separately licensed production score is excluded from this branch. No mission recordings or reference footage are needed to run the film.

## Required inputs

The [input manifest](../assets/inputs.json) records exact download URLs, derived-file digests and source digests for the six converted maps. The [scene index](../assets/index.json) maps shader channels to files. The three processed maps for cloud cover, terrain and the water mask match the [Space Elevator branch](https://github.com/NVlabs/nanolize/tree/code2video-space-elevator/materials/space). The fetch step installs the remaining inputs.

| Source | Files | Use and credit |
|---|---:|---|
| [Poly Haven](https://polyhaven.com/license) | 21 | CC0 lighting environments and surface maps, including the displacement sampled in the seat builder. |
| [ambientCG](https://docs.ambientcg.com/license/) | 18 | CC0 texture channels from 14 materials, including opacity maps sampled during construction. |
| [NASA Earth Observatory](https://science.nasa.gov/resource/blue-marble/) | 4 | Blue Marble Next Generation daytime texture, cloud coverage from the Blue Marble 2002 map by Reto Stöckli and two derived GEBCO_08 layers. The cloud source is an archived copy. |
| [NASA Scientific Visualization Studio](https://science.nasa.gov/svs/cgi-moon-kit/) | 2 | CGI Moon Kit by Ernie Wright. Color and displacement use Lunar Reconnaissance Orbiter LROC and LOLA data. |
| [CMU Graphics Lab Motion Capture Database](https://mocap.cs.cmu.edu/) | 7 | Seven converted body motion clips for the Mission Control performance. |

The terrain and water mask use NASA-distributed GEBCO_08 elevation and bathymetry grids. See the [GEBCO_08 documentation](https://www.gebco.net/data_and_products/gridded_bathymetry_data/documents/gebco_08.pdf) and review the source terms before further use or transfer. The Earth and Moon maps are rendered inputs. The original large source grids are excluded. [inputs.py](../tools/inputs.py) records the resampling, water classification and 16-bit lunar displacement conversion.

## Motion capture

The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.

The clips use the BVH conversion by Bruce Hahne. See the [CMU FAQ](https://mocap.cs.cmu.edu/faqs.php), [conversion notes](https://sites.google.com/a/cgspeed.com/cgspeed/motion-capture/the-motionbuilder-friendly-bvh-conversion-release-of-cmus-motion-capture-database/readme-file-for-the-bvh-conversion-release) and [clip manifest](../assets/mocap/MANIFEST.json). Retain this credit and do not sell the motion data or converted recordings as a standalone product. The fetch step obtains seven BVH files. The action library is built locally.

## Optional simulation files and software

The optional launch cache contains solver outputs produced by the film’s code. The branch includes checksum records for the primary bakes and normalized metadata. The cache itself is generated locally. [VOLUME_SHA256SUMS](../reference/VOLUME_SHA256SUMS) covers the four archives and [volume-files.json](../reference/volume-files.json) covers their contents. The secondary volume passes are implemented in the scene programs.

Blender, FFmpeg, Chrome, Python, Pillow and NumPy are external software. Their executables are excluded. [SHA256SUMS](../SHA256SUMS) covers the tracked files other than itself.
