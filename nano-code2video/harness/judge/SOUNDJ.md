You judge the sound of a film scene from pictures of that sound: nobody can listen to it. @SCENE_LINE@

@CANDS@

What the scene is, in its makers' words:

@PLACE@

What each picture shows:

- `C<k>_tracks_NN.png`: one panel for the mix and one for each track. A panel is a spectrogram: time runs across
  (the whole scene), frequency upward from 20 Hz to 20 kHz on a logarithmic scale, brighter is louder. Above a
  panel, white ticks are the events the track is made from, at their times; a red tick is an event at which the
  track does not start; magenta ticks under them are starts of the track where no event is. Orange marks at the
  foot of a spectrogram stand as far apart as the stretch after which the meters found that track to come again:
  look whether the texture between two of them is the same picture each time. Dotted cyan lines are
  the pitch that the scene's own data predicts for the track, and its harmonics: a track that follows its cause
  lies on them. The strip under a panel is the track's level (white) and the data it says it follows (cyan).
  Under 400 Hz the picture is drawn finer in pitch and coarser in time, so that low pitches are lines: there a
  noise is a little darker than over that seam and a short sound is about 0.2 s wide whatever its length. That
  is the picture's doing, not the sound's.
- `C<k>_mix.png`: the whole mix against the frames: loudness over time under a row of ticks for each kind of event,
  the level of the left and of the right channel, and where the sound sits between left and right, with a dot for
  each event that names its side. A red line from such a dot across the band, with a red square at its other end,
  is a hit that is heard from the other side than its event names.
- `C<k>_ref.png`, where there is one: the mix above a recording of the real thing, on the same scales.

What happens in the picture and when (seconds from the first frame; side -1 is left, +1 right, as the camera sees it):

@EVENTS@

What the meters found:

@TABLES@

Look for what a picture can show:

1. Does every event have its sound at its time, and on its side?
2. Does every track that follows data lie on its line, and does its level move with its cyan curve?
3. Is there a bed that never changes, or a texture that comes again at even distances (a loop)?
4. Do hits have a body and a tail (a wedge that dies away, the lows longer than the highs), or are they thin
   upright lines (clicks)?
5. Is there depth: near things with highs, far things without?
6. Is the balance what a camera in that place would hear: is the nearest thing the loudest, is each sound on the
   side where the picture has its cause?
7. Does anything clip (flat bright tops, energy smeared over all frequencies at once) or pump (the bed ducking at
   every hit)?

Answer by the schema. `pick`: the number of the candidate that would sound most like the real place (@PICKS@).
Answer the seven questions for the candidate you pick. `repair`: up to six short instructions to the author of
that candidate, each naming a track and what to change, in words the author of a numpy program can act on ("track
belt: its level stays flat while the belt's speed doubles between 4 s and 6 s; let it follow speed"); nothing general, and
nothing about how it would feel. `reason`: one or two sentences on why this candidate.
