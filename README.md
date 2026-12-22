# The Last Bowl · A 30-second 4K film made entirely from code

![Six wontons in a blue-rimmed bowl at the serving hatch, frame 300 of The Last Bowl](assets/cover.jpg)

Guangdong, 1986. The rain is letting up. At the last stall still open on the street, a bowl of wontons
waits on the counter. Three minutes later, we see the same counter from the kitchen. The bowl is gone.
On a floured board, six more wontons are ready to cook.

Six shots, 720 frames, 3840 × 2160 at 24 frames a second, with stereo sound. Python builds the sets,
moves the cameras and synthesizes the sound, from the rain on the awning to the whistle of a radio.
Blender Cycles renders the pictures. All the geometry, textures, lighting and sounds come from the code here.

![The six shots in order. Top row, the street, the hatch and the bowl. Bottom row, the view back out, the kitchen and the floured board.](assets/shots.jpg)

## Quick start

- Linux x86-64, Bash, Python 3.9 or later and about 20 GB of free disk space for the full film.
- Blender 4.5 LTS. The official Linux build of 4.5.17 includes the Python and NumPy used for the sound.
- An NVIDIA GPU with CUDA for rendering. You can build and compare the scenes and make the soundtrack on a CPU.
- FFmpeg with libx264 and AAC for the final cut. The original used FFmpeg 9.0.2.

```bash
git clone --single-branch --branch code2video-last-bowl https://github.com/NVlabs/nanolize.git last-bowl
cd last-bowl
export BLENDER=/path/to/blender-4.5/blender   # omit if blender is on PATH

./run_all.sh check     # check the source files and the 720-frame edit
./run_all.sh preview   # build the sets and render one 4K frame per shot
./run_all.sh           # make out/film/film_4k.mp4 and out/film/film_1080.mp4
```

To try just the cover shot, run `./run_all.sh preview --scene lb_a --shot S3` and open
`out/preview/lb_a/3060.png`. A full preview writes `1060.png`, `2060.png` and `3060.png` under each of
`out/preview/lb_a/` and `out/preview/lb_b/`, in the order shown above. Set `BOWL_OUT` to put the output
elsewhere, or `FFMPEG` to select a particular FFmpeg executable.

The original 720 frames took **21.3 GPU-hours on H100s**. To use several GPUs on one machine, run
`GPUS="0 1 2 3" ./run_all.sh`. If you stop and start again, the script reuses unchanged builds and
completed render sessions. It restarts an interrupted session at its first frame to keep the same frame order.

## The steps

Run each step on its own with `./run_all.sh build`, `./run_all.sh lock` and so on.

| Step | What it does |
|---|---|
| `build` | Builds one Blender file per shot in `out/build/<scene>/<shot>/`. The street is `lb_a` and the kitchen is `lb_b`. |
| `lock` | Applies the film's resolution, sampling settings and per-frame time limit to each file. |
| `verify` | Compares the six locked scenes with the original scene descriptions. This is an optional check. |
| `render` | Runs the [75 render sessions](reference/sessions.json) and writes 4K PNGs to `out/frames/`. The three street shots averaged 44, 47 and 207 seconds per frame, the kitchen shots 55, 67 and 218. |
| `sound` | Synthesizes two 15-second tracks and joins them into `out/film/ambience.wav` at 48 kHz stereo. |
| `film` | Cuts the frames and sound together and encodes the 4K and 1080p MP4 files. |

On two machines sharing the same output directory, run `build` and `lock` once. Then run
`PART=1/2 ./run_all.sh render` on one and `PART=2/2 ./run_all.sh render` on the other.
When both finish, run `sound` and `film` on one machine.

## How close the result is to the original film

[VERIFIED.md](VERIFIED.md) records the comparisons and how to repeat them.

- **Scenes.** All six rebuilt shots matched the original files on every field checked, including geometry,
  materials, generated images, lights, cameras and animation.
- **Frames.** We rendered the middle frame of each of the six shots again. Against the original 4K PNGs,
  these six frames averaged 64.64 dB PSNR, with a low of 60.49 dB. Cycles works to a time limit, so the
  sample count and noise can change between runs.
- **Sound.** Both separate tracks and the finished soundtrack matched the original WAV files byte for byte.
- **Cut.** With all 720 original PNGs and the rebuilt soundtrack, the same FFmpeg build produced two
  byte-identical MP4s. The fresh renders cover six frames. We have not rerendered all 720 for this comparison.

## What is where

```text
scenes/lb_a/   Still open · street, stall and soup
scenes/lb_b/   One more portion · kitchen, stove and folding board
kit/           Materials, motion, lens effects, color and CUDA setup
sound/         One Python sound synthesizer per scene
tools/         Build driver, scene checks, rendering, sound edit and video encoding
reference/     Edit, render sessions, scene descriptions, frame statistics and checksums
docs/          Original brief, continuity notes, set plans, lighting and sound notes
```

Start with the [brief](docs/BRIEF.md) and [continuity notes](docs/BIBLE.md). In each scene, `base.py`
lays out the set, `region_*.py` builds its parts, `finish.py` and `look.py` bring them together, and
`shot_s1.py` through `shot_s3.py` choreograph the camera and motion.

AI coding agents wrote the scene, shot and sound code as a film crew. The two JPEGs above are stills for
this page. The build needs no external artwork or recordings. It generates the Blender files, frames,
soundtrack and movies locally.
