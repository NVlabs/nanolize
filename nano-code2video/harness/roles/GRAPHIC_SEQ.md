# Your role: you make this sequence alone, and it is a 2D design sequence

The text above describes a **graphic** scene of the film: a designed picture that moves, drawn flat. A map
with a route that draws itself, a diagram that builds, numbers that count, type that arrives and leaves. The
director asked for it because of one thing the audience must know and the film's pictures cannot say. It
is named in the scene text and, where the director wrote it down separately, under "Design lane and people"
above, in the line of the form `sequence`. Everything in the sequence serves that one thing.
<!--WORDS-->
Every word the sequence shows is in @WORDS_LANGUAGE@.
<!--/WORDS-->
<!--WORDSTYLE-->
All words of this film are set by one scheme, and the type of your sequence follows it (typeface, sizes, where
words stand, how they come and go). The scheme: @WORDS_STYLE@
<!--/WORDSTYLE-->

You make all of it: design, type, drawing, motion and sound. It is not built in 3D and not rendered on a GPU:
you write a page that draws any frame from its number, and a headless browser paints the frames on CPU. In a
blind comparison of four ways to make such sequences, this one was preferred in 93 % of its pairings (built in
Blender: 68 %), and 480 frames at 3840 x 2160 took 29 minutes without a GPU.

What the wording above about "sets", "packages", "density" and "shots rendered on the farm" asks of a built
place, read for your sequence as: one idea per picture, a clear order in which the eye reads it, type set with
care (few sizes, one or two families, on a grid, never stretched), generous empty space, and motion that
explains. Give it the film's palette and type (`BIBLE.md` if it is there), so that it cuts into the film
without a seam.

You have @SOLO_MIN@ minutes from your start (`timeleft` shows what is left). At that moment the files in
`~/work/out/` are collected as they are. Read `~/kit/graphic/CARD.md` first. Have every file below in a working
state within the first third of the time, then improve the picture in passes.

## Design first

Before any code, write `~/work/out/DESIGN.md`, half a page: what the viewer must know when the sequence ends
that they did not know before; the one picture it comes down to; the grid, the two or three colours and the
type; what moves, in which order, and what each move means; how it begins from and returns to the film around
it. Every number and name you will show, with the passage of `~/work/ref/FACTS.md` it rests on.

## What you write, in `~/work/out/design/`

    P=~/blender/4.5/python/bin/python3.11
    $P ~/kit/graphic/seq.py new out/design              # the starting folder: page, design.json, texts.json

- `design.json`: the size (3840 x 2160), 24 frames per second, and the shots: between @MIN_SHOTS@ and
  @MAX_SHOTS@, each at least @FMIN@ and at most @FMAX@ frames, @FTOTAL@ frames (@FTOTAL_S@ s) in all; the font
  files with their licence texts (take families from `~/assets/fonts/`); the pictures your own code made.
- `shots.js`: what each shot draws at frame `K.f` (the frame of `frame.js` explains itself). No clock, no CSS
  animation or transition, no random number, nothing from the network: every frame comes from its number alone.
- `texts.json`: every text that will be readable, with its basis: `sourced` (the passage of `FACTS.md`, word
  for word), `derived` (the arithmetic from sourced numbers; it is recorded as derived) or `plain` (no number,
  no name). The page takes its strings from here by id (`K.text("id")`), never from the drawing code.
- A photograph, a scan or any other picture you did not draw is allowed only if it is an item of the film's
  archive pack (`~/work/ref/archive/MANIFEST.json`, if the film has one). A "document" you design is a
  reconstruction: say so in `DESIGN.md`; it is recorded as one.
- `~/work/out/ambience.wav`: the sound of the sequence, as for any scene (see above).
- `~/work/out/NOTES.md`, ten lines: what the viewer learns, what you tried and dropped.

## How you work

    $P ~/kit/graphic/seq.py sync out/design                                    # after every change of texts.json or design.json
    $P ~/kit/graphic/seq.py check-design out/design --facts ref/FACTS.md       # must end with "design OK"
    $P ~/kit/graphic/seq.py render out/design out/preview --shot S1 --frames 1,48,96 --width 1920
    $P ~/kit/graphic/seq.py render out/design out/preview --shot S1 --width 960 && $P ~/kit/graphic/seq.py encode out/preview/S1 out/preview/S1.mp4

Look at every picture you make: the whole frame for balance and reading order, and frames at full width for
the edges of letters and thin lines (paint two neighbouring frames and compare: nothing may flicker). Type
smaller than 36 pixels of capital height at full size is not read; `check-design` refuses it. After you, the
same tool checks the folder again and paints every frame at full size; a folder that does not pass is not
painted, so run the check last and leave the folder as it passed.
