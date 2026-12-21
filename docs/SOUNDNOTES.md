# North Spur 17 • Sound plan

The same five seconds pass three times. Listen for the wire bending in the wind, the load coming off the diesel and the relay picking up again. Each view moves closer to the meter. The camera stays **outside** the glass.

Distances are estimates in metres from the camera zones. Sides are listener-relative. The contracts locate the window and approach but leave some lateral positions open. I place the truck on the left and the mast on the right. These are the foreground cues in each view. The quieter carryovers appear in the full mix table below.

## S1 • The ridge, 0–5 s

| Source | Distance | Side | Action |
| --- | --- | --- | --- |
| Wind over the gate | 1–9 m | wide, left to right | Heavy buffeting as the opening fills |
| Spindrift | 0.5–5 m | left through right | Powder scours the crust in sheets |
| Mast guys and overhead line | 10–22 m | right, above | A taut strand sings, bends and relaxes with the gusts |
| Pickup bed cover | 10–12 m | left | The loose hem beats against the bed |
| Windsock | 7–10 m | high right | Lighter cloth cracks as it fills |
| Feeder loop | 16–20 m | right | A dull slap and a little steel ring on the rebound |

## S2 • The door, 5–10 s

| Source | Distance | Side | Action |
| --- | --- | --- | --- |
| Wind at the eave | 2–6 m | broad, higher on left | Air curls past the recess |
| Spindrift over the prints | 1–3 m | left to right | A dry skitter close to the ground |
| Sodium ballast | 5–6 m | just left of centre | Buzz fails, catches, breaks up and rebuilds |
| Inspection tag and chain | 4–6 m | centre-left | Uneven, paired strikes on the hollow door |
| Cable bight | 5–7 m | left | Rubber jacket knocks against the wall |
| Eave runoff on shovel | 4–5 m | left | Individual wet ticks excite the blade |

## S3 • The window, 10–15 s

| Source | Distance | Side | Action |
| --- | --- | --- | --- |
| Snow grains on the pane | 0.2–0.8 m | across the glass | Fine impacts and short sweeps along the rebate |
| Melt at the lower seal | 0.25–0.7 m | lower left towards centre | Tiny wet contacts as beads merge and slide past during the dip |
| Rack blower | 0.8–1.6 m | right through glass | Blade wash coasts through the brief loss of power |
| Power supply | 0.6–1.2 m | near centre | Transformer vibration couples into the frame, drops and swells back |
| Rack relay | 0.6–1.2 m | just right of centre | Armature releases, chatters and seats with the returning traffic |

## Beyond the frame in all three shots

| Source | S1 | S2 | S3 |
| --- | --- | --- | --- |
| Air across the far crags, continuous bed | 300–600 m, wide left | 300–600 m, wide | 300–600 m, wide right |
| Diesel set beyond the tank end of the hut | about 23 m, right | about 13 m, right | about 10 m, right, screened by the wall |

## Timing

Frame 1 starts at local time zero. At 24 fps each frame occupies 2,000 sample frames. Wind crests at frames 26, 78 and 106 (1.042, 3.208 and 4.375 s). Power dips at 68, catches at 70, stutters at 74 and starts recovering at 79 (2.792, 2.875, 3.042 and 3.250 s).

The parked pickup is silent apart from the flapping cover. I used a four-cylinder diesel driving a 50 Hz alternator for the station. Its speed changes as the load shifts. The lamp and transformer share that frequency reference. The blower coasts and the relay follows the supply with a small mechanical delay. A softer return near frame 117 leaves the metal cabinet ringing across the cut. The LEDs and beacons themselves stay silent.

## Perspective and reproduction

All 17 sources run on one continuous timeline. The shot cues repeat with fresh turbulence, impact strengths and timing variations. The snow front travels left to right over 360 ms. The direct sound of the door hardware grows as the camera approaches. The window brings forward the sharp contacts on its outer surface while softening the equipment behind it.

At 5 and 10 s a 48 ms crossfade centred on the edit blends the outgoing and incoming perspectives. Each has its own direct level, bandwidth, stereo placement and reflected level. The master fades in over 0.4 s and out over 0.6 s. A single gain adjustment leaves headroom, followed by triangular dither before 16-bit rounding.

Run `~/blender/4.5/python/bin/python3.11 out/sound.py` from the work directory. The script uses fixed random seeds, NumPy and the standard library. It verifies a temporary WAV before replacing the master and regenerates the measurements below. Checks are numerical, without an audition.

## WAV measurements

`ambience.wav` is 15.000 s of 48,000 Hz, stereo, signed 16-bit PCM. The file contains 720,000 stereo frames (720,000 samples per channel, 1,440,000 samples in total). The first and last stereo frames are both zero.

The mix figures use the 16-bit file read back from disk. Peak is the largest absolute sample on either channel. RMS averages the squared samples across both channels. Both use a full-scale amplitude of 32,768 as 0 dBFS. The band shares sum left and right energy from a real FFT.

| Interval | Peak dBFS | RMS dBFS | L/R correlation | <200 Hz | 200 Hz–<2 kHz | ≥2 kHz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Full film | -4.20 | -22.24 | 0.5669 | 41.88% | 52.17% | 5.96% |
| S1 | -4.20 | -20.92 | 0.4864 | 41.98% | 52.69% | 5.33% |
| S2 | -7.03 | -23.06 | 0.5971 | 42.75% | 48.22% | 9.03% |
| S3 | -6.41 | -23.11 | 0.6711 | 38.60% | 57.51% | 3.89% |

Fourfold band-limited interpolation estimates a peak of -4.18 dBFS. The mono fold (L + R)/2 measures -23.30 dBFS RMS, 1.06 dB below stereo.

### Each second of the master

| Time in s | Peak dBFS | RMS dBFS | L/R correlation |
| --- | ---: | ---: | ---: |
| 0–1 | -6.82 | -23.20 | 0.4886 |
| 1–2 | -4.20 | -20.93 | 0.4896 |
| 2–3 | -9.37 | -22.89 | 0.5161 |
| 3–4 | -6.72 | -18.55 | 0.4942 |
| 4–5 | -5.91 | -20.69 | 0.4690 |
| 5–6 | -10.82 | -24.03 | 0.6974 |
| 6–7 | -10.43 | -23.20 | 0.6021 |
| 7–8 | -7.03 | -24.80 | 0.6234 |
| 8–9 | -7.95 | -21.95 | 0.4907 |
| 9–10 | -7.14 | -22.03 | 0.6312 |
| 10–11 | -8.59 | -22.54 | 0.7186 |
| 11–12 | -10.70 | -22.92 | 0.6832 |
| 12–13 | -6.41 | -23.33 | 0.6408 |
| 13–14 | -9.09 | -22.98 | 0.6218 |
| 14–15 | -8.10 | -23.91 | 0.6868 |

### Layer RMS in dBFS

Each stereo layer includes its reflections, crossfades, end fades and final gain. These values precede the final PCM rounding and dither. Very quiet entries are distant carryovers.

| Layer | S1 | S2 | S3 |
| --- | ---: | ---: | ---: |
| Crag air | -45.93 | -50.75 | -50.02 |
| Wind | -22.85 | -29.76 | -34.89 |
| Spindrift | -29.78 | -30.76 | -36.92 |
| Guys | -30.76 | -36.76 | -43.98 |
| Bed cover | -36.76 | -49.76 | -58.06 |
| Windsock | -38.76 | -51.76 | -60.76 |
| Feeder loop | -40.76 | -48.76 | -56.39 |
| Wall cable | -54.76 | -40.76 | -50.14 |
| Door tag | -55.75 | -37.76 | -50.32 |
| Shovel drops | -60.76 | -42.76 | -52.66 |
| Gasket melt | -74.76 | -57.76 | -42.76 |
| Ice on pane | -75.71 | -58.76 | -41.86 |
| Diesel | -32.97 | -31.76 | -37.02 |
| Ballast | -52.66 | -28.77 | -42.01 |
| Blower | -54.91 | -41.67 | -27.05 |
| Power supply | -53.94 | -40.70 | -29.16 |
| Relay | -56.76 | -45.75 | -38.13 |

The crag air sits 23.1, 22.0 and 23.0 dB below the strongest layer in S1, S2 and S3 respectively.

### Power event by picture frame

RMS in dBFS over the 2,000 stereo samples of each listed frame. A dash marks a relay level below −100 dBFS. The blower slows after the supply drops.

| Frame | S2 ballast | S3 power supply | S3 blower | S3 relay |
| --- | ---: | ---: | ---: | ---: |
| 67 | -29.7 | -32.4 | -26.3 | — |
| 68 | -43.3 | -49.9 | -26.1 | -24.8 |
| 70 | -28.5 | -33.4 | -27.0 | -27.5 |
| 74 | -43.4 | -49.2 | -27.7 | -26.6 |
| 78 | -43.8 | -54.6 | -27.6 | -56.3 |
| 79 | -29.0 | -33.4 | -28.0 | -27.8 |
| 81 | -26.9 | -29.8 | -28.0 | -36.3 |

### Cut checks

Absolute differences between successive samples on the same channel. Each search covers 100 ms on both sides of the cut. The last column isolates the pair straddling the cut itself. All amplitudes are fractions of full scale.

| Cut | Max L | Max R | Largest jump in PCM counts | Offset of largest jump | At cut, max L or R |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5.0 s | 0.0178528 | 0.0219727 | 720 | -69.188 ms | 0.0017395 |
| 10.0 s | 0.0304565 | 0.0275574 | 998 | +65.417 ms | 0.0054932 |
