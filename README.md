# Rally · A 40-second forest stage in 4K

[**View the interactive demo**](https://nanolize.github.io/nanolize-rally/)

![In fifth gear on a wet bend, the road disappears into the mist. Rainy, frame 306.](assets/cover.jpg)

The camera rides just behind the driver’s right shoulder as the road winds through a spruce forest. At **24.4 seconds**, a puddle throws muddy water across the windscreen. The wiper clears a fan-shaped window through it.

We used **GPT-6.3 Astra** with the [**nano-code2video**](https://github.com/NVlabs/nanolize) harness to build the scene in Python. We rendered the same drive in Blender Cycles under rain, overcast skies and direct sun. Each version runs **40 seconds** in a single take with stereo sound and **960 frames at 3840 × 2160 and 24 fps**.

[Quick start](#quick-start) · [Compare the opening](#the-first-20-seconds) · [Change the weather](#same-camera-three-kinds-of-weather) · [Explore the 3D scene](clay/README.md)

<table>
  <tr>
    <th align="center" width="33.33%"><a href="clay/mesh.py">Wireframe</a></th>
    <th align="center" width="33.33%"><a href="clay/chassis.py">Chassis</a></th>
    <th align="center" width="33.33%"><a href="clay/dolly.py">Suspension</a></th>
  </tr>
  <tr>
    <td align="center" width="33.33%"><a href="assets/mesh.jpg"><img src="assets/mesh.jpg" alt="Blue wireframe of the cockpit and forest road seen through the windscreen"></a></td>
    <td align="center" width="33.33%"><a href="assets/chassis.jpg"><img src="assets/chassis.jpg" alt="A side view of the driver inside the exposed tubular frame"></a></td>
    <td align="center" width="33.33%"><a href="assets/suspension.jpg"><img src="assets/suspension.jpg" alt="A low camera behind the wheel reveals the coil spring and suspension links"></a></td>
  </tr>
  <tr>
    <th align="center" width="33.33%"><a href="clay/water.py">Wiper sweep</a></th>
    <th align="center" width="33.33%"><a href="clay/shift.py">Paddle shift</a></th>
    <th align="center" width="33.33%"><a href="clay/camera.py">Camera</a></th>
  </tr>
  <tr>
    <td align="center" width="33.33%"><a href="assets/wiper.jpg"><img src="assets/wiper.jpg" alt="A wiper cuts through the water on the glass"></a></td>
    <td align="center" width="33.33%"><a href="assets/shift.jpg"><img src="assets/shift.jpg" alt="A gloved hand holds the orange paddle as the display reads fifth gear"></a></td>
    <td align="center" width="33.33%"><a href="assets/camera.jpg"><img src="assets/camera.jpg" alt="The camera and its field of view inside the cockpit"></a></td>
  </tr>
</table>

The [vehicle simulation](scene/simulate.py) samples the ground under all four tyres **480 times a second**. A bump travels through the suspension to the seat and camera mount. The clay views follow that same motion from outside the car and inside the cockpit.

## The first 20 seconds

The Rainy film opens with a reconstruction of [OpenAI’s Voyager rally demo](https://openai.com/index/voyager/#animation-and-game-development). Each row pairs frames at the same elapsed time. After the reference ends, the car continues down the road for another 20 seconds.

<table>
  <tr>
    <th align="center" width="50%">GPT-6.3 Astra + nano-code2video · Rainy</th>
    <th align="center" width="50%">GPT-Ada · OpenAI reference</th>
  </tr>
  <tr>
    <td align="center" width="50%"><a href="assets/rainy-0750.jpg"><img src="assets/rainy-0750.jpg" alt="Rainy at 7.50 seconds, fourth gear between two white roadside blocks"></a></td>
    <td align="center" width="50%"><a href="assets/reference-0750.jpg"><img src="assets/reference-0750.jpg" alt="OpenAI reference at 7.50 seconds, white blocks at both edges of the road"></a></td>
  </tr>
  <tr>
    <td align="center" width="50%"><a href="assets/rainy-1450.jpg"><img src="assets/rainy-1450.jpg" alt="Rainy at 14.50 seconds, muddy tyre tracks around the left bend in third gear"></a></td>
    <td align="center" width="50%"><a href="assets/reference-1450.jpg"><img src="assets/reference-1450.jpg" alt="OpenAI reference at 14.50 seconds, the muddy left bend in third gear"></a></td>
  </tr>
</table>

**Top row · 7.50 s** — Fourth gear, a pair of white blocks at the roadside.<br>
**Bottom row · 14.50 s** — Third gear, muddy tyre tracks on a left turn.

The two reference stills (`assets/reference-0750.jpg` and `assets/reference-1450.jpg`) come from
[OpenAI’s Voyager demo](https://openai.com/index/voyager/#animation-and-game-development).
OpenAI describes the demo as the work of a Voyager candidate model. *GPT-Ada* is our comparison label.
The project's Apache-2.0 license covers our code. It grants no additional rights to the reference
frames or the original film. Check the source terms before reusing them.

## Same camera, three kinds of weather

All three views show **frame 152** of the same animation. Look at the reflection of the trees on wet asphalt, the soft light of the overcast pass and the shadows across the sunlit road.

<table>
  <tr>
    <th align="center" width="33.33%"><a href="render/rainy.py">Rainy</a></th>
    <th align="center" width="33.33%"><a href="render/dry.py">Dry</a></th>
    <th align="center" width="33.33%"><a href="render/sunny.py">Sunny</a></th>
  </tr>
  <tr>
    <td align="center" width="33.33%"><a href="assets/rainy.jpg"><img src="assets/rainy.jpg" alt="Wet tarmac mirrors the trees as a wiper sweeps across the windscreen"></a></td>
    <td align="center" width="33.33%"><a href="assets/dry.jpg"><img src="assets/dry.jpg" alt="A clear windscreen and a dry road in soft overcast light"></a></td>
    <td align="center" width="33.33%"><a href="assets/sunny.jpg"><img src="assets/sunny.jpg" alt="Direct sunlight and tree shadows across the dry road"></a></td>
  </tr>
</table>

<details>
<summary><strong>See the splash at 24.50 s and the next wiper sweep</strong></summary>

Four frames separate these two moments. The upper row shows the finished film. The lower row isolates the water and blade in the clay pass.

<table>
  <tr>
    <th align="center" width="50%">24.50 s · Frame 589</th>
    <th align="center" width="50%">24.67 s · Frame 593</th>
  </tr>
  <tr>
    <td align="center" width="50%"><a href="assets/impact.jpg"><img src="assets/impact.jpg" alt="Muddy spray blocks the view ahead"></a></td>
    <td align="center" width="50%"><a href="assets/recovery.jpg"><img src="assets/recovery.jpg" alt="The blade opens a gap in the spray"></a></td>
  </tr>
  <tr>
    <td align="center" width="50%"><a href="assets/splash.jpg"><img src="assets/splash.jpg" alt="Water strikes the pane around the upright wiper"></a></td>
    <td align="center" width="50%"><a href="assets/wiper.jpg"><img src="assets/wiper.jpg" alt="The blade pushes the water to the side, leaving a curved edge"></a></td>
  </tr>
</table>

[Windshield simulation](water/README.md) · [Clay frame map](clay/README.md#frame-map)

</details>

## Quick start

Use Linux, Python 3.11, Blender 4.5.17 LTS and FFmpeg with libx264, AAC and ffprobe. Run the commands from the repository root after cloning. The offline check verifies the file hashes, parses the scripts and checks all three exposure tracks.

```sh
git clone --single-branch --branch code2video-rally https://github.com/NVlabs/nanolize.git code2video-rally
cd code2video-rally
python3 rally.py check

export BLENDER=/path/to/blender-4.5.17/blender
python3 rally.py assets
python3 rally.py simulate
python3 rally.py build rainy
python3 rally.py inspect rainy
```

The asset step fetches the [listed inputs](scene/sources.json), verifies their checksums and prepares seven model libraries. The simulation writes the motion and event tracks to `scene/data/`. The build creates `scene/scene_s1.blend` and the windshield cache. The CPU inspection sets up the final render and visits frames 1, 587 and 960 without writing images.

For a short test, render the cover and the two frames from the splash above.

```sh
python3 rally.py render rainy --frames 306,589,593
python3 rally.py grade rainy --frames 306,589,593
```

Look in `output/rainy/graded/` for `1306.png`, `1589.png` and `1593.png`. The onboard commands count frames from **1**. Image filenames add **1000** to that number.

## Render the full film

For **Rainy**, skip the next block. For **Dry** or **Sunny**, build the shared Dry scene once and inspect the two lighting setups.

```sh
python3 rally.py build dry
python3 rally.py inspect dry
python3 rally.py inspect sunny
```

Set `look` to `rainy`, `dry` or `sunny` for the full sequence.

```sh
look=rainy
python3 rally.py render "$look"
python3 rally.py grade "$look" --jobs 2 --force
python3 rally.py sound "$look"
python3 rally.py encode "$look"
python3 rally.py verify "$look"
```

The finished file is `output/<look>/rally-<look>-4k.mp4`. Rendering reuses checked EXRs. The grading command above replaces any preview PNGs. To distribute a render, assign disjoint frame ranges with `--frames`, then grade and encode the complete sequence.

### How the looks work

- **Rainy** starts from `scene_s1.blend`. The [mist pass](render/rainy.py) splits the first ten depth intervals into 94 thin layers. The forest comes into view gradually as the car approaches. The pass preserves light transmission and raises the transparent bounce limit from 51 to 135.
- **Dry** uses `scene_dry.blend`. The [scene build](scene/build.py) selects the dry road materials, omits the windshield water and parks the wiper.
- **Sunny** opens the same Dry scene and applies [directional sunlight and a new sky](render/sunny.py). Both the mist and the daylight passes run in memory when you invoke `render`.

The [grade](post/grade.py) processes half-float linear RGB EXRs with a separate exposure track for each look. The [sound mix](post/sound/sound.py) follows vehicle motion and timed events. Dry and Sunny share the same mix.

## Rebuild the cutaways

After building Rainy, extract the animated rigs. Inspect the paddle shift and render the two windshield images shown above.

```sh
python3 -m pip install numpy opencv-python-headless
python3 clay/render.py extract
python3 clay/render.py shift 1009 --check
python3 clay/render.py water 861 893 --device CUDA
```

Onboard frames are one-based. The [clay timeline](clay/README.md#frame-map) counts output frames **from zero** and slows the action for selected close-ups. For example, clay frames 861 and 893 correspond to onboard frames 589 and 593. The camera close-up reads the matching Rainy images from `output/rainy/graded/`.

## Match the production render

- [Scene preparation and asset credits](scene/README.md) · [Windshield simulation](water/README.md) · [Camera paths and frame ranges](clay/README.md)
- The launcher uses Blender’s Python at `4.5/python/bin/python3.11` relative to the Blender executable. Set `BLENDER_PYTHON` if your layout differs. For matching colour, use Blender’s bundled NumPy, OpenImageIO, PyOpenColorIO and colour configuration.
- CUDA is the default render backend. The production render used adaptive sampling, a 2,048-sample ceiling and a time limit per frame. You can select `--device OPTIX` or `--device CPU` for rendering. Hardware, denoising and library versions can affect the final pixels.
- Keep enough disk space for the EXRs and PNGs. The scenes, simulation caches, frames, audio and movies are built locally. None of the README stills are inputs to the render.
