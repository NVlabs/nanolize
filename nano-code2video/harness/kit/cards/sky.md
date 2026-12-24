# sky.md: skies, sea and space that hold the frame together

A sky is the largest thing in most wide shots and the light of every exterior. What gives a rendered sky away,
from the test renders this card was written on: a plain gradient with no sun in a place and no horizon haze;
light on the set that does not come from where the sky is bright; a horizon that is a hard line between a blue
card and a flat plane; a sea that is glass or a blue carpet; cloud that looks like snow (bumps without valleys
in shade); a planet lit from a different side than the craft in front of it; stars as bright as the sunlit hull.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import sky

Directions are compass bearings (0 = +Y, 90 = +X), elevation is above the horizontal, metres, Z up. One
brightness convention: with `strength=1` a white card facing the midday sun at sea level reads 1.0; `dusk`,
`night`, `eclipse` and `storm` take a `level` instead (what a white card facing up reads), because a camera
opens up for them. Everything survives saving and the farm (no Python at render time).

1. **Daylight: one call, and the sun in a place.** `sky.daylight(scene, sun_elevation_deg, sun_azimuth_deg,
   altitude_m=0)` replaces the world with a physical sky and makes the sun lamp `SKY_SUN` that matches it in
   direction, colour and strength. Decide the sun's place for the shot, not for the scene file: a sun 15 to 35
   degrees up and 30 to 60 degrees to the side of the lens gives shape, long shadows and a glitter path on
   water; a sun behind the camera gives a flat postcard. Measured: the sky fills the shade at 7 % of the sun at
   sea level (5.7 % with the sun at 20 degrees), so shadows are deep; if they must open, bounce light from the
   ground or a wall rather than raising the sky. `turbidity` 3 to 6 whitens the horizon and warms the sun.
2. **Altitude changes the sky more than anything.** `altitude_m=17000` (a supersonic cruise) gives a
   blue-black zenith, a pale band at the horizon and a sun 10 % stronger; the sky's own fill drops to under
   1 % of the sun, so the shade of a fuselage is lit only by what lies below: put a `cloud_deck()` or an
   `ocean()` there, they are the fill light. The sky texture ends at 60 km; above that use `space_light()`.
3. **The horizon is geometry.** From 17 km it lies 4.2 degrees under the horizontal and 470 km away, and it is
   curved by a few pixels over a wide frame. `cloud_deck()` and the far ring of `ocean()` are bent with the
   Earth's radius and fade into the sky's own horizon colour (`ground_haze` of `daylight()`), so the line is
   soft where air is thick and never a card edge. Do not draw a horizon with a plane of your own.
4. **Cloud from above is valleys, not bumps.** `sky.cloud_deck(scene, top_z=-7000, altitude_m=17000)` is a
   displaced shell: billows 5 km wide and 1.3 km high with smaller ones on top, valleys shaded blue-grey,
   drifting with `drift_m_s` (Scene Time). `coverage=0.55` breaks it into fields with holes to the sea below.
   Light it from the side (sun under 45 degrees): from straight above it is a white sheet. Use the shell for
   every cloud more than about 2 km from the lens; it adds about a second to a 4K frame. Real volumes
   (`kind='volume'` for a deck the camera skims, `sky.cumulus()` for separate clouds) are for the one shot that
   flies close: they are the dearest thing in this file (costs below), they need `volume_bounces` of 8 or more
   to turn white instead of grey, and a camera inside one multiplies the frame time. A real drift of 12 m/s
   cannot be seen from 7 km above in a four-second shot (measured: frames 1 and 49 are the same picture). What
   moves the deck in an aircraft shot is the aircraft: give `drift_m_s` its ground speed backwards (600 m/s at
   Mach 2) and leave the set at the origin.
5. **Sea.** `sky.ocean(scene, size_m=300, wind_m_s=9, wind_azimuth_deg=...)`: tiles of real waves near the set
   (Blender's Ocean modifier, time keyframed) and a ring of rippled water out to the horizon. The water is
   opaque on purpose: open sea is a mirror of the sky over a dark body. So it looks only as good as the sky it
   reflects: a low sun or moon in front of the lens for the glitter path, cloud for grey water, `storm=True`
   with `sky.storm()` for a gale (4 m waves, foam, green-grey water). Keep the camera inside the tiles and a few
   metres up; a camera at 20 cm sees the grid. Breaking waves, spray and wakes are not in it: build spray as
   geometry near the subject.
6. **Vacuum is harsh, keep it harsh.** `sky.space_light(scene, sun_dir)` gives one hard sun, 18 % stronger and
   whiter than at sea level, and a black sky. What fills the shadows in real pictures is the planet:
   `sky.earth()` does it by itself as bounce light (so do not add `earthshine` as well; that parameter is for
   scenes without an Earth). The sun itself is drawn as a white disc half a degree wide; in frame it needs the
   lens layer's glare to read as a sun. Grey fill from nowhere and soft shadows are what make a space shot look like a
   studio.
7. **Scale: build it true.** Cycles has no depth buffer, so a bolt and a planet fit in one scene.
   `sky.earth(scene, altitude_m=400e3, lat_deg, lon_deg, heading_deg)` puts a sphere of 6,371 km under the set,
   which stays at the origin; the place (lat, lon) is straight below, and the globe turns under the set at the
   orbital speed along `heading_deg` (keyframed), which is how the ground moves in a real orbit shot. From
   400 km the limb is 20 degrees under the horizontal: tilt the camera down or the frame is black. From 36,000
   km (`altitude_m=36e6`, `ground_speed_m_s=0`) the whole disc is 17 degrees wide. Three rules: every camera
   needs `clip_end = 1e9` (the functions set it on the cameras that exist when they are called); never move
   the camera by kilometres, turn the Earth; do not put the set and the planet inside one volume. `scale=0.001`
   builds a miniature instead, right only for a still camera. Maps come from `~/assets/space/` (day, night
   lights, cloud, relief, water); without them the continents are noise and hold only out of focus.
8. **The atmosphere is a line, not a glow.** The shell that `earth()` adds is densest at the ground and gone
   60 km up: at the limb a thin blue line, over the disc a haze that thickens towards the edge, white-hot where
   you look towards the sun through it, orange at the terminator. A thick soft halo around a planet is the
   commonest fake in space pictures.
9. **Stars are faint and small.** `sky.stars(scene)` AFTER the base call (`daylight`, `night`, `space_light`
   and `eclipse` replace the world), and after the lens is chosen: it fixes the star size at `px` pixels of the
   present camera. A camera exposed for a sunlit hull sees no stars; if the shot wants them keep `strength`
   at 0.3 to 1. With `~/assets/space/stars_8k.exr` the Milky Way comes from the map, sharp stars from the node
   tree. They are seen by the camera and in reflections only, so they add no noise.
10. **Night and dusk.** `sky.dusk(scene, -4, azimuth)` is the sky with the sun under the horizon, exposed up to
    `level`: a big soft source, warm towards the sun's azimuth: the best light there is for lamps that should
    glow. `sky.night(scene, moon_elevation_deg, moon_azimuth_deg, level=0.03)` is moonlight with hard shadows
    and a quarter of it from the sky; `glow` adds a town's dome on the horizon.
11. **Eclipse.** `sky.eclipse(scene, sun_elevation_deg, sun_azimuth_deg)`: black disc, corona with streamers,
    a sky as dark as deep twilight and the orange glow all round the horizon. The disc is 0.53 degrees wide: 57
    pixels with a 50 mm lens, 228 with 200 mm, so frame the corona long and the landscape wide, as two shots.
    From the stratosphere: `eclipse(..., far_sun=0.8)` + `cloud_deck()` + `sky.umbra(scene, center, radius_m)`:
    the umbra is a disc high up that blocks only the sun lamp, so the cloud under the set is dark and the cloud
    beyond the shadow's edge stays sunlit: the bright ring at the horizon is then real. `bead` adds the diamond
    ring. For the minutes before and after, use `daylight()` with `sun_scale` falling to 0.01 and `umbra()`.
12. **Storm.** `sky.storm(scene, flashes=(22, 71))`: heavy overcast, three times as bright overhead as at the
    horizon, and lightning as keyframes: a hard light that jumps on for two frames, flickers and is gone, with
    the cloud base lighting up. Rain is geometry and belongs to the set.

**Costs**, one H100, 3840 x 2160, 128 samples with denoising, second frame of a saved file opened on the farm's
terms (a ball, a block and a pole as the set):

    daylight() and the set alone                                   17.5 s
    + cloud_deck() shell, seen from 17 km                          18.3 s   (+1)
    eclipse() + cloud_deck() + umbra()                             19.5 s
    + ocean()                                                      20.4 s   (+3)
    storm() + ocean(storm=True)                                    21.5 s
    space_light() + earth() + stars() + moon() + a small station   26.8 s
    + cloud_deck(kind='volume'), 10 km x 10 km x 0.9 km of cloud   28.3 s   (+11)
    + 7 cumulus() at density 0.02, 8 volume bounces                40.7 s   (+23)
      (the same at density 0.008 and 6 bounces: 28.6 s, but they are soft blobs without shade)

At 1920 x 1080 and 96 samples each of these renders in 4.5 to 10 s, so look at them often. Skies, lamps, stars,
the Earth and the shell cost little; real cloud volumes are what to budget for, and only in the shots that need
them.

Built but never rendered in a test, so render a check frame before a shot depends on them: `earth(scale=0.001)`,
`eclipse(bead=...)`, `daylight(sun_scale<1)` with `umbra()` for the partial phases, `cloud_deck()` as a lid seen
from below. Known weak: the storm sky is an even grey without cloud shapes; inside the umbra the cloud deck
reads warm brown from the horizon glow (lower `glow` for a colder, darker deck).

Check each of these on a picture: where is the sun and does the light on the set come from there; is the
horizon soft; do shadows have a colour; is anything in the sky brighter than the subject.
