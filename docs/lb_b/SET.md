# One more portion | assembled kitchen
All 14 packages loaded and all 440 stand-ins came out. There are 4,299 objects including cameras, 1,512,713 source mesh faces and seven lamps.
These observations use base cameras and lights before look.py. Counts below are objects. Only REAR, HATCH, FIRE, ELM and SHOPS have lamps. Frame numbers restart at each cut.

## Through the cameras
* ROOM · 33. Two lime walls, roof runs, cement and two grates. Two peel scraps flex and wet reflections shift.
  S1 low centre shows the drain well but the dark patch behind it loses the tread marks. At 1 the coal reflection on the floor at right forms a conspicuous orange spot.
* REAR · 62. Larder with 62 provisions, sink and return. One 18 W passage point. Two reed banks part, towels and keys shift, tap drips.
  S2 centre at 60 shows the open curtain against a nearly blank brown panel. The trap and bottom shelf disappear in shadow.
* HATCH · 661. Front wall, hood, sill and sign. West/east points 42/36 W. Sign, catch, keys, brush, tie and trivet swing.
  S1 upper third loses both green shade tops into the awnings. The right jamb clips outer stroke tips early. Both characters read clearly by 60.
* PASS · 276. Little pot, damp footprint, two cruets and orders. Waves, foam, 26 bubbles, beads, rag and chits move.
  S2 lower right at 1 has a broken wet highlight over visible grain. At 60 the ring looks almost solid brown. The white reflection to its right competes as focus leaves.
* FIRE · 552. Range, open stockpot, kettle, flue and tools. One 1500 K grate point varies 3.26–6.35 W. Coals pulse, clinker falls, fan turns, stock heaves and beads slide.
  S2 upper left at 1 shows the gold crescent, already soft. At 60 the near grip reads well but the smoked base merges into the range.
* BAMBOO · 322. Three tiers, teak rack, 24 shelf vessels and ladle. Fan, towel, herbs, tools and four beads move.
  S2 left at 60 shows only a slice of the baskets beside the pot grip. The vapour reads against the crock. S1 right shows all tiers until the edge crops them late.
* ELM · 831. Four bench planks, nine hooks and south prep. One 76 W task area. Towel, scallions, slips and hanging tools stir.
  S1 left has strong detail in the hooks and jars but the towel merges with the lit tabletop at 60. In S2 at 112 the onion tips graze the lower right bowl in projection.
* CHINA · 161. Stacks of six and four, six spoons, five saucers and 23 sticks. Hook water releases at 31 and 105, splashes and spreads. Ties flex.
  S2 right at 112 resolves both stacks but the board hides the feet, the stripe spacing looks very uniform and the tiny drip has little contrast against the green jar.
* DIAL · 512. Cupboard, radio, date block and receipts. Steady emissive dial only. Page and ink bend together, five slips flutter, key tie sways.
  S2 upper right at 112 shows the grille weave and turned corner well. The 18 washes to coral and the tuning scale is close in tone to the brass.
* RINSE · 43. Empty bowl, pork dish, paddle and six loose skins. The running bead gathers drops, inner bead grows and top skin lifts.
  S3 right at 19 shows the bead crossing the stripe. It fades against the wet bench by 60. The bright inner wall loses crazing and the pork barely enters at upper right.
* FOLDS · 25. Scored board, six filled wrappers and starch. Tips and stuck grains lift near 32, 54, 96 and 101.
  S3 centre at 60 has distinct tails but four similar pink domes. At 32 the drag lines left of the nearest fold resolve better than the lifted front tip. Focus is on the shoulder.
* STREET · 97. Slate, 18 pools, valve covers, gutter and stall furniture. Wet normals flow, foam and leaves drift, paper and sprig flex.
  S1 shows a slim strip above the sill. At 120 the rings resolve well at 4K but line up in a row under the left bay. Keep the broken gold reflection through the centre.
* SHOPS · 233. Seven bays. Swinging 42 W grocer area and fixed 30 W repair area. Awning, blinds, laundry, leaves, bundles and fan move.
  S1 centre has depth. The bay left of it is very dark behind the small plume. The sign and stock steam obscure the repairer's right side.
* LIFE · 488. Three plumes, nine wisps, 4,342 rain paths, 85 wave meshes, two eave trains, 13 insects, ladle drops and airborne flour. Emissive glints only.
  S1 opening curl grazes the jamb and makes a tight spiral. S2 at 60 the drop reads at 4K near (0.33, 0.33) but is easy to miss wide. S3 motes vanish against pale dough.

## Integration and cost
* finish.py takes 5 mm off the top of HATCH's inner rain ledger to clear ROOM's pipe flange. Its lower edge still covers the tin join.
* At the SHOPS steps it moves one STREET leaf with vein, one stem and five stones 81 mm towards the road and seats them on the paving. It skips missing objects and checks for contact first.
* No builder modules, cameras, lights or sampling changed. No thinning. Leave shallow contacts at wet films, hems, wall mounts, steam sources and step foundations.
* CUDA S1 frame 60 at 1920 × 1080 and 48 samples took 9.6 and 9.5 s excluding construction. Rebuilt 960 × 540 midpoints took 6.6 / 5.4 / 5.8 s. Allow about 30 s for assembly.
* FOLDS is largest after modifiers at about 433k faces. ELM has the most objects. No large volumes. Roughly one minute at UHD and 128 samples by pixel and sample scaling after fixed overhead. Final shutter and look costs are unmeasured.

## Camera limits
* S1 keep the opening curl at (0.332, 0.422). The ladle grazes the pot in projection there and clears on the move. The grate gets cropped at the bottom late.
* S2 use the high opening for the broth. By the 56.4 drop the pot hides much of the steamer. Avoid lingering on the dark sink base or the plain wall beyond the little pot.
* S3 all six separate at 1, 60 and 120. Keep the bead in profile on the right and leave space below the nearest tip. Check the front pinch at 32 before pulling to the back pair.
