# North Spur 17 | Integrated set
All 14 packages loaded. The build removed 572 proxy objects. The assembled file has 1,162 objects including instance sources, 1,970,738 source polygons and five lamps.
Observations use the construction cameras and base light, before the lighting and shot passes. Counts below are objects and source mesh polygons from build_report.json.

## Package notes
- **RIDGE** · 27 / 178,980. Three ranges, approach cut and 7,163 grit instances. No lamps. Sedge bends and snow moves in nine gullies.
  S1 left of centre, the high peak and next shoulder merge at their bases. The peak competes with the windsock and the lower dark bedding loses separation behind the truck.
- **YARD** · 15 / 189,125. 53 banks, two ruts and 30 sole marks. No lamps. Powder fills tracks, grass bends and scraps twist.
  S2 bottom centre, the heel edges disappear into wet rubble, so the filling is hard to see. The right bank below the window has a broad smooth crown.
- **FENCE** · 98 / 98,929. 41 posts, 44 panels, two gates and pole. No lamps. Sock, wires, tape, chains and RF notice move.
  S1 lower right, overlapping gate mesh, diagonal brace and notice obscure the diesel fittings. The left warning clips by mid-shot and most of the RF notice leaves frame by the cut.
- **TRUCK** · 40 / 176,998. Crew cab, ladder, coils and four cases. No lamps. Tarp, strap and whip flex.
  S1 lower left, the pole and gate hide much of the moving bed canvas. The near rim fades into blowing powder. At 4K the blank front plate stands out against the detailed grille.
- **PLANT** · 54 / 102,762. Diesel tank, generator, eight coax runs. No lamps. Pilot emissions change, cap chatters, chain, tag, returns and tape move.
  S1 right, the gate post crosses the tank and the generator is largely hidden. S2 upper right, only a sliver of the hanging A8 tag shows under the first tray clamp.
- **MAST** · 47 / 117,012. Ten bays, three stays and eight feeds. No lamps. Guys, guards, loop, seal and cut lead move.
  S1 right, the loose feeder's thin return fades against the mountain. The front guy crosses the small Yagi and is fine above its striped sleeve. S2 clips the grounding gear at far right.
- **RIG** · 47 / 116,223. Two dishes, radome, five panels and three whips. Crown and East are blinking 3 W red points. West dish slews, whips, booms and leads flex.
  S1 upper right, crown hardware bunches into one silhouette. The lower beacon is close to the fixed rim in projection. Check both flashes against the chosen sky.
- **SHELL** · 114 / 120,990. Hut, service room, three vents, 97 icicles. No lamps. Turbine, loose flashing and seven beads move.
  S2 top, short ice tips disappear against the mottled wall. The long tips beside the lamp read better. Below the sill the bare wall strip is much quieter than either side.
- **FEED** · 108 / 124,761. Eight feeders, six returns, service panels, tools and pail. No lamps. Pilot, needle, pendulum, tags, wrist loop and tools animate.
  S2 lower left, the glove clears the snow but the spill and most pail lettering are buried. At right the return overlaps dark loops and its travel is hard to follow.
- **DOOR** · 111 / 105,124. Four hinges, lock, intercom and landing. Sodium point 72 W with matching flicker and dips. Test tag, chain, tape, water and tread snow move.
  S2 top centre, bright diffuser detail washes out inside the cage. Low on the door, kick plate scratches and the slushy grate compete with the small tag.
- **FRAME** · 106 / 130,430. Sash, seals, two auxiliary bays and 224 pilots. One 11 W work strip. Strip, pilots, readouts and two water beads animate.
  S2 right of centre, the top of both bays blurs into the strip reflection. S3 extreme right, the digital display is clipped and brighter than its neighbours.
- **RACK** · 34 / 229,519. Eleven modules, DC meter, 24 jewels and six guarded switches. One 0.88 W meter area. Needle, ladders, alarms, display, fan and seal animate.
  S3 bottom left, frost hides the first guards and part of RF GAIN. LINE, BATT and RESET are legible but dim. At frame 70 the needle is clear near 39 V and the amber row reads well.
- **GLASS** · 137 / 225,430. Pane, crystal branches and 26 running drops. No lamps. Trails narrow and the thaw margin changes.
  S3 bottom left, dense ice reads as one grey mass in the reduced view. At 4K the longest fronds show regular straight stems. Central runnels lose contrast over black metal.
- **LIFE** · 221 / 54,455 including 43 instance sources. 46,094 seeds, seven dripping tips, spindrift and exhaust. No lamps. Snow, spray, plumes and eddies all move.
  S1 roofline, flue breath is faint against the ridge. S2 the streaks read over dark steel but disappear across the sill and pale foreground.

## Assembly and cost
- No builder modules, cameras, lighting or sampling settings changed. Keep region_shell_weather.py with SHELL.
- finish.py moves the fixed east dish 22 cm along +X to clear the mast chord and patch leads. The cradle extends with it while its two rear clamps stay on the tower.
- finish.py retargets LIFE's baked drops and four splash origins to FEED's rolled scoop lip and ten more splashes to DOOR's snow above the grate. The original release times and tips stay fixed.
- FEED_Pendulum cut 21 mm into YARD at frame 71. finish.py lowers a narrow strip of snow by up to 32 mm across all deposit layers. The cable keeps its length and both attachments.
- Reopened with scripts disabled. Both dishes clear the mast and moving cables, and the return clears the bank across 120 frames. All 14 splashes coincide with the drops and surfaces at impact.
- CUDA S1 frame 60 at 1920 × 1080 and 48 samples took 8.4 s and 8.7 s excluding assembly. The integrated rebuild took 30.5 s including 0.3 s for finish.py. Final 960-wide previews took 4.4 s, 4.7 s and 5.0 s for S1–S3.
- GLASS builds in about 6.7 s. Its transmission and frost over RACK and the instanced LIFE storm are the main areas to watch. No global volume or excessive lamp count. No thinning needed. Final 4K cost depends on the selected look.

## Camera cautions
- S1 keep room above the crown and left of the sock. Avoid lingering over the right gate mesh or trying to see the generator through the RF plate.
- S2 keep the grate, shovel and last heels on screen. Avoid the extreme right gap past the cable tray and the cropped left edge of the mains cabinet.
- S3 favour the clear needle path, repaired pink lead and distinct frond tips. Avoid dwelling on the extreme right display or the dense frost at the bottom seal.
