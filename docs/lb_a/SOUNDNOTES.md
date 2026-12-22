# Still open | listening positions

Approximate ranges in metres from each lens, looking north into the hatch. Left and right follow the screen. Each cut moves the listener. Water and the workings of the shop run on a single clock.

## S1 · The corner · 0–5 s

| Source | Range | Direction and action |
|---|---:|---|
| Drizzle on slate and puddles | 0.8–7 m | Wide, a few discrete splashes either side of the low camera |
| Rain on the parked bicycle | About 0.8–2 m | Slips off left, brief wet ticks on steel diminish as we pass |
| Runoff along the gutter, iron grate | 5–6 m | Centre to right, current broken by little pockets of air |
| Ribbed hood and drops from its lip | 5.6–6.3 m | Left of centre to centre right, two unequal streams |
| Washing on the balcony | 7–8 m | Upper left, a pair of soft pulls in the wind |
| Stockpot through the hatch | 7.4 m | Slight left, low simmer almost lost behind rain |

## S2 · The pass · 5–10 s

| Source | Range | Direction and action |
|---|---:|---|
| Tin and strings of eave drops | 2.6–3.4 m | West thread shifts left, east thread right of centre, impacts below |
| Gutter and grate under the eave | 2.3–3.5 m | Centre right, intermittent hollow splashes |
| Board on two hooks | 3–3.4 m | Left, small rub at a change of swing |
| Big pot and coal stove | 4.4–4.8 m | Left through the skimmer, wet bubbling over a dry tick |
| Blanching water | 3.9–4.5 m | Right, lighter breath at the rim |
| Tired exhaust fan | 8–9 m | Rear of shop near centre, low flutter through the opening |

## S3 · The last bowl · 10–15 s

| Source | Range | Direction and action |
|---|---:|---|
| Wet porcelain and broth | 0.4 m | Just left of centre, tiny meniscus sounds, leave the spoon still |
| Little pot | 1 m | Right, close fine hiss with a few small pops |
| Stockpot | 1.6 m | Left, an uneven low roll behind the rising curl |
| Coal in the range | 1.7 m | Left, separated soft cracks |
| Drizzle behind us and tin overhead | 1.5–7 m | Broad and screened under the hood |
| Bakelite receiver on the cupboard | 4.1 m | Centre right, tuning noise resolves to the whistle for the reverse angle |

## Beyond the frame

| Source | S1 | S2 | S3 |
|---|---|---|---|
| Wind and distant town air between buildings | 25 m and beyond, wide | 28 m and beyond, wide | 32 m and beyond, diffuse through the opening |
| One small engine passing beyond the lane | 38–50 m, far right moving inward | 50–70 m, right to centre, behind masonry | 75 m and receding, faint centre |

## Mix and handoff

- Run `./run_all.sh sound` from the repository root to rebuild the WAV and refresh the measurements. Every source uses seeded NumPy synthesis. There are no recordings, voices or music. Verification is numerical only.
- The two streams fall 2.53 m from the hood. Allow about 0.72 s between a release and the first landing. In S2 the west strings start landing around 5.91, 7.66 and 8.82 s. The east strings land around 6.67, 8.04 and 9.39 s. These cues follow the shot descriptions and estimated motion timing.
- Level, high-frequency detail, pan and reflected sound change together at each edit. The town air runs throughout. The camera moves under cover for S3, leaving the street wash behind the two pots. The receiver hiss comes through the hatch from the right.
- Fade in from 0 to 0.4 s. Fade the ambient layers out from 14.4 to 15 s. The whistle alone carries across the cut as specified in the film guide. It settles in the centre at 14.5 s and holds **880 Hz at −32 dBFS peak per channel** through the last 12 frames. The script checks all 24,000 samples of this isolated tone per channel against 440 complete cycles before writing the mix. Scene B starts at the rising zero crossing.

## Measurements from ambience.wav

15.000 seconds at 48,000 Hz, stereo signed 16-bit PCM. 720,000 sample frames, 720,000 samples per channel, 1,440,000 samples in all. Every 10 ms block contains signal.

Peak **-4.30 dBFS** (0.609528 full scale), RMS **-23.97 dBFS** (0.063328 full scale). The 4× interpolated peak is -4.29 dBFS. Left/right correlation is **0.3281**. The mono average measures -25.75 dBFS RMS.

Peak takes the larger absolute sample across both channels. RMS averages the squared samples of both channels before taking the root. Full scale is 32,768.

| Seconds | Peak dBFS | RMS dBFS |
|---|---:|---:|
| 0–1 | -5.05 | -24.51 |
| 1–2 | -7.72 | -24.08 |
| 2–3 | -6.50 | -23.54 |
| 3–4 | -6.11 | -24.19 |
| 4–5 | -7.12 | -23.58 |
| 5–6 | -9.89 | -24.64 |
| 6–7 | -6.30 | -23.81 |
| 7–8 | -6.88 | -23.23 |
| 8–9 | -4.30 | -22.87 |
| 9–10 | -5.33 | -23.17 |
| 10–11 | -8.81 | -24.07 |
| 11–12 | -10.93 | -24.35 |
| 12–13 | -10.74 | -24.16 |
| 13–14 | -10.09 | -24.22 |
| 14–15 | -10.21 | -25.93 |

### Layer RMS in dBFS

Values include panning, distance filtering, reflections, fades and master gain. Each layer is measured separately just before summing to 16-bit PCM. The two receiver rows separate the hiss from the calibrated tone.

| Layer | S1 | S2 | S3 |
|---|---:|---:|---:|
| Town air | -48.92 | -50.39 | -51.01 |
| Drizzle on flags | -26.06 | -33.06 | -40.34 |
| Rain on tin | -35.45 | -30.29 | -35.41 |
| Gutter current | -31.51 | -28.12 | -37.28 |
| West drops on stone | -39.78 | -33.77 | -43.90 |
| East drops at grate | -40.83 | -33.55 | -45.17 |
| Bicycle rim | -46.38 | -65.89 | -73.97 |
| Distant engine | -35.98 | -46.27 | -61.36 |
| Balcony laundry | -43.84 | -45.67 | -58.80 |
| Sign hooks | -54.38 | -44.11 | -53.32 |
| Stockpot | -46.63 | -35.32 | -27.72 |
| Little pot | -57.30 | -41.83 | -32.33 |
| Coal range | -56.21 | -44.14 | -35.54 |
| Wet rim | -83.86 | -69.08 | -49.54 |
| Exhaust fan | -53.23 | -40.87 | -36.71 |
| Receiver hiss | -65.35 | -53.10 | -43.19 |
| Radio whistle | −∞ | −∞ | -43.15 |

### Energy by band and stereo balance

Both channels contribute to the power spectrum. The middle band includes both boundary frequencies.

| Span | Below 200 Hz | 200 Hz–2 kHz | Above 2 kHz | L/R correlation |
|---|---:|---:|---:|---:|
| Full | 16.61% | 65.63% | 17.76% | 0.3281 |
| S1 | 12.85% | 62.43% | 24.72% | 0.2465 |
| S2 | 14.99% | 70.57% | 14.44% | 0.3587 |
| S3 | 22.88% | 63.04% | 14.08% | 0.3894 |

### Edit checks

Each 50 ms crossfade spans 1,200 samples per side of the cut. The table measures absolute steps between consecutive samples in the same channel. The offset marks the earlier sample of the largest step in the ±100 ms window.

| Cut | Window maximum (full scale) | PCM counts | Channel | Offset | Step at cut (full scale) |
|---|---:|---:|---|---:|---:|
| 5 s | 0.096344 | 3157 | L | +81.71 ms | 0.012970 |
| 10 s | 0.083710 | 2743 | R | -86.10 ms | 0.010193 |

The final sample is -95 counts on both channels. The next sample on the shared oscillator is zero with positive slope.
