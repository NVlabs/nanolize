# Fish Market · 鱼市

![A lit stall at the edge of the quay before sunrise](assets/cover.jpg)

A trawler waits beside the quay in the blue light before sunrise.
Under the roof of the market, the price board is up and the scales are ready.
The camera comes to rest at eye level with the fish in the ice.

**3 shots, 360 frames, 15 seconds.** Python builds the set, animates the cameras and synthesizes
the stereo sound. Blender Cycles renders at 3840 × 2160 and 24 frames per second.
FFmpeg makes both the 4K and 1080p movies.

## Quick start

- Linux x86-64, Bash, Python 3.9 or later and about 20 GB of working space.
- Blender 4.5 LTS. The original Linux build of 4.5.17 includes Python 3.11 and NumPy 1.26.4.
- An NVIDIA GPU with CUDA for rendering. Scene construction, comparisons and sound synthesis also work on a CPU.
- FFmpeg with libx264 and AAC. The original used FFmpeg 9.0.2.

All models, surface details, lighting and sound are generated locally. No external artwork or recordings are needed.

```bash
git clone --single-branch --branch code2video-fish-market https://github.com/NVlabs/nanolize.git fish-market
cd fish-market
export BLENDER=/path/to/blender-4.5/blender  # omit if blender is on PATH

./run_all.sh check
./run_all.sh preview --shot S1  # cover frame
./run_all.sh preview  # one 4K frame from each shot
./run_all.sh          # complete film with sound
```

The first preview writes `out/preview/show_fishmarket/1060.png`.
Find `film_4k.mp4`, `film_1080.mp4` and `ambience.wav` in `out/film/show_fishmarket/`.

## The shots

![A moored boat, the scales, and fish in crushed ice](assets/show_fishmarket.jpg)

The first two shots use `S1a` and `S2a`. The close-up uses `S3fix`.
The [soundtrack](sound/show_fishmarket/sound.py) runs continuously through the cuts.
The virtual microphone changes position to pick up the gulls, the scales and the ice.

## How to reproduce the film

The original frames took about 11.0 GPU-hours on H100s in total. To use several GPUs on one machine,
run `GPUS="0 1 2 3" ./run_all.sh`. The script reuses completed render sessions when their inputs match.
An interrupted session restarts from its first frame to keep the recorded order.

| Step | Action |
| --- | --- |
| `./run_all.sh check` | Check the source files, edit, render order and frame records offline. |
| `./run_all.sh build` | Assemble a Blender file for each shot under `out/build/`. |
| `./run_all.sh lock` | Restore the recorded render settings. |
| `./run_all.sh verify` | Compare the locked scenes with descriptions of the originals. |
| `./run_all.sh render` | Render 360 source PNGs in 60 recorded sessions under `out/frames/`. |
| `./run_all.sh sound` | Synthesize a stereo WAV at 48 kHz. |
| `./run_all.sh film` | Assemble the [edit](reference/show_fishmarket/edit.json) and encode both movies. |

To split the render between two machines that share an output directory, build and lock once.
Run `PART=1/2 ./run_all.sh render` on one and `PART=2/2 ./run_all.sh render` on the other.
When both finish, run the sound and film steps on one machine.

Set `FILMS_OUT` to change the output directory, `FFMPEG` to select the encoder, or `FILMS_PYTHON`
to choose a Python executable with NumPy for the sound step.

## Source and verification

Start with the [shot descriptions](scenes/show_fishmarket/contracts.json). The [scene code](scenes/) lays out the set in `base.py`,
runs the `region_*.py` modules in the order given by `regions.json`, and animates the shots in
`shot_s*.py`. The [kit](kit/) supplies the shared Blender helpers. The [tools](tools/) build,
compare, render and encode the film. The [sound directory](sound/) contains the synthesizers.

[VERIFIED.md](VERIFIED.md) records the scene comparisons, per-shot 4K previews, soundtrack and
encoding tests. Time-limited Cycles renders can vary in sample count and noise. The original
PNG sequence and movies are excluded. The JPEGs on this page are stills from the original film.

AI coding agents wrote the scene, camera and sound code.
