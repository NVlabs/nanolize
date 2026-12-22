# Still open • last light in a wet street
Two pools of tungsten guide us over wet flags to the pass, where greenish light from the kitchen catches the steam and glints in the broth.
- **S1** takes its key from the serving lamps. `LOOK_West return` and `LOOK_East return` stretch their reflections across the paving when the bulb images slip below the frame.
- Leave the shutters and balcony undersides dark so the stall stands out. A rose transom, silver on the bicycle and a shifting TV reflection across the lane reveal detail in those shadows.
- **S2** uses the warmer west bulb for the stockpot and the east bulb for the sill. `LOOK_Skimmer` grazes the mesh. Keep the fan below the brightness of the steam.
- **S3** has a low gold key from behind on the left and a cool line in the broth. Keep the wood above the rim dark behind the curl at (0.33, 0.42) and the floor beyond it blue.
- The west and east opals stay at 2700 and 2950 K, trimmed to 47 and 35 W. Reflector emission falls off toward the lip. The green 4300 K tube runs at 21 W and the coal stays at 1500 K.
- Other rooms mix 3200 K tungsten and 5500 K daylight, with a mint service bulb and a violet-blue TV. A fixed seed varies local fixtures by up to 300 K and one third in power.
- AgX Medium High Contrast at +0.39 EV throughout. For a tighter shot try a tenth of a stop on `scene.view_settings.exposure` and keep all three within half a stop.
- For hot folds multiply `bpy.data.objects['LOOK_Shaded gold'].data.energy` by 0.85. Trim `LOOK_Broth silk` separately for liquid glints. Adjust `_LAMP_` power independently of visible `_EMIT_` glass.
- Keep objects in their package collections for light linking. The CPU compositor adds distance mist past 4.64 m, bloom, lifted print blacks, halation and fine moving grain. The 180° shutter is on. Set focus per shot.
- A small test volume at the hatch speckled the ceiling and washed out the alley. Keep that out. Wet food and overlapping transparent layers are already costly.
## CUDA check times
Frame 60 at 1920 × 1080 and 48 samples on one 8,362-object build, before the final food light trims. Two runs each, excluding assembly. The second pair adds mist, shutter, grade and lens to the same lighting.
- **S1** took 8.9 and 7.9 s before, then 9.3 and 10.2 s with the finish.
- **S2** took 9.3 and 7.5 s before, then 9.7 and 9.0 s with the finish.
- **S3** took 13.3 and 10.2 s before, then 11.1 and 11.9 s with the finish. Shared GPU variation exceeds the difference here. Use these figures only at check resolution.
- The final set reopened with automatic scripts disabled took 8.4 / 8.2 / 10.7 s for S1 / S2 / S3 at that same resolution. The share below 2% display brightness was 0.48% / 3.27% / 5.28%. All three kept less than 0.02% over 98%.
