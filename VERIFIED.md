# Reproducing Space Elevator (Two Scenes)

All 7 shots rebuilt from this checkout matched their recorded scene summaries.
The 4K samples below come from the earlier render test of these scenes.
We tested the complete edit with the 720 original source frames and newly synthesized sound.
The test did not rerender the full image sequence.

## Source and scene checks

Run from the checkout root using the [required software](README.md#quick-start).

```bash
./run_all.sh check
./run_all.sh fetch
./run_all.sh build
./run_all.sh lock
./run_all.sh verify
./run_all.sh preview
```

The offline check verifies the [file manifest](SHA256SUMS), shot lengths, frame records,
edit ranges and coverage of all 184 recorded render sessions. We also tested session
assignment across two partitions, reuse of completed sessions and recovery from a missing
frame with a simulated renderer.

Starting with an empty asset directory, we downloaded 25 images and copied the four bundled Earth layers.
We checked every file against the [image manifest](materials/index.json) by SHA-256.
After `./run_all.sh fetch`, run `python3 tools/materials.py` to repeat the image check offline.

We used Blender 4.5.17 LTS on Linux x86-64. The [inspector](tools/inspect_blend.py)
reads saved scenes with embedded scripts disabled and evaluates the beginning, middle and end
of each shot. The [comparison](tools/compare_blend.py) covers render settings, objects, mesh
summaries, shaders, compositing, images, lighting, cameras and animation. It ignores the filename
and compares numbers within `1e-5 × max(1, |a|, |b|)`. The check compares these fields only.
Blender file bytes can differ.

## One frame per shot

Before packaging this standalone example, we rendered one 3840 × 2160 preview per
shot with Cycles using CUDA on an NVIDIA H100. We verified the standalone builds against
the original scene descriptions. We did not repeat the GPU render after packaging.
We compared each preview with its source PNG before edits and fades.
Mean PSNR was **68.90 dB**. Minimum SSIM was **0.999816**.

| Shot and reference | Take | Extra pass | Preview | PSNR (dB) | SSIM |
| --- | --- | --- | --- | ---: | ---: |
| [elev_a/S1](reference/elev_a/blend_S1.json) | S1fix | dim | 1044.png | 73.01 | 0.999976 |
| [elev_a/S2](reference/elev_a/blend_S2.json) | S2fix | dim | 2034.png | 68.17 | 0.999915 |
| [elev_a/S3](reference/elev_a/blend_S3.json) | S3fix | dim | 3044.png | 64.26 | 0.999816 |
| [elev_a/S4](reference/elev_a/blend_S4.json) | S4fix | shallow | 4070.png | 72.00 | 0.999965 |
| [elev_b/S1](reference/elev_b/blend_S1.json) | S1fix | shallow | 1042.png | 70.48 | 0.999962 |
| [elev_b/S2](reference/elev_b/blend_S2.json) | S2fix | shallow | 2078.png | 67.69 | 0.999920 |
| [elev_b/S3](reference/elev_b/blend_S3.json) | S3fix | dim | 3048.png | 66.66 | 0.999880 |

The [measurements](reference/previews.csv) apply to this run. Cycles uses a time limit
and sample cap. GPU speed and noise can change the pixel values. With the original PNGs,
repeat one comparison using FFmpeg.

```bash
for metric in psnr ssim; do
  ffmpeg -hide_banner -i out/preview/elev_a/1044.png -i "$ORIGINAL/elev_a/1044.png" \
    -lavfi "[0:v][1:v]$metric" -f null -
done
```

## Sound and edit checks

We verified all 720 source PNG checksums, synthesized the 48 kHz stereo WAV with
NumPy 1.26.4 and encoded both movie sizes using FFmpeg 9.0.2. We checked frame counts,
3840 × 2160 and 1920 × 1080 dimensions, H.264 video at 24 fps and stereo AAC at 48 kHz
with `ffprobe`. All three output files for each edit matched the original SHA-256 digests.

| Edit | Frames | WAV, 4K MP4 and 1080p MP4 |
| --- | ---: | --- |
| [`elev`](reference/elev/edit.json) | 676 | [All three match](reference/elev/masters.sha256) |
| [`elev_a`](reference/elev_a/edit.json) | 384 | [All three match](reference/elev_a/masters.sha256) |
| [`elev_b`](reference/elev_b/edit.json) | 336 | [All three match](reference/elev_b/masters.sha256) |

Use `./run_all.sh` for a fresh render. The optional recut test below requires the original
source PNGs in `$ORIGINAL/elev_a/` and `$ORIGINAL/elev_b/`. Set `ORIGINAL` to their parent directory.
The PNGs are excluded from the checkout. New renders or other encoder builds can produce
different hashes.

```bash
./run_all.sh recut --original "$ORIGINAL"
manifest="$PWD/reference/elev/masters.sha256"
(cd out/film/elev && sha256sum -c "$manifest")

./run_all.sh recut --cut elev_a --original "$ORIGINAL"
manifest="$PWD/reference/elev_a/masters.sha256"
(cd out/film/elev_a && sha256sum -c "$manifest")

./run_all.sh recut --cut elev_b --original "$ORIGINAL"
manifest="$PWD/reference/elev_b/masters.sha256"
(cd out/film/elev_b && sha256sum -c "$manifest")
```
