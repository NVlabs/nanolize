# What was checked, and what came out

Checked on 2026-12-21 by running this repository from fresh copies, on nodes with NVIDIA H100 80 GB cards
(driver 535.216.03), Blender 4.5.17 LTS and ffmpeg 9.0.2. "The film" means the files of the film as it was made
on 2026-12-19.

| part | result |
|---|---|
| scene files | the same as the film's in everything that was compared (section 1) |
| sound | byte-identical (section 2) |
| cut | byte-identical mp4 files when it is given the film's frames (section 3) |
| frames | not byte-identical; with the check that `run_all.sh render` does, all 360 agree with the film's frames to the renderer's noise floor: 64.0 dB PSNR on average, 56.2 dB at the lowest (section 4) |
| the two mp4 files of a complete run | 44.2 dB (4K) and 41.1 dB (1080p) PSNR against the film's, which is the size of the encoder's own loss (section 4.5) |

## 1. Scene files

`run_all.sh build` and `run_all.sh lock`, then `tools/inspect_blend.py` on the rebuilt file and
`tools/compare_blend.py` against the description of the film's file (`reference/blend_S<n>.json`).

| shot | objects | meshes (vertices) | node trees (nodes) | generated images | animation curves (keys) | instances at the middle frame | result |
|---|---|---|---|---|---|---|---|
| S1 | 1,564 | 1,333 (2,816,942) | 726 (17,324) | 22 | 8,581 (112,466) | 85,638 | SAME, 0 differences |
| S2 | 1,558 | 1,327 (2,804,860) | 720 (17,302) | 22 | 8,573 (111,691) | 85,640 | SAME, 0 differences |
| S3 | 1,630 | 1,335 (2,805,091) | 721 (17,304) | 22 | 9,003 (116,439) | 85,706 | SAME, 0 differences |

Compared: every render, Cycles, colour and output setting; per object its type, data, parent, modifiers and
materials; per mesh the vertex positions (to 0.1 mm); every node tree with its values and links; the pixels of
every generated image; lamps and cameras; every animation curve; and the evaluated scene at frames 1, 60 and 120
(number of instances, sums of their positions, the camera's position, lens, focus and aperture).

## 2. Sound

`sound/sound.py` run again: `ambience.wav` has the same MD5 as the film's
(`815e165baa9511a02bf587a00a90e512`, the file in `reference/`).

## 3. Cut

`film.sh` on the film's own 360 frames and sound, with the same ffmpeg build: both files come out byte-identical
to the film's (MD5 `c7ea8a2488c7abf604aa5e637188b83d` for `film_4k.mp4`, `ade8e72da64ae6bb208229eba700dade`
for `film_1080.mp4`). With another ffmpeg or x264 version the pictures are the same but the bytes may differ.

## 4. Frames

Every figure compares a frame with the film's frame of the same number over the whole 3840 × 2160 picture.

### 4.1 Result

`./run_all.sh` from a fresh copy on 16 H100 cards (two machines sharing the folder, `PART=1/2` and `PART=2/2`),
then `MATCH=1 ./run_all.sh render` and `./run_all.sh film` in the same folder:

| shot | frames | PSNR, mean | PSNR, lowest | SSIM, mean | SSIM, lowest |
|---|---|---|---|---|---|
| S1 | 120 | 65.29 dB | 65.21 dB | 0.9999 | 0.9999 |
| S2 | 120 | 64.82 dB | 63.75 dB | 0.9999 | 0.9998 |
| S3 | 120 | 61.90 dB | 56.22 dB | 0.9998 | 0.9992 |

284 frames are at 64 dB or more, 41 between 60 and 64 dB, and 35 between 55 and 60 dB, all of them in shot 3. None is
byte-identical to the film's, and none can be expected to be: two renders of one frame from one file on one
machine measure about 65 dB against each other. At 65 dB two frames differ by 0.14 levels of 255 (root mean
square), at 56 dB by 0.40. The frames of shot 3 all run into their time limit (227.1 s), so the number of
samples differs from render to render; that shot varies most.

### 4.2 A render process does not always give the film's frames

The first part of that run rendered the film's 55 sessions once, without the check (57 minutes):

| shot | sessions | sessions whose frames are the film's | PSNR, mean | PSNR, lowest |
|---|---|---|---|---|
| S1 | 9 | 5 | 56.33 dB | 40.42 dB |
| S2 | 12 | 12 | 64.82 dB | 63.75 dB |
| S3 | 34 | 34 | 61.90 dB | 56.22 dB |

The 54 frames of the four other shot-1 sessions came out at 40 to 49 dB. They are not noisier: the snow blown
off the ridge crest and the snow drifting through the foreground sit a little differently. Side by side the
frames look the same; the difference shows when they are subtracted. With the check, the four sessions were
rendered again: three gave the film's frames in their first new process, one in its second.

An earlier complete run rendered each shot's frames in consecutive order, fifteen to a process, instead of in
the film's sessions. There the difference appeared in all three shots (mean 53.3, 52.2 and 56.6 dB; lowest
40.5, 43.0 and 35.8 dB; 138 of 360 frames below 50 dB). That is why the sessions of the film are kept.

### 4.3 What we know about the cause

- It is not the scene. The evaluated scene of a frame (every instance, every vertex, the camera) has the same
  checksum in every process we tried: both rebuilt files, 1 and 12 threads, any frames rendered before it.
- It is not the time limit. Every render of shot 1 takes the full 2,048 samples in the same steps.
- It belongs to the render process. One command run six times on one machine gave six times the same picture
  (65.3 dB against each other), and it was not the film's (48.0 dB). The same command with one thread
  (`-t 1`) gave the film's frame, twice (65.2 dB). On another machine the command with 12 threads gave the
  film's frame. Two files built from the same code, equal in everything section 1 compares, gave different
  states for the same frames on one machine.
- We did not find what sets the state inside the renderer.

So the film's frames cannot be had by choosing a setting. They can be recognised, and that is what the script
does.

### 4.4 The check

`reference/frames/<id>.json` holds the mean and the spread (standard deviation) of the brightness of each of
the film's frames, as its render farm recorded them. `tools/render.py --match` compares each new frame with
them. Over the runs above, a frame that is the film's differs from the record by at most 0.000005 in spread
(306 frames), one that is not by 0.000086 or more (54 frames); the limit is 0.00003, and 0.0002 for the mean.

`run_all.sh render` ends a process at its first frame that is not the film's and starts the session again, with
12 threads and with 1, up to six times; then it keeps what the last process gave and lists the session. If
after two tries no session on the machine has given a film frame (a different GPU, see 4.6), it stops trying
and renders every session once. `MATCH=1` keeps trying in any case and also checks sessions that are already
rendered; `MATCH=0` renders every session once. At the end the script prints how many frames agree.

### 4.5 The mp4 files

The two files of the complete run measure 44.17 dB (4K) and 41.14 dB (1080p) against the film's files, far
below the frames themselves. This is the encoder: H.264 at CRF 16 and 20 loses about that much, and it loses
it differently on frames that differ in their fine noise. For comparison, the film's own
`film_4k.mp4` measures 43.31 dB against the frames it was cut from and its `film_1080.mp4` 39.77 dB; the new
`film_4k.mp4` measures 43.31 dB against its frames. The two films are as close to each other as each is to
its own frames.

### 4.6 On another machine

- A GPU slower or faster than an H100 gets fewer or more samples inside the same time limit in shot 3 (and in
  shots 1 and 2 when it is much slower): a little more or less noise in dark areas, the same picture otherwise.
  Such frames may not pass the check.
- `tools/render.py … --fixed-samples N` renders exactly N samples a pixel with no time limit and no noise
  threshold, so the picture does not depend on the GPU's speed. This is not how the film was rendered.
- Not tested: another GPU model, another driver, another Blender version, OptiX, CPU rendering.

## 5. What differs from the production's files

The scene code (`scene/`), the three libraries (`kit/`) and the sound script are the production's own files.
Two lines were edited: the folder in which `scene/build.py` looks for the libraries (a path of the production
machine, now `../kit`), and the same path in two comment lines of `kit/craft.py` and `kit/cuda_setup.py`.

Three scripts were written for this repository, because in the production these steps were part of a larger
scheduling system that is not needed to remake the film:

- `tools/lock.py` sets what the production's lock step set in the saved file, and takes the time limits from
  `reference/lock.json` instead of timing a frame again.
- `tools/render.py` opens the file and renders frames as the production's farm worker did (same settings, same
  refusal of black or flat frames), without the farm's job queue. `reference/sessions.txt` and
  `reference/frames/` were written from the farm's own records. The check of section 4.4 is new: the
  production rendered every session once.
- `film.sh` runs the two ffmpeg commands of the production's cut.
