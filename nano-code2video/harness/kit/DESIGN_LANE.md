## Design lane and people

This scene was given tools that most scenes do not have. Use each only for what is written here for this
scene; where nothing is asked, the scene is made exactly as any other.
<!--WORDS-->
Every word these tools show (laid on the picture, drawn in a sequence, set in a document) is in @WORDS_LANGUAGE@.
<!--/WORDS-->
<!--WORDSTYLE-->
All words of this film are set by one scheme; whoever lays words on a picture or draws a sequence is given it,
and what you ask of them should fit it. The scheme: @WORDS_STYLE@
<!--/WORDSTYLE-->
<!--ONPIC-->

**Graphics on the picture.** The director asked that this scene carry, for the viewer:

@DESIGN_INFO@

For a line of the form `onpicture`: the lead writes into the contract row of the one shot that carries it
`"info": {"form": "onpicture", "says": "<the information, as above>", "from": "<who asked>"}`, names in
`intent` the thing the label will point at, and the camera of that shot leaves quiet space beside it for the
whole shot (words need 56 frames to be read: 12 to arrive, 36 settled, 8 to leave). No other shot gets
graphics, and nobody paints words into the picture itself. After the shot is locked, one session lays the
graphics over the finished frames with `~/kit/onpicture/onpic.py` (card: `~/kit/onpicture/CARD.md`); the plain
frames are kept, and the version with graphics stays only if viewers who compare the two blind understand more
and do not find that it fits the film less.
<!--/ONPIC-->
<!--SEQ2D-->

**A 2D design sequence.** For a line of the form `sequence`, the whole scene is drawn flat by a page and
painted by a browser on CPU, by one session (`~/kit/graphic/seq.py`, card: `~/kit/graphic/CARD.md`); nothing of
it is built in 3D.
<!--/SEQ2D-->
<!--ARCHIVE-->

**Archive material.** The film has a pack of real material at `~/work/ref/archive/` (`INDEX.md` lists it,
`MANIFEST.json` records the licence text of every file). The director named for this scene: @ARCHIVE_ITEMS@.
Only these may appear, loaded through the manifest:

    import sys; sys.path.insert(0, "/home/c2v/kit/archive"); import archive
    path = archive.path_of("/home/c2v/work/ref/archive/MANIFEST.json", "item_id")    # raises for anything else

No other outside picture, footage, sound or font may be used, and nothing from `~/work/ref/img/`: those
pictures are for looking at. Every saved shot is compared with the pack (`~/kit/archive/blendcheck.py`); a
file that is not an admitted item is written into the film's licence record, and a film with such a file is
not released. A related record is never shown as the event itself. `LICENCES.md` among your files lists
what this scene may use; card: `~/kit/archive/CARD.md`.
<!--/ARCHIVE-->
<!--PEOPLE-->

**People in the distance.** The director asked for people in this scene: @PEOPLE_BRIEF@. They come from
motion capture (`~/kit/people/`, card: `~/kit/people/CARD.md`) and are for the far and the middle distance
only: a figure may be at most 250 pixels tall on the 2160-line frame (12 % of the frame height). Closer than
that, and for hands, faces or a body that fills the frame, this tool is not to be used. The lead writes the
`"people"` block of `contracts.json` (who, how many, which paths or spots, which shots); one builder places
them with `people.add(...)` after the set and the lamps exist; every saved shot is checked with
`~/kit/people/people.py check`, and what it finds is written into the scene's record. `LICENCES.md` among your
files names the licence of the clips.
<!--/PEOPLE-->
<!--CAST-->

**Recorded people in this scene.** The director asks for @PEOPLE_BRIEF@. Read `~/kit/cards/figure.md`.
Give every person a role with a `figure` in the contract's `people` block. One author places them with
`people.add` after setting the frame range, set and lights. The saved shots are checked and the motion
licence travels with them. The permitted recordings are in `~/assets/mocap`. Inspect the largest
view and the action through contact at full size.
<!--/CAST-->
