# Reproduction results

All 27 locked shots were rebuilt from source and compared with the production scenes.
We rendered **one new 3840 × 2160 frame per shot**. To test the complete edits independently,
we combined the original 3,240 PNGs with newly synthesized audio. A full render of all 3,240
frames from these sources remains untested.

## Coverage

| Film or scene | Shots matched | Fresh frames | Mean PSNR | Lowest PSNR | Lowest SSIM | Original WAV and both MP4 hashes matched |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| [Watchmaker](reference/show_watchmaker/) | 3/3 | 3 | 62.26 dB | 60.28 dB | 0.999617 | Yes |
| [Street Corner After Rain, team edition](reference/ctl_team/) | 3/3 | 3 | 63.58 dB | 61.32 dB | 0.999799 | Yes |
| [Fish Market](reference/show_fishmarket/) | 3/3 | 3 | 65.25 dB | 64.93 dB | 0.999880 | Yes |
| [Projection Booth](reference/booth/) | 6/6 | 6 | 67.92 dB | 66.08 dB | 0.999846 | Yes |
| [Black Hole and Accretion Disk](reference/bhole/) | 5/5 | 5 | 68.95 dB | 67.52 dB | 0.999884 | Yes |
| [Space Elevator, combined](reference/elev/) | 7/7 | 7 | 68.90 dB | 64.26 dB | 0.999816 | Yes |
| ↳ [Sea platform](reference/elev_a/) | 4/4 | 4 | 69.36 dB | 64.26 dB | 0.999816 | Yes |
| ↳ [Orbital station](reference/elev_b/) | 3/3 | 3 | 68.28 dB | 66.66 dB | 0.999880 | Yes |

The elevator rows break down the same seven shots. Across the 27 distinct shots, the arithmetic
mean of the per-frame PSNR values was **66.96 dB**. The [per-shot measurements](reference/previews.csv)
give the exact frame numbers. Each comparison uses the full image before the editor's opening and closing fades.

## Source and input checks

```bash
./run_all.sh check
./run_all.sh fetch
python3 tools/materials.py all
```

The first command verifies [the file manifest](SHA256SUMS), all eight edit lists, source frame ranges,
frame statistics and the coverage of the 506 recorded render sessions. It works offline without Blender.
The second command prepares the external maps. The third checks the prepared files offline.

The published image inventory was checked against the packed images of the original scenes.
We retrieved 43 images from their public sources and checked all 47, including the four Earth maps,
by SHA-256. Both the scene and the audio builds work without access to production folders.
The separate [source and credit list](materials/README.md) identifies the files that require a download.

## Scenes and frames

For example, to reproduce the six projection booth comparisons after preparing the maps, run

```bash
./run_all.sh build booth
./run_all.sh lock booth
./run_all.sh verify booth
./run_all.sh preview booth
```

The tests used Blender 4.5.17 LTS on Linux x86-64, the CUDA backend of Cycles and H100 80 GB GPUs.
The [scene inspector](tools/inspect_blend.py) reads the saved file with embedded scripts disabled.
Both original and rebuilt files were inspected with six CPU threads. The [comparison](tools/compare_blend.py)
checks the recorded fields, including render settings, object and mesh summaries, shader and compositor
digests, image pixels, lights, cameras, animation summaries, and evaluated scene samples at the beginning,
middle and end. It ignores the filename. Numeric comparisons use a tolerance of
`1e-5 × max(1, |a|, |b|)`. Matching these summaries does not imply identical Blender file bytes.

Cycles uses the original time limit and sample cap. Noise, hardware and the number of samples completed in
the allotted time affect the resulting pixels. The optional `MATCH=1` render mode tries up to three times
to match each frame's recorded mean and standard deviation of luminance. If the check fails, it reports
the miss and renders the session once without the check. This is a brightness diagnostic only.

With original PNGs on disk, compare one preview as follows. Set `ORIGINAL` to the parent of the scene
directories. Each directory contains files such as `booth/1075.png`.

```bash
for metric in psnr ssim; do
  ffmpeg -hide_banner -i out/preview/booth/1075.png -i "$ORIGINAL/booth/1075.png" \
    -lavfi "[0:v][1:v]$metric" -f null -
done
```

## Sound and editing

The sound check used the NumPy 1.26.4 bundled with Blender 4.5.17. All eight synthesized WAVs matched
the original SHA-256 digests, including the two independent scenes and the 676-frame elevator edit.
The WAVs are 16-bit PCM at 48 kHz with two non-silent channels.

We checked each source PNG against its manifest and repeated all eight edits with FFmpeg 9.0.2.
All sixteen MP4s matched the original SHA-256 digests. We checked frame counts, H.264 video at
24 fps, both output dimensions, 48 kHz stereo AAC and equal stream durations with `ffprobe`.
Newly rendered frames or a different FFmpeg or x264 build can change the file hashes.

To repeat the encoding test for Space Elevator, place the original PNGs in `$ORIGINAL/elev_a/`
and `$ORIGINAL/elev_b/`. With the default output location, run

```bash
./run_all.sh recut elev --original "$ORIGINAL"
manifest="$PWD/reference/elev/masters.sha256"
(cd out/film/elev && sha256sum -c "$manifest")
```

Without original frames, run `./run_all.sh all elev` after fetching the images.
That path generates its own frames, sound and final video.

## Companion film

For [The Last Bowl at dd7009e](https://github.com/NVlabs/nanolize/tree/dd7009e1b9b6040785ad69e71068aefbf8f3050d)
we checked the published file manifest and the six-shot, 75-session, 720-frame edit. Both synthesized
scene tracks and the joined WAV matched their recorded hashes. The scene, preview and encoding results
for that film are in its [separate verification report](https://github.com/NVlabs/nanolize/blob/dd7009e1b9b6040785ad69e71068aefbf8f3050d/VERIFIED.md).
