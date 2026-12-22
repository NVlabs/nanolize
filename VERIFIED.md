# Reproducing Black Hole and Accretion Disk · 黑洞与吸积盘

All 5 shots rebuilt from this checkout matched their recorded scene summaries.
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
edit ranges and coverage of all 91 recorded render sessions. We also tested session
assignment across two partitions, reuse of completed sessions and recovery from a missing
frame with a simulated renderer.

Starting with an empty asset directory, we downloaded the 8K star map.
We checked every file against the [image manifest](materials/index.json) by SHA-256.
After `./run_all.sh fetch`, run `python3 tools/materials.py` to repeat the image check offline.

We used Blender 4.5.17 LTS on Linux x86-64. The [inspector](tools/inspect_blend.py)
reads saved scenes with embedded scripts disabled and evaluates the beginning, middle and end
of each shot. The [comparison](tools/compare_blend.py) covers render settings, objects, mesh
summaries, shaders, compositing, images, lighting, cameras and animation. It ignores the filename
and compares numbers within `1e-5 × max(1, |a|, |b|)`. The check compares these fields only.
Blender file bytes can differ.

The three Color Balance controls for offset, power and slope use RGB values. The inspector
compares all three channels and skips the unused fourth component of those sockets, which
varied across systems. We applied the same rule to the original and rebuilt scenes.

## One frame per shot

Before packaging this standalone example, we rendered one 3840 × 2160 preview per
shot with Cycles using CUDA on an NVIDIA H100. We verified the standalone builds against
the original scene descriptions. We did not repeat the GPU render after packaging.
We compared each preview with its source PNG before edits and fades.
Mean PSNR was **68.95 dB**. Minimum SSIM was **0.999884**.

| Shot and reference | Take | Extra pass | Preview | PSNR (dB) | SSIM |
| --- | --- | --- | --- | ---: | ---: |
| [bhole/S1](reference/bhole/blend_S1.json) | S1fix | — | 1108.png | 69.92 | 0.999968 |
| [bhole/S2](reference/bhole/blend_S2.json) | S2fix | dimmer | 2072.png | 69.58 | 0.999971 |
| [bhole/S3](reference/bhole/blend_S3.json) | S3fix | dimmer | 3054.png | 69.34 | 0.999955 |
| [bhole/S4](reference/bhole/blend_S4.json) | S4fix | — | 4048.png | 67.52 | 0.999884 |
| [bhole/S5](reference/bhole/blend_S5.json) | S5fix | — | 5078.png | 68.40 | 0.999904 |

The [measurements](reference/previews.csv) apply to this run. Cycles uses a time limit
and sample cap. GPU speed and noise can change the pixel values. With the original PNGs,
repeat one comparison using FFmpeg.

```bash
for metric in psnr ssim; do
  ffmpeg -hide_banner -i out/preview/bhole/1108.png -i "$ORIGINAL/bhole/1108.png" \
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
| [`bhole`](reference/bhole/edit.json) | 720 | [All three match](reference/bhole/masters.sha256) |

Use `./run_all.sh` for a fresh render. The optional recut test below requires the original
source PNGs in `$ORIGINAL/bhole/`. Set `ORIGINAL` to their parent directory.
The PNGs are excluded from the checkout. New renders or other encoder builds can produce
different hashes.

```bash
./run_all.sh recut --original "$ORIGINAL"
manifest="$PWD/reference/bhole/masters.sha256"
(cd out/film/bhole && sha256sum -c "$manifest")
```
