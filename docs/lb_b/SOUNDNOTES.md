# One more portion · sound map

The ear follows the camera. Left and right are screen directions. Distances in metres are estimates from the guide cameras and the shot zones. Times below run from the start of this scene. The same kitchen and lane continue through both cuts.

## S1 · The other side · 0–5 s

| Source | Range | Side and action |
| --- | --- | --- |
| Bakelite radio | 1.3 → 1.0 m | Left at the bench, then just behind. Carry the centred tuning whistle from the soup shot and let it sink into local receiver hiss. |
| Blanching water | 4.4 → 3.4 m | Left of centre in the pass. A thin breath under the matching curl. |
| Stock and range | 3.8 → 2.8 m | Right. Low liquid movement, individual bubbles at the rim and dry ticks from the grate as the coals wake. |
| Sign wire | 5.4 → 4.5 m | Right beyond the sill. Small strain at the turn of the swing. |
| Drizzle and gutter | 6–12 m | Wide beyond the opening, breaking up across wet paving. |
| Tin lip | 5.4 → 4.3 m | Sparse impacts, little runs to the left and just right of centre. |

## S2 · Closing time · 5–10 s

| Source | Range | Side and action |
| --- | --- | --- |
| Tin hood, runoff and street | 1.2–7 m | Above and behind the head, both sides. The rain opens up at the cut. |
| Small pot | 1.3 m | Right at the sill, slipping towards centre. |
| Open stock and coals | 2.4 m | Centre-left to far left. Heaves at the start of the pan. |
| Bamboo seam and hanging ladle | 2.5–3.3 m | Left. A small pressure leak, then spaced wet ticks beneath the ladle. |
| Radio and date leaf | 4.7 m | Right towards centre as the grille comes into view. Hiss through the opening and a dry flap. |
| Reed curtain | 6.6 m | Deep centre, drifting left. A little cane chatter in the same draught. |

## S3 · Six folds · 10–15 s

| Source | Range | Side and action |
| --- | --- | --- |
| Loose skin on the board | 0.38 m | Near centre, a light dry lift and touch. Leave the suspended flour silent. |
| Bead on the rinsed bowl | 0.37 m | Right. A tiny wet slip, then a catch at the foot of the china. |
| Receiver and loose page | 1.2–1.3 m | Left, past the board. A brief return of the tuning whistle fading over the last pinch. |
| Fluorescent fitting and air over the elm | 1.2 m | Near centre, overhead. A quiet electrical undertone and moving air. |
| Stock, grate and bamboo | 2.2–2.5 m | Behind to the right. Let the boil fall back into the room. |
| Hatch, tin and wet road | 2.5–10 m | Right through the opening, softened again. |

## Beyond the frame

A small engine on a cross street passes well beyond the far shops, roughly 28–55 m away. It moves from left to right looking out, reversing in the exterior view, dying away before the close detail. A low diffuse bed of room air runs the length of the scene.

## PCM measurements

Checked the written samples of `ambience.wav`. 15.000 s at 48,000 Hz, 720,000 stereo frames (1,440,000 signed 16-bit samples, interleaved L/R).

Overall peak **-8.08 dBFS**, RMS **-25.41 dBFS**, left/right correlation **0.3718**. The mono average measures -27.05 dBFS RMS.

Peak takes the larger absolute sample in either channel. RMS averages the squares of both channels. All levels use 32,768 as full scale.

| Seconds | Peak dBFS | RMS dBFS |
| --- | ---: | ---: |
| 0–1 | -14.05 | -27.78 |
| 1–2 | -10.52 | -26.01 |
| 2–3 | -8.60 | -24.51 |
| 3–4 | -10.10 | -24.51 |
| 4–5 | -9.19 | -23.92 |
| 5–6 | -8.08 | -22.93 |
| 6–7 | -9.15 | -22.40 |
| 7–8 | -8.73 | -24.80 |
| 8–9 | -8.57 | -25.09 |
| 9–10 | -10.51 | -24.83 |
| 10–11 | -15.72 | -27.43 |
| 11–12 | -14.77 | -27.04 |
| 12–13 | -13.49 | -28.52 |
| 13–14 | -15.82 | -28.80 |
| 14–15 | -15.66 | -31.02 |

### Energy and stereo width

One-sided Fourier energy of both channels summed over each interval, with the 200 Hz and 2 kHz bins included in the middle band.

| Interval | Below 200 Hz | 200 Hz to 2 kHz | Above 2 kHz | L/R correlation |
| --- | ---: | ---: | ---: | ---: |
| All | 14.34% | 69.28% | 16.38% | 0.3718 |
| S1 | 18.14% | 70.77% | 11.09% | 0.4093 |
| S2 | 12.67% | 66.01% | 21.31% | 0.3771 |
| S3 | 10.93% | 75.47% | 13.60% | 0.2948 |

### Edit checks

For each cut the search covers 100 ms before and 100 ms after. The last column isolates the exact frame boundary.

| Cut | Largest adjacent step | Fraction of scale | Location | Step at cut |
| --- | ---: | ---: | --- | ---: |
| 5 s | 2,812 counts | 0.085815 | +15.958 ms, L | 443 counts |
| 10 s | 2,072 counts | 0.063232 | -80.396 ms, L | 188 counts |

### Layer RMS in dBFS

Measured after panning, filtering, reflections, camera transitions and end fades, before summing and 16-bit dither. A dash means the layer has no sound in that shot. Brief events include the intervening gaps in their five-second average.

| Layer | S1 | S2 | S3 |
| --- | ---: | ---: | ---: |
| Room air | -50.27 | -52.00 | -54.24 |
| Rain on paving | -35.28 | -29.00 | -35.32 |
| Receiver hiss | -34.74 | -35.42 | -32.68 |
| Tube and ballast | -41.77 | -49.15 | -40.95 |
| Distant engine | -36.04 | -33.15 | -67.70 |
| Open stock | -28.28 | -29.47 | -36.95 |
| Blanching water | -39.14 | -35.97 | -43.43 |
| Bamboo seam | -46.22 | -37.99 | -50.38 |
| Coal draught | -35.90 | -37.83 | -43.49 |
| Coal ticks | -44.96 | -50.87 | -57.25 |
| West tin | -44.96 | -40.67 | -52.79 |
| West eave drops | -49.75 | -45.95 | -60.97 |
| East tin | -45.91 | -41.29 | -51.76 |
| East eave drops | -52.39 | -46.07 | -59.00 |
| Sign wire | -49.93 | -51.72 | -61.50 |
| Ladle drips | -58.26 | -42.91 | -65.33 |
| Air over elm | -42.12 | -47.19 | -38.33 |
| Calendar leaf | -56.12 | -44.97 | -65.33 |
| Reed curtain | -58.76 | -50.12 | -60.64 |
| Wrapper tip | — | — | -47.70 |
| Rinse bead | — | — | -50.00 |
| Dial whistle | -43.88 | — | -42.95 |

### Perspective check

The table gives right channel RMS minus left channel RMS in dB. Positive values place the sound to the right.

| Source | S1 | S2 | S3 |
| --- | ---: | ---: | ---: |
| Receiver hiss | -7.1 | +1.7 | -5.7 |
| Open stock | +3.7 | -3.9 | +2.9 |
| Blanching water | -2.3 | +4.3 | +6.2 |
| West tin | +2.6 | -5.9 | +3.3 |
| East tin | -2.5 | +5.5 | +6.6 |

### Cue and mix details

The whistle begins at a rising zero crossing, 880 Hz for 24,000 samples (440 cycles, 12 frames) with a −32 dBFS peak. The entire opening rises over 400 ms. After the match the frequency drifts and the whistle recedes beneath the pot. It surfaces again during the last shot and dies away with the final 600 ms fade.

The same continuous sources feed the different camera positions. Each edit blends two stereo perspectives over 48 ms, centred on the cut. The outside paving bed is set 6 dB above its indoor level before the fades. The emitter positions, small-room reflections and timings are estimates from the guide and contracts. The strongest ladle impact falls at 7.386 s, the leaf stirs around 9.2 s, the skin settles at 11.657 s and the bead catches at 12.301 s. These are sound cues chosen from the shot descriptions, without final picture sync.
