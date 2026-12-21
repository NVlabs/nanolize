# North Spur 17 | Shared construction contract

Read SYNOPSIS.md, your entry in regions.json and the constants at the top of base.py. They are the survey. Use the same set in all three shots. The boxes in the preview are disposable guides. A package works alone with stand-ins just as it works in the complete build.

## Delivery

Write `out/region_<lowercase id>.py` with build() taking no arguments. Import base. Create a single scene-linked collection named exactly as your ID, with every object of yours in it, including helpers and lights. Every object, mesh, curve, material, image, node group, light datablock and subsidiary collection starts with your ID and an underscore. The root collection alone is the bare ID. Name every light object `<ID>_LAMP_<name>` and every emitting material `<ID>_EMIT_<name>`, even tiny LEDs. Set stable seeds. Leave other packages, proxies, cameras, frame settings, render settings and world alone. Avoid global select/delete, context-dependent operators, shared-name materials, imports from another builder and dependencies on build order. Keep build() under about 40 seconds. Generate everything by code. Pack any generated images in the file. No external assets, brand names or logos.

## Survey and ownership

Metres, right handed. +Z up. +X right along the facade. The cameras face roughly +Y. A sign looks towards -Y, with its top towards +Z. FRONT is the outside wall face at y=0. Inside is positive Y. A larger negative Y is farther outside. Tuple bounds give min and max. Use base.CAM_PATHS and the actual previews for sightlines. Boxes in regions.json are bounding envelopes. Ownership inside them follows the surfaces and attachment points below. Empty space between disconnected parts stays empty. Have your own bolts, gaskets, supporting brackets, surface dirt, edge ice, water film and snow load. Sink contact edges a few mm into their hosts or use a real joint. Never lay two faces in the same plane.

* YARD owns grade(x,y) within YARD_X and YARD_Y, including the entrance path, drift banks around all assets, bootprints and wheel tracks. RIDGE continues it everywhere outside, including the approach at the very bottom of S1. Meet exactly on the rectangular seam, easing added relief to zero there. Keep the apron around feet, steps, wheels and shovel close to grade. YARD may bank snow onto their bottom edges. Leave DOOR's step top and FEED's shovel face exposed. All elevated snow belongs to its supporting object.
* FENCE runs on FENCE_X and FENCE_Y with a through gap at GATE in the front only. It owns POLE, windsock and overhead service wires to SERVICE on the roof. SHELL makes the masthead insulator there. TRUCK sits on WHEELS in its rotated footprint. PLANT owns the tank and generator island and only a narrow tray bridge outside that island. FEED supplies ENTRY and ends its harness at TRAY_START. PLANT spans via TRAY_ELBOW to TRAY_END. MAST receives these cables and goes up inside the tower. Match FEED_D jackets to TRAY_PORTS (tangent +X) at the wall and MAST_PORTS (+Y) at the tower. PLANT alone supplies the rail structure and supports between these planes.
* MAST owns the footings, four tapered chords, steelwork, climbing gear, vertical coax, guys to GUYS and the loose loop. RIG owns everything mounted outboard at its antenna stations including collars, projecting arms, short leads into chords, the crown above MAST_Z and both beacon assemblies. Use mast_chord(i,z) and MAST_BAYS. GUY_HEADS pair with GUYS in order. Keep the west dish sweep, guy lines and antenna clearances open.
* SHELL makes the building with two real through openings DOOR_X by DOOR_Z and WIN_X by WIN_Z. It owns the slab, wall finish, all roof edges, eave icicles, FLUE, side and back walls and the interior background. No extra front props. DOOR fits the first hole, step and lamp, using the facade from x=-1.82 through +.055. FEED has two separate front strips FEED_L and FEED_R, including tools on their ground. FRAME fits the second hole, projecting at most 60 mm to either side. It also owns the two secondary rack bays on the right at AUX_X. Leave openings clear of unrelated pipes, icicles and snow. Keep SODIUM_CLEAR free for DOOR. SHELL lands the seven thawing ice tips at DRIP_TIPS and LIFE starts water a millimetre below them.
* Clear glass on CLEAR_X by CLEAR_Z, outer surface GLASS_Y, extends inward GLASS_T. GLASS alone owns the pane, frost and adhering water. Bury glass edges by GLASS_BITE into FRAME's inner seals. FRAME builds metal surround, seals, reveals, sill and their snow. The jamb returns behind the pane may reach x=.298 on the left and x=1.82 on the right to close the side gaps. Leave clear aperture unobstructed. Keep bottom and head trim behind the pane short of y=.070 so they clear the instruments. No bars across this inspection window. RACK is the left bank at RACK_X. Its instrument face at RACK_Y almost touches the heated pane. The lower-left pane is seen at submillimetre resolution. The ray to METER crosses the glass at x=.563, z=1.238. Keep a radius of .085 m transparent there, also a clear view through x=.67 to .76 near z=1.23 onto LED_FIELD. Concentrate frost at the left and bottom and give it individual fronds reaching into shot.
* Treat OPTICAL_X by OPTICAL_Z as perfectly clean transmission between fine deposits. Build optical surfaces only where they change rays. Taper the thin glass and the reflection into this clear section without a visible seam. Only distinct drops, streaks and grains cross the sightline here. This saves bounces and allows opaque material-override views to see both the ice and the dial. A solid transparent carrier across this region would conceal RACK from the diagnostic cameras. Include genuine glass thickness at the outer frame and real refraction in the moving water.
* LIFE owns airborne weather outdoors only, from above RIDGE to the eaves and lens foregrounds, exhaust from EXHAUST and FLUE, detached eave drops and airborne powder. Avoid glass, interiors and large flakes in the short S3 sightline. GLASS owns water touching the pane. YARD owns changing snow in prints. Only the look session may add scene-wide haze. No package adds a global volume. The look owns sky, broken moving cloud cover, moon and all fill. Frame the beacon with a darker opening between cloud layers.

## Wear, colour and legibility

A working repeater, several decades of repairs with present-day electronics. Pale mineral concrete, violet shale, dark reds in rust, olive steel, varied zinc, tobacco stains, old off-white plastics. Break the family with a cobalt plastic shovel, vermilion windsock and raspberry-pink cable repair at the meter. Slightly different paint batches, replacements and improvised fixes. Scrapes where touched, salt runs below fasteners, wet at heated metal and thresholds, dry powder on top and uphill rime on -X faces. Wind carries snow right and a little inland. SNOW_RGB and CRUST_RGB are shared linear diffuse references for new powder and compressed snow. Vary them with local history and use ICE_IOR for clear ice. Keep relief, translucency and gloss changes local to their causes. Give thin things thickness, joints a reveal, corners real bevels and repeated things several profiles. Avoid whole rows of equal spacing except manufactured holes and markings. Use concise legible markings, site number 17, DC bus 48 V. Keep them plausible in scale and density.

At 4K each pixel spans roughly 6 mm at the S1 hut, 1.8 mm on S2 steel and 0.16 to 0.21 mm on S3 ice and instruments. Check a 1:1 crop for your smallest visible details. The inventory is a floor. Count individual features in joined geometry, instances and procedural patterns. Disorder counts are instances within or additional to inventory. Spend the most detail where visible. No placeholders in a delivered region.

## Where to look

Approximate frame 60 crop windows are in build.py order, left and top first. The framing can change a little in the shot pass. Carry detail past the crop.

|Shot|Subject|Useful 4K crop|
|---|---|---|
|S1|Wind below the lines, truck and left gate|.03 .57 .35 .96|
|S1|Mast head and tracking dish|.585 .015 .825 .45|
|S1|Front guy anchor, diesel and right gate|.56 .57 .99 .99|
|S2|Lamp, ice and head of door|.195 .0 .50 .39|
|S2|Shovel, threshold and last prints|.085 .635 .50 1.0|
|S2|Inspection window and entry cables|.515 .17 .965 .625|
|S3|Gasket, dendrites and switch guards|.025 .515 .415 1.0|
|S3|Dial, runnels and traffic lamps|.39 .13 .825 .715|

Construction cameras have depth of field off. On S3, preserve submillimetre detail on both the glass and faceplate when choosing focus. The nominal focused distance between layers is .755 m at mid-shot.

## Light, cost and motion

Set only the practical sources assigned below. Watts are starting Cycles energy values. Match visible emitting surfaces with the lamp motion. Tiny indicators and distant sources can use material emission alone with cycles.emission_sampling set to 'NONE'. For weak lamps use at most one indirect bounce. Keep animated power on lamp data and node sockets for the look team to scale. No package adds a beauty light. The base includes five illustrative practical lights, each removed with its proxy. Use distinct names for the final lamps and emitters without the word PROXY.

|ID|Polygon budget|Light objects and starting power|
|---|---:|---|
|RIDGE|180000|0|
|YARD|190000|0|
|FENCE|100000|0|
|TRUCK|180000|0|
|PLANT|110000|0|
|MAST|125000|0|
|RIG|135000|2 red points at 3 W peak each|
|SHELL|130000|0|
|FEED|140000|0|
|DOOR|145000|1 sodium at 72 W|
|FRAME|135000|1 cabinet strip at 11 W|
|RACK|265000|1 meter light at 0.88 W|
|GLASS|230000|0|
|LIFE|75000|0|

Aim for 60 to 120 seconds per 4K frame across the whole scene. Budget evaluated geometry sensibly, including bevels and curves. Batch static pieces by material or function, reuse data, instance repeated detail. Keep real object counts in the low hundreds per package where possible. Use efficient shaders, limited transparent stacking and no full-screen ray tricks. Check --only YOURID before handing off.

All animation lives in the saved file, frames 1 through 120 at 24 fps, sampled in any order with auto-execution disabled. Use keyframes, cyclic or noise F-curve modifiers, animated material values, shape keys and Geometry Nodes Scene Time. No handlers, drivers, runtime Python or unbaked simulation. Give each moving assembly a proper pivot and its own phase. WIND is the direction of travel. GUSTS are broad peaks at 26, 78 and 106. SAG marks the power falter at 68, catch at 70, second dip at 74 and recovery from 79. POWER_KEYS gives the relative power envelope at the door and dial. FLASH is the beacon rhythm on a protected circuit with relative intensity from BEACON_KEYS. Both key lists contain (frame, multiplier) pairs. Proxy animation is disposable. Rebuild all assigned motion in your own collection. Allow readable travel and brightness changes across substantial areas. Shape quick flakes along their velocity so they read without global motion blur. Keep actions visible beyond just the middle frame.
