# Still open | Assembly handoff

Checked all three midpoints, S1 entry, S2 endpoints, the S3 cut and a 4K crop across the pass with base cameras and provisional light. No look or shot overrides here.
Object counts include empties, fixtures and animated parts. Face counts are source mesh polygons before modifiers.

## S1 exterior
- **ROAD** (56 objects, 119k faces) 972 flags, 34 pools and a grated gutter. No lights. Foam and leaves drift, twigs stir and puddle highlights shift.
  S1 lower centre has a strong pale column. The west gold reflection only really reads at the bottom edge and rings disappear under the tables.
- **BIKE** (621 objects, 95k faces) Two wheels, a loaded wire carrier and a wet cape. No lights. Cape, ties and detached drops move.
  S1 left at frame 60 shows just the basket and front wheel. Spokes disappear against WEST and the tyre merges into the road.
- **WEST** (424 objects, 102k faces) Three closed shops, a scale and baskets. Two dim window materials, no light objects. Pan, hem, paper, vines and drips move.
  S1 left, the pan shows above the cape at entry then vanishes against the shutters. At S2 far left the string bag reads clearly but little of the scale shows.
- **UPPER** (364 objects, 109k faces) Six garments on three lines. One varying 3.2–8.4 W TV light. Washing, curtains, leaves, gecko and hangers move.
  S1 top centre cuts off the waist of the trousers. White cloth reads well. Denim barely separates from the rail and the slab underside goes black.
- **EAST** (404 objects, 127k faces) Three fronts and five lane houses. Steady 8.4 and 9.5 W points. Blinds, quilts, gauze, plants and hat tapes stir.
  S1 right, good warm panes but the blind and door merge. Little separates the ground pots from the threshold under the hanging sieve.
- **LANE** (596 objects, 116k faces) 311 flags, 18 pools, nine wires and a laden cart. One 12 W service point. Foliage, umbrella, leeks and runoff move.
  S1 right of hatch, the bright grille carries the alley. Cart wheel and path vanish together below it. The lane narrows quickly behind the pole.

## S2 hatch and kitchen
- **STALL** (457 objects, 125k faces) Shop shell, hood, sill, two shared pendants at 42 and 36 W. The wonton sign rocks on a 3.8 s cycle.
  S2 upper edge nearly loses the corrugations. Lamp shades read as thin black rims around bright undersides. Very little apron detail survives below the sill.
- **FIRE** (1,085 objects, 118k faces) Range, stockpot, rack, three tiers and six spare lids. Coal point pulses around 2 W. Ladle, lids, cloth and bubbles move.
  S2 left third, the plume reads but the pot wall is flat in shade. The skimmer and plume obscure part of the fan at entry. Stock surface is below the sightline.
- **KITCHEN** (2,255 objects, 309k faces) Five shelves, ten bowls, radio, calendar and washstand. One 76 W tube. Fan, date flap, greens, tap and towels move.
  S2 right of centre, the lit 18 pulls hard against the dark fan. Radio is legible at 4K. The tube crosses a ladle handle late.
- **PASS** (531 objects, 103k faces) Blanch pot, 42-wire skimmer, two ladles, trays and wipes. No lights. Hooks carry swinging tools, droplets fall and water simmers.
  S2 centre left, the mesh reads at 4K but fades into steam at preview scale. The little pot rim reads against the pier but water is occluded. S3 rag competes with the upper curl.
- **SEATS** (183 objects, 143k faces) Two tables, seven stools and 31 chopsticks. No lights. Paper, umbrella, fan, greens, towels and splashes move.
  S2 lower left reads well down to the paper. By midway the legs are out of shot. S1 lower centre loses the blue stool and hanging umbrella against the apron.

## S3 and effects
- **BOWL** (245 objects, 293k faces) Six wontons, striped bowl and wet spoon. No lights. Four tails, rocking scallion, separating oil, soup and a descending bead.
  S3 lower centre, the front wrappers and filling blend into a warm mass. Tiny oil eyes and the bead below the blue lines lose contrast. The spoon is clear.
- **LIFE** (1,052 objects, 94k faces) 13 curling steam layers, 6,831 rain traces, 14 dripping channels and eight flying moths. Unsampled emission, no lamps or volumes.
  S1 fine rain is hard to see on the upper floor. S2 stock steam reads stronger than the thin plume at right. S3 final curl reads on wood but loses its upper edge against the striped wipe.

## Integration and budget
All 13 loaded and all 580 stand-ins were removed. 8,276 objects including cameras, eight light objects and 1,852,657 source mesh faces.
`finish.py` moves SEATS_seat_02 65 mm east only at its original placement with the LIFE channel present. Five runoff paths at X −1.25 crossed the seat. Retest found no crossings and the feet still touch ROAD.
The fallen stool stays down. Hook plates seat in the lintel. Both the spoon and the bowl rest at Z 0.910 on the STALL sill, as does the PASS pot.
`region_bowl.py` now removes spent parts in batches after combining their meshes. Assembly for BOWL went from 37.4 to 28.1 and 27.2 s, retaining 245 objects and 292,767 faces. No visual cuts.
S1 frame 60 at 1920 × 1080, CUDA, 48 samples took 10.6 and 14.5 s excluding construction. About 4 s each was scene preparation and 6–10 s was tracing.
Scaling just tracing by pixels and samples suggests roughly 70–115 s at 4K and 128 samples before final lens and grade. Shared GPU timings vary. Check shutter cost separately.
No thinning. KITCHEN has the most objects. BOWL adds thin subdivided skins and transmission. S3 took 6.4 s at 960 wide versus 6.0 for S1 and 5.6 for S2.

## Camera cautions
S1 basket rim just clears the sign at entry. Avoid holding on the black strip under the balcony or the cart base. Keep the bright lane window and enough ground to catch both streaks.
S2 avoid lingering under the sill. Keep the early chopstick overlap brief. Bowl centre is visible at frames 1, 16, 60 and 120, ending 56% across and 77% down.
S3 avoid the open floor and furniture feet along the top. WISP_CUT is clear at 33% across and 42% down at frame 120. Keep the dark wood behind it.
