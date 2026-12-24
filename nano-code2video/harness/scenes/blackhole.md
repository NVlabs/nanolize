"The survey ship holds station above the disc."

Deep space, close to a black hole: a black disc of sky, ringed by a thin bright line of light, with a wide,
thin, turning disc of glowing gas around it. Because the hole bends light, the far side of the gas disc is seen lifted above the black disc and
its underside is seen folded below it, the side of the disc that turns towards the camera is clearly brighter
and whiter than the side that turns away, and the stars behind are drawn into arcs around the edge. This picture
is computed, not painted: `~/kit/lensing.py` and the card `~/kit/cards/blackhole.md` give the lensed hole, disc
and star field as a world for Cycles, checked against a direct calculation. Design the disc yourself with the
tool's parameters (temperature, size, tilt, brightness, streaks): it must be this film's own black hole, drawn
from the physics, not a copy of any picture or film you know.

In front of it, small against it, a crewed survey ship of your own design holds station, a few hundred metres
long, built to look at the hole: a long truss spine, a ring of radiator panels glowing dull red at their roots,
tanks, a shadow shield towards the disc scorched on its lit side, dishes and a long interferometer boom,
navigation lamps, docking gear, an observation cupola at the bow, and a small instrument probe on a tether
that is being paid out towards the disc. Everything is lit by the disc from one side, hard and warm-white, and
by starlight barely at all from the other; the ship's own lamps and windows are the only other light. Inside
the cupola (seen from outside through its glass, and from inside looking out) there are instrument racks,
handholds, a tethered notebook and a coffee bulb drifting, screens with plots, and the disc itself mirrored in
the curved glass. No figure needs to be seen; a helmet's reflection or a shadow moving across the racks is
enough.

About 30 seconds. The scene should show the hole whole, with the ship found late and small against it; the ship
as a machine at work (what turns, what glows, what drifts, the probe going out on its tether); the disc turning
and the light of it sliding over the ship's structure; and the view from inside the cupola, close, with the
disc in the glass. The strongest picture is the first sight of the whole hole with its disc, and it should be
held long enough to look at. Keep the set between the camera and the hole small compared with its distance to
the hole, as the card explains, and light it from the hole's side.

The hole is the world of the scene, and the world has one owner: the lead calls `lensing.black_hole(...)` in
`base.py`, with the hole's place, size, tilt and colour decided there, and every camera is placed against it.
Nobody replaces the world afterwards. The lighting sessions work with what it returns (the brightness,
temperature and Doppler values, the optional key light of the tool) and with lamps on the ship; the shot
sessions may keyframe those values for their shot.

All shots show the same place at the same time, so they share one set and one lighting.
