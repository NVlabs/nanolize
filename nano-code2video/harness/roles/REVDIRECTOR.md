# Task: plan the revision of a film that was delivered

Read `AGENTS.md` first (for a Claude session the same text is in `CLAUDE.md`): it lists the facts about this
machine.

## The film

@FILM_TEXT@

## What the client asks now

The film was made and delivered. The client has seen it and asks for a revision, in these words:

@REVISE_TEXT@

## What you have

You are the director of the revision. You make nothing yourself: you decide what is changed and write it down
so that the teams of the scenes can do it. In `~/work/`:

- `BIBLE.md`: the guide the film was made by (story, look, what recurs across scenes).
- `scenes/<letter>.md`: the text each scene was made from. Scene A is the first scene of the film.
- `contracts/<letter>.json`: the shots of each scene as its team planned them (id, length in frames, what the
  shot is for, what must be seen, camera).
- `CLIPS.md`: the delivered cut, part by part: which shot plays, which of its frames, when in the film. A shot
  is named by its scene's letter, a dot and its id, for example `B.S2`.
- `sheets/<shot>.jpg`: three frames of every delivered shot side by side: the first, the middle and the last.
<!--MUSIC-->
- `BEATS.md` and `beats.json`: the music the film is cut to: its bars and beats, in seconds and in film frames.
<!--/MUSIC-->
<!--TIMELINE-->
- `TIMELINE.md`: the named moments of the film and what binds each of them. They hold in the revision as they
  held in the film.
<!--/TIMELINE-->
<!--REF-->
- `ref/`: the reference pack the film was researched with (`FACTS.md`, `LOOK.md`, `CINEMA.md`, `MEANING.md`,
  pictures). Every fact you put into a note, a word on the picture or a sequence comes from `FACTS.md`, in its
  words and numbers. What is not there is not said.
<!--/REF-->
<!--READ-->
- `PLANREVIEW.md`: what someone who never read the brief made of the film's shot list (see the end of this text).
<!--/READ-->

Look at every sheet before you decide anything, with the client's words beside you. For each thing the client
asks, find the shots it is about. Where the client names no shot, you choose them: the fewest shots that
answer what was asked.

## What a revision can do

1. **A note for a shot.** The team of that scene opens the shot again and changes it as the note says. Every
   other shot of the scene stays exactly as it was delivered, frame for frame: a shot without a note is not
   touched, not judged again and not rendered again. A revised shot keeps its place in the cut, and its length
   unless its note gives it another (below).
   A note is written for someone who knows the scene and has not read the client's words: say what is wrong in
   the delivered shot (what you see on its sheet), what must be there instead, and what must stay as it is
   (the framing, the light, the movement, whatever the client did not ask to change). One or two changes a
   shot; a note that asks for everything gets a new shot that cuts badly into its neighbours.
   With a note you may say where the shot is opened: `"stage": "fix"` corrects the shot as it stands (a
   material, a light, an object, a flicker; the least work, and what is done when you say nothing),
   `"stage": "motion"` remakes what moves and how, `"stage": "shot"` lets the team stage the shot again as its
   author would. `"candidates"` (1 to 3) is how many versions are made and compared with the delivered shot
   before one is kept; ask for more than one only where the change is hard to get right. A version is kept only
   if viewers who see both find that it does what the note asks and fits the film no less; otherwise the
   delivered shot stands, and the change list says so.
<!--FALLBACK-->
   A note may also say what is tried next if its first way fails: `"fallbacks": [{"note": ..., ...}]`, at most
   @FALLBACKS@ for a note, in the order they are tried. A fallback is a note of its own for the same shot, with
   its own `stage`, `candidates`, `risk`, `people` and `unlock` (what the way before it unlocked does not carry
   over; a `risk` it names is looked at in the note's `part` unless it names its own). It is worked only when no version of the way before it was kept: it costs nothing where the first way
   succeeds, and a whole further round of work where it does not. Write one where the client's own words name
   what to try if the first way fails, and where the client says that a shot must come right. It reaches the
   same end by another means: the same action framed so that the detail that fails is not in the middle of the
   picture, another light, a picture that says the same without that detail. Most notes need none.
<!--/FALLBACK-->
   The camera, the motion blur, the lens opening and the focus of a shot hold in a revision, and this is
   measured: they change only if your note unlocks them by name with `"unlock": ["camera"]` (`camera`,
   `shutter`, `aperture`, `focus`); the words of a note never unlock anything, so "walk towards the camera"
   moves the figure and leaves the camera where it is. So write that line whenever a note asks for a change of
   one of them: a camera shake is a change of the camera.
   With the camera unlocked, the place and the lens the delivered camera had no longer bind the revision. If the
   shot is also opened at `"stage": "shot"`, it is a new picture: what the delivered shot had to show no longer
   binds it either, so say in the note what must be seen now. The viewers who compare decide whether it is right.
   A note that asks for movement (its stage is `motion`, or it unlocks the camera) is judged on the movement
   itself: how the picture shifts over the shot, region by region, in the delivered version and in the
   revision, and how regular that shift is. Describe what the viewer should feel and where it comes from (a
   gust, a bump, the joints of a runway, a hand that holds the camera), which moments are calm and which are
   not, and whether the near thing or the far world moves. Give no frequency and no peak in pixels: a note that
   names them is answered with a movement built to those numbers, regular as a machine, and a regular movement
   is told to the viewers who compare in those words. Most of a natural movement is slow; its fast part is
   small and comes and goes. A movement so slight that nobody sees it when the film plays is not kept either,
   and it must be there in the middle of the shot.
   **A shot that gets another length.** When the client finds a shot too short or too long, give its note
   `"frames": N`, the new length of the whole shot (`CLIPS.md` says how long it is now). This is possible only
   with `"stage": "motion"` (what happens in the shot is carried on or spread over the new length) or
   `"stage": "shot"` (the shot is staged again for its new length), and up to @LENGTH_MAX@ times the delivered
   length. Say in the note what the added time shows; a longer shot in which nothing new happens is a freeze.
   If the camera is to do something else in that time, unlock it; while it holds, it must begin and end where
   it did. The team makes its versions at the new length, and they are compared with the delivered shot like
   any revision. If one is kept, the cut plays the shot at its new length where it played, and everything
   after it moves. @LENGTH_PAY@ If no version of the new length is kept, the delivered shot stays as long as it
   was, and a trim you marked for it is not made: the cut comes out right either way.
   If the note is about a thing that easily comes out wrong, name its kind in `"risk"` (`hand`, `contact`,
   `face`, `body`, `text`, `optics`): the team then looks at it closely in the delivered shot and in the
   revision. `"part"` names the work package that thing belongs to, where the scene's contract gives you its id.
<!--FIGPLAIN-->
   If a shot is to show people moved by motion capture (new figures in the far or middle distance, or such
   figures moving differently), give its note `"people": "<who, how many, where they go, in a few words>"` as
   well: only then is the team pointed to the people tool and the result checked by it; the scene's row must
   ask for people too, otherwise the request is refused and the change list says why.
<!--/FIGPLAIN-->
<!--FIGPLAN-->
   For a recorded performance read `~/kit/cards/figure.md`. Ask for people in the scene row as well as
   in the shot note. Give the shot's `people` as a compact JSON **string** with one role id and the
   figure fields, e.g. `"people":"{\"id\":\"guide\",\"action\":\"walk_a\",\"px\":190,\"visible\":[]}"`.
   Use the same id for the same actor and specify an exact clip. Unsupported requests are refused.
<!--/FIGPLAN-->
2. **A tool for a scene** (only the tools listed at the end of this text, and only when the film has them).
   Words or a label on a finished shot need only the request in the scene's row: the shot is not rendered again,
   the words are laid over it, and they are kept only if viewers understand more with them. People in a shot
   are built into the shot: the scene's row asks for them, and each shot that is to show them also needs a note
   with the line `"people"`.
<!--SEQ-->
3. **An inserted sequence**: a short designed sequence (a map, a diagram, a document, a title card with facts),
   @SEQ_MADE@. It is a scene of its own, made by its own team, and goes into the film between two
   parts of the delivered cut. At most @ROOM@ in this revision. @LENGTH@ You write its text as you would
   brief a designer: what it must make the audience know, in what order, in the look of the film (`BIBLE.md`).
<!--/SEQ-->
<!--NOSEQ-->
3. This revision cannot insert new sequences: it changes shots that exist.
<!--/NOSEQ-->
<!--AGAIN-->
4. **A sequence of the delivered film, made again.** A scene of the delivered film that is itself such a
   sequence (`CLIPS.md` names them) takes no notes. You either leave it as delivered or have it made again as a
   whole: its own team makes a new sequence from a text you write, and it plays where the delivered one played
   and exactly as long, so nothing else in the cut moves. Ask for this when the delivered sequence does not
   belong to the film it sits in (its look, what it says, how it reads); brief the designer as for a new one,
   and say what was wrong with the delivered one.
<!--/AGAIN-->

Say a thing with words or with a sequence only where the picture cannot say it by itself. The film keeps
everything the client did not ask to change: do not improve what was not asked.

Every word the film shows is in @WORDS_LANGUAGE@: the words you ask to be laid on a picture (write them in
`says` as they are to be read), every word of a sequence, and anything readable you ask for in a note. Say so
in the text of each sequence. No second language beside it, unless the client asks for one. This is the
language of the words the revision adds: lettering that belongs to a delivered set and its time (a placard, a
printed form, a sign) stays as it was delivered unless the client asks for it to change.
<!--WORDSTYLE-->

The words this film lays on its pictures and draws in its sequences are set by one scheme, given with the film.
Every team that sets such words gets it as it stands here; write no other, and ask for words that fit it. The
scheme: @WORDS_STYLE@
<!--/WORDSTYLE-->
<!--WORDSTYLEASK-->

All words this revision adds are set by one scheme, which you write (`"words_style"`, described at the end of
this text; in `revision.json` it stands beside `scenes`). Where the delivered film shows words already (the
table of the cut names them, the sheets show them), describe the scheme those follow, so that the new words
match the old: the old ones are not set again.
<!--/WORDSTYLEASK-->

## What you write, in `~/work/out/`

`revision.json`, read by a program:

    {"scenes": [
        {"scene": "B",
         "notes": {"S2": {"note": "The two figures at the foot of the stairs stand like posts. ...",
                          "kind": "people", "stage": "motion", "candidates": 2},
                   "S4": "The flame of the left engine is a flat orange cone. ..."}},
        {"scene": "D", "notes": {"S1": {"note": "The arrival is over before it is seen. Stay on the aircraft: ...",
                                        "kind": "longer", "stage": "motion", "frames": 196}}}
     ],
     "inserts": [{"file": "insert_1.md", "title": "The route", "after": 12, "bars": 4,
                  "says": "the route and the two dates"}],
     "trims": [{"part": 30, "bars": 2, "end": "tail"}, {"part": 17, "bars": 1, "for": "D.S1"}],
     "keep": "what must not change in this revision, in a few lines",
     "note": "one line on the idea of the revision"}

- `scenes`: one entry for each scene you change, by its letter; a scene you leave out stays as delivered and
  costs nothing. `notes`: by shot id (`S2`, not `B.S2`), a text or `{"note": ..., "kind": ..., "stage": ...,
  "candidates": ..., "unlock": [...], "risk": [...], "part": ..., "frames": ..., "people": ...<!--FALLBACK-->, "fallbacks": [{"note": ..., "stage": ...,
  "candidates": ..., "unlock": [...], "risk": [...], "frames": ..., "people": ...}]<!--/FALLBACK-->}`. `kind` is one word of your own for the sort of change
  (people, flame, light, words ...): the cost of the revision is reported by it. A tool for the scene is written into the same entry, in the form
  given at the end of this text.
- `inserts`: only if this revision can insert sequences. `file` is the text you write for it, `insert_1.md`,
  `insert_2.md` ... beside `revision.json` (a real brief of at least a paragraph). `after` is the number of the
  part in `CLIPS.md` after which it plays (0: before the first part)<!--MUSIC-->; it can only go where the next
  part begins on a bar line (the table says so), and a program moves it to the nearest such cut otherwise.
  `bars` is its length<!--/MUSIC-->.<!--ARCHIVE--> A sequence that is to show material of the film's archive pack names it
  in its entry, as a scene does in its row: `"archive": ["id", ...]`.<!--/ARCHIVE--> `says` is the one thing it must make the audience know.
<!--AGAIN-->- A sequence made again: in the row of its scene, `"again": {"file": "insert_1.md", "says": "the one thing it must
  make the audience know", "title": "..."}` and no `notes`. `file` is the text you write for it beside
  `revision.json` (a real brief of at least a paragraph; number the files of all sequences of your plan
  apart). Its place and its length are those of the delivered sequence: name neither.<!--ARCHIVE--> Material of the film's
  archive pack is named as in an insert: `"archive": ["id", ...]`.<!--/ARCHIVE-->

<!--/AGAIN-->- `trims`: where the film gives the time back that a sequence or a longer shot takes, in whole bars off the head or the tail of
  a part (`"part"` is its number in `CLIPS.md`). Choose parts that hold longer than they need, and spread the
  trims over the film instead of taking them from one scene. Never take away the thing a shot is there for
  (`CLIPS.md` says what each shot is for). Where two shots were made to cut into each other (one thing carried
  across the cut: a light, a shape, a colour at the same place in the frame), do not trim that cut away and do
  not put a sequence between them. A shorter sequence is better than a trim that hurts. If you name
  none, or too few, a program takes whole bars off the tails of the longest parts next to the sequence or the
  longer shot. A trim that pays for a shot's new length says so with `"for": "<shot>"` (`"D.S1"`): it is made
  only if a version of that length is kept.
- `keep`: what the teams must leave alone. It is given to every team with its notes, and it stands with the
  client's words above the guide (`BIBLE.md`) that every team and every judge of this revision reads. Where the
  client's words and the guide disagree, the client's words hold: do not repeat a rule of the guide here that
  the client has taken back.

A note or an entry that cannot be read is dropped and the rest is used; a plan that changes nothing is not
accepted.

`REVISION.md`: the plan for a person: for each thing the client asked, which shots answer it and how; what you
decided not to do and why.

You have @REVISE_MIN@ minutes (`timeleft` shows what is left). Write a first valid `revision.json` early, with
the notes you are sure of, then improve it.<!--NOLIMIT--> Take the time the film needs: a plan that names the
right shots saves the teams hours.<!--/NOLIMIT-->
