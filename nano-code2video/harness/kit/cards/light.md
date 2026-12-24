# light.md: light with an idea, at a price you have measured

**What happened last time.** Of two lighting proposals the heightened one (deeper contrast, clear separation of
warm lamps and cool ambience) beat the naturalistic one 9 votes to 0. The same film was then called a render in
every frame, and the reviewers' notes on the light were: "the colours are too well matched: one teal, one
amber"; "the red lantern draws the eye more than the subject"; "the shop interiors on both sides sink into the
dark". The one fix they accepted 5 to 1 lifted the shadows. So: a strong idea wins, but with many light colours,
with the subject as the brightest warm thing, and with shadows one can see into.

1. **One idea, said in one sentence** in `LOOK.md` before you place a lamp: where the key light comes from in
   each shot and what causes it (the last sky in the west, the lamp over the counter, a window). Every other
   light is there to support that sentence or it goes.
2. **Ratios, in stops** (one stop is a factor of two in brightness; these are working targets, not laws):
   - the subject of a shot is 0.5 to 1 stop brighter than what surrounds it, and no other thing in the frame is
     brighter and more saturated than the subject, except the cores of lamps;
   - key to fill: 2 to 3 stops for dusk and night, 1 to 2 for daylight and bright interiors. More than 3 stops
     and whatever stands in the shade is lost, and with it the things the builders made;
   - nothing that the audience should read lies more than 4 stops under the key;
   - the lock step measures the share of the frame that is nearly black (under 2 % of display brightness) and
     nearly white (over 98 %): keep black under about a tenth of the frame and white to lamp cores and glints.
3. **Shadows that hold detail.** Fill comes from somewhere: the sky (a large, soft, cool source, 2 to 3 stops
   under the key), light bounced from a wall or the wet ground (a soft area light of the wall's colour, low),
   and a dim lamp of its own in every interior that a camera can see into. Do not raise the world's ambient
   until the frame is flat grey; put the fill where the things are.
4. **Practical lamps that glow without clipping.** Separate what the lamp looks like from what it casts: the
   visible bulb, tube or shade is an emissive material (`<ID>_EMIT_...`), set so that it is bright but keeps its
   colour after the view transform; the light on the things around it comes from a light object
   (`<ID>_LAMP_...`) of realistic size next to it (a bulb is a sphere of 3 cm, a tube an area light 60 or 120 cm
   long), set as strong as the picture needs. Light falls off with the square of the distance: a lamp 0.5 m
   over a counter lights it 16 times as strongly as the same lamp at 2 m.
5. **Many colours of light, and ages.** Approximate linear RGB for a colour temperature: 1900 K candle or oil
   (1, .22, .005); 2700 K old bulb (1, .39, .10); 3000 K bulb (1, .44, .16); 3500 K warm tube (1, .53, .27);
   4000 K (1, .62, .38); 5000 K cool tube (1, .78, .62), with a little extra green for a cheap one; 8000 K
   overcast dusk sky (.72, .79, 1); 12000 K deep dusk, a television (.55, .64, 1). Give lamps of one kind a
   spread with a fixed seed: plus or minus 300 K, plus or minus a third in strength; let one in ten be dead, one
   dim, one failing (`craft.flicker(lamp, .6)`). The wide shot should hold at least four clearly different
   light colours, and no two neighbouring windows the same.
6. **Wet and glossy ground** returns every lamp a second time. A reflection appears where the line from the
   camera to the mirror image of the lamp (the lamp, the same distance below the ground) crosses the ground: a
   low camera (0.3 to 1.2 m) stretches reflections towards itself. Put lit signs and lamps so that their
   reflections fall between camera and subject, and keep glossy bounces at 3 or more.
7. **Air.** Two ways, with different prices. A mist pass mixed in the compositor (the last film: start 5 m,
   depth 31 m, quadratic) costs under a second and gives depth, but no glow around lamps. `filmlook.haze(scene,
   density=0.02)` is real thin air as a bounded stack of uniform slabs: lamps get glow and cones, distance gets
   depth; 0.01 is thin evening air, 0.02 after rain, 0.04 mist. It adds noise around every lamp, so the frame
   needs more samples for the same cleanness: read the cost in its docstring and time a frame with and without.
   If the scene has both, halve the mist pass. Never fill the scene with a volume of your own: measured, a
   volume that fills the frame can double the frame time. Haze is not a default. Blind test on the last film:
   on whole frames of the medium shot (a stall with many lamps) the hazed version won "more like a photograph"
   and "the better film frame" 4 to 0; on 1:1 crops of the same shot it lost "the better film frame" 0 to 4
   (mottled noise in the air, even at 2,048 samples); the wide shot gained nothing and lost on crops; the close
   shot has no air between lens and bowl. Rendered to the same sample count it cost 1.9 to 2.5 times the frame
   time; inside a fixed budget the samples fell from 2,048 to under 300. Use it for one shot with lamps in
   frame, thin (0.01 to 0.02), and look at a 1:1 crop of the air before you keep it.
8. **Finish.** `filmlook.standard(scene, size)` adds motion blur and the lens layer (grain, halation, fringes):
   in a blind test it was the one finish that won on every shot ("more like a photograph" 8 to 0, "the better
   film frame" 8 to 0) at under 3 s per frame; details in `lens.md`. `filmlook.grade(scene)` gives a gentler
   contrast curve and less saturation than the high-contrast look of the last film, which read as "a tidy,
   saturated two-colour picture"; blind, it looked more like a photograph (6 to 2, 8 to 0, 7 to 1) and lost
   "the better film frame" 0 to 8 on all three shots, so it is a choice to test, not a default: more colours
   in the set do what a grade cannot. Exposure: set it on the subject, then check the three shots side by
   side; they must differ by half a stop at most, or they are not the same place.

**What a frame costs** (H100, 3840 x 2160, the last film's set of 1,240 objects and 4.5 million triangles):
0.41 to 0.53 s per sample plus 5 s fixed. A budget of 80 s buys about 170 samples, 150 s about 300. With the
look's own noise threshold the medium shot would have needed 65 s, the wide one 91 s and the close one, through
liquid, glass and steam, 228 s. Whatever raises the noise is paid in visible noise, not in time. The traps:

- many small lamps: weak ones (a few watts) need no indirect light: `lamp_obj.data.cycles.max_bounces = 1`; the
  last film's look did this for its own small kicker lights under 4 W. Far windows are emissive materials, not
  lamps, and those that only need to glow can be taken out of light sampling, as two packages of the last film
  did: `mat.cycles.emission_sampling = 'NONE'`;
- light paths: the last film used 5 bounces in all (diffuse 2, glossy 3, transmission 4), caustics off, indirect
  clamp 5, direct clamp 35. `filmlook.quality(scene, size)` raises glossy and transmission paths for a close
  shot through liquid and glass and leaves the rest alone; do not raise diffuse bounces to brighten shadows, add
  fill;
- volumes and motion blur (about 2.7 times per sample, measured on simple scenes);
- the compositor must stay on the CPU (the GPU compositor returns black frames here without an error).

**Check** on a 1920-wide frame of each shot and one 4K crop: is the subject found within a second; can you name
things in the darkest quarter of the frame; do lamps have a colour, not white holes; are there four light
colours; does the wet ground show at least three reflections; how many seconds did the frame take.
