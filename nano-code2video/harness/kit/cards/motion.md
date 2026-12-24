# motion.md: motion that survives the render farm, and is seen

**The measured problem.** In the last film 248 things were animated in the wide shot and 174 in the medium one,
yet the things that moved covered only 3.4 % and 4.5 % of the frame, and the reviewers wrote "the drips from the
eaves are almost invisible". Enough things moved; they were too small, too dim and too slow to see. A frame in
which nothing visibly moves for five seconds is a photograph of a model.

**The rule of the farm.** The frames are rendered from the saved `.blend` by many machines, in small groups of
frames, out of order, with Python switched off. So the state of every moving thing must be a function of the
frame number alone, stored in the file.

| survives | does not survive |
|---|---|
| keyframes; F-curve modifiers (Cycles for loops, Noise for irregular motion); linear extrapolation | frame-change handlers, `bpy.app.handlers`, scripted nodes |
| animated node values in materials, lamps and Geometry Nodes | drivers with Python expressions (only plain arithmetic of `frame` is evaluated without Python: avoid drivers) |
| Geometry Nodes that read the Scene Time node; Wave modifier; keyframed shape keys | anything with memory: unbaked cloth, soft body, fluid, particles, rigid bodies, simulation zones |

    import sys; sys.path.insert(0, "/home/c2v/kit"); import craft
    craft.sway(lantern, 'rotation_euler', 0, amplitude=.08, frames_per_swing=45, seed=1)   # irregular, endless
    craft.flicker(lamp_obj, amount=.25, frames_per_change=5, seed=2)                       # a lamp's strength
    craft.flicker_socket(mat.node_tree, craft.principled(mat).inputs['Emission Strength'], .5, 3)   # a sign
    craft.drift(mapping.inputs['Location'], 'default_value', 2, -.004)   # a texture that flows for ever
    craft.drift(fan, 'rotation_euler', 2, .12)                           # a wheel or fan: radians per frame
    craft.steam('LIFE_steam_pot', (x, y, z_of_rim), radius=.18, height=.7, collection=coll, seed=3)

Call `sway` twice with another `index` and `seed` for a second axis; put the origin of a hanging thing at its
hook. For a loop made of your own keyframes add `fcurve.modifiers.new('CYCLES')` and shift the keys of each copy
by a different number of frames, so that copies do not move in step. Read the curves of a thing with
`craft.curves(thing)`, not with `thing.animation_data.action.fcurves`: an object and its data (a lamp and its
light, a camera and its lens), or a material and its nodes, share one action once both are keyed, and
`action.fcurves` is then the curves of the first of them only. Cloth, awnings, flags, laundry, a water
surface: a Wave modifier (`ob.modifiers.new('wave', 'WAVE')`; start from height .02 to .05, width .5, speed .03,
and a vertex group that leaves the fixed edge still), plus a `sway` of the whole object.

**A camera or a vehicle that trembles** (air, a runway, a road, a hand): `~/kit/tremble.py`, never sines.

    import tremble
    got = tremble.bake(cam, frames=112, seed=7, preset='chase')                 # a long lens following from another vehicle
    got = tremble.bake(vehicle, frames=84, seed=3, preset='mount', peak_px=9)   # the camera rides on `vehicle`: bake onto the vehicle
    print(got['say'])                                # sizes on screen, and whether it measures irregular

Presets: `mount`, `chase`, `ground`, `handheld`, `shiver` (the header of the file says what each is for and
what to bake it onto). The movement comes from seeded noise: most of it slow, a small fast part in gusts, a bump
now and then, nothing that repeats; it is keyed on the delta transforms at quarter frames, so your own camera
move stays and motion blur sees it. `strength` scales it, `peak_px` sets the largest shift of the far world.
A sum of sines written by hand puts most of the movement into one frequency at constant strength; over a whole
shot that reads as a machine, and it is measured. Give the thing that is filmed its own small movement with
another seed, so that it does not move as one block with the camera.

**A menu.** Pick what the place motivates; each line is ten minutes or less.

1. Steam over a pot, bowl, cup, kettle, vent: `craft.steam`; put a lamp behind it, or it will not show.
2. Smoke from incense, a cigarette end, a chimney: `craft.steam` with radius .02 to .05 and rise .08.
3. A hanging lamp or lantern that swings: `sway` on two axes, 3 to 6 degrees; its light moves on the walls.
4. A tired tube, a flame, a failing sign: `flicker` .25 for the first two, `flicker_socket` .6 for the sign.
5. A television behind a curtain: emission of the window pane, `flicker_socket` .7, a change every 3 to 8 frames.
6. Laundry, a door curtain of strips, an awning's edge, a flag, paper lanterns: Wave modifier and `sway`.
7. Things on hooks and wires that turn: signs on chains, bulbs on a cable, dried food, wind chimes; a seed each.
8. Drips from eaves, taps, pipes: a drop 4 mm wide and 4 cm long (a round drop is under a pixel), Z keyframed
   from the edge to the ground over 10 to 14 frames, Cycles modifier, a different offset and period per drop,
   a light behind; 20 drops, not 3.
9. Rings where drops land in a puddle: a thin ring whose scale and transparency are keyframed over 15 frames.
10. Ripples and shivers on puddles and on any liquid in a vessel: `drift` on the W of a 4D noise in the bump.
11. Water that runs: in a gutter, down a pane, from a tap: `drift` on the Mapping location along the flow.
12. Boiling and simmering: fast `drift` (.2 per frame) on the bump of the surface, plus a few bubbles whose
    scale is keyframed with a Cycles modifier.
13. A flame: `sway` on the scale and lean of the flame shape, `flicker` on its lamp.
14. Insects at a lamp: 8 to 20 small bright bodies, `sway` on all three location axes (amplitude .1 to .3 m,
    5 to 10 frames per swing), each with its own seed.
15. A fan: `drift` on its rotation, under .15 radians per frame, or its blades strobe without motion blur.
16. Plants: `sway` of 2 to 5 degrees on stems and large leaves; for many leaves a Geometry Nodes rotation that
    reads Scene Time and the point index.
17. An animal that barely moves: a cat's tail tip and ears, a bird's head; a few keys and a Noise modifier.
18. A light that passes: a far headlight sweeping over walls, a bicycle lamp, a door that opens somewhere and
    lets light out: one keyframed lamp changes a tenth of the frame.
19. Something small that crosses far away: a bicycle, a figure as a silhouette, a boat; linear keys, slow.
20. A clock's second hand, a pendulum, a turning shop sign, a spinning vent: `drift`, or keys with Cycles.

**So that it is seen.** A motion reads when the thing travels at least 1 % of the frame width (40 pixels at 4K)
during the shot, or changes brightness by a fifth, and is lit: back light for steam, drops and insects. Without
motion blur, anything that moves more than about 20 pixels per frame strobes: stretch fast things along their
path (rain, drops) or slow them. Wet ground doubles every moving light for free: put lamps that swing or
flicker where a puddle reflects them.

**How much.** Each shot's contract lists what must be seen moving (five things in the wide shot, four in the
medium, three in the close one). The lock step measures on the saved file how many things move without Python
(fewer than three fails) and the share of the frame that belongs to them; aim for 10 % or more. Large shares
come from large things: cloth, steam, liquid surfaces, hanging signs, plants. The number is a floor, not the
goal: judges compare four frames of the shot side by side, and a value that is animated but changes nothing
visible counts for nothing with them.

**Check it yourself** on the saved file, with Python off, as the farm will see it:

    blender -b --factory-startup -t 8 -P out/build.py -- --shot S2 --save
    blender -b --disable-autoexec out/scene_s2.blend -t 8 --python-expr "import bpy, sys; sys.path.insert(0, '/home/c2v/kit'); import cuda_setup; s = bpy.context.scene; cuda_setup.enable_cuda(s); s.render.resolution_percentage = 25; s.cycles.samples = 32; s.render.filepath = '//motion_'" -f 1 -f 60 -f 120

This writes `out/motion_0001.png`, `motion_0060.png` and `motion_0120.png`. Open them and find each thing of the
list in all three: is it in a different place or state, and large enough to notice?
