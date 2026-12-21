# North Spur 17 | Light through a break in the storm
The eye follows the warm lights from the hut in a blue valley, through the amber doorway, to the brass pivot of the voltmeter.

- In S1 the moon rakes the ridge from high left. A cold edge from behind right separates the mast from the sky. Keep the upper rig dark against the cloud gap and the shaded valleys distinct.
- In S2 the caged sodium keys the wall. `LOOK_Sodium reflector` spreads the pool across the grate and `LOOK_Suspended crystals` catches the snow and truck grille. The power dip shifts attention to the window.
- In S3 `LOOK_Dial return` casts the needle shadow from above left. `LOOK_Ledge` and `LOOK_Hoar` skim the frost. `LOOK_Ladder` and `LOOK_Traffic` reflect changes in the rack lights onto the moving beads.
- Keep the rack recesses, undercarriage and fence backs dark for depth. Recover lost labels locally. `LOOK_Contact strip` lights the lower panel and `LOOK_Second return` catches the entry gear.
- Linear RGB centres are (1,.31,.04) for sodium, (.47,1,.68) for the green tube, (1,.36,.09) for tungsten and (1,.012,.004) for beacon red. Fixtures vary by name with a fixed seed. Preserve the individual LED lens colours.
- AgX Medium High Contrast at +0.185 stops. In a shot module try `bpy.context.scene.view_settings.exposure += .15` first. Keep cuts within half a stop. Focus and aperture stay with the shot.
- Trim in stops with `bpy.data.objects['DOOR_LAMP_Sodium'].data.exposure -= .2` to retain the keyed buzz and dips. Trim matching returns too. Use `look.trim_emit(mat,.9)` for a 10% reduction in a visible emitter.
- Two drifting cloud layers, two curtains of valley snow, a distance mist pass and local scatter following the practicals keep the foreground clear. Full volume haze costs contrast and adds noise on glass.
- The 0.24-frame shutter accounts for the swept snow geometry. The CPU compositor adds halation, slight edge falloff and fine grain. The farm sets the sample cap and time limit.
- CUDA checks used frame 60 at 1920 × 1080 with 32 samples on the same 1.97M-face set before the integrator's contact fixes. Both passes keep the sky, lights, AgX and denoising. The second adds air, shutter and the compositor finish.
- Shared GPU timings include scene sync and PNG writing, excluding set construction. S1 took 4.8 and 4.9 seconds before, then 5.7 and 5.9 seconds with the finish.
- S2 took 6.2 and 6.6 seconds before, then 7.1 and 7.2 seconds with the finish.
- S3 took 7.8 and 6.9 seconds before, then 8.4 and 8.8 seconds with the finish. Check the moving water and fine lettering at full scale when setting focus.
