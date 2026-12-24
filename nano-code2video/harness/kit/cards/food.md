# Card: food and liquids seen close

For whoever builds food, drink or anything wet that a camera comes close to. Reviewers of the last film said of the
bowl in the close shot: "plastic", "glazed porcelain dumplings", "black soup". Everything below was built, rendered
and looked at on this machine at 100 %; the helpers are in `~/kit/craft.py` (`import sys;
sys.path.insert(0, "/home/c2v/kit"); import craft`). The calls below are the whole recipe of the test bowl.

## Why food reads as plastic, and what real food has

1. **Thin layers let light through.** A wrapper, a leaf, a slice of onion is 0.3 to 1 mm thick: against a lamp its
   edges and folds glow, and what is inside shows as a darker, warmer core. An opaque white shape is porcelain.
   Use subsurface scattering on a mesh with REAL thickness (a sheet with Solidify), and light it from behind.
2. **Wet is not glossy.** Boiled food is wet, but its skin is wrinkled, so the lamp shows as many small broken
   highlights, never as one long smooth one. Rough coat (0.1 to 0.15), bump on the coat as well as on the base.
3. **Nothing is the shape you would model first.** A wonton is not a bun with a frill: it is a square sheet
   gathered round a ball, pinched, with four loose corners trailing; it lies on its side, sags, and no two are
   alike. Rings of scallion are squashed or cut open. Use a seed per piece and look at each.
4. **A liquid sits in its vessel.** It climbs the wall and every floating thing by a millimetre (the meniscus):
   that bright wet line is what the eye checks first. A flat disc of "water colour" cut by objects is a render.
5. **A broth is not tea.** Pale gold, clear enough to see the bottom dimly, with eyes of fat on the surface that
   catch the lamp, and bits floating in it. A soup that renders dark brown or black is a light-path mistake.
6. **It has been served.** Drops on the rim and on the table, crumbs, a spoon left at an angle, the bowl off-centre
   in the frame, one wonton half under the others, steam drifting to one side. Symmetry and centring say "model".

## The calls

    bowl  = craft.bowl('BOWL_bowl', (x, y, z_table))                      # 16 cm across, 6.2 cm high, foot ring
    level = z_table + 0.75 * 0.062                                         # surface of the soup, world z
    skin  = craft.dough('BOWL_dough')                                      # one material for all wontons
    ws    = [craft.wonton('BOWL_wonton_%d' % i, (x_i, y_i, level - 0.004), seed=i, dough_mat=skin) for i in range(6)]
    craft.tuck(ws, bowl)                                                   # no tail may stick out through the wall
    soup  = craft.liquid('BOWL_soup', bowl, level, craft.broth('BOWL_broth'), touching=ws)   # AFTER the wontons
    craft.scallions('BOWL_scallion', (x, y, level), 0.055, count=26)
    craft.flecks('BOWL_pepper', (x, y, level + 0.0002), 0.06, count=110, size=0.0007)
    craft.beads('BOWL_drops', [table_obj, bowl], (x + 0.07, y - 0.1, z_table + 0.2), 0.09, count=45)
    craft.spoon('BOWL_spoon', (x + 0.125, y - 0.045, z_table + 0.0024), heading=-0.6)
    craft.steam('BOWL_steam', (x, y, level), radius=0.05, height=0.22, density=2.5)
    bpy.data.materials['BOWL_steam_vol'].cycles.volume_step_rate = 2

- `wonton(name, location, size=0.08, seed, dough_mat, filling_mat, collection, filling=0.022, sheet_mm=0.6, heading)`:
  `location` is the centre of the filling: 3 to 5 mm UNDER the surface, so the head breaks it and the tail floats.
  Put them close, overlapping, at different depths (2 to 7 mm under), tails in different directions, heads within
  0.45 of the bowl's radius from its centre. 40 000 faces each at render.
- `tuck(objs, vessel, margin=0.002)`: pushes back whatever pokes through the wall or bottom of the vessel.
- `dough(name, color, wet_coat=0.6, thickness_mm, see_through=0.3, inside, wrinkles=1.0, lit_through=True)`: the
  wrapper. The filling shows through where the sheet lies on it (`wonton()` marks that). Also right for noodles
  and buns with `see_through=0`. Do not raise `wet_coat` to make it "wetter": it turns to glaze.
- `broth(name, color, depth_tint=10, oil=0.3, ripple=0.3, cloudy=0)`: soup, tea (`oil=0`), water (`depth_tint=0`).
  The eyes of fat drift and the surface swells slowly, in the file, with Python off.
- `liquid(name, vessel, level, material, touching=[...], rise=0.0012, reach=0.0035)`: fills ANY open vessel to a
  world height (a cup, the stock pot, a ladle, a wok, a puddle in a tray) and raises the meniscus at the wall and
  at every object in `touching`.
- `scallions`, `flecks` (pepper, fried garlic, sesame, crumbs: also on tables), `beads` (drops that sit on whatever
  is below them: rim, table, a rail in the rain), `spoon`, `bowl`. Every one takes `collection=` and a `seed`.
- Other foods the same way. Noodles: bevelled curves, `dough(see_through=0)`. Greens: a thin solidified leaf,
  subsurface 0.5, wet coat, paler rib. Meat: subsurface 0.6 and `vary()` with a large hue shift.

## Render settings that matter (measured)

One H100, the test bowl (6 wontons, 345 000 faces, steam), Cycles with the denoiser:

- **Transparent bounces: 8 or more** (`scene.cycles.transparent_max_bounces`, the Cycles default). The light reaches
  the bottom of the bowl and the filling through shadow rays that pass the soup and the dough. Brightness of the
  soup against that number: 8 -> 100 %, 4 -> 98 %, 2 -> 54 %, 1 -> 33 %. A look that lowers it "to save time"
  makes the soup black. Transmission bounces: 3 are enough (1 -> 97 %, 2 -> 99.4 %); total bounces 5; volume
  bounces 0; caustics may stay off, nothing here needs them.
- **Samples.** A whole 3840 x 2160 frame takes 0.71 s per sample: 91 s for 128 samples. 128 samples are clean at
  100 %, but the finest wrinkles of the skin soften; from about 200 they hold. A 150 s budget gives 190.
- **What costs** (1920 x 1080, 96 samples, whole scene 17.5 s): steam in front of the lens 30 to 45 % of the frame
  (12.0 s without it; `volume_step_rate = 2` takes a quarter off the steam's share with no visible change); light
  through the dough about 25 % (13.3 s with `lit_through=False`, 13.1 s with `see_through=0`); six wontons
  instead of three 15 %. Oil eyes, ripple, meniscus, flecks and drops: nothing measurable.
- **Steam** reads only against something darker than itself and lit from behind or the side. Seen from above over
  a white bowl it is invisible and still costs its share: then leave it out, or lower the camera. Density 2 to 3
  for a column the width of a bowl (5 was a solid white cone).
- **Light**: a soft lamp behind and to one side (thin edges glow, steam reads), a weak cool fill from the camera's
  side, one small bare bulb for the sharp highlights that say "wet". Keep the big lamp out of the direction in
  which the liquid mirrors it to the camera: we had half the soup as a white sheet that read as milk.
- **Focus**: at 35 cm with a 70 mm lens, f/4 holds about one centimetre, the head of one wonton; f/2 holds 3 mm
  and the bowl turns to mush. Use f/4 to f/5.6 and focus on the nearest head, not on the centre of the bowl.

## Mistakes we made, so that you do not

- **Porcelain wontons**: a smooth coat (roughness 0.07) on a smooth shape. Fixed by a rough wrinkled coat.
- **Black soup**: shadow rays tinted on top of the absorption, density 22 per metre. Leave the tint to the volume
  (10 per metre for a broth), keep 8 transparent bounces, and check that the bottom of the bowl is visible.
- **A tail through the porcelain**: a wonton near the wall, its tail pointing out. `tuck()`.
- **Chunks instead of rings**: scallion slices taller than wide read as white blocks. Slices are 1 to 2 mm thick.
- **Bun shape**: a blob standing upright with a frill round its waist. See point 3.
- **One colour**: every wonton the same white. `dough()` shifts each object; the filling adds pink blotches.
- **Everything centred**: bowl in the middle, wontons in a ring. Push the bowl off the lens axis, crowd one side,
  let a tail hang over another wonton. And the 20 cm of table round the bowl are in the frame: drops, crumbs.
