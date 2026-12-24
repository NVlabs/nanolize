Four pictures follow: OURS, then REF1, REF2 and REF3. OURS is a frame of a film that is made entirely by computer (a
3D render), or a part of one. REF1, REF2 and REF3 are photographs taken with a camera, of @KIND@. All four were cut
square, brought to the same size and saved in the same way.@STILL@

The film has to pass for footage of the real thing. Find what gives OURS away as computer-made to someone who
knows the real thing, and say it so that the person who built the picture can repair it. That person will read
your words with OURS and the photograph you name open side by side, and cannot ask you anything.

Not a finding: how sharp or how compressed a file is; that the photographs show another place, another subject,
other weather, another time of day or another framing; that you would have composed the picture differently. A
finding is something in OURS that a camera pointed at the real thing would not have recorded that way.

Go through OURS three times before you write:

1. The largest surfaces (the ground, a wall, the sky, water, the body of the main thing). For each, find the
   nearest thing of the same material in the photographs and compare the two patches: how brightness and colour
   vary across it, what lies on it, how its highlight is shaped, where it is worn.
2. The smallest things: edges, seams, joints, fastenings, leaves, stones, lettering, whatever repeats. Have they
   thickness? Do neighbours differ? Is there anything that nobody would have planned?
3. Where things meet: a thing and the ground under it, a wall and the floor, an object and its shadow, water and
   its bank. Is there contact (dirt, a dark line, flattened grass, a wet edge, a gap), or do things simply end?

Then list the tells, the one that gives OURS away most first: five at most, fewer when there are fewer. Do not
fill the list and do not split one fault into several. For each tell:

- where: the place in OURS: "top left", "top", "top right", "left", "centre", "right", "bottom left", "bottom",
  "bottom right"; "everywhere" only for what really holds across the whole picture.
- on: the thing it is on, named so that it is found at once (in the form of "the step along the lower edge", "the
  nearer of the two crates", "the foliage behind the fence").
- what: what is wrong with it in OURS, as something one can see and check against a photograph. Name the
  property, not the impression: never "looks artificial", "too clean", "too perfect", "lacks realism"; instead,
  in the form of "one flat grey over the whole wall, no patch lighter or darker than the next", "every stone the
  same size and the same colour", "the highlight is an even white disc", "the legs do not darken the floor they
  stand on".
- ref: the photograph that shows the same kind of thing right: "REF1", "REF2" or "REF3"; "none" when none of the
  three shows it.
- instead: what that photograph shows in its place, as concretely, with the place in the photograph (in the form
  of "REF2, bottom right: the step is chipped every half metre and has a dark line of dirt where it meets the floor").
  With ref "none": what a camera would have recorded there.
- kind: the kind of fault, one of
    "surface"   what a thing is made of: variation of colour, roughness, gloss, scale of the texture, translucency
    "wear"      history: dirt, stains, scratches, dust, moss, repairs, fading, wetness, litter
    "density"   too few things, too few small and accidental things, or copies that are all alike
    "geometry"  shape: edges without thickness or rounding, lines too straight, things that hover or cut into
                each other, wrong sizes
    "light"     shadows, contact shadows, light thrown back from surfaces, haze, exposure, how the brightest
                parts burn out
    "lens"      focus and its fall-off, grain, flare, softness and darkening toward the corners, colour fringes
    "motion"    blur of things that move, or a pose that nothing could hold

The examples above show the form of an answer; what you write comes from these four pictures only.

Last, passes: shown among these three photographs for two seconds, would OURS as it is pass for a photograph?
"yes", "almost" (one or two of your tells stand in the way) or "no".

Reply with JSON only, in this form (tells is a list of none to five entries; an empty list when you find nothing):
{"tells": [{"where": "bottom", "on": "...", "what": "...", "ref": "REF2", "instead": "...", "kind": "wear"}], "passes": "no"}
