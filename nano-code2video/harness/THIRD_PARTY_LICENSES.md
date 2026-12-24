# Third-party material and dependencies

DRAFT for v0.1.0 Research Preview. Web pages named here were read on 2026-12-24 unless another day is given.

The project's own code, documents, briefs, test records and rendered pictures are covered by the project's
licence (not decided yet, see `NOTICE`). This file lists everything else: what lies in the repository
(section 1), what the harness fetches or expects at run time and does not ship (section 2), the programs and
libraries it runs with (section 3), and the model services (section 4).

No third-party program code is copied into this repository. The two small web pages (`kit/graphic/page/`,
`kit/onpicture/page/`) are the project's own and load no library. Formulas taken from standards and papers
(ITU-R BS.1770-4, EBU Tech 3341 and 3342, Schwarzschild light paths, published body measurements) are
implemented anew; the source is named where it is used.

## 1. Third-party files in this repository

| files | what | origin | licence |
|---|---|---|---|
| `tests/data/gfx/mocap/bvh/08_03.bvh`, `35_01.bvh`, `40_10_cut.bvh`, `READMEFIRST.txt` | three recorded human motions and the readme of their conversion | Carnegie Mellon University Graphics Lab Motion Capture Database, BVH conversion by Bruce Hahne | the database's own terms (1.1) |
| `tests/data/gfx/fonts/BarlowSemiCondensed-Medium.ttf`, `OFL.txt` | a typeface for the tests of the design kits | The Barlow Project Authors | SIL Open Font License 1.1 (1.2) |
| `kit/people/hm08/body.npz`, `skin.jpg`, `shirt.jpg`, `jacket.jpg`, `shoes.jpg`, `hair.png`, `eyes.png`, `brows.png` | a clothed adult body for background figures | MakeHuman (MPFB2 2.0.18 and the MakeHuman system assets) | CC0 1.0 Universal (1.3) |
| `tests/data/closeup/hand_hm08_L.npz` | one hand with finger bones and skin weights | MakeHuman (MPFB2 2.0.18) | CC0 1.0 Universal (1.3) |
| `tests/data/real/pack/img/photo_*.jpg` (24), `strip_three_places.jpg` | small views cut from photographic panoramas | Poly Haven | CC0 1.0 Universal (1.4) |

Everything else in the tree was made by the project: the pictures `kit/flora/thumbs/*.jpg` are renders of the
kit's own plants and of CC0 library items (their metadata names Blender and the day); the tables
`kit/lensing_D.npy`, `lensing_U.npy`, `lensing_G.npy` are computed by `kit/lensing.py` (`make_tables()`, which
rebuilds them when they are missing); `tests/data/real/pack/img/chart_room_plan.png` is drawn from rectangles;
the JSON files, `tests/data/pool/*`, and `tests/data/votes_ballots.json.gz` are records of the project's own
runs or stand-ins written for the tests.

### 1.1 Motion capture: CMU Graphics Lab Motion Capture Database

- Source: http://mocap.cs.cmu.edu/ (subjects 8, 35 and 40; trials 08_03, 35_01, 40_10).
- Conversion: the second (2010) Motionbuilder-friendly BVH conversion release by Bruce Hahne
  (`READMEFIRST.txt` v1.1 of 26 June 2010 ships with it and lies beside the clips). The files were taken from
  a public copy of that conversion (`https://github.com/una-dinosauria/cmu-mocap`, `data/NNN/NN_TT.bvh`).
- Changes: `08_03.bvh` and `35_01.bvh` are unchanged. `40_10_cut.bvh` holds the first 1,100 frames of
  `40_10.bvh` with every fourth frame kept (30 a second); its header is unchanged.
- sha256: `08_03.bvh` `341df8c3b8d99976e8fe320ddc3e1cd764f55ecac3165e69df07ef0e439b5ca5`, `35_01.bvh`
  `91d947f840845d00054dd331cb7e5c6a0195ee56406dc43273dbdc26467bc066`, `40_10_cut.bvh`
  `af26fbd9a94fde7aedb77b319bb7d559fda7c5cf8642f0e2dfe03794b3176433`.
- Terms, from the database's home page: "This dataset of motions is free for all uses." "You may include
  this data in commercially-sold products, but you may not resell this data directly, even in converted
  form." From its FAQ: "The motion capture data may be copied, modified, or redistributed without
  permission." From the conversion's readme: "CMU places no restrictions on the use of the original dataset,
  and I (Bruce) place no additional restrictions on the use of this particular BVH conversion."
- Acknowledgment the database asks for: "The data used in this project was obtained from mocap.cs.cmu.edu.
  The database was created with funding from NSF EIA-0196217."
- How the sentences were read: in copies of the two pages kept by the Internet Archive (home page, copy of
  2026-12-14; FAQ, copy of 2026-12-18). The site itself did not answer a request on 2026-12-24.
  **Under review:** the pages are to be read once at the site itself before a public release.
- These clips are not under the project's licence. They may be passed on with the repository; they must not
  be sold as data.

### 1.2 Typeface: Barlow Semi Condensed Medium

- Barlow Semi Condensed Medium, version 1.408, by Jeremy Tribby. "Copyright 2017 The Barlow Project Authors
  (https://github.com/jpt/barlow)". No Reserved Font Name is declared.
- Licence: SIL Open Font License, Version 1.1. The full text is `tests/data/gfx/fonts/OFL.txt`; it must stay
  beside the font file wherever the file is copied.
- sha256 `4998b693a190b76f2b11315844345a8546c1e2e6a320905507a9eed04edf8b48`. The file is unchanged.
- The licence "does not apply to any document created using the Font Software": a picture or a film set in
  this type carries no obligation. The font file itself may not be sold on its own.

### 1.3 Human body, clothes and hand: MakeHuman

- Sources: MPFB2 2.0.18, the MakeHuman extension for Blender (archive sha256
  `c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad`), and the pack "MakeHuman system
  assets" (`makehuman_system_assets_cc0.zip`, sha256
  `b542127a8e25547c7c29c19f2d1d2adb9a664c80396ecd694095dbc8028a0107`).
- Used from MPFB2: `data/3dobjs/base.obj` (the hm08 base mesh), the rigs `rig.cmu_mb.json` and
  `rig.default.json` with their weights, and macro targets. Used from the system assets:
  `male_casualsuit01`, `male_casualsuit05`, `shoes02`, hair `short04`, `eyebrow001`, the `high-poly` eyes with
  the brown iris, and the skin picture of `middleage_caucasian_male`.
- How the files here were made: `kit/people/prepare.py` (body, clothes, pictures) and
  `kit/closeup/extract.py` (hand) read the data files directly. `kit/people/hm08/SOURCE.md` gives the
  command. No program of MakeHuman or MPFB is run or included; that code is GPL-3.0 and is not part of this
  repository.
- Licence: CC0 1.0 Universal, https://creativecommons.org/publicdomain/zero/1.0/legalcode. MPFB's
  `LICENSE.md` (https://github.com/makehumancommunity/mpfb2/blob/master/LICENSE.md), section C: the assets ("The base mesh and proxies", "Targets and modifiers", "Textures",
  "Clothes (any MHCLO-based asset)", "Rigs, poses and expressions", "JSON data with mesh information") are
  "released under CC0 1.0 Universal"; section D makes no claim over output. The listing of the system assets
  pack (https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html) gives "CC0" for
  every item named above.
- sha256: `kit/people/hm08/body.npz` `1532b7045fb2e4cf24e48248ee395f487d245a7658bdfe56d7838dfd72851b5d`,
  `tests/data/closeup/hand_hm08_L.npz` `3ad93b97351fd38caa2504b95ef9ade1e1565983d767a4dd9c51358805997bc0`.

### 1.4 Photographs: Poly Haven

- Each `photo_*.jpg` is one view (576 x 432) cut from one environment panorama of Poly Haven
  (https://polyhaven.com); `tests/data/real/README.md` names the panorama of each. `strip_three_places.jpg`
  is three of the views side by side.
- Licence: CC0 1.0 Universal. From https://polyhaven.com/license: "Our assets are all licensed as CC0"; "You
  can redistribute them"; "You do not need to give credit or attribution when using them (although it is
  appreciated)".

## 2. Material used at run time and not shipped

The asset library (`ROOT/assets`, seen by a session as `~/assets`) is not part of this repository. A site
builds its own. What the harness was developed with:

| part of the library | source | terms | how to get it |
|---|---|---|---|
| environment pictures, texture sets, models | Poly Haven, https://polyhaven.com | CC0 1.0 (https://polyhaven.com/license). The public API asks every client for a name of its own in the user-agent (`ToS.md` of https://github.com/Poly-Haven/Public-API, read on 2026-12-21) | `tools/library_fetch.py` (it sends the client name `asset-fetch/1.0`) |
| texture sets, decals, sheets of cut-outs, models | ambientCG, https://ambientcg.com | CC0 1.0 (https://docs.ambientcg.com/license/) | `tools/library_fetch.py` |
| Earth, Moon and star maps (`space/`) | NASA Earth Observatory (Blue Marble, Black Marble, GEBCO-based topography), NASA Scientific Visualization Studio (CGI Moon Kit, Deep Star Maps 2020) | NASA content "generally are not subject to copyright in the United States" (https://www.nasa.gov/nasa-brand-center/images-and-media/). The NASA insignia, logotype and identifiers are not in the public domain and are protected by law; a film must not suggest that NASA endorses it | downloaded by hand from the addresses in the library's index; no tool of this repository fetches them |
| recorded human motion (`mocap/`) | CMU Graphics Lab Motion Capture Database, BVH conversion by B. Hahne | as in 1.1; a film that shows figures moved by this data carries the acknowledgment sentence | the clips are fetched by hand; `kit/people/library.py` checks their licence records and bakes them |
| the hand (`closeup/hand_hm08_L.npz`) | MakeHuman, as in 1.3 | CC0 1.0 | the same file as `tests/data/closeup/hand_hm08_L.npz`, or `kit/closeup/extract.py` from the MPFB2 archive |
| type for graphics (`fonts/`) | Inter 4.1 (The Inter Project Authors, https://github.com/rsms/inter), JetBrains Mono 2.304 (The JetBrains Mono Project Authors, https://github.com/JetBrains/JetBrainsMono) | SIL Open Font License 1.1 (the licence files of the two release archives, read on 2026-12-20); the licence text travels with the font files | the release archives of the two projects |
| a headless browser (`tools/chrome-headless-shell/`) | Chrome for Testing, `chrome-headless-shell` | the Chromium licences that ship with the binary, and Google's terms for Chrome | installed by the site; not passed on by this project |
| music for a cut, reference pictures and clips, archive material | whatever the user of the harness supplies | the user's responsibility | `kit/archive/` records source, licence and credit of archive items and refuses an item without them |

What a film must carry is decided by what it uses. The harness writes a licence record per scene and per film
(`hand/LICENCES.md`, `film/LICENCES.json`) with the credits and with what is still to be checked before the
film is published.

## 3. Programs and libraries the harness runs with

None of these is included in this repository. A site installs them itself.

| dependency | licence | how the harness uses it | consequence |
|---|---|---|---|
| Blender 4.5 LTS, with Cycles | GNU GPL, version 3 or later, for Blender itself (`release/license/license.md` of its source); the libraries inside it have licences of their own | called as a program (`blender -b ... -P script.py`) by the scheduler, the job scripts and the tools; the kit's scripts, the scene code that sessions write, and about a fifth of the tests run inside Blender's Python and import `bpy`, `bmesh`, `mathutils`, `bpy_extras`, `blf`, `imbuf` | Blender's licence page: "Blender's Python API is an integral part of the software, used to define the user interface or develop tools for example. The GNU GPL license therefore requires that such scripts (if published) are being shared under a GPL compliant license." (https://www.blender.org/about/license/, read on 2026-12-24 in the Internet Archive's copy of 2026-12-01; the page itself refused automated requests that day). The Free Software Foundation on plug-ins that form one program with a GPL program: "you must license the plug-in under the GPL or a GPL-compatible free software license" (GPL FAQ, "GPLAndPlugins", Internet Archive copy of 2026-11-30). The scripts of `kit/`, the Blender half of `tools/library_fetch.py` and the tests that import `bpy` therefore need the GPL or a licence compatible with it, and whoever passes them on together with Blender does so under the GPL. The programs that only start Blender as a separate process are not bound by this. What Blender produces (saved files, pictures, films) belongs to whoever made it: "What you create with Blender is your sole property." (the same page); "The GPL only applies to the Blender application and not the artwork you create with it." (Blender Manual, "About Free Software and the GPL"). TODO(owner): this row is finished when the project's licence is chosen. |
| OpenImageIO, OpenColorIO, OpenVDB (Python modules that ship inside Blender) | Apache-2.0, BSD-3-Clause, Apache-2.0 (OpenVDB before version 12: MPL-2.0) | imported inside Blender's Python (`OpenImageIO` in `kit/lensfilm/lensfilm.py`, `tools/library_fetch.py` and tests; `PyOpenColorIO` in `kit/lensfilm/lensfilm.py`; `openvdb` in `kit/medium/flow.py`) | none beyond Blender's own |
| Mantaflow (fluid solver inside Blender) | Apache-2.0 | through Blender's fluid modifiers | none beyond Blender's own |
| NumPy | BSD-3-Clause | imported, in Blender's Python and in the system Python | none for source distribution |
| Python 3 | PSF-2.0 | the interpreter of the scheduler and tools; standard library only, plus NumPy | none |
| ffmpeg (a static build) | depends on the build. The one the harness was developed with is FFmpeg n9.0.2 from BtbN/FFmpeg-Builds, configured with `--enable-gpl --enable-version3`: GPL, version 3 or later. It came inside the Python package imageio-ffmpeg (BSD-2-Clause) | called as a program for decoding, encoding and measuring; the masters are encoded with libx264 and AAC | none for this repository. Whoever passes an ffmpeg binary on must follow its licence. H.264 and AAC are covered by patents in some countries; that concerns whoever distributes encoders or encoded films commercially |
| bubblewrap (`bwrap`) | GNU LGPL (the `COPYING` of https://github.com/containers/bubblewrap is the text of version 2.1) | called as a program: every session and code task runs inside it. The harness was developed with the `bwrap` that ships inside the Codex CLI package | none |
| Slurm (`sbatch`, `squeue`, `scancel`) | GPL-2.0-or-later | called as programs | none |
| NVIDIA driver, CUDA and OptiX run-time | proprietary (the vendor's licence) | used by Cycles on the GPU nodes | the site's own installation |
| git, curl, coreutils, util-linux (`timeout`, `flock`) | GPL-2.0, curl licence, GPL-3.0-or-later, mixed | called as programs | none |
| Codex CLI (with Node.js) | Apache-2.0 (https://github.com/openai/codex); Node.js: MIT | called as a program: one of the two kinds of session | the user's own account and the provider's terms (section 4) |
| Claude Code | proprietary: "© Anthropic PBC. All rights reserved. Use is subject to Anthropic's Commercial Terms of Service." | called as a program: the other kind of session | the user's own account and the provider's terms (section 4) |
| Chrome for Testing, `chrome-headless-shell` | Chromium's BSD-style licence and the licences of its parts; Google's terms for Chrome | called as a program by the design kits to paint pictures on CPU | installed by the site |

## 4. Model services and what they write

Sessions are run with the user's own accounts at the model providers. Their terms decide what may be done
with what the sessions write (scene code, plans, judgements). As read on 2026-12-24:

- Anthropic, Commercial Terms of Service (effective 17 June 2025), section B: "Anthropic agrees that Customer
  (a) retains all rights to its Inputs, and (b) owns its Outputs." "Anthropic hereby assigns to Customer its
  right, title and interest (if any) in and to Outputs."
- OpenAI, Services Agreement (effective 1 January 2026), section 4.1: "OpenAI hereby assigns to Customer all
  OpenAI's right, title, and interest, if any, in and to Output." Section 3.3(e) forbids using Output "to
  develop artificial intelligence models that compete with OpenAI's products and services".

Other plans of the same providers have other terms: read the ones of the plan in use. Whether text or code
written by a model can be protected by copyright at all differs from country to country.
