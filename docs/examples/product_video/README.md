# The sample project of product mode

`project/` is a repository whose purpose is one rendered file: a film of two seconds. Product mode
(`$nanolize <folder> product=video`) and its tests use it as the smallest project of that kind.

| file | what it is |
|---|---|
| `render.sh [width]` | the render command: builds the two scene programs, renders each scene, writes the score and joins them into `out/film-<width>.mp4` |
| `src/scene_a.c`, `src/scene_b.c` | one program for each scene: 24 frames of raw rgb24 on the standard output |
| `src/common.h` | what both scene programs include |
| `tools/score.py` | writes the score as a WAV file |
| `src/unused_backend.c`, `tools/preview.py`, `docs/README.md` | never read by the render: what a smaller edition leaves out |

The picture is 64 by 32 unless a width is named (a multiple of four; the height is half of it), so a
render takes about a second. It needs `sh`, a C compiler as `cc`, `python3`, and an ffmpeg with the
x264 and AAC encoders (`ffmpeg` on the `PATH`, or the program the variable `FFMPEG` names). The scene
programs draw with nothing but arithmetic, the encoder runs on one thread and converts the colours
exactly: two renders on one machine are the same film, frame for frame and sample for sample. A
scene program that fails fails the render.

`product.json` is the manifest block that declares the film as this project's product: a quick
render at 32 by 16 (`probe`) and the film itself (`full`). A run with `sizes=all` writes such a
block; a run without the option (`sizes=one`) declares the film alone, since a smaller size is no
probe there. The block names no `accept`, which asks for a film that looks the same
(`accept=visual`). The scene programs hand their frames to the encoder through a pipe and not as
picture files, so a job holds this film frame for frame all the same, and says why.

    cd project && ./render.sh            # out/film-64.mp4
    nanolize product-fingerprint out/film-64.mp4
    nanolize product-compare out/film-64.mp4 ../another/out/film-64.mp4

`tests/product_sample.py` copies the project into a new Git repository and renders a copy;
`tests/test_product_sample.py` holds what the other tests rely on.
