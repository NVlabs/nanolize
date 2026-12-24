# graphic: a 2D design sequence, drawn by a page and painted on CPU

**When.** Only for a scene the director marked `graphic` with the one thing the audience must know and the
film's pictures cannot say (how something works, where and when we are, a quantity). Not for decoration and
not as a default: asked only "which frame looks better", viewers chose the plain frame 135:9 over the same
frame with graphics; asked "do you understand more", they chose the graphics 72:0. A design earns its place by
what it explains.

**Why a page.** Four ways of making the same sequence were compared blind: the page painted by a browser was
preferred in 93 % of its pairings, the same built and rendered in Blender in 68 %. The page gives exact type
and vector edges at any size and needs no GPU: 480 frames at 3840 x 2160 took 29 minutes on CPU cores, and a
simple page paints a 4K frame in 0.5 to 1 s on a CPU node of this cluster, inside the session sandbox.

**The one rule that makes it work.** Every frame is drawn from its number alone (`index.html?f=37&shot=S1`):
no clock, no CSS animation or transition, no random number, no file from the network. Then frames can be
painted in any order on any node and painted again with the same bytes. `seq.py check-design` reads your
page for these and refuses it.

**The calls** (`P=~/blender/4.5/python/bin/python3.11`):

    $P ~/kit/graphic/seq.py new out/design                    # page (index.html, frame.js, shots.js), design.json, texts.json
    $P ~/kit/graphic/seq.py sync out/design                   # after every change of texts.json or design.json
    $P ~/kit/graphic/seq.py check-design out/design --facts ref/FACTS.md [--archive ref/archive/MANIFEST.json]
    $P ~/kit/graphic/seq.py render out/design out/preview --shot S1 --frames 1,48,96 --width 1920
    $P ~/kit/graphic/seq.py encode out/preview/S1 out/preview/S1.mp4
    $P ~/kit/graphic/fonts.py check fonts/Name.otf "a text"   # does this file have these characters
    $P ~/kit/graphic/capture.py --probe                       # is there a browser on this machine

`frame.js` gives the page `K.f` (frame), `K.shot`, `K.W`, `K.H`, `K.text(id)`, `K.span(a, b)`, `K.ease(t)`,
`K.mix(a, b, t)`, `K.font(family, px)` and `K.ready(draw)`, which loads the fonts of `design.json` from their
files and then calls your drawing once. A fault (a missing text, a font that did not load, drawing code that
stopped) is painted as a magenta bar across the top of the frame with the reason in it; `render` and `deliver`
refuse such a frame and keep it beside the output as `NAME.fault.png` for you to open.

**Numbers and names.** Every readable text is a row of `texts.json` with its basis, and the page takes its
strings from there (`K.text("id")`):
- `sourced`: the passage of `FACTS.md` it rests on, word for word; every number in the text must be in it.
- `derived`: computed by you from sourced numbers; give the arithmetic (`expr`). It is recorded as derived,
  and a rounding coarser than the digits shown needs a word that says so ("about").
- `plain`: no number and no name.
A film without `FACTS.md` can show only plain texts. A "document" you design (a form, a log page, a ticket) is
a reconstruction, however real it looks: say so in `DESIGN.md`, and never date or sign it as if it were found.

**Type.**
- Fonts are files, with their licence text beside them, declared in `design.json`; families lie in
  `~/assets/fonts/`. The machines that paint have no Chinese, Japanese or Korean fonts and few Latin ones: a
  character your file lacks is painted as an empty box, and `check-design` names it before that happens.
- Capitals at least 36 px high on the 2160-line frame (a font size of about 52 px for most families); this
  includes units, small numerals and credits. One or two families, few sizes, tabular figures for numbers that
  change, medium weight or heavier on a moving background.
- Keep everything inside the inner 90 % of the frame (`?guide=1` paints its edge).

**Motion.** Words stand still; lines, exposure and positions move, with slow-in and slow-out and no
overshoot. About 12 frames for a thing to arrive, 8 to leave, and at least 36 settled before the next thing
asks for the eye. A number that counts must stay readable: fixed digit positions, no blur.

**Pictures.** What your code draws is yours: list it under `"own"`. Anything else (a photograph, a scanned
map) must be an item of the film's archive pack, unchanged in its bytes; `check-design` compares.

**After you.** `seq.py deliver` paints every frame at full size and hands them on in the farm's own layout,
with a receipt for each frame that names the digest of your folder. It refuses a folder that changed after
`check-design` passed: run the check last.

**Not checked by any tool:** whether the sequence matches the neighbouring shots in colour and grain (compare
your first and last frame with the stills in `BIBLE.md` yourself), and whether it is understood: that is what
the blind comparison after you decides.
