# Repeated patterns and bare patches in the set

With `texture_check: true`, each set view records what it found on the full-size middle frame under
`texture_check` in the shot's JSON. Round 2 gets the first set's findings and 1:1 crops. These are places
to look. A regular weave, smooth glaze or quiet background may be right. No result decides a vote or a gate.

Each package has `pixels` on the ID map and `measured_px` in complete 64 × 64 squares assigned to it.
That is the set view's 4K search block, kept at the same pixel size on smaller frames. The grid starts at
the top left. Mixed squares and partial squares at the edges are left out. Zero measured means unobserved,
with a `reason`. Even a measured square can show a clear layer, blur or a compositor effect absent from the
ID map.

- `bare_px` counts pixels in squares where the standard deviation of every RGB channel is at most one level
  of the 8-bit picture, allowing for rounding and dither. The crop gives the largest channel deviation as `rms`.
- `tiled_px` counts the area of squares that show a returning pattern. Measure at 1:1 and average down by
  powers of two up to 8, so the biggest square still fits the usual 960-pixel crop. Fit out a plane of light
  and use the channel with most detail. Try translations of 2 to 16 samples along the larger axis, enough
  to sample a period and fit four in the square. The squared difference over the overlap must cost at most
  a quarter of the two patches' combined energy at both one and two shifts, and at least three quarters
  near halfway to the first. Use the nearest intermediate pixel on that line. If there is none, require
  a return in another direction too. This avoids mistaking a single fine diagonal rule for a repeating
  pattern but can miss an oblique repeat along one direction only. `score` is one
  minus the worse of the two return errors as a fraction of energy. `shift` gives the displacement in pixels.
  Perspective, irregular spacing and larger repeats may escape. Regular shadows or rows can register too.

The two areas can overlap. Repeats at several scales count once. Each finding gives one example, with the
tested square `sample` and the crop `box` in pixels from the top left, right and bottom excluded. The
controls in `tests/more/texturecheck.py` plant a noisy tile under a gradient, oblique checks, colour stripes,
a large check and dither, with grain, a ramp, an edge, a disc and a package boundary as counterexamples.
