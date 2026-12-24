# density.md: many distinct things, cheaply

**You can afford far more than you think.** Measured on this GPU (Cycles, CUDA, 3840 x 2160):

| what | measured cost | what follows |
|---|---|---|
| the last film's set: 1,240 objects, 4.5 million triangles, 14 packages of 135,000 to 674,000 triangles | 0.41 to 0.53 s per sample, 5 s fixed per frame | this size is the starting point, not the ceiling |
| one triangle of real geometry | 66 bytes of GPU memory | 20 million triangles are 1.3 GB of 80 GB; memory is not your limit |
| one instance (Geometry Nodes, Instance on Points) | 360 bytes on the GPU, 1.3 KB of main memory, 7 microseconds on the first frame | 100,000 instances: +1 s; 1 million: +5 s on the first frame of every farm task |
| 10 million instances of a 10,000-triangle mesh | first frame 66 s, then 6.8 s, 7 GB | renders, but the first frame eats a whole frame budget: stay under 1 million per scene |
| the same mesh as 10,000 real copies (Realize) | 27 GB of main memory; 100,000 copies crash | never realize instances, never join thousands of copies of a heavy mesh |
| 100,000 instanced trees that each instance 200 leaves | 20 million render objects, first frame 130 s; with the leaves joined into the tree mesh first: 6 s | an instanced thing must not itself carry instances |
| bevel modifier on everything | +5 % | edges are affordable; see `real.md` |
| a volume that fills the frame; many small lamps | up to twice the frame time; "a lot more" | these two, not polygons, are what makes a frame slow |

What limits you is your own time, the seconds your `build()` takes in Python (keep it under about 40), and
the lead's budget for your package in `CONTRACT.md`. In the last film the builders delivered six times what
their lists asked for and used their polygon budgets to the full; nobody was too heavy.

**What counts as "more".** Judges count distinct, identifiable things; repeats of one shape count less, and
things lost in blur, darkness or sub-pixel size count nothing. In a test of teams against single sessions the
team frames won "more things" 53 to 1 while a count of visible mesh pieces was only 20 % higher: the judges
saw more kinds of things and more materials (470 against 130), not more copies. So: for every ten copies of a
thing, make one new kind of thing.

**Density by distance** (`seen` in `regions.json`; a pixel covers d x 9.4 / f mm, see `real.md`):

- `near`, under 3 m. A pixel is 0.2 to 0.8 mm. Things down to 1 cm are seen as things: crumbs, coins, caps,
  thread, drops, labels. 20 or more small things per square metre of table or shelf, 5 to 15 per square metre
  of ground. Every thing needs thickness, a bevel and its own wear. The close shot of the last film showed only
  351 pieces: here each added kind of thing is visible to every judge.
- `mid`, 3 to 10 m. A pixel is 1 to 3 mm. Things from 3 cm up count; what is smaller only adds texture. Spend on
  the number of kinds and on silhouettes that differ: 40 or more large and medium things per package, shelves
  with more than 8 things per level, something on every horizontal surface, something hanging from every hook.
- `far`, over 10 m. A pixel is 3 mm to 2 cm. Small parts are wasted. What counts: variety of silhouette on the
  skyline (tanks, aerials, chimneys, laundry, plants, added storeys), windows that differ (lit and unlit,
  curtain, grille, open shutter, a shape inside: use emissive materials, not lamps), signs, cables, pipes,
  stains large enough to read. In the wide shot of the last film 95 % of the 7,266 visible pieces were beyond
  10 m: the far packages decide how full the wide shot looks.

**How to make many things in little time.**

1. A kit: write one function per kind of thing with parameters (size, proportions, colour, seed), call it 8 to
   12 times with different values, and keep the results as the variants of that kind.
2. Up to a few thousand placements: linked copies. `c = v.copy()` shares the mesh (no new geometry);
   link it to your collection, place it, then `craft.jitter(copies, seed=1, loc=.03, rot_deg=12, scale=.06)`.
   With `craft.vary(mat)` on the material every copy gets its own shade without a new material.
3. Tens of thousands (leaves, gravel, rice, rivets, tiles, raindrops on a surface): a mesh that has only
   vertices, which you compute in Python, with a Geometry Nodes modifier that puts a variant on each vertex with
   random turn and size. The pattern, for Blender 4.5 (test it once with `--only`):

       me = bpy.data.meshes.new(name); me.from_pydata(points, [], [])          # points: list of (x, y, z)
       ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
       ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
       ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
       ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
       N, L = ng.nodes, ng.links
       gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
       inst, info = N.new('GeometryNodeInstanceOnPoints'), N.new('GeometryNodeCollectionInfo')
       info.inputs['Collection'].default_value = variants          # a collection that holds the 8 to 12 variants
       info.inputs['Separate Children'].default_value = True
       info.inputs['Reset Children'].default_value = True
       inst.inputs['Pick Instance'].default_value = True
       yaw, size, rot = N.new('FunctionNodeRandomValue'), N.new('FunctionNodeRandomValue'), N.new('ShaderNodeCombineXYZ')
       yaw.inputs[3].default_value = 6.283                         # data type FLOAT: inputs 2 and 3 are Min and Max
       size.inputs[2].default_value, size.inputs[3].default_value, size.inputs['Seed'].default_value = .8, 1.25, 7
       L.new(gi.outputs[0], inst.inputs['Points']); L.new(info.outputs[0], inst.inputs['Instance'])
       L.new(yaw.outputs[1], rot.inputs['Z']); L.new(rot.outputs[0], inst.inputs['Rotation'])
       L.new(size.outputs[1], inst.inputs['Scale']); L.new(inst.outputs[0], go.inputs[0])
       ob.modifiers.new('scatter', 'NODES').node_group = ng

   Keep the variants collection out of the picture (do not link it to the scene; the node still finds it). Do
   not add a Realize Instances node. If you delete points in the node tree, give the points a stable `id`
   attribute first, or every remaining instance changes its random values.
4. Small static things of one kind that never move can also be joined into one mesh per kind (a few hundred
   thousand triangles is fine). The shader's Geometry node has `Random Per Island`, which gives each joined
   piece its own value for colour and roughness.

**Do not**: build one giant mesh for a whole package (nothing can be varied, moved or animated afterwards); put
a lamp in every window or bulb (use `<ID>_EMIT_...` materials and a few real lamps where light must fall on
things); fill the scene with a volume; subdivide everything two levels "for quality" (edges need a bevel, not
subdivision); spend time on what no camera sees: check `seen` and the pictures first.
