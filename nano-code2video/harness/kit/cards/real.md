# real.md: why a frame reads as a render, and what to do about it

In the last film made this way, reviewers called six of six shot versions "render" at first sight. Their
reasons, in their words: "everything stands too tidily and in line" (four stools in a row), "the colours are too
well matched" (one teal, one amber), "edges and surfaces are too clean, like a carefully made miniature", "the
folds are too hard and too bright, like a plastic model", "the pieces are all the same size", "the gloss is too
even". None of them said "too few polygons". The eight checks below answer those sentences. Run them on a 1:1
crop of your own work, not on the code.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import craft

**How big is a pixel?** At distance d metres, with a lens of f mm (36 mm sensor, Blender's default), one pixel
of the 3840-wide frame covers d x 9.4 / f millimetres: 0.5 mm at 2 m with a 35 mm lens, 3.4 mm at 10 m with a
28 mm lens, 0.08 mm at 0.4 m with a 50 mm lens. What is smaller than one pixel in every shot is wasted work;
"fine" is decided by what is between 2 and 30 pixels large.

1. **Nothing in line.** Things that people move (stools, crates, bottles, bowls, bicycles): shift each by 3 to
   15 % of its size, turn it by 5 to 25 degrees, vary the gaps by a third, and put one in eight clearly out of
   place (fallen, turned round, pushed away, stacked on another). Things fixed by a builder (tiles, shutters,
   posts, planks): 1 to 3 mm and 0.5 to 2 degrees, and one in twenty missing, crooked or replaced.
   `craft.jitter(stools, seed=3, loc=.05, rot_deg=15, scale=.04)`; `upright=False` for what can tilt.
2. **No two things the same.** Build 8 to 12 variants of every repeated kind (different proportions, not only
   scaled), and vary each copy again: size by 5 to 15 %, fill level, a label, a dent, its dirt.
   `craft.vary(mat)` gives every object and every instance that uses the material its own small shift of hue and
   brightness, and mottles each surface at two sizes; it costs nothing measurable.
3. **Edges.** A real edge catches a line of light; a razor edge is the mark of a render. Bevel width by size of
   thing: hand-sized (cup, bottle, tool) 0.3 to 1 mm; furniture 1 to 3 mm; doors, counters, frames 2 to 5 mm;
   masonry, kerbs, steps 5 to 15 mm, with a few chipped corners as real geometry. `craft.bevel(obj, width=.002)`
   (modifier, measured +5 % render time; the Bevel shader node costs +11 to 28 %, an Ambient Occlusion node
   +56 %: do not use those two on large surfaces). Everything thin gets a thickness: sheet metal 1 mm, cloth and
   paper 0.5 mm, glass 3 to 5 mm, a bowl's rim 3 mm. A plane with no edge reads as paper.
4. **Surfaces in three layers**, in this order of calls: what it is made of, with variation inside it
   (`craft.vary(mat, hue=.02, value=.12, rough=.10)`); what use has done (paint worn to the layer below on
   corners and where hands and feet touch, scratches along the direction of use, polish on handles); what lies
   on it now (`craft.grime(mat, amount=.6, height=.5)` for splash dirt near the ground, blotches and runs under
   sills; `craft.wet(mat, puddles=.45)` for damp ground with puddles). Roughness matters more than colour: one
   roughness value over a whole surface is what "plastic" means. Let it vary by 0.1 to 0.2. No material at
   roughness 0 except still water and clean glass; no pure white (keep below 0.85) and no pure black (above 0.02).
5. **Contact.** The eye checks where things meet. The lowest 10 to 50 cm of every wall, leg and wheel is darker
   and duller; under a thing that stands on wet ground there is a dry or a darker outline; things sink 1 to 3 mm
   into what they stand on, lean against each other, overlap, hang over an edge. Cables and ropes sag by 2 to
   5 % of their span and are never straight; cloth has folds; a stack is not aligned. Anything that touches at
   one mathematical point, or at none, floats.
6. **Colour.** Many hues inside one family: plus or minus 7 degrees between copies of one thing (`hue=.02`),
   20 degrees between different things of one family. One in ten boards, tiles, panes or shutters is a
   replacement in another shade. Parts in the sun are faded (saturation x 0.6, a little lighter). Two or three
   things per view in a colour that does not belong (a blue plastic stool, a red bucket, a green crate). Paint
   saturation below 0.8.
7. **Scale cues.** A place reads as a miniature when the smallest thing in it is 20 cm. Add what is 1 to 5 cm:
   screws and nail heads, switches, sockets, wires clipped along walls, hinges, handles, labels, price cards,
   string, bottle caps, cigarette ends, leaves, matchsticks, coins; joints of 2 to 4 mm between boards and
   tiles. Where a camera is nearer than 3 m: 20 or more small things per square metre of table or shelf, 5 to
   15 per square metre of ground. They can be instances (see `density.md`).
8. **Asymmetry and history.** Something mended (a patch, wire, tape, a different screw), something replaced
   (one newer board, one newer lamp of another colour), something left behind (a rag, a bucket, a broom, a cup),
   something added later (an extra shelf, a cable run across a wall, an awning extended with another material).
   At least one such story per 2 metres of wall or counter that a camera sees from near or mid distance.

**What does not help.** Render noise is not detail and blur is not mood: judges look at 1:1 crops and count
things. Darkness that hides a clean surface is seen as an empty area. Procedural noise laid evenly over
everything reads as "textured render"; dirt has causes (gravity, water, hands, feet, wheels) and sits where
they act.

**Check before you hand in.** Render one 1:1 crop where your work is nearest to a camera and ask the reviewers'
questions: Can I find two things that are exactly alike? A row, or equal gaps? An edge without a highlight? A
face of one colour and one gloss? A thing that touches nothing? A surface that could carry small things and
carries none? Each "yes" is ten minutes well spent.
