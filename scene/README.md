# Rebuild the rally scene

Run the commands below from the repository root. The rainy and dry shots use one 960-frame take at 24 fps. Both share the same vehicle and camera simulation. Build the dry shot as the starting point for sunny lighting. The fog correction is applied by the final rendering pipeline.

## 1. Set up Blender

The original build used the Linux distribution of Blender 4.5.17 LTS. Set `BLENDER_HOME` to the extracted installation directory, which contains both `blender` and the `4.5` directory. The bundled Python 3.11 includes NumPy. The asset helper uses a standard Python 3 installation.

```bash
BLENDER="$BLENDER_HOME/blender"
BPYTHON="$BLENDER_HOME/4.5/python/bin/python3.11"
"$BLENDER" --version
"$BPYTHON" -c 'import numpy; print(numpy.__version__)'
```

## 2. Prepare surface maps, models and fonts

```bash
python3 scene/prepare_assets.py --blender "$BLENDER"
python3 scene/prepare_assets.py --check
```

The first command downloads the inputs listed in [sources.json](sources.json) and creates `scene/assets/`. To place the library elsewhere, export `C2V_ASSETS` with a dedicated directory before running both preparation and build commands. The helper checks file hashes, builds seven model libraries in Blender with automatic script execution disabled and checks the dimensions and triangle counts at each level of detail. It retains the downloaded model inputs and archives in the library's `.sources/` directory for reuse. The offline check verifies the surface maps and fonts and checks for the generated libraries and matching catalog.

[Poly Haven](https://polyhaven.com/license) and [ambientCG](https://docs.ambientcg.com/license/) supply the CC0 meshes and surface maps. The [Inter 4.1](https://github.com/rsms/inter/releases/tag/v4.1) and [JetBrains Mono 2.304](https://github.com/JetBrains/JetBrainsMono/releases/tag/v2.304) typefaces are distributed under the SIL Open Font License. Their license files are installed alongside the fonts.

## 3. Simulate the take

```bash
"$BPYTHON" scene/simulate.py
```

The program evaluates all four wheel contacts at 480 Hz. It writes motion channels, 110 timed events, a copy of the ground profile and metadata to `scene/data/`. A clean run on the production Python and NumPy build writes 19,241 samples including the handles. The recorded SHA-256 for `channels.npz` is `84132a913b6ba07898c3b4d44538ee14017043c549573fc11afe0e4fe98d7057`. Run this step again after changing the course or dynamics.

## 4. Build the packed scenes

```bash
"$BLENDER" -b --factory-startup --disable-autoexec -t 8 --python-exit-code 1 -P scene/build.py -- --shot S1 --weather rainy --save
"$BLENDER" -b --factory-startup --disable-autoexec -t 8 --python-exit-code 1 -P scene/build.py -- --shot S1 --weather dry --save
```

Choose the command for the desired weather or run both. The outputs are `scene/scene_s1.blend` and `scene/scene_dry.blend`. Rainy builds generate the windscreen water simulation in `scene/wet/` automatically. Keep this directory alongside the scene for the subsequent rendering steps. Dry builds park the wiper and omit the glass water layer.

Blender runs exposure measurements as part of scene assembly. The build selects CUDA when available and can run those measurements on the CPU. Set `RALLY_DEVICE=CPU` to force CPU metering. A GPU is recommended for speed. Cycles sampling is adaptive and time limited, so image noise and small exposure differences can depend on the device. Follow the repository's rendering instructions to produce the final frames.
