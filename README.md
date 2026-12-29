# Concorde Chases the Sun

![Concorde 001 beneath the eclipsed Sun](assets/cover.jpg)

On 30 June 1973, Concorde 001 flew east with the shadow of the Moon. The film follows the flight from the installation of the rooftop instruments to the eclipse and the return to the runway. Python builds the Blender scenes, animates the cameras and synthesizes the sound effects.

[Sources and credits](docs/SOURCES.md) · [Map chart](film/map/CHART.md) · [License](LICENSE)

| | Finished film |
|---|---|
| Length | 4,778 frames at 24 fps (3 min 19.083 s) |
| Picture | UHD 3840 × 2160, HEVC Main 10, limited-range BT.709 |
| Sound | 48 kHz stereo ALAC, 9,556,000 sample pairs |

## Quick start

You need Linux with Bash, Git and Python 3.10. Blender 4.5.17 with CUDA, FFmpeg and FFprobe must be on `PATH`.

Clone the film branch and set up Python.

```bash
git clone --single-branch --branch code2video-concorde https://github.com/NVlabs/nanolize.git concorde
cd concorde
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1
```

Check the source, then install and verify the 47 public inputs. They take 1.04 GB in `assets/`.

```bash
./run_all.sh check     # works offline
./run_all.sh fetch
./run_all.sh inputs
```

Once the inputs are installed, the build runs offline. See [tools and resources](#tools-and-resources) for the GPU, time and storage requirements.

**Effects only (default).** Leave `C2V_SCORE` unset to render the film with the synthesized effects.

```bash
./run_all.sh
```

**With the score.** The score is separately licensed. This branch ships no MP3 and never downloads music. If you have permission to use the [matching recording](docs/SOURCES.md#music), set the absolute path to your local copy.

```bash
C2V_SCORE="/absolute/path/to/recording.mp3" ./run_all.sh all --strict-pcm
```

Both builds use the same mix automation. The effects-only mix has its own gain and PCM. The strict check compares against the scored master only.

The output is `out/Concorde_Chases_the_Sun_4K24.mp4`. Use separate `C2V_WORK` directories to keep both mixes.

## Project layout

| Path | Contents |
| --- | --- |
| [film](film/) | [Timeline](film/edit.json), shot compositors, grade, mix, encoding and verification |
| [scenes](scenes/) and [kit](kit/) | Blender scene generators, aircraft geometry, lighting, character rigs and motion |
| [reference](reference/) | Camera and sampling settings, scene trims, render batches, exposure and sound cues |
| [assets](assets/) and [captions](captions/) | Input manifests, fonts, meshes and lettering |
| [sound](sound/) | Ambience synthesis for the twelve scenes and the [stereo mix](film/audio/) |
| [tools](tools/) | Scene assembly, motion baking, rendering, captions and title cards |

## Build notes

With no command, `run_all.sh` runs `all`. For one step, use a command such as
`./run_all.sh map` after the native pass. Extra arguments after a step name
go to `python -m film`. Run `./run_all.sh --help` for the full list.

| Variable | Default | Purpose |
|---|---|---|
| `PYTHON` | `python3` | Python executable |
| `C2V_WORK` | `out/` in the checkout | Work directory |
| `C2V_SCORE` | unset | Absolute path to your copy of the matching recording |

### Tools and resources

- Use Linux x86-64, Python 3.10, the official Blender 4.5.17 LTS Linux archive
  with its Python 3.11 and NumPy, Cairo and FreeType (`libcairo2` and
  `libfreetype6` on Debian). Install Blender as a complete distribution.
  Point `BLENDER` at its executable. The two Python interpreters have
  different roles. Run the commands below with the host interpreter.
- Install FFmpeg including libx265 with Main 10 support, libx264, ALAC,
  MP3 decoding, scale and framehash. Provide FFprobe too. The reference
  environment used FFmpeg 7.0.2 for the final print and FFmpeg 9.0.2 with
  x264 for the optical intermediate. Set `C2V_AVC` to the second executable.
  The same FFmpeg can perform both steps if small picture differences are
  acceptable. Use Pillow with libraqm for the Inter tabular numerals.
- Cycles uses a CUDA GPU and a compatible driver. Allow ample VRAM for
  packed scenes and the full-resolution denoiser. Plan for about 54 GPU-hours
  for the main scene renders. Budget several hundred GB of
  scratch space, at least 32 GB of host RAM and a long render window.
  Store the work directory on a filesystem that supports symlinks and
  hard links. Keep the checkout available while resuming the build.

### Offline installation

The [input manifest](assets/inputs.json) lists the 47 files by size and SHA-256.
The fetcher skips verified files and stops if a local file has changed.
Allow additional space for temporary texture archives. Move an incorrect
file aside before retrying.

For an offline build, set `C2V_INPUTS` to an absolute directory containing
the same `assets/` hierarchy, or to a ZIP containing exactly the 47 manifest
paths. Run `python -m film.native --stage inputs --work out` to stage and
verify that library. The launcher’s `inputs` command checks the checkout
itself, independently of `C2V_INPUTS`.

### Short tests

After setup, build just the locked G.S2 scene, evaluate all 139 camera
poses, and render one frame. The second example rebuilds the map with the
props and moving shadows. Both examples use the same scratch directory.

```bash
testwork="$PWD/out/spot"
python -m film.native --work "$testwork" --stage build --frames 2798
python -m film.wing --work "$testwork" --check
python -m film.wing --work "$testwork" --frames 2867
python -m film.native --work "$testwork" --frames 1819
python -m film.map --work "$testwork" --frames 1819
python -m film.audio --work "$testwork"
```

Expect RGB48 PNGs in `wing/002867.png` and `map/001819.png`, plus
`audio/master.wav`. The audio command synthesizes the entire soundtrack
without rendering any images. Set `C2V_SCORE` and add `--verify` for an exact comparison with the scored mix. For a sea test use the two commands below.

```bash
python -m film.native --work "$testwork" --frames 817
python -m film.sea --work "$testwork" --frames 817
```

## How the edit is assembled

All ranges are one-based and inclusive. The first displayed frame begins
at zero. The [edit table](film/edit.json) records all 46 segments. One
frame spans exactly 2,000 samples per channel. The credit cue follows the
first light of the second card at frame 4,579 (local frame 93).

| Film frames | Picture or sound operation | Source |
| --- | --- | --- |
| 1–4486 | Build and lock 43 scenes, render source handles in batches, print captions and conform 44 cuts | [native](film/native/), [shot builders](scenes/), [edit](reference/edit.json) |
| 279–361, 1939–2049, 2134–2278 | Print the roof crew, operator, face and hand through an AVC intermediate | [optical](film/optical.py), [scene A](scenes/A/), [scene F](scenes/F/) |
| 721–831 | Continuous exterior C.S1. Frames 776–831 keep the ocean look. The asymmetric volume rises and breaks away at 811–825. The pressure front lands at frame 817 | [volume and composite](film/sea/), [procedural sound](film/audio/) |
| 1773–1883 | Project speed labels and two arrows onto the chart behind the foreground props | [chart](film/map/CHART.md) |
| 2798–2936 | The second underside shot tracks the wing with a moving 3D camera | [wing](film/wing/README.md) |
| 2937–3059 | Travel through the roof window into the overhead pass. Preserve eclipse scale, use the 16-bit sky pass at 2984–3015, then resume G.S4 at source frame 41 | [roof](film/roof/) |
| 3375–3415, 3740–3930 | Offset the fade of both lines by 36 frames, then position the returning sunlight relative to the aircraft | [light](film/light/) |
| 4487–4778 | Generate the title and credits with the bundled Inter font, grain and fades | [ending](tools/ending.py) |
| Entire print | Apply the shot look once, encode closed GOPs, mux the stereo mix and verify | [grade](film/color.py), [press](film/press.py), [checks](film/verify.py) |

## Resume and diagnose

For the direct Python commands below, set `work="${C2V_WORK:-$PWD/out}"`.

- Run one stage with `./run_all.sh STEP` after its prerequisites. The order is
  `native`, `audio`, `optical`, `sea`, `map`, `wing`, `roof`, `light`,
  `encode`, `mux`, `verify`.
  The scene library and raw sequence live under `base/`. The native
  launcher can also install an unpacked directory containing `assets/`.
- To inspect an input failure, run `python -m film.native --stage inputs
  --work "$work"`. A wrong digest stops
  installation. Keep the suspect file apart and retry in a fresh tree.
  Keep the scene scripts and the Blender version together. Packed assets,
  camera poses and the motion bake are sensitive to changes in either.
- The native pass renders 737 ordered batches. It skips a
  complete batch and rerenders the entire batch if any PNG or completion
  record is missing. To refresh a selected frame
  after rebuilding the scene, use `python -m film.native --stage render
  --work "$work" --frames 320 --force`. Rebuild the affected downstream
  stages. The light pass needs the unlettered H.S2 images under
  `base/frames/H`. Other printed pictures come from `base/seq`.
- A missing or incorrectly sized source frame stops the print. Raw inputs
  are full-range RGB8. The five finished picture stages write full-range
  RGB16 per component. Only the encoder maps to limited-range BT.709.
  Reprint a single reel with `python -m film encode --work "$work" --part 2798`.
  Run `mux` and `verify` again after changing any reel. Use the same x265
  build for all reels. Keep each build in its own directory.
- Cycles uses adaptive sampling and time limits. GPU speed, warm-up,
  render batches, denoising, font rasterization and codec versions affect
  pixels or bytes. Different PCM requires checking the bundled Python,
  NumPy, SciPy and FFmpeg versions. A matching timeline alone cannot
  establish visual, PCM or MP4 equality.

## Editing

`check` compares the source with `SHA256SUMS`, so it stops as soon as a listed file has changed. While you are editing, run the film check and the tests directly.

```bash
python -m film check --work "$PWD/out"
python -m unittest film.test_edit film.map.test_chart
```

## Verification

| Command | What it covers |
|---|---|
| `./run_all.sh check` | File hashes in `SHA256SUMS`, the film check, and the edit and map chart tests |
| `./run_all.sh inputs` | The 47 public input files in `assets/` |
| `./run_all.sh verify` | Full picture, sound and timing checks |

The last stage checks the stream formats, packet timestamps, fast start,
every decoded UHD frame and the full stereo track. For exact sound comparison
on a scored build, run `./run_all.sh verify --strict-pcm`. The verifier checks
container bytes, decoded pictures and decoded stereo samples separately.

| Reference master with score | SHA-256 |
| --- | --- |
| MP4 | `d9789223da2f5350be7296ed76f995d2e2e3e86cd9b2e7b40265821d2fc7be68` |
| Pictures | `ae6f89d74c9dbbcc3fd795e777435aa3b24279d68deea11face245feb568541e` |
| Stereo | `feec86b696e9b0b2ad5a5f3e0dbec80d46a58460ff2f8b4899f3155c4f54515c` |

The picture digest covers the concatenated binary SHA-256 digests of all
decoded `yuv420p10le` frames in presentation order. The audio digest covers
interleaved little-endian float32 PCM. Use `--strict-pcm` to make a sound
mismatch fatal. A successful decode alone does not guarantee matching bytes.

## License

See [LICENSE](LICENSE) for the Apache License 2.0 that covers the code. Third-party assets retain their own terms, listed in [Sources and credits](docs/SOURCES.md).
