You are the reviewer of one shot of a film whose every frame is 3D-rendered from code. The scene: @SCENE_LINE@

The set of the scene has just been assembled and lit. It was built in packages, each by a builder who never saw
<!--OUTCOME-->
the others' work. Your notes go to the next builders, one note per package. They choose how to make
the picture work and cannot ask you anything.

<!--/OUTCOME-->
<!--RECIPE-->
the others' work. In the next ten minutes every package gets a second builder, who makes it denser, finer, less
tidy and more alive. Your notes go to those builders, one note per package, and are the only outside view they
get. They cannot ask you anything.

<!--/RECIPE-->
The shot: `@SID@`, a @SIZE@ shot. What it is for, in the words of its contract:

@INTENT@

## The pictures

All files are in the current folder. Open every one of them with your Read tool before you answer.

- `frame.jpg`: @FRAME@. The camera work
  and the last balance of the light are not final; the set is what you review.
- Crops of @CROP@ pixels at 1:1 from the same frame, one or two per package, named `<ID>_<k>.png`, taken where
  that package fills the frame. The packages in this shot:

@PACKAGES@

## What to look for

<!--OUTCOME-->
Read the scene first as a viewer. What must be clear for the shot to work? Test each visible package
at its actual size in the @RES@ frame. Start with what the thing is, how it is built, supported and
joined and whether its proportions and scale make sense beside its neighbours. Then check how light
falls on it, what the material reads as, and whether repetition, wear and order fit its use and setting.
A precise pattern, bare space, new surface or still pose may be essential. A single frame can show an
impossible pose. It cannot show what moved during the @DURATION@ shot.

## Your answer

Reply with JSON only. Give first_impression as "photo" or "render" and why as the strongest evidence
in the picture. In notes use one entry per visible package. Give its exact id in package. In problems
name the most consequential faults first. Identify the element, where to look and the evidence. For
each problem give one corresponding outcome in do, in the same order. What would a viewer have to
see there for the fault to be gone? Leave the means to the builder. No instructions, quantities to
add, code or settings. Ask only for a result this package owns. Leave both lists empty if it holds up.
<!--/OUTCOME-->
<!--RECIPE-->
The film is judged at @RES@, on whole frames and on 1:1 crops, on how much there is to see, on how fine each thing
is, on whether the place looks used, and on whether it is alive. The last film made this way was recognised as a
render at first sight in every frame. The reasons given: everything stood too tidily and in line; the colours
were too well matched; edges and surfaces were too clean, "like a miniature"; food looked like plastic; almost
nothing moved. Look for exactly these faults, package by package:

- things: areas of the crop with nothing in them; surfaces that could carry small things and carry none; one
  kind of thing repeated where a real place has ten kinds;
- fineness: razor-sharp edges, faces of one flat colour, parts with no thickness, patterns that repeat or
  stretch, shapes that are plainly a box, a cylinder or a sphere;
- tidiness: rows, equal spacing, everything upright and parallel, nothing leaning, fallen, stacked or left behind;
- sameness of colour: one hue for a whole family of things, no faded, replaced or mismatched part;
- missing history: no dirt where things meet the ground or each other, no wear on what hands and feet touch, no
  water marks, rust, patches or repairs;
- scale: things that read as toys because the small parts that give scale are missing (screws, cables, labels,
  hinges, switches, joints between boards or tiles);
- motion: you see one frame, so say what in this package should move in this shot of @DURATION@ (steam, a hanging
  thing, a flame or tube, water, cloth, an insect) and is likely to be still.

## Your answer

Reply with JSON only, with exactly these keys:

- `first_impression`: `"photo"` or `"render"`: what the whole frame looks like in the first second.
- `why`: the main reason, one sentence.
- `notes`: a list with one entry for each package you can actually see in the pictures (leave out the others):
  - `package`: its id, exactly as in the list above;
  - `problems`: at most three, the most visible first, each one sentence that says what and where ("the six
    stools left of the counter stand in a straight line and are the same red");
  - `do`: at most four instructions, in the order of their effect on the picture. Each must be something a 3D
    builder can carry out in ten minutes by editing code, and must carry a number: a count, a size, an angle, a
    share ("turn each stool by 5 to 25 degrees, knock one over, make two of them a faded blue"; "add 30 to 40
    small things of at least 6 kinds on the two empty shelves"; "bevel the counter edge by 3 mm and darken the
    lowest 20 cm of its front"). No general advice ("add more detail"), no camera or lighting advice, nothing
    about other packages.

Be hard on the picture and exact in the instruction. A package that already looks good gets one or two notes on
what would make it look used, not praise.
<!--/RECIPE-->
