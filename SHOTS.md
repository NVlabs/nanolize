# The 27 shots

Each still below comes from the middle frame of the corresponding source shot.
The image number combines the shot number and the three-digit frame within that shot.
For example, `3060.png` is frame 60 of S3. The numbering starts again in each scene.

Each scene has its own `contracts.json` with the shot lengths, framing and movement,
`regions.json` with the set construction order, and one `shot_sN.py` per camera move.
The [build script](tools/build.py) loads these modules in a fresh Blender process.
Where the cut uses a second lighting or lens pass, [lookpass.py](tools/lookpass.py)
applies the values in the scene's `shots.json` after the [lock step](tools/lock.py).

## The Watchmaker · 钟表匠

![The shop after closing, the bench and the open watch](assets/show_watchmaker.jpg)

Through the doorway, past a row of clocks, down to the first beat of an open movement.
The shop uses the original region passes, followed directly by the lighting pass.

[Set and cameras](scenes/show_watchmaker/) · [Takes S1fix, S2a, S3fix](reference/show_watchmaker/shots.json) · [Sound](sound/show_watchmaker/sound.py)

## Street Corner After Rain · 雨后街角（多会话团队版）

![A wet street, the noodle stall and ripples in an enamel basin](assets/ctl_team.jpg)

The camera follows reflections on wet paving to a stall that is still serving.
In the last shot a drop lands on a pair of painted fish. This is the multi-session team
film *The Last Drops*. It has its own [lens and color module](scenes/ctl_team/filmlook.py).
The earlier pilot and single-session comparison film are outside this edition.

[Set and cameras](scenes/ctl_team/) · [Takes S1fix, S2fix, S3fix](reference/ctl_team/shots.json) · [Sound](sound/ctl_team/sound.py)

## Fish Market · 鱼市

![The quay, the scales and the fish packed in ice](assets/show_fishmarket.jpg)

Before sunrise the market is ready for the first weighing. The last shot brings the camera
down to the crushed ice at the front of the stall.

[Set and cameras](scenes/show_fishmarket/) · [Takes S1a, S2a, S3fix](reference/show_fishmarket/shots.json) · [Sound](sound/show_fishmarket/sound.py)

## The Projection Booth · 放映室

![Two projectors, the last reel, the gate, the missed cue, the loose spool and the beam over the seats](assets/booth.jpg)

A missed cue leaves the second machine dark. The camera follows the last strip of film through
the gate, then looks back from the empty seats. S1, S5 and S6 use the shallow-focus pass.

[Set and cameras](scenes/booth/) · [Six selected takes and settings](reference/booth/shots.json) · [Sound](sound/booth/sound.py)

## Black Hole and Accretion Disk · 黑洞与吸积盘

![The accretion disk, the radiator, the probe, a reflection and the tethered notebook](assets/bhole.jpg)

A probe pays out from a ship beside a bright disk. The [lensing code](kit/lensing.py)
computes three lookup tables at build time for a Schwarzschild black hole. It bends the
light from the disk and the star map in the world shader. S2 and S3 use the dimmer pass.

[Set and cameras](scenes/bhole/) · [Five selected takes and settings](reference/bhole/shots.json) · [Sound](sound/bhole/sound.py)

## Space Elevator · 太空电梯（两场戏）

### Sea platform · 海上基站

![The sea platform and car 07 at the dock, taking the load and ascending](assets/elev_a.jpg)

Car 07 leaves its sea platform at dawn. S1–S3 use the dim pass. S4 uses shallow focus.

[Set and cameras](scenes/elev_a/) · [Four selected takes and settings](reference/elev_a/shots.json) · [Sound](sound/elev_a/sound.py)

### Orbital station · 轨道站

![Car 07 arrives above the lights of Earth and a worn latch closes](assets/elev_b.jpg)

The same car arrives in silhouette above Earth. S1 and S2 use shallow focus. S3 uses the dim pass.

[Set and cameras](scenes/elev_b/) · [Three selected takes and settings](reference/elev_b/shots.json) · [Sound](sound/elev_b/sound.py)

### The combined cut

The two standalone scenes run for 16 and 14 seconds. The [final edit](reference/elev/edit.json)
takes these inclusive frame ranges from each shot. Source frame numbers are one-based.

| Scene | Shot | Frames kept | Timeline | Length |
| --- | --- | --- | --- | ---: |
| Sea platform | S1 | 1–80 | 1–80 | 80 |
| Sea platform | S2 | 1–64 | 81–144 | 64 |
| Sea platform | S3 | 9–88 | 145–224 | 80 |
| Sea platform | S4 | 1–136 | 225–360 | 136 |
| Orbital station | S1 | 1–68 | 361–428 | 68 |
| Orbital station | S2 | 5–156 | 429–580 | 152 |
| Orbital station | S3 | 1–96 | 581–676 | 96 |

At 48 kHz and 24 fps, each picture frame covers 2,000 stereo samples.
The [audio edit](sound/synthesize.py) accounts for the shot's starting offset within the scene
and applies a 720-sample fade at each end of every retained clip. The cut runs for
1,352,000 samples per channel. The two full scenes remain independently reproducible.

### Lighting settings

All three passes use the film lens layer and motion blur. The ambient factor scales the sky,
sun and broad area lights while preserving animated changes in intensity.

| Pass | Ambient factor | Exposure change | Aperture |
| --- | ---: | ---: | --- |
| Dim | 0.35 | +0.5 stops | Original |
| Dimmer | 0.18 | +0.9 stops | Original |
| Shallow | 0.35 | +0.5 stops | Open one stop, subject to the shot's f-stop limit |
