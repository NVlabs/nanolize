# Verification

The original production tests below used the full edit. The public branch supplies the stereo effects and ambience mix.

The reference is the 5,578-frame final cut of *Apollo 11 · The Eagle Has Landed* at 24 fps. We rebuilt all 57 scenes and rendered a 4K sample from each. **We did not rerender all 5,657 source frames.** The complete picture edit and the three master encodes were tested separately using the original pictures and freshly synthesized audio.

## Inputs and launch effects

- Verified all 52 input files and their 339,653,141 bytes against the [manifest](assets/inputs.json). Converted all six Earth and Moon maps again from local copies of the source grids with Pillow 13.0.0 and NumPy 2.5.5. All six hashes matched. The tests did not download every item again from its provider.
- Rebuilt all seven motion candidates from BVH. The action arrays matched the original data, including both waiting clips.
- Verified the four optional archives and all 3,809 [expanded files](reference/volume-files.json). The build used all 55 primary simulation keys. Each test metadata file was created separately with its 20-character directory key and matched its reference digest. The primary VDB files remained unchanged.
- Generated the secondary volumes from those primary bakes. In LB.S3, `2f9cc9270e13908db49d` produced the entrainment pass `4c799d752aeb70d1c451`, which produced the shear pass `c34ec85099f43edc0401`. Ran a cold build of `a92617b9c197756c26ad` through the Blender child process using the original specification and geometry. It used eight threads, produced 60 grids and wrote the same 20-character key as the reference. Only the bake and conversion times differed in the metadata. The other 54 primary solves were not repeated.
- Moved the saved LA–LD shots away from their build directories and rendered without access to an adjacent cache. Sixteen shots requested volumes. All 3,878 file references were restored from packed bytes.

## Scene and render comparisons

Built and locked all shots in Blender 4.5.17 LTS, including the 29 additional lighting passes. All 57 [scene descriptions](reference/blends) passed the [comparison](tools/compare_blend.py). The descriptions cover render settings, geometry, materials, node graphs, images, lights, animation and evaluated instances and cameras at the first, middle and last frames. Numeric fields use a tolerance of `1e-5 × max(1, |a|, |b|)`. The file name and the thread count overridden at load time are ignored.

On NVIDIA H100 80 GB GPUs, each midpoint render passed the 3840 × 2160 size and finite-value checks. We compared RGB8 values with the original frames before overlays. The mean absolute difference across the 57 samples was 0.0312 on a 0–255 scale. The 56 finite per-frame PSNR values averaged **65.021 dB**. LB.S5 had the lowest PSNR at 46.619 dB. The largest absolute shift in mean luminance was 0.0000719 on a 0–1 scale. Timed Cycles sampling and batch order can change pixels.

The T.S1 midpoint at frame 70 and additional frames 7, 66 and 140 had identical decoded RGB values to their references. The PNG hashes differ. The [per-frame measurements](reference/render-check.json) use `null` for PSNR when the pixel error is zero. We also rendered all 22 extra frames in D.S6, H.S2, I.S5 and J.S2 at 4K with two samples to check the extended time ranges, including negative frames.

## Graphics and picture edit

- Regenerated all 42 transparent layers with Chrome headless shell 159.0.8154.6. All PNG digests matched. Reprinting the title and credits reproduced `scenes/T/plates.py` byte for byte.
- Reapplied the seven timed layouts to the original frames, including the 0.8-pixel blur on J.S6. All 614 printed images matched the original SHA-256 records.
- Replayed 59 cuts, the 14-frame fade into the title and the 120-frame hold on T.S1 frame 140. All 5,578 PNGs passed `verify-seq` against the [original sequence](reference/sequence.json). The five black frames at T.S1 frames 66–70 are intentional. The last PNG still shows the credits. The final fade to near black is in the encoder.

## Audio and masters

The public sound check compares each of the 16 synthesized stems and four assembled tracks with the production checksums. The output contains 11,156,000 stereo sample pairs at 48 kHz.

The original production tests encoded the full PNG sequence with FFmpeg 9.0.2 and 24 x264 threads. The [master records](reference/masters.json) retain the original file checksums, including versions with a score. The public 4K edit pairs the original 4K picture stream with the effects and ambience AAC stream from the full-length 1080p edit. The [stream checks](reference/public-4k.streamhash) compare encoded video and audio separately, independent of container metadata.

| Public output | Check performed by `./run_all.sh verify-film` |
| --- | --- |
| `film_4k_no_music.mp4` | SHA-256 of each encoded stream |
| `film_1080_no_music.mp4` | SHA-256 of the complete 161,888,332-byte MP4 |

The reference frames, Blender files, simulation caches and master files are excluded from Git. A fresh GPU render can differ from the original. Use the scene comparisons and image measurements above to assess those differences.
