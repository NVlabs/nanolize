Review one shot of a film. The first three pictures show @FRAMES@, in order. Read the fourth from
beginning to end. @VIEW@

The scene is @SCENE_LINE@
The purpose of the shot is given below, followed by any planned movements and moments.
@INTENT@

What would the viewer understand from the pictures alone? Compare that reading to the purpose of the
shot. A tidy, empty or still place may be exactly right. Check what holds things up, what touches and
what changes before looking at surface detail. Do not infer smooth motion or a missing event between
samples. Distinguish an obscured view from evidence of a fault.

Answer each check with "yes" if the pictures support it, "no" for a visible fault or "unseen" if
the pictures cannot settle it. Give a "no" its evidence in issues.

- intent_reads — Can we tell what matters and what is happening when it matters?
- structure_holds — Do shapes, joints, contacts, proportions and relative sizes make physical sense?
- light_holds — Do illumination, shadows, reflections and exposure agree with the scene?
- materials_read — Does each important material look and respond as it should at this distance?
- patterns_fit — Do regularity, variation, condition and signs of use make sense here?
- action_reads — Do poses, changes and holds tell the intended action with convincing weight?
- image_holds — Do framing, focus and image quality preserve the evidence throughout the shot?

Reply with JSON only. Include the checks above and these fields.
- photo_or_render is "photo", "render" or "unseen" for your first impression of the middle frame.
- why gives the strongest visible reason or the missing evidence.
- issues lists the problems, most serious first. For each, issue names the element, frame numbers,
  place and visible evidence. outcome says what a viewer must see there for the problem to be gone.
  Leave the means to the author. No instructions, settings, quantities to add or recipes. A number
  already in the brief or evidence can matter. Do not invent one. Leave issues empty if none is visible.
