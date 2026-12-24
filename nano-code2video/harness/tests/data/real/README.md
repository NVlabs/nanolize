# The small reference pack of the real-check tests

`pack/img/` holds twenty-six small pictures for `tests/more/real_*.py`:

- `photo_*.jpg`, twenty-four photographs, 576 x 432. Each is one view cut from a photographic panorama: the
  panorama looked at in one direction through a 60 degree lens, exposed so that its middle tone is a middle grey,
  clipped at white as a camera clips, saved as JPEG. Nothing was added to the pictures and nothing was drawn into
  them.
- `strip_three_places.jpg`, three of those views side by side: a picture that a camera took only in part.
- `chart_room_plan.png`, a plan of a room drawn with rectangles: a picture that no camera took.

Why twenty-four: the measure of `kit/photostats.py` says nothing with fewer than sixteen photographs, and its rule
for several numbers taken together needs nineteen; the tests hold four photographs out of twenty-four.

Where the photographs come from: twenty-four panoramas of Poly Haven (https://polyhaven.com), all under CC0 1.0
Universal (public domain dedication). They are HDRI files of the harness's own assets (`assets/hdri/*.exr`; the
licence is recorded in `assets/LICENCES.md`):

| picture | panorama | picture | panorama |
|---|---|---|---|
| photo_hall.jpg | abandoned_hall_01 | photo_harbour.jpg | simons_town_harbour |
| photo_boiler.jpg | boiler_room | photo_field.jpg | lythwood_field |
| photo_carpentry.jpg | carpentry_shop_02 | photo_snow.jpg | snowy_forest_path_01 |
| photo_street_night.jpg | cobblestone_street_night | photo_cliff.jpg | cloudy_cliffside_road |
| photo_beach.jpg | fish_hoek_beach | photo_roof.jpg | teufelsberg_roof |
| photo_forest_slope.jpg | forest_slope | photo_railway.jpg | dresden_station_night |
| photo_hangar.jpg | hangar_interior | photo_laboratory.jpg | vintage_measuring_lab |
| photo_autumn_ground.jpg | autumn_ground | photo_interior.jpg | old_room |
| photo_bridge.jpg | cedar_bridge | photo_quarry.jpg | old_quarry_gerlingen |
| photo_park.jpg | cloudy_vondelpark | photo_lake.jpg | winter_lake_01 |
| photo_workshop.jpg | aircraft_workshop_01 | photo_water.jpg | small_harbor_01 |
| photo_forest.jpg | epping_forest_02 | photo_grassland.jpg | rural_landscape |

The strip and the plan were made from those views and from rectangles. The views, the strip and the plan are given
to the public domain under CC0 1.0 as well.

`pack/FACTS.md` is there so that the scheduler takes the folder for a reference pack.
