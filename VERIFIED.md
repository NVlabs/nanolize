# What was checked, and what came out

The reference is the original 30-second cut of *The Last Bowl* (最后一碗). It has three five-second shots
on the street, followed by three in the kitchen. Each shot has 120 frames. The [edit](reference/edit.json)
lists them in order. [verification.json](reference/verification.json) contains the measurements and hashes.

| Part | Result |
|---|---|
| Scene builds | All six matched the original scene descriptions in every field compared. |
| Rendered pictures | Six new 4K renders, one per shot, averaged 64.64 dB PSNR against the original PNGs. |
| Sound | Both 15-second WAVs and the 30-second mix matched byte for byte. |
| Final cut | Both MP4 files matched byte for byte when encoded from the 720 original PNGs and the rebuilt mix. |

## 1. Scene files

With Blender 4.5.17 LTS, run the following from the repository root. These steps work without a GPU.

```bash
./run_all.sh check
./run_all.sh build
./run_all.sh lock
./run_all.sh verify
```

[inspect_blend.py](tools/inspect_blend.py) opens each saved shot and describes it. [compare_blend.py](tools/compare_blend.py)
compares that description with the one made from the original Blender file in
`reference/<scene>/blend_<shot>.json`. An earlier build on a CUDA host and a CPU-only build both gave
zero differences for every shot.

| Scene and shot | Objects | Mesh vertices | Animation keys | Differences |
|---|---:|---:|---:|---:|
| `lb_a` S1 · The corner | 11,513 | 2,440,819 | 346,300 | 0 |
| `lb_a` S2 · The pass | 11,259 | 2,377,797 | 334,020 | 0 |
| `lb_a` S3 · The last bowl | 11,321 | 2,386,252 | 333,574 | 0 |
| `lb_b` S1 · The other side | 5,318 | 1,829,712 | 144,837 | 0 |
| `lb_b` S2 · Closing time | 5,319 | 1,837,923 | 144,854 | 0 |
| `lb_b` S3 · Six folds | 5,415 | 1,883,695 | 159,049 | 0 |

The comparison covers render and color settings, objects, modifiers, materials, mesh counts and vertex
positions rounded to 0.1 mm, node trees, generated image pixels, lights, cameras and animation summaries.
It also evaluates the instances and camera at local frames 1, 60 and 120. The scripts compare descriptions
of the scenes. The binary layout of a saved Blender file can vary.

## 2. Pictures

We rendered local frame 60 of each shot at 3840 × 2160 on an NVIDIA H100 80 GB with driver 535.216.03.
We used FFmpeg's `psnr` and `ssim` filters to compare the uncompressed pictures with their original PNGs.
The frame column counts from 1 at the start of the film.

| Scene and shot | Frame | Time limit (s) | PSNR (dB) | SSIM |
|---|---:|---:|---:|---:|
| `lb_a` S1 · The corner | 60 | 39.765 | 66.19 | 0.999917 |
| `lb_a` S2 · The pass | 180 | 43.561 | 66.07 | 0.999892 |
| `lb_a` S3 · The last bowl | 300 | 202.087 | 64.40 | 0.999766 |
| `lb_b` S1 · The other side | 420 | 50.967 | 65.60 | 0.999872 |
| `lb_b` S2 · Closing time | 540 | 63.198 | 65.10 | 0.999854 |
| `lb_b` S3 · Six folds | 660 | 214.114 | 60.49 | 0.999678 |

`./run_all.sh preview` renders these six pictures. For example, the cover comes from the original frame
300 and its new render is `out/preview/lb_a/3060.png`. The JPEGs in the README are for viewing only.

Cycles uses CUDA, up to 2,048 samples per pixel and a time limit specific to each shot. The GPU and
the order of frames in a Blender process can affect the sample count and the noise. The six measurements
above are the full extent of the rerender test.

A full run follows 35 sessions for the street and 40 for the kitchen. Each session runs once by default.
`MATCH=1 ./run_all.sh render` compares each frame's mean brightness and standard deviation with the
original records. It tries up to three times per session and then keeps a complete ordinary render if
the check still fails. Similar brightness alone cannot establish a pixel match. We have not tested this
optional retry mode or a split run across machines on the full film.

## 3. Sound

`./run_all.sh sound` uses the Python 3.11 and NumPy 1.26.4 bundled with Blender 4.5.17 for Linux.
If Blender is installed in a different layout, set `BOWL_PYTHON` to a Python executable with NumPy.

Each scene produces 720,000 stereo sample frames of 16-bit PCM at 48 kHz. The cut overlaps 12,000 sample
frames with a linear crossfade and pads the end with 12,000 silent sample frames. The SHA-256 hashes of
all three WAVs matched [masters.sha256](reference/masters.sha256).

## 4. Final cut

For this test we checked the order and [SHA-256 hashes](reference/frames.sha256) of all 720 original
PNGs, synthesized the sound again and encoded both movies from those inputs. FFmpeg 9.0.2 used
libx264 at the medium preset and AAC at 192 kb/s. Both versions fade in over 0.4 seconds and fade out
over the last 0.6 seconds.

| File | Resolution | CRF | x264 threads | SHA-256 |
|---|---|---:|---:|---|
| `film_4k.mp4` | 3840 × 2160 | 16 | 67 | Exact match |
| `film_1080.mp4` | 1920 × 1080, Lanczos | 20 | 34 | Exact match |

If you already have the original PNGs, you can repeat just this test with
`./run_all.sh recut --original /path/to/frames`. Under that directory, `lb_a/` and `lb_b/` must each
contain `1001.png` through `1120.png`, `2001.png` through `2120.png` and `3001.png` through `3120.png`.
The script verifies every PNG before encoding. The original PNGs are outside this repository.

For a new render use `./run_all.sh`. Freshly sampled frames or a different encoder build can change the
MP4 hashes. The exact matches above establish that the edit and encoding reproduce the film given the
same frames.

## 5. Source files

The [source manifest](reference/sources.json) covers 50 Python files, four scene configurations and
12 production notes. The build scripts load the bundled libraries and write into a separate directory
per shot. The driver replaces the original job queue and uses the saved time limits and session order.
The scene geometry, shading, camera motion and sound synthesis are preserved.

Run `sha256sum --check --quiet SHA256SUMS` to check the complete checkout against the packaged files.
