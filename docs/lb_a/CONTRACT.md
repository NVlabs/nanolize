# Still open • department handoff

Read BIBLE.md and SYNOPSIS.md. This is scene A, Guangdong, 18 September 1986 at 18:42. No people, human shadows, brand names or modern fittings. Limit lettering to the two characters for “wonton” on the shop sign, the date on the shared calendar and the tiny station markings inside. The room is still working. The street is closing up. Every new thing should help tell those two stories.

## Build and names

Work only in your own `scenes/lb_a/region_<lowercase id>.py`. Importing must create nothing. Provide build() with no arguments. Use private deterministic seeds. Everything made here by code, no downloaded assets, external fonts, AI pictures or external files. No dependency on build order or on the presence of a neighbour. Do not edit another package, existing datablock, shared.py, base.py, world, compositor, camera, render settings or proxies. build.py drops your `PROXY_<ID>` on success. Check the report for actual success. Look for the physical join against stand-ins, then against the live set.

Make one collection named exactly `<ID>` directly under the scene root. Link all your objects there. Every object, mesh, curve, light data, material, node group, image and additional collection starts with `<ID>_`. Name all actual light objects `<ID>_LAMP_...` and every material that emits, including visible emitters with sampling disabled, `<ID>_EMIT_...`. Use short descriptive suffixes. Give every shared factory a different prefix. The optional context manager below creates the collection, gathers new objects and normalises names including shared lamp internals on exit. Pass the collection explicitly to factories. Name unusual emitters such as custom groups yourself.

    import base, shared

    def build():
        with base.package('PASS') as col:
            pot = shared.pot(small=True, prefix='PASS_small_', collection=col)
            # Add the rest of this package here.

## Survey and seams

Metres. Z up, +Y north into kitchen, +X east and frame right. Road datum at (0,0,0) on the front wall axis. Angles in radians. Rectangles in base.py are xmin, xmax, ymin, ymax. Use the constants there and the default shared factory transforms for every join. regions.json boxes are bounding envelopes. Ownership within them is restricted to the following solids and anchors. Never fill a whole envelope. Butt walls at borders, no overlapping coplanar faces. Give hung things real mounts, leave clearance for their swing, and seat feet in the surface by 1–2 mm. Preserve intentional offsets on the shared props.

* ROAD owns ROAD_RECT to ROAD_Z and its thin debris and water. Keep clear at feet. LANE picks up at Y zero between LANE_X. WEST ends at X −2 and EAST starts at 4.6. EAST supplies EAST_APRON past the end of ROAD. They can dress their own frontage on ROAD_Z. LANE owns the alley slot up to LANE_END, west rear row at Y 5.48 onward and north stop beyond LANE_END. Only LANE spans the slot. Attach cross wires to WIRE_ANCHORS along LANE_WIRES. Adjacent lots recess wall details within their own bounds. Keep the mouth legible.
* STALL owns the shell on SHOP_X and SHOP_Y, FLOOR_Z through CEILING_Z, fixed wall finishes, exterior pier hardware, sill, sign, lamps and hood. UPPER starts at CEILING_Z with the slab and its projecting balconies. UPPER owns washing. Leave the opening completely clear except for shared trim and the assigned props. No wall penetrations by other packages.
* In the clear room use FIRE_RECT for FIRE, PREP_RECT and REAR_RECT for KITCHEN. Leave the central aisle empty. The east bench continues into the rear zone. FIRE owns the range, stockpot and rack, KITCHEN the tube, fan, cupboard, calendar, radio and bowl stacks. No chopping board or raw batch yet.
* PASS owns movable goods on SILL_RECT above SILL_Z and hooks on the lintel, excluding BOWL_RECT. BOWL owns everything loose inside that rectangle, including the spoon. STALL owns wood and old scars right under both. No blank second counter surface. BIKE and SEATS sit on ROAD_Z at the named anchors. Keep all customer furniture north of Y −2.4.
* LIFE owns exterior rain, the air above the three hot vessels, moths, falling eave water and impacts on POOLS, with rings just above WATER_SKIN_Z. ROAD supplies those skins and the channel flow. Leave the centres open, including the two under DRIP_X. Keep steam away from the lens and above the liquid. Only LIFE may build local volumes. Scene air, if used, belongs solely to look.py.

## Cost and practicals

Aim for a 4K frame in 60–120 seconds on CUDA. Each build() should take under about 40 seconds. The mesh budgets below count source polygons including shared parts. Keep evaluated geometry close, use modest bevel and curve resolution, instance repeated details, and batch small parts by material. Avoid high subdivision away from food, layered glass, shader AO or bevel over broad areas and clouds of tiny sampled emitters.

| ID | Faces in thousands | Light objects and starting power |
| --- | ---: | --- |
| ROAD | 135 | 0 |
| BIKE | 110 | 0 |
| WEST | 105 | 0 |
| UPPER | 115 | 1 TV bounce ≤9 W |
| EAST | 130 | 2 recesses ≤10 W each |
| LANE | 125 | 1 service bulb ≤12 W |
| STALL | 170 | 2 shared pendants 42 W west, 36 W east |
| FIRE | 130 | 1 coal point ≤3 W |
| KITCHEN | 330 | 1 shared tube 76 W |
| PASS | 160 | 0 |
| SEATS | 170 | 0 |
| BOWL | 380 | 0 |
| LIFE | 95 | 0 |

Use shared built-ins once, keep their colour and steady output. Other practicals only where motivated in your brief. No extra fill, sun, rim, exposure or grade from builders. Lighting should balance the named lights and preserve the blue twilight, silver west and the warm trail on wet stone. Keep transparent bounces at least eight through soup, no black transmission. The base sky is provisional. The two pendant bulbs, the tube and the small alley bulb already have temporary lights in their own proxy collections. These disappear as their packages load. For accurate inspection the base stores focus distances and aperture values with camera DOF off. Shot and look teams handle lens effects, depth of field, grain and shutter cost. CPU compositor only.

## Finish and time

Use shared.linear once on sRGB paints. Indigo air, varied slate granite, faded bottle enamel, tea wood and smoked lime. Accents are seal red lacquer and calendar, ink blue china and a worn stool, shoot green scallion and a few leaves. Protect the colour variety of old brick, dull nickel, split cane, washed cotton and replaced paint. No single colour or roughness per surface. Outside is waterlogged under fresh drizzle. Under the hood there are splash zones and dry shadows. Inside, greasy film near heat, polish along hand paths and dust only in shelter.

Build the listed inventory and disorder counts. Put the finest detail on visible parts. Cluster things by use. Tilt, mend, replace and leave one in eight out of place. Respect gravity. Give edges thickness and highlights, dull contact patches, chipped corners, fibres and fasteners. Aim for many legible 2–30 pixel details and a story of use every two metres. Check a 4K crop at your nearest view.

All motion lives in the saved file through frames 1–120 at 24 fps. Use keys and F-curve cycles or noise, shape keys, animated shader values or Geometry Nodes with Scene Time. No handlers, scripted drivers, unbaked simulations or cache dependencies. Start before frame one and continue past 120. Wind pushes east and slightly north. Stagger gusts and drop phases. Give movement real screen area through cloth, reflections, steam and liquid. Check frames 1, 60 and 120 with the same camera. No flickering pendants. At the cut hold a thin rising curl one third across and 42% down, with a warm ellipse under it and cool light beyond.

## Camera and cut notes

CAM_PATHS gives start and finish, each a pair of camera position and aim. The 36 mm horizontal gate has 22, 29 and 57 mm lenses. The base keys location and XYZ Euler rotation on the camera object, and focus distance on its data. When replacing a move, account for both actions. Keep the chosen camera inside camera_zone and check the subject throughout. The wide reveals the hatch past spokes in the first half. BIKE_LIMIT_Y keeps all bicycle parts behind S2. The western chopsticks graze the sightline in the first seconds of S2. Leave the departing table and both sides of the lip legible.

For S3, WISP_POS is on the rising path. WISP_CUT projects to (0.33, 0.42) in the final frame, measured from top left. The ray meets the wood at WISP_BACK. Keep a darker strip there between the rim and the faded blue cloth at RAG_POS. Preserve the spoon and both stripes even as the base of the foot slips out of view. Protect the food and the curl from excess defocus. The proxy uses shared china and a low subdivision version of the common six folds to check transmission. BOWL replaces it all. LIFE's stand-ins are empty markers so no solid geometry blocks the effects.
