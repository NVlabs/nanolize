# Baked gas, fire, suspended dust, flying grains and pouring liquid

**No unbaked simulation in the file.** A stationary pattern with texture drifting through it gives itself
away when a source stops, an edge divides a flow or a cloud ought to travel on. Use the simplest tool
that can carry the action. If you need the past to explain the present, declare a bake.

| What has to read | Tool and limits | CPU solve and cache, measured below |
|---|---|---|
| Slow buoyant gas, smoke, condensed steam or entrained fine dust | `gas`, Blender Mantaflow. A hot tracer rises, rolls under a solid and thins. The temperature is relative. Smoke can stand for visible droplets, with no phase change. Use fuel for flame, check that light falls on the set. | 30 frames, 72 cells across in 8.3 s and 2.18 MB. At 144, 108 s and 9.63 MB. |
| A fast jet | `gas` with initial velocity. Use well below the speed of sound. Resolve the opening and leave room for travel between frames. No pressure waves or shocks. | 12 frames, 48 cells, 8 m/s release in 1.46 s and 0.70 MB. |
| A spray of grains, coarse grit or loose powder | `grains`, separate ballistic paths in constant gravity. Use when drag and mutual contact are small. A rough strike stops the grain. It stays or drops straight down. No rolling heap or suspension. | 6,000 grains over 24 frames in 0.07 s and 1.82 MB. |
| A pouring stream, pool or splash | `liquid`, Blender FLIP under gravity, with a new water surface each frame. Use for bulk water. No foam or mist, no reliable sheet finer than a cell. There is no interpolation or deformation blur between changing topologies. | 18 frames, 48 cells in 6 s and 9.20 MB. |
| Stable haze, backlit air, a small distant wisp | A shaped mesh with only a volume shader, e.g. `sim.beam` or `sim.plume`. Good where boundaries hardly change and no interaction or travel is visible. | No bake. See `sim.md` for render costs. |

These are single examples on three CPU threads, Blender 4.5.17. MB counts the playback files. A trial
also renders up to twelve labelled 256 px views at 16 samples. Allow more for a bigger domain, a longer
warm-up, fire or faster flow. Doubling linear resolution means roughly eight times the cells before
extra time steps. Liquid may also make a very large shot file. Inspect the lock for actual render time.
The default 30 minutes per bake allows roughly the measured water cost scaled to 144 cells and
192 frames by cell count alone. The scheduler can set `medium_bake_min`. As a size check, the kit uses the
existing 512 MB motion data allowance for raw grain positions or a cubic grid of two velocity fields plus
density (28 bytes/cell). The solver and on-disk sequence can take more.

## Ask for a bake

The lead or solo author puts a list called `medium` at the top of `contracts.json`. Omit for none.
An entry describes one fixed source in one shot. Here is the measured gas example above, for a 26-frame shot with two handles at each end.

```json
{
  "medium": [{
    "shot": "S1", "part": "POT_vapour", "regime": "gas",
    "what": "A short puff from the spout hits the underside of the ledge and curls past its lip.",
    "window": [2,25], "emit": [1,7], "lifetime_s": 0.8,
    "box": [[-0.45,-0.275,0.02],[0.48,0.275,0.68]],
    "source": [-0.05,0,0.145], "radius": 0.023, "velocity": [0.3,0,0.9],
    "strikes": [{"name":"ledge","box":[[-0.106,-0.09,0.36],[0.23,0.09,0.397]]}],
    "temperature": 0.9, "fuel": 0, "vorticity": 0.065, "resolution": 144,
    "color": [0.96,0.975,1], "density": 10,
    "expect": {"reach_m":[0.26,0.6], "peak_m_s":[1,4], "loss":[0.05,0.6]}
  }]
}
```

* All positions are world XYZ in metres, Z up. A box is its minimum and maximum corner. Use a package
  with an `id` and a nonempty `brief` in `regions.json` even in solo. Reserve the entire `part` prefix for
  the result, with a distinct prefix per entry in a shot. Build the real nozzle, floor and other visible
  solids yourself. `strikes` supplies
  invisible static collision boxes in the same positions. Give each a name, or use `[]` for open space.
  Keep them clear of the source. A moving obstacle, moving emitter or two interacting fluids need another plan.
* `source` and `radius` describe a ball. `velocity` is the initial vector in m/s. `emit` turns it on over an
  inclusive range on the shot's 24 fps clock. Use a start before frame 1 for warm-up. The bake covers both
  handles. `window` gives at least two consecutive shot frames in which it must read. Centre it on the action.
* For gas or liquid, `resolution` counts cells on the longest side. The coarse solve uses half (rounded down).
  Give that grid at least six cells on the short side, three across the opening and one clear around it.
  These are Blender's minimum grid and the smallest source with an interior between two surface cells.
  Give obstacles real thickness on that grid. Shorter axes round outward by less than a cell. The domain
  boundaries are open. Keep them away from visible action. An abrupt flat edge fails the strip.
* `color` is linear RGB from 0 to 1. Gas takes `density` (extinction scale per metre), relative `temperature`
  from −10 to 10 (0 is neutral), `fuel` from 0 to 10 (0 for no fire) and `lifetime_s` (Blender's logarithmic
  dissolve time in seconds, rounded to 1–10000 frames). For fuel above zero give `emission`, linear RGB
  strength multiplied by the simulated flame field. Optional `vorticity` (0 to 4, default 0) reinforces small eddies.
  Use it sparingly. In trials, 0.065 kept the turn at the ledge, 0.3 broke up a puff near the source.
  For fire start at zero. Blender already adds vorticity in burning cells. In a 96-cell fire test with
  fuel 0.7, peak speed in eight frames jumped from 6.1 m/s at zero to 68.7 m/s at 0.3 and the plume hit
  the box. A plausible upper bound on speed catches this even when the coarse strip looks good.
* For liquid drop the gas fields. Water persists until it exits the box or the shot ends.
  For grains replace resolution and gas fields with `"count":6000, "grain_m":0.002, "spread_m_s":0.45,
  "gravity":9.81, "seed":10, "lifetime_s":1.5`.
  They give total count over the emission, physical grain radius in metres, standard deviation of each
  velocity component in m/s, downward acceleration in m/s², random seed and time to removal in seconds.
  The trial samples the first half of the grains. Use at least two.
* `expect` contains inclusive ranges. Estimate from the scale, time in flight and force you intend, leaving
  room for grid error. `reach_m` is greatest distance from the source centre, including the release radius.
  `peak_m_s` is the largest speed sampled among active cells, at the water surface or among live grains.
  `loss` is one minus the last amount divided by the peak over the saved interval **including handles**.
  Amount is integrated smoke density, enclosed surface volume or live grain count. It can rise while emitting.
  This measures disappearance, including boundary loss and numerical diffusion. It cannot certify mass balance.

## Acceptance and playback

The contract writer’s own build skips the declaration while it awaits the scheduler. After hand-over, CPU tasks make
the trials on their own clocks. A seat sees the request, measurements and chronological strip in neutral
light with the strike boxes. It must accept the release, transport, contact and persistence before the full
bake runs. A full measurement outside any range refuses the plan. The stage note records the decisions and
cost. Read `~/work/medium/PIN/manifest.json` for the solver request, frame measurements and file digests.

Later builds add the frozen result before `base.setup_shot`. Leave the pinned entries, objects and clock
intact. You can tune the named material, lighting and camera in the shot. The farm uses a verified OpenVDB
sequence for gas, keyed meshes for water and keyed positions with instances for grains. Every frame must
read from cold with scripts off. A private cache or live solver cannot do that here.

The lock and early set views estimate a volume's contribution at mid shot from matching renders with and
without it. This includes light or shadow it casts. Surface piece counts stay separate. Reserve `must_see`
for a package present at the middle. The pilots get a close target for each bake and check a gas at the start,
middle and end of its window. For a shaped medium give a target with `"risk":"medium"`, a prefix naming
only the medium, a window and a description. Add `"mode":"volume"` for that visibility check. A close look
needs a short burst of consecutive crops in the saved light. Follow detail across frames, check the source
and the strike, and reject a sliding texture, fixed outline, leak or jump. An unmeasurable burst is unverified.
