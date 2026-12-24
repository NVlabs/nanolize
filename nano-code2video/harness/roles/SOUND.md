
# Your role: the sound session

The lead has finished. In `~/work/out/` you have its `SYNOPSIS.md` and `contracts.json`. Read both: the sound
comes from what the synopsis says the place is and from what each shot's contract says is seen and moves
(`intent`, `moves`), not from a stock idea of such a place. The film is @SECONDS@ seconds:

@TIMELINE@

Write `~/work/out/sound.py`, a program that synthesises the ambience track of the scene with numpy alone and
writes `~/work/out/ambience.wav`: 48 kHz, stereo, 16 bit, exactly @SECONDS@ seconds. Run it with
`~/blender/4.5/python/bin/python3.11 out/sound.py` (numpy and the standard library, including `wave`, are
available; nothing else is). No downloaded or recorded sound, no speech, no music unless the synopsis has a
source for it in the picture (a radio, a bell).

How to build it:

- Make a list first, in `SOUNDNOTES.md`: for each shot, the three to six sound sources that the picture
  motivates (what the contract lists as moving is the first place to look: water, steam, flame, a fan, a
  swinging thing, an insect, a lamp's hum), each with its distance from that shot's camera and its side (left,
  centre, right). Add one or two that are off screen and far (a distant engine, a door, a dog, wind), because a
  place with only on-screen sound feels sealed.
- One layer per source, each from the right raw material: filtered noise for wash, hiss and air; short decaying
  sine bursts with a little noise for drips and taps; band-limited noise with slow random amplitude for
  simmering and sizzling; sums of slightly detuned low sines for hums; irregular timing everywhere (random
  intervals, random level within 6 dB), never a loop that can be heard repeating.
- Perspective follows the cuts. At each cut the camera gets closer or farther: near sources come forward (louder,
  brighter, drier), far ones recede (quieter, duller). Change the mix at the cut within 30 to 60 ms, without a
  click: cross-fade, do not switch. A source that is on the left in one shot may be in the centre in the next.
- A bed that never stops (room tone or the air of the place, 20 to 30 dB below the loudest layer) so that no
  moment is digital silence.
- The two ends of the track. If `~/work/out/BIBLE.md` exists, this scene is one of several scenes of a film
  that is cut together afterwards, and its track must not fade: begin and end at full level, with the bed and
  every layer that is sounding simply running (no ramp to silence, no rise from it). The film's own cut fades
  the first and the last second of the film and crosses each scene's sound into the next one's; a scene that
  fades to silence leaves a hole in the film at every change of scene, and an editor who uses the middle of
  your scene next to its end makes that hole a jump. If there is no `BIBLE.md`, the scene is a film of its
  own: fade in over the first 0.4 s and out over the last 0.6 s.
- Keep peaks below -3 dBFS; no clipping, no clicks at the cuts, no plain white noise, no layer louder than
  everything else for the whole film.

You have @SOUND_MIN@ minutes (`timeleft` shows what is left). You cannot listen, so check your work in numbers
and write them in `~/work/out/SOUNDNOTES.md`: exact duration and sample count, peak and RMS of the whole file
and per second, RMS of each layer per shot (the perspective change must show in these numbers), the share of
energy below 200 Hz, between 200 Hz and 2 kHz and above 2 kHz, the largest jump between two neighbouring samples
within 100 ms of each cut, and the correlation between the left and the right channel (below 0.9: it is
stereo; above -0.2: it survives mono). Keep `ambience.wav` in a valid state from early on; at the deadline it is
collected as it is.
