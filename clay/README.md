# Clay and wireframe views

These passes use the animated Rainy scene, with a separate observer camera for the five cutaway shots. The wireframe pass uses the original cockpit camera and the full environment. The scripts output independent PNG sequences without a comparison layout, titles or sound.

## Prepare the scene

Use Blender 4.5.17 and the asset, simulation and Rainy build steps in the [main README](../README.md). Keep `scene/data/channels.npz` and `scene/wet/cache/` with the scene. The launcher reads the `BLENDER` environment variable or accepts `--blender PATH`. For the monitor composite and mesh grade, install NumPy and OpenCV in the Python environment that runs the launcher.

```sh
python3 -m pip install numpy opencv-python-headless
python3 clay/render.py extract --out output/clay-preview
python3 clay/render.py shift 985 --out output/clay-preview --check
python3 clay/render.py water 850 --out output/clay-preview --width 640 --samples 4
python3 clay/render.py mesh 120 --out output/clay-preview --width 640 --samples 4
```

Extraction preserves the original scene and creates two local rigs in a `data/` directory under the selected output folder. The wet rig keeps glass geometry, the original wiper and the animated water. The lighter rig supplies the other shots. Both use the same driver animation. The road and suspension follow the saved steering, wheel loads, tyre heights, vehicle pose and route. Water uses the matching cache from [the windshield simulation](../water/README.md). If several caches exist, select the matching simulation file with `--water-cache PATH`.

## Frame map

The source is a 40-second take at 24 fps. The shot numbers below are **zero-based output frames**, with inclusive endpoints. The first 480 frames are the normal cockpit view. `timing.py` integrates the speed ramps after this opening and samples the source at fractional frames. This preserves the original car motion during slow motion.

| Take | Frames | Camera and geometry |
| --- | --- | --- |
| `chassis` | 480–779 | Cockpit lens moves out through the removable trim to the rolling chassis |
| `water` | 780–934 | Windshield splash, optical film, rain droplets and the returning wiper |
| `shift` | 935–1071 | Glove, paddle, steering column and gear display |
| `suspension` | 1072–1277 | Low rear-quarter tracking shot, tyre deformation and suspension travel |
| `camera` | 1278–1407 | Mounted camera and projected display, ending on the native cockpit view |
| `mesh` | 0–959 | Separate wireframe view of source frames 1–960. The opening used frames 72–383. |

## Render the passes

The monitor in the final close-up reads the matching Rainy images. Run the render and grade steps for source frames 831 through 960. The default plate directory is `output/rainy/graded/`, with files `1831.png` through `1960.png`. Use `--plates DIR` to point to another directory with the same numbering. The final 16 output frames show the native image.

```sh
python3 clay/render.py extract
python3 rally.py render rainy --frames 831-960
python3 rally.py grade rainy --frames 831-960
python3 clay/render.py chassis 480-779 --device CUDA
python3 clay/render.py water 780-934 --device CUDA
python3 clay/render.py shift 935-1071 --device CUDA
python3 clay/render.py suspension 1072-1277 --device CUDA
python3 clay/render.py camera 1278-1407 --device CUDA
python3 clay/render.py mesh 72-383 --device CUDA
```

The default device is CPU. Use `--device OPTIX` or `--device CUDA` on a compatible installation. The default clay frames are 1920 × 1080 at 56 samples. The mesh pass uses 3840 × 2160 at 32 samples, with a transparent windshield, metric road lattice and blue cabin materials. It installs the display shaders directly on the rebuilt scene.

The launcher accepts individual frame numbers and ranges in one call. `--check` evaluates the shot without writing an image. The camera check can run before the plates exist. PNGs are stored in `output/clay/frames/` and `output/clay/mesh/`. Existing files are skipped. Keep preview and final frames separate by choosing another `--out DIR` for the extraction and subsequent passes, or move the preview PNGs before a full run.
