# Street Corner After Rain (Multi-Session Team Edition)

![Light from the noodle stall reflected in a street after the rain](assets/cover.jpg)

At dusk, a noodle stall is still serving at the turning of a wet street.
The camera follows its reflection across the paving. In the last shot a drop lands
on a pair of fish painted inside an enamel basin.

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
git clone --single-branch --branch code2video-street-corner-after-rain https://github.com/NVlabs/nanolize.git street-corner-after-rain
cd street-corner-after-rain
export BLENDER=/path/to/blender-4.5/blender  # omit if blender is on PATH

./run_all.sh check
./run_all.sh preview --shot S1  # cover frame
./run_all.sh preview  # one 4K frame from each shot
./run_all.sh          # complete film with sound
```

The first preview writes `out/preview/ctl_team/1060.png`.
Find `film_4k.mp4`, `film_1080.mp4` and `ambience.wav` in `out/film/ctl_team/`.

## The shots

![The street, the open stall and a drop landing among two painted fish](assets/ctl_team.jpg)

This is *The Last Drops*, the multi-session team edition. All three shots use the final
revised takes, `S1fix`, `S2fix` and `S3fix`. The [lens and color module](scenes/ctl_team/filmlook.py)
lives beside the scene code. The [sound synthesizer](sound/ctl_team/sound.py) layers drips,
the pot, the fan and movement in the alley.

The shop signs, menus and price tags use the original hand-drawn lettering.
The scene scripts use Unicode escapes to look up each glyph in the stroke tables.

## How to reproduce the film

The original frames took about 8.9 GPU-hours on H100s in total. To use several GPUs on one machine,
run `GPUS="0 1 2 3" ./run_all.sh`. The script reuses completed render sessions when their inputs match.
An interrupted session restarts from its first frame to keep the recorded order.

| Step | Action |
| --- | --- |
| `./run_all.sh check` | Check the source files, edit, render order and frame records offline. |
| `./run_all.sh build` | Assemble a Blender file for each shot under `out/build/`. |
| `./run_all.sh lock` | Restore the recorded render settings. |
| `./run_all.sh verify` | Compare the locked scenes with descriptions of the originals. |
| `./run_all.sh render` | Render 360 source PNGs in 26 recorded sessions under `out/frames/`. |
| `./run_all.sh sound` | Synthesize a stereo WAV at 48 kHz. |
| `./run_all.sh film` | Assemble the [edit](reference/ctl_team/edit.json) and encode both movies. |

To split the render between two machines that share an output directory, build and lock once.
Run `PART=1/2 ./run_all.sh render` on one and `PART=2/2 ./run_all.sh render` on the other.
When both finish, run the sound and film steps on one machine.

Set `FILMS_OUT` to change the output directory, `FFMPEG` to select the encoder, or `FILMS_PYTHON`
to choose a Python executable with NumPy for the sound step.

## Source and verification

Start with the [shot descriptions](scenes/ctl_team/contracts.json). The [scene code](scenes/) lays out the set in `base.py`,
runs the `region_*.py` modules in the order given by `regions.json`, and animates the shots in
`shot_s*.py`. The [kit](kit/) supplies the shared Blender helpers. The [tools](tools/) build,
compare, render and encode the film. The [sound directory](sound/) contains the synthesizers.

[VERIFIED.md](VERIFIED.md) records the scene comparisons, per-shot 4K previews, soundtrack and
encoding tests. Time-limited Cycles renders can vary in sample count and noise. The original
PNG sequence and movies are excluded. The JPEGs on this page are stills from the original film.

AI coding agents wrote the scene, camera and sound code.
