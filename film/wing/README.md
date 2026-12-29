# Wing tracking shot

The shot uses the G.S2 aircraft, atmosphere, Moon, corona and lighting from
`scenes/G`. The scene builder applies `shot_s2.py` to the assembled geometry.
It animates the wing reflection, sets the engine lights and adjusts the
scattered light at the solar limb. The camera pass in `scene.py` changes
only the camera object's animation. The aircraft keeps its bank and sway.

## Rebuild and render

Run from the repository root with the base inputs in place. Set `BLENDER`
to Blender 4.5.17 LTS. The host Python needs NumPy and OpenCV. The build
and lock steps below are already complete after a full base build.

```sh
work="$PWD/out/wing-test"
python -m film.native --work "$work" --stage build --frames 2798
python -m film.wing --work "$work" --check
python -m film.wing --work "$work" --frames 2798,2867,2936
```

The scene file is `base/build/G.S2/locked.blend` under the work directory.
It stays unchanged. The check evaluates the moving camera, solar plane and
wing without rendering. Rendering needs Cycles CUDA. For the full shot run
`python -m film.wing --work "$work"`. This writes or replaces
`wing/002798.png` through `wing/002936.png` in the work directory.
Film frames 2798–2936 correspond to local frames 1–139 at 24 fps.
Local frame 140 stays outside the edit.

## Image formation

The 468 mm lens uses a 36 mm horizontal gate, f/8 and a focus distance of
1320 m. The camera tracks a point on the nominal wing while the view of
the eclipse eases toward the roof window in the next shot. Linear camera
keys extend beyond both cuts for a centered half-frame shutter.

The reference render used one CUDA GPU per Cycles process, a single tile,
seed 0, adaptive sampling with a minimum of 10 and a noise threshold of
0.033, and OpenImageDenoise. The 2048 sample ceiling and 82.4812088 s
time limit come from the G.S2 lock. If multiple GPUs are available, select
one with `CUDA_VISIBLE_DEVICES` to match this setup. Sampling can end at
different points with different devices, load or frame batches. Grain,
denoising and subpixel detail can therefore vary even on identical hardware.

The CPU compositor and AgX Medium High Contrast view at +0.1 exposure
and gamma 1 produce a full-range 3840 × 2160 sRGB RGB8 PNG. The shared
`film.color.grade` applies the totality look once, using the film frame
number. Each full-range RGB48 PNG is decoded and checked before being
moved into place. The 16-bit output preserves grading precision.
