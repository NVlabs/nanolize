# Windshield water

The Blender build computes the windshield water automatically. The optional check below builds just the pane and its water. Run it from the repository root after generating the scene data with `scene/simulate.py` as described in the main README.

```sh
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 \
  -P water/precompute.py -- --frame 587 --verify
```

Frame 587 falls just after the first splash reaches the windshield. Choose any frame from 1 through 960. The simulation always spans the entire 40-second drive so moving to a later frame preserves water that landed earlier. Only the selected frame gets geometry in this check. No images or scene files are saved.

The script reads the same pane, wiper angle, vehicle speed and splash events as the full scene. The default simulation has 125,692 impacts, 100 sweep records across two blade sections and two splashes. The wiper angle is sampled at 240 Hz and speed at 24 Hz. The event archive includes a digest of the drop trajectories, water film, pane geometry and timing.

- `scene/wet/cache/` holds the reusable simulation. The file name depends on the model and settings.
- `scene/wet/wet_glass_hits.npz` stores the impacts, wipes and splashes across the entire drive.
- The full scene build also writes a camera-specific event table. The pane check leaves that table alone.

Use Blender 4.5.17 with its bundled NumPy. The `--verify` option checks every impact, wipe and splash column byte for byte. It checks the full simulation including water trajectories at Blender's single-precision geometry resolution. Differences in double-precision arithmetic can affect the digest in the archive header without changing the rendered coordinates. Omit this option when changing the simulation settings. The script still reports the digest and tests geometry creation. Generated files are local build products.
