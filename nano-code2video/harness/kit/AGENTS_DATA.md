
# Motion that comes from data (this scene)

- The contract of this scene (`out/contracts.json`) has a block `data`: the motion of the things it names comes
  from a simulation the team wrote (`out/simulate.py` writes `out/data/`), because here cause and effect must be
  seen. This is the other case of the advice above on `~/kit/tremble.py` and on noise: **the motion of a bound
  thing is the data's, and nothing bound is shaken.** No `tremble.bake` and no Noise modifier on a bound thing,
  on what carries it, or (unless the block says `"no_noise": "bound"` or `false`) on the camera; no keys of your
  own on a bound thing or on what carries it (a camera the data does not carry you may key).
  If such a thing should tremble, the trembling belongs in the simulation. The same holds for a thing
  that rides the data (the block's `rides`, a camera the rig parents to a bound thing): it keeps its parent and
  gets nothing of its own that moves it.
- `out/build.py` keys every bound channel into the shot it sets up, from `out/data/`, and the lock compares the
  saved file with the data at every step. A candidate whose file differs, whose bound things carry noise, or
  that hides a fast turn from the renderer is not chosen. `~/kit/cards/data.md` has the rules and one page on
  how to read the data for your own part (`channels.load`), `~/kit/channels.py` the functions.
- Things the data does not bind move as before: the menu of `cards/motion.md` and `tremble` are yours for them.
