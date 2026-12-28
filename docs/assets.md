# Scene assets

Run the following command from the repository root before building a scene.

```sh
python3 tools/prepare_assets.py
```

The script uses the Python standard library. It verifies the included textures,
fetches four 4K EXR sky maps from Poly Haven and installs MPFB 2.0.18 and the
MakeHuman character packs. Allow 1.31 GB for the download cache in
`build/downloads/` and another 1.31 GB for the installed files in `assets/hdri/`
and `assets/human/`. The Blender extension loads from the project directory
without changing your Blender installation.

For an offline build, copy the four EXR files named in
[`skies.json`](../assets/skies.json) and the 23 ZIP files named in
[`archives.json`](../assets/human/archives.json) to a local folder and run

```sh
python3 tools/prepare_assets.py --offline --cache ./downloads
```

Every download must match its SHA-256 digest. Only the files listed in the
manifest are installed. If a download changes, use a cached copy with the
listed digest.

## Materials and lighting

[`index.json`](../assets/index.json) maps the 26 material and lighting sets to
their source pages, authors where available, licenses, dimensions and paths.
[`checksums.json`](../assets/checksums.json) records the SHA-256 digest of
each file. The material choices in [`supply/`](../assets/supply/) also specify
which surfaces use procedural geometry or shading, including the boy's cotton
shirt and the leaves of the pear tree.

| Source | Contents | License |
| --- | --- | --- |
| [Poly Haven](https://polyhaven.com/license) | 13 texture sets and four 4K sky maps | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| [ambientCG](https://docs.ambientcg.com/license/) | Eight texture sets and one leaf atlas | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |

The four skies represent clear weather, cloud, noon and sunset. The
[`look.py`](../scenes/common/look.py) lighting setup separates the direct sun
from the diffuse sky so the same directional light can follow the action.

The color and normal maps for five fabrics omit workstation paths from the
EXIF and Photoshop metadata. Their decoded pixels are unchanged.

## Characters

- [MPFB](https://extensions.blender.org/add-ons/mpfb/) is the MakeHuman
  extension for Blender. Its code is licensed under GPL-3.0-or-later.
  [Upstream source](https://github.com/makehumancommunity/mpfb2).
- [`humankit.py`](../assets/human/humankit.py) sets up the rigs, facial
  controls, hair and wardrobe. It is licensed under
  [GPL-3.0-or-later](../assets/human/COPYING).
- MakeHuman identifies the [core assets](https://static.makehumancommunity.org/about/license.html)
  as CC0. The installer downloads 22 additional character data packs listed
  in the [archive manifest](../assets/human/archives.json). It preserves the
  included license notices under `assets/human/data/packs/`.

Some older files use different license headers from the upstream catalog.
For example, [the trousers in S3](../scenes/common/region_check.py) use
`cortu_cargo_pants` by Cortu. [The pack listing](https://static.makehumancommunity.org/assets/assetpacks/pants01.html)
and clothing metadata say CC0, while the OBJ header mentions AGPL.
See [MakeHuman’s licensing history](https://static.makehumancommunity.org/oldsite/faq/what_changed_regarding_the_license_in_2020.html).
The installer downloads the original archives separately. This source distribution
does not include the garment OBJ. If you package the downloaded assets, keep
their original notices with them. Resolve the conflicting terms for this garment
with its publisher before including it in a redistributed archive.
