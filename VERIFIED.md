# Reproducing The Watchmaker · 钟表匠

All 3 shots rebuilt from this checkout matched their recorded scene summaries.
The 4K samples below come from the earlier render test of these scenes.
We tested the complete edit with the 360 original source frames and newly synthesized sound.
The test did not rerender the full image sequence.

## Source and scene checks

Run from the checkout root using the [required software](README.md#quick-start).

```bash
./run_all.sh check
./run_all.sh build
./run_all.sh lock
./run_all.sh verify
./run_all.sh preview
```

The offline check verifies the [file manifest](SHA256SUMS), shot lengths, frame records,
edit ranges and coverage of all 46 recorded render sessions. We also tested session
assignment across two partitions, reuse of completed sessions and recovery from a missing
frame with a simulated renderer.

This film generates all its textures in Blender. No image download is required.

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
Mean PSNR was **62.26 dB**. Minimum SSIM was **0.999617**.

| Shot and reference | Take | Preview | PSNR (dB) | SSIM |
| --- | --- | --- | ---: | ---: |
| [show_watchmaker/S1](reference/show_watchmaker/blend_S1.json) | S1fix | 1060.png | 61.57 | 0.999859 |
| [show_watchmaker/S2](reference/show_watchmaker/blend_S2.json) | S2a | 2060.png | 64.92 | 0.999870 |
| [show_watchmaker/S3](reference/show_watchmaker/blend_S3.json) | S3fix | 3060.png | 60.28 | 0.999617 |

The [measurements](reference/previews.csv) apply to this run. Cycles uses a time limit
and sample cap. GPU speed and noise can change the pixel values. With the original PNGs,
repeat one comparison using FFmpeg.

```bash
for metric in psnr ssim; do
  ffmpeg -hide_banner -i out/preview/show_watchmaker/1060.png -i "$ORIGINAL/show_watchmaker/1060.png" \
    -lavfi "[0:v][1:v]$metric" -f null -
done
```

## Sound and edit checks

We verified all 360 source PNG checksums, synthesized the 48 kHz stereo WAV with
NumPy 1.26.4 and encoded both movie sizes using FFmpeg 9.0.2. We checked frame counts,
3840 × 2160 and 1920 × 1080 dimensions, H.264 video at 24 fps and stereo AAC at 48 kHz
with `ffprobe`. All three output files for each edit matched the original SHA-256 digests.

| Edit | Frames | WAV, 4K MP4 and 1080p MP4 |
| --- | ---: | --- |
| [`show_watchmaker`](reference/show_watchmaker/edit.json) | 360 | [All three match](reference/show_watchmaker/masters.sha256) |

Use `./run_all.sh` for a fresh render. The optional recut test below requires the original
source PNGs in `$ORIGINAL/show_watchmaker/`. Set `ORIGINAL` to their parent directory.
The PNGs are excluded from the checkout. New renders or other encoder builds can produce
different hashes.

```bash
./run_all.sh recut --original "$ORIGINAL"
manifest="$PWD/reference/show_watchmaker/masters.sha256"
(cd out/film/show_watchmaker && sha256sum -c "$manifest")
```
