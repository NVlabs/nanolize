# blackhole.md: a black hole that is computed, not painted

`~/kit/lensing.py` makes the world of the scene a non-rotating black hole with an accretion disc and a star sky
behind it. The bending of light is exact: for a camera at 30, 6 and 4 Schwarzschild radii, looking at the hole,
past it and away from it, the rendered frames were compared with a direct integration of half a million light
paths each. Mean error 0.004 to 0.13 % of the mean brightness; the median pixel is off by 0.002 to 0.006 %; the
worst 1 % of the pixels (the disc's edges and the photon ring, one pixel wide) by 1 to 2 %.

## What the picture must show

A viewer who has seen one real simulation checks five things, in this order. All five come out of the tool by
themselves; your job is not to hide them.

1. **The shadow is big.** A black disc 5.2 Schwarzschild radii (rs) wide, 2.6 times the hole itself, and round
   from every side.
2. **A thin bright line hugs the shadow**: the photon ring, light that went once around the hole. It is one or
   two pixels wide at 4K. Do not blur it away with a wide aperture or heavy bloom.
3. **The disc is seen three times.** The near half crosses in front of the lower part of the shadow as a band.
   The far half is lifted over the top of the shadow as an arc. Its underside appears again below the shadow, as
   a thinner arc. From 5 to 20 degrees above the disc's plane all three read at once; from the pole the disc is
   a plain ring around the shadow and the picture is dull.
4. **One side is brighter.** The side that turns towards the camera is brighter and bluer. `doppler=1` is the
   physics (the bright side is many times brighter, the far side nearly gone); `doppler=0` makes both sides
   equal, which reads as designed; 0.4 to 0.7 keeps the asymmetry and both sides.
5. **The stars near the hole are disturbed**: pushed outward, stretched into arcs around the shadow, and each
   bright star appears a second time on the opposite side. A moving camera makes them slide around the shadow;
   that motion is the strongest proof that the bending is real, so move the camera sideways, slowly.

What reads as fake: a flat glowing ring with a black dot; a shadow as small as the disc's hole; a disc that is
white from edge to edge (too bright: lower `strength` until the streaks show); stars that sit undisturbed next
to the shadow; a disc that turns like a rigid wheel (it does not here: inner rings turn faster).

## How to call it

    import sys; sys.path.insert(0, "/home/c2v/kit"); import lensing
    bh = lensing.black_hole(scene, location=(0, 6000, 0), rs_m=100.0, normal=(0.05, -0.14, 1.0),
                            disc_inner=3.0, disc_outer=14.0, temperature=6500, doppler=0.6, strength=8.0)
    print(lensing.angular_size_deg(bh, camera.location))    # width of shadow and disc in degrees: choose the lens
    lensing.key_light(scene, bh, target=(0, 0, 0), strength=4.0, world_light=False)   # optional, see below

- **Sizes are free.** The hole is not an object: `location` and `rs_m` only fix its direction and angular size.
  Build the set near the origin in real metres and put the hole wherever the frame wants it. At 60 rs the shadow
  covers 5 degrees and a disc of 14 rs covers 26; at 12 rs the shadow covers 25 degrees and the sky is visibly
  warped across the whole frame. The camera must stay 2 rs or more from the centre.
- **A move towards the hole** needs a camera travel that is a real fraction of the distance (a tenth or more),
  so choose `rs_m` small enough for that (rs 20 m at 600 m, travel 150 m), or keyframe `bh['rs']` /
  `bh['centre']` (Value and Combine XYZ nodes of the world; their numbers can be keyframed).
- **The disc turns by itself** (`spin_speed` radians per second at the inner edge, slower farther out); nothing
  to animate, and it renders on the farm. Brightness, opacity, streaks, Doppler and temperature are the Value
  nodes in `bh['nodes']` and can be keyframed (a flare: `strength` up and down over a second).
- **Colour**: `temperature` 3500 gives a red-orange disc, 6500 white with a warm rim, 12000 blue-white. The
  colour shifts across the disc with the Doppler factor. `color=(r, g, b)` forces one tint.
- **Bloom** is not in the world: add it with `filmlook.lens(scene, halation=...)` on the shot, lightly. The
  photon ring and the disc's inner edge are the things that should glow.
- **One owner for the world.** Whoever sets `scene.world` last wins: the session that calls `black_hole` owns
  the sky; the lighting session must not replace the world, only add lamps.

## A ship or a station in front

- Everything in the scene is in front of the hole and is not bent. That is right for a set that is small
  compared with its distance to the hole; nothing can pass behind the hole or into the disc.
- **Light.** The disc is the key light and it is in the world, so it lights the set from the right direction
  with the right colour, and it shows in every reflection: polished metal and glass facing the hole are where
  the picture gains most. Measured (a painted hull at 15 m, 64 samples, denoised): the world alone gives clean,
  soft light, but at `strength=8` it needs two stops more exposure than the disc itself to read.
  `key_light(strength=4)` adds a sun lamp of the disc's angular size from the hole's direction; with
  `world_light=False` the world still shows in the camera and in reflections but no longer lights diffuse
  surfaces, so the key is not counted twice. Use it when you need harder, cleaner shadows or more light than
  the disc gives at the exposure that keeps the disc itself from burning out.
- **The exposure problem is real**: an exposure that shows the streaks in the disc leaves a set lit only by the
  disc rather dark, as in a photograph. Put the set's own lamps (cabin windows, work lights, a fill from a
  nearby surface) where the story needs to see, and let the side that faces away from the hole go nearly black.
- A set between the camera and the hole is seen from its dark side: you get a silhouette with a bright rim.
  That is the strongest composition (shadow, ring, black machine in front); put the readable detail on parts
  that catch the disc's light at a grazing angle.

## Cost and limits

- The world alone at 3840 x 2160, 128 samples, on one H100: about 6 seconds for the frame without denoising
  (0.01 s per sample; the rest is start-up) and 18 seconds with Blender's denoiser at 4K. `black_hole()` itself
  takes 1.5 s in a build. The tables add 3 MB to the saved file; the 8k star map (`stars='auto'`, when
  `~/assets/space/stars_8k.exr` is there) adds 130 MB to every saved shot file, `stars='procedural'` nothing.
- The hole does not rotate (no Kerr hole: no flattened shadow, no frame dragging). The disc is flat and thin
  (no thickness, no jets). The camera is treated as standing still (no aberration from a fast ship).
- The lensed sky is drawn in the direction the ray leaves: correct for stars; do not put a nearby planet into
  the star map.
- Motion blur and depth of field work as usual (the world is at infinity for the lens).
