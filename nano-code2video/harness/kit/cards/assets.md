# assets.md: photographed light and surfaces, where they help and what they cost

**What this is.** `~/assets` holds external CC0 and public-domain material: 120 environment pictures (4k),
571 texture sets (2k, a few 4k), 323 scanned and modelled things (plants, rocks, dead wood, street and
workshop things, furniture), 52 sheets of cut-outs (leaves, grass, litter), and maps of the Earth, the
Moon and the stars. `~/kit/assets.py` turns them into worlds, materials and objects in one line. The counts
are those of `~/assets/index.json`. The library is new: no film has been judged with it yet, so nothing below is a
verdict of reviewers. What reviewers did say about the films made without it: "edges and surfaces too clean,
like a miniature", "everything too well matched". A photograph carries the irregular stains, chips and colour
drift that a noise pattern lacks, and a photographed sky gives every reflection something real to show. Both
also bring faults of their own, and those are what this card is about. The costs are measured on this machine.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import assets
    assets.find('pbr', 'plaster')                        # names; or open ~/assets/sheets/pbr_01.jpg ... and choose by eye
    mat = assets.pbr('WALL_plaster', 'worn_cracked_plaster', variation=0.2)
    assets.assign(wall, mat)
    assets.hdri(scene, 'qwantani_dusk_2_puresky', floor=0.08, sun_azimuth_deg=250)
    rocks = assets.model('rock_moss_set_01')             # one object per rock; choose on ~/assets/sheets/model_NN.jpg
    mat, cards = assets.atlas('acg_leafset012'); leaf = assets.card_mesh('acg_leafset012', cards[0], bend=0.3)

1. **Use a texture set where the camera can read a surface, not everywhere.** It pays on large surfaces seen
   from 0.5 to 15 m: walls, floors, ground, doors, table tops, sheet metal, cloth. It does not pay on small
   props (a procedural material with `craft.vary` is as good and costs no memory), on anything farther than
   about 30 m (one copy of the picture is then a few pixels: only its mean colour arrives), or on things that
   must be specific (signs, labels, dials: draw those).
2. **Scale first.** `scale_m` is the edge length that one copy of the picture covers. For Poly Haven sets the
   real size of the photographed patch is in the index and is the default; for ambientCG sets (`acg_...`) it is
   the source's where it gives one, an estimate (`info(set)['size_from'] == 'estimate'`: trust it to a quarter)
   or unknown, and then the default is 1 m, so set it. A brick is 20 to 25 cm long, a plank 10 to 20 cm wide, a floor tile
   20 to 60 cm, concrete formwork panels 1.2 to 2.5 m. Render a 1:1 crop next to something of known size (a
   door, a stool) before going on. A texture at the wrong scale is the commonest way to make a set look like a
   model. `pbr` lays one copy of the picture out as a square: for a patch that is not square (bark, a plank, a
   strip of paint; `assets.patch_aspect(set)` is not 1) call `assets.shaped(mat)` on the material, and
   `scale_m` is then its width.
3. **A repeat that the eye can find is worse than no texture.** The same stain every two metres along a wall is
   seen at once. In order of effect:
   - `variation` (0.1 by default, 0.2 to 0.3 on big walls and floors): a slow change of brightness and roughness
     over several copies;
   - `per_object=True` (default): every object gets its own offset, so a row of crates or panels is not a row
     of copies; give neighbours different `seed`s or, better, different sets (three kinds of plaster on one
     street, not one);
   - `break_tiling` bends the coordinates: on by default for irregular surfaces (concrete, ground, rust,
     plaster, rock), off for sets with straight joints (bricks, tiles, planks, paving), where it would bend the
     joints;
   - layer the older tools on top: `craft.grime(mat)`, `craft.wet(mat)`, `craft.vary(mat)` work on a material
     made by `assets.pbr` (tested), and `assets.imperfect(mat, 'acg_fingerprints009', amount=0.15)` puts
     fingerprints (`'acg_surfaceimperfections003'`: wipe marks) into the roughness of any glossy material
     (glass, lacquer, a steel counter). Tested: 0.1 to 0.2 reads as a used surface, 0.5 as a filthy one;
   - and cover it: no real wall is only a wall. Pipes, cables, a notice, a patch of new plaster, something leaning
     against it. The texture is the ground the things stand on, not a replacement for them.
4. **The box projection needs no UV map** and gives square, unstretched texture on a cube scaled into a wall,
   whatever its rotation (tested). What it cannot do: turn the picture (for planks that must run the other way
   use `mapping='object', axis='y', rotation_deg=90` on that wall) and make joints meet around a corner (put a
   corner trim, a pipe or a shadow there, as builders do). Relief comes from the height map as bump; use
   `displacement='true'` only on the one surface the close shot grazes, on a mesh fine enough for it.
5. **An environment picture is a photograph, exposed like one.** At `strength=1` a white floor comes out near
   paper white under almost every map: 1.2 to 1.5 under an overcast sky, 1.5 to 2.0 under a clear noon, and
   still 0.25 to 0.9 under the night-street maps and 0.65 under a clear night sky (measured; the table is
   `~/assets/hdri_light.json`, read with `assets.light_of(name)`). So never take a night map at 1.0. Say how
   bright it should be instead: `floor=1.0` for full day, `0.3` for heavy overcast or shade, `0.05` to `0.1` for
   dusk, `0.005` to `0.02` for night, and let the scene's own lamps do the rest. The stars give 0.004
   (`stars_8k`) and 0.013 (`stars_4k`) at strength 1, which is right for a clear night next to lamps; in space
   use strength 5 to 30 for the look of a long exposure.
6. **One sun.** Maps whose light comes mostly from one small bright patch (`light_of(name)['sun_share']` over
   0.5: clear days, the lamp-lit streets, some halls) cast sharp shadows of their own. Do not add a second sun
   against them. Turn the map so that its sun stands where the scene's key light is:
   `sun_azimuth_deg=...` (angle from +X towards +Y; tested against the shadow of a pole, within 3 degrees). An
   overcast, dusk or pure night-sky map has no direction and goes with any lamp set-up.
7. **What a map is good and bad at.** Good: soft fill with real colour in it, reflections in wet ground, glass,
   metal and eyes, the glow behind a window or at the end of a street. Bad: as a sharp backdrop. A 4k map has 11
   pixels per degree; through a 35 mm lens at 3840 wide that is a sixfold enlargement, and it shows as blur
   and blocks. Keep it behind the set, behind depth of field, haze or dirty glass, or hide it from the camera
   (`backdrop_strength=0`) and let it only light and reflect. The lower half of an outdoor map is somebody
   else's ground: your set must cover the horizon. An interior map in an interior set reflects a second room;
   use it at low strength for reflections only, and never a lamp-lit street map inside a windowless room.
8. **Cost, measured** (one H100, 1920 x 1080, 128 samples, 30 boxes and balls on a floor):

       light and materials              first render   again   GPU memory   saved .blend
       HDRI, plain materials                 5.6 s     5.4 s     4.1 GB        -
       procedural sky, plain materials       5.7 s     5.4 s     4.1 GB        -
       HDRI, 10 texture sets (42 pictures)   6.0 s     6.1 s     4.5 GB      219 MB
       HDRI, 30 texture sets (130 pictures)  8.9 s     6.6 s     5.4 GB      548 MB

   An environment picture costs the same time and memory as the procedural sky. A 2k set is four or five
   pictures; 10 to 30 sets add 10 to 20 % of render time, two seconds of loading before the first frame,
   and about 45 MB of GPU memory per set. You share the GPU with other sessions, so stay under about 30
   sets in a scene, and reuse a set with other `scale_m`, `tint` and `seed` before loading a new one (the
   pictures are loaded once however many materials use them). `build.py --save` packs the pictures into
   the .blend: about 16 MB per set and 20 to 100 MB for an environment picture, saved in under a second.
   The farm needs nothing else; a packed file renders the same with the library absent (tested: the same
   frame differs by 0.15 % of full scale on average, which is noise).
9. **The maps in `~/assets/space/`**: `earth_day_8k.jpg` (no clouds), `earth_night_8k.jpg` (city lights),
   `earth_clouds_8k.jpg` (white = cloud), `earth_topo_8k.png` (land height, for bump), `earth_water_8k.png`
   (white = sea, for the glint of the ocean; lakes are missing), `moon_color_8k.jpg`, `moon_disp_4k.tif` (height
   in metres = 32767.5 * value - 10000), `stars_8k.exr` and `stars_4k.exr`. All are equirectangular with
   longitude 0 in the middle; load them with `assets.image(assets.path('earth_day_8k'), 'sRGB')` (data maps
   with `'Non-Color'`) onto a UV sphere. The Earth from orbit is a thin blue rim, a bright cloud layer casting
   shadows, a sun glint on the water and nothing else that glows on the day side.
10. **Rules.** Only what is in `~/assets`; nothing is downloaded, and no picture from the reference pack goes
    into the film. Say in your report which sets and maps you used and on what, so that a version with and
    without them can be compared.
11. **Scanned models, cut-outs and decals** (`~/assets/models/`, `~/assets/atlas/`, the `decal ...` groups of
    `pbr/`). A scan brings what a session cannot build: the outline and the dirt of a real rock, stump, fern,
    crate or chair. It cannot be specific: a scanned label says what it says, so keep such things out of
    close shots or turn them away.
    - **Choose on the sheets.** `~/assets/sheets/model_NN.jpg` shows every model under one light beside a scale
      (a blue person of 1.8 m, a red and white stick of 1 m, a yellow and black one of 10 cm) with its size,
      the number of things in it and its triangles; the models of a group stand together.
      `assets.find('model', 'crate')` gives names, `assets.info(name)['desc']` a line written by someone who
      looked at the model. Take a thing at the size it has: a scan scaled by more than about 1.5 gives itself
      away (moss as large as leaves), so choose a bigger rock instead of blowing up a pebble.
    - **A model is often a set**: six rocks, four ferns, the sixteen parts of a fence. `assets.model(name)`
      returns one object per thing, side by side as on the sheet; `only='rock03'` (the end of a thing's name,
      its number, or a list) picks, and a single thing comes at the world's origin. The origin of a thing is
      under it, on the ground: set `location`, turn it about Z. `info(name)['pieces']` says per thing its
      `size_m`, its triangles per level, and `origin` with `below_m` (how far it reaches under its origin):
      `'ground'`: stand it by its origin, what is below is roots or a buried foot and belongs in the ground;
      `'top'`: it hangs from its origin; `'inside'`: a part of a kit that is joined by its origin, or a thing
      for a wall (lift it by `below_m` to stand it on a floor).
    - **Instance, never copy.** Every call of `assets.model` gives new objects on the same mesh, material and
      pictures: a hundred calls cost a hundred objects and one mesh. For ground cover bring the things in once
      with `collection=False` and put objects on their meshes (`bpy.data.objects.new(n, src.data)`), or
      instance them with Geometry Nodes. Do not edit a shared mesh and do not `copy()` it.
    - **Levels.** `lod=0` is the scan, `1` about a quarter, `2` about a sixteenth of its triangles, with the same
      material. Use 0 only where the camera comes close; 1 from about 5 m, 2 from about 20 m. A lighter level
      of a plant has fewer leaves on the same stems. A thing that does not bear being made lighter (thin
      boards, wires, blades) has fewer levels: `info(name)['pieces'][i]['tris']` lists them, and a `lod`
      beyond the last gives the lightest there is. The trees are heavy (`info(name)['tris']`: 1.4 to 20
      million for a set): take one tree with `only=0` and the lightest level that holds in the shot, and
      remember that a set of trees also holds the loose twigs it was made of.
    - **Cut-outs.** `mat, cards = assets.atlas('acg_leafset012')`; `assets.card_mesh(name, card, bend=0.3)` is a
      small strip of quads of the leaf's real size, its origin at the stalk, lying along +Y. Leaf litter is some
      thousands of objects on a dozen such meshes, 5 to 15 mm above the ground, each turned and slightly
      tilted; leaves on a twig hang by their pivot. `~/assets/atlas/<name>/cards.jpg` shows every cut-out with
      its number. An atlas is one material and four pictures however many cards are used.
    - **Decals.** A set of a group that begins with `decal` (stains and leaks, road paint, damage, manhole
      covers, the ends of logs, scattered leaves) is one motif with nothing round it. Put a plane with UVs from
      0 to 1 a few millimetres above the surface, as long and wide as the motif (`info(set)['size_m']` is its
      width, `resolution` gives the proportion), and give it
      `assets.pbr(NAME, set, mapping='uv', break_tiling=0, variation=0, per_object=False, displacement='none')`.
      Tested on every decal set of the library over a grey floor: the motif shows and the floor round it.
    - **Cost, measured** (one H100, 1920 x 1080, 128 samples, a textured ground of 80 m under an HDRI):

           what stands on the ground                    objects  triangles  render   GPU memory  saved .blend
           nothing                                            0       -      4.8 s     4.2 GB       82 MB
           ground cover, 7 kinds of plant, level 0         1500    8.4 M     7.8 s     7.1 GB      238 MB
           the same, level 1                               1500    2.2 M     7.7 s     7.1 GB      235 MB
           rocks, stump, logs, branches: 8 models           120    4.1 M     6.6 s     6.2 GB      336 MB
           props: 12 models with 2k pictures                 60    1.1 M     5.4 s     4.9 GB      149 MB
           props: 12 models, 11 of them with 4k pictures     60    1.0 M     7.6 s     9.2 GB      920 MB
           one small tree 40 times, level 0                  40     56 M    10.5 s     4.9 GB      193 MB
           the same, level 2                                 40    3.3 M     8.4 s     4.7 GB      162 MB
           one pine of 20 m 30 times, level 0                30    248 M    22.5 s     6.3 GB      438 MB
           the same, level 2                                 30     23 M    12.4 s     5.1 GB      241 MB
           leaf litter: 6,000 cards from 4 atlases         6000    0.1 M     6.1 s     4.4 GB      110 MB

      Triangles are cheap when they are instances of one mesh: 248 million in view cost 18 s and 2 GB over
      the empty scene. Pictures are what costs. Every model brings its own: about 65 MB of GPU memory and 6 MB
      of saved file with 2k pictures, about 420 MB and 70 MB with 4k ones (`info(name)['res']` says which;
      thirty models that stand close to a camera are 4k). So take few kinds and many instances, stay under
      about fifteen kinds of model in a scene, and keep in mind that the GPU is shared. Leaves cut out by
      opacity cost render time by the layers the light passes: a pine at level 0 took nearly twice the time
      of level 2. Bringing a model in takes a second at most, also from the file of the pines (1.1 GB); saving
      took 1.2 s for the largest file here. A second render of the same scene took the same time.
