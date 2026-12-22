Two bulbs gild the steam against the blue lane in S1, the work tube pulls us from the wet sill into the kitchen in S2, and its reflection off the old tiles rakes the flour in S3.

- **S1** — The low western break paints blue silver across the hatch. `LOOK_Blanch` edges the first curl against a dim bay. `LOOK_Open door` and `LOOK_Under shutter` pick up rain rings.
- Keep the flue recess and the corners under the counters dark. `LOOK_Aisle` and `LOOK_Floor bounce` recover the hardware and worn paint.
- **S2** — `LOOK_Sill` puts a narrow reflection in the water lip. Check frames 1 and 15 after moving the opening camera.
- `LOOK_Copper` carries the west bulb onto the bamboo. `LOOK_Steam` crosses the stock. The lip goes out of view early, so try bringing focus to it before frame 30.
- `LOOK_Wireless` lifts the brass against the cooler wash stand. `LOOK_Passage` falls through the moving reeds onto the wet floor. Keep the rear dimmer than the radio.
- **S3** — `LOOK_Starch` grazes the folds from the southeast. Leave a clear path from the tiled wall past the meat dish. `LOOK_Tile return` catches the shadow side.
- `LOOK_Glaze` gives the moving bead a catchlight from just below board level. Check at frames 11, 30 and 60 after changing the bowl.
- The opals are 2700 K west and 2950 K east. The tube is greenish 4300 K, coals 1500 K, passage and grocer around 3200 K, repair shop around 5500 K.
- Keep the package lamp and emission prefixes. New lamps get repeatable variation by name. The visible cores and the power cast are balanced separately.
- To ease the grazing light by 10%, use `bpy.data.objects['LOOK_Starch'].data.energy *= .9`. For keyed coals adjust light data exposure in stops.
- AgX Medium High Contrast at +0.16 EV with 4880 K balance. Trim `scene.view_settings.exposure` in tenths, within half a stop across the cuts.
- The 180° shutter weights the centre of the exposure. Fine moving grain, halation and mist run on the CPU. Avoid a second lens layer or broad volumes.
- Five bounces, two diffuse, three glossy, four transmission, sixteen transparent. For more glass paths the close shot can call `filmlook.quality(scene, 'close')`.
- S1 frame 60 at 1920 × 1080, 24 samples, 1.51M base polygons on shared CUDA, identical set and shutter. Two runs took 5.7 s each without finishing, 6.0 and 6.4 s with mist and the CPU lens and grade.
- Times include sync, denoising and PNG, excluding Python assembly. Sampling took 1.84–1.86 s. Earlier checks at 1.37M polygons took 6.1 and 6.4 s bare, 6.7 and 8.3 s finished.
- Watch the cost of transparent steam, small bright reflections and skin scatter. Weak bounce lights have limited indirect paths.
