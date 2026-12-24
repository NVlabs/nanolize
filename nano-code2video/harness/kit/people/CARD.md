# people: distant and middle-distance figures that move like people

**Size limit: between 40 and 250 pixels of figure height on a 2160-line frame** (2 % to 12 % of the frame
height). Tested by blind vote at 91 to 194 px (108:0 over the same shot without people). Above 250 px the
tube limbs, the mitt hands, the missing face and the absence of cloth folds show: do not use the kit there.
Under 40 px a figure is a few pixels of colour (one at 69 x 60 px read as a dark blob with a head).
**Close hands, faces and bodies are out of its scope**: a hand that fills the frame needs a different tool,
and in a blind comparison a hand-built close hand beat a generated one 12:0.
`people.py check` measures every figure in the saved shot and fails the shot above the limit.
Size on screen: pixels = focal length in pixels x 1.76 / distance. At 35 mm on 4K: 200 px at 32 m, 100 px at 65 m.

**When.** A wide or medium-wide shot of a place where people work or pass, when the director asked for them.
A set without them can read as a model; a stiff figure is worse than none, which is why these move with
captured motion: every clip is a recording of a person, retargeted to a 22-bone figure, with the planted feet
pinned so that they do not slide.

**The contract.** The lead writes the `"people"` block of `contracts.json`: roles (who), counts, tags of the
actions (`walk`, `stand`, `wait`, ... as the library offers them), paths or spots in scene coordinates, the
shots each role appears in, and the clothes' colours from the film's bible (see the top of
`~/kit/people/people.py`). Nothing about who they are is built into the kit.

    import sys; sys.path.insert(0, "/home/c2v/kit/people"); import people, figures
    rep = people.add(contract["people"], shot="S2")       # after the set and the lamps exist; all or nothing
    figures.action_names(["walk"])                        # what the library has for a tag
    figures.hold(prop, arm, "hand.R"); figures.camera_only(prop)      # a prop on a bone; a glowing one is camera-only

    blender -b out/scene_s2.blend --disable-autoexec --python-exit-code 1 -P ~/kit/people/people.py -- check out/contracts.json --shot S2

**What `add` does for you.**
- Motion is keyframes on bones and objects (walks repeat with the Cycles F-curve modifier): no driver, no
  constraint, nothing needs Python on the farm.
- Each walker moves along its path at exactly the speed of its clip, scaled by its height. Never key a walker
  by hand or stretch a path so that he "arrives on time": change the start point or the speed range.
- Corners of a path are rounded to arcs of 6 m radius (`"corner_radius"` of a role changes it; where the
  stretches beside a corner are short the arc is tighter). The whole figure turns about its middle, so a
  planted foot is dragged in a bend. Worst slide measured on three clips: straight 6 to 10 mm; turning
  radius 9 m 15 mm, 6 m 17 mm (20 mm for a tall, fast figure), 4 m 22 mm, 2.5 m 33 mm, 1.5 m 55 mm. Give
  paths wide bends, or let a figure that must turn sharply be small in the picture.
- Each figure gets its own clip (while the library has more), phase, speed, height (1.62 to 1.86 m), outline
  (build, shoulders, hips, head) and clothes; a figure that would read as a copy of another is drawn again.
  Two figures in step with one silhouette are the first thing a viewer sees.
- **Lights.** Lamps with a receiver set ignore every object that is not in it: a new figure next to a lit
  wall gets bounced light only and renders far too dark, nearly black indoors (found in two separate
  explorations; measured here in open sun: a sixth of the light; a quarter of the archived scenes use such
  lamps). `add` puts each figure into the receiver and blocker sets of the ground it stands on. If nothing is
  under a figure, it stops and asks for `figures.link_lights(parts, like=<object>)`.
- If any figure cannot be built, the ones already made are removed again: no half crowd is left in the file.

**Props and light.** A small glowing thing in a hand (a lamp lens, a screen) is there to be seen: make it
`figures.camera_only(prop)`. As a light source a 5 cm emitter made every 4K frame of a full set 34 % slower.
Measured here: the camera sees the prop as bright as before, and the light it throws on the figure falls to
a thousandth.
If it must light something, add a small lamp object for that. Keep cloth albedo under 0.5: pale clothes under a
strong lamp become the brightest thing in a dark frame.

**Checks to run** (the last is the one that counts: it runs on the saved shot, with that shot's camera and
frames, not on the set at build time).
1. `people.py check`: no drivers or constraints; every figure lit like its ground; glowing props camera-only;
   pixel height inside the limit at the first, middle and last frame; planted feet of walkers slide at most
   3 px of a 2160-line frame at the figure's size in the picture, and 20 mm is always allowed (so a far
   figure may take a tighter bend than a near one; a wrong path speed fails at any size); no sole more than
   15 mm under the figure's ground level, no figure more than 30 mm above or under the floor beneath it; no
   two figures alike.
2. A strip of eight frames of the shot at full size, then the clip at speed: people are judged in motion.
3. Two figures whose paths cross merge into one blob for some frames: look at the first and last frame of
   each and move a path.

**Cost**: 7,100 to 7,750 triangles per figure (measured here and in the exploration); eight figures added
1.2 % to a 5.0 M triangle set and nothing measurable to the render time; building four figures and checking
them takes a few seconds on a CPU node.

**The library** lies outside the tree (`~/assets/mocap`: clips, their licence manifest, recipes, baked
actions) and is made with `~/kit/people/library.py`. A clip without a licence record is not baked. One-shot
actions end (the figure holds its last pose): start them so that they fill the shot.

**Not in this kit:** carrying a load between two figures, pushing a cart, climbing stairs (the exploration
had them; they were not ported because they are not covered by a test here), faces, fingers, cloth.
