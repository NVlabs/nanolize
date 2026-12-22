# Black Hole and Accretion Disk · 黑洞与吸积盘

![A bright disk bends around the shadow of a black hole](assets/cover.jpg)

A survey ship pays out a probe beside a bright accretion disk. The disk appears again
inside the ship, reflected in the glass. A notebook drifts to the end of its tether.

**5 shots, 720 frames, 30 seconds.** Python builds the set, animates the cameras and synthesizes
the stereo sound. Blender Cycles renders at 3840 × 2160 and 24 frames per second.
FFmpeg makes both the 4K and 1080p movies.

## Quick start

- Linux x86-64, Bash, Python 3.9 or later and about 20 GB of working space.
- Blender 4.5 LTS. The original Linux build of 4.5.17 includes Python 3.11 and NumPy 1.26.4.
- An NVIDIA GPU with CUDA for rendering. Scene construction, comparisons and sound synthesis also work on a CPU.
- FFmpeg with libx264 and AAC. The original used FFmpeg 9.0.2.

The world shader uses one 8K EXR star map from NASA Goddard. Allow 131 MB for that download.
Run `./run_all.sh fetch` once to download and verify the inputs. You can then work offline.
See the [image sources, checksums and credits](materials/README.md).

```bash
git clone --single-branch --branch code2video-black-hole https://github.com/NVlabs/nanolize.git black-hole
cd black-hole
export BLENDER=/path/to/blender-4.5/blender  # omit if blender is on PATH

./run_all.sh check
./run_all.sh fetch
./run_all.sh preview --shot S1  # cover frame
./run_all.sh preview  # one 4K frame from each shot
./run_all.sh          # complete film with sound
```

The first preview writes `out/preview/bhole/1108.png`.
Find `film_4k.mp4`, `film_1080.mp4` and `ambience.wav` in `out/film/bhole/`.

## The shots

![The radiators, the probe, the second sky and the tethered notebook](assets/bhole.jpg)

The [lensing code](kit/lensing.py) computes three lookup tables in memory for a nonrotating
Schwarzschild black hole. The world shader uses them to trace directions to the star map
and find crossings of the disk. The foreground ship sits outside this effect.
Shots 2 and 3 use the [dimmer pass](reference/bhole/shots.json), with 18% of the original
ambient light and 0.9 stops of added exposure. The [sound code](sound/bhole/sound.py)
synthesizes the machinery, shutters and rustle of the notebook.

## How to reproduce the film

The original frames took about 8.4 GPU-hours on H100s in total. To use several GPUs on one machine,
run `GPUS="0 1 2 3" ./run_all.sh`. The script reuses completed render sessions when their inputs match.
An interrupted session restarts from its first frame to keep the recorded order.

| Step | Action |
| --- | --- |
| `./run_all.sh check` | Check the source files, edit, render order and frame records offline. |
| `./run_all.sh build` | Assemble a Blender file for each shot under `out/build/`. |
| `./run_all.sh lock` | Restore the recorded render settings and replay the selected lighting and lens passes. |
| `./run_all.sh verify` | Compare the locked scenes with descriptions of the originals. |
| `./run_all.sh render` | Render 720 source PNGs in 91 recorded sessions under `out/frames/`. |
| `./run_all.sh sound` | Synthesize a stereo WAV at 48 kHz. |
| `./run_all.sh film` | Assemble the [edit](reference/bhole/edit.json) and encode both movies. |

To split the render between two machines that share an output directory, build and lock once.
Run `PART=1/2 ./run_all.sh render` on one and `PART=2/2 ./run_all.sh render` on the other.
When both finish, run the sound and film steps on one machine.

Set `FILMS_OUT` to change the output directory, `FFMPEG` to select the encoder, or `FILMS_PYTHON`
to choose a Python executable with NumPy for the sound step.

## Source and verification

Start with the [shot descriptions](scenes/bhole/contracts.json). The [scene code](scenes/) lays out the set in `base.py`,
runs the `region_*.py` modules in the order given by `regions.json`, and animates the shots in
`shot_s*.py`. The [kit](kit/) supplies the shared Blender helpers. The [tools](tools/) build,
compare, render and encode the film. The [sound directory](sound/) contains the synthesizers.

[VERIFIED.md](VERIFIED.md) records the scene comparisons, per-shot 4K previews, soundtrack and
encoding tests. Time-limited Cycles renders can vary in sample count and noise. The original
PNG sequence and movies are excluded. The JPEGs on this page are stills from the original film.

AI coding agents wrote the scene, camera and sound code.
