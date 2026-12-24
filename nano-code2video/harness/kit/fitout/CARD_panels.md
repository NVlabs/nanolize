# CARD_panels.md: type, controls and read-outs that pass at 30 cm

`import sys; sys.path.insert(0, "/home/c2v/kit"); from fitout import panels`. Sizes in millimetres, places
in metres (`at=`, `normal=`, `up=`, `turn_deg=`, `parent=`, `collection=`, `name=` on every maker). For any place
with a panel: a pump station at night, a lighting desk, a field radio. Meshes, pictures and keys: no Python on the
farm. It needs the library's fonts (`~/assets/fonts`: Inter, JetBrains Mono) and `kit/graphic/fonts.py`.

**Type** (one object each; give `seen_m`, the nearest the camera comes; default 0.3, `stencil` 1.0)
- `label(text, cap_mm=2.5)` silk-screened ink; `kind='embossed'` punched tape; `kind='strip'` a printed strip.
- `engrave(text, cap_mm=3, fill=colour)`; `placard(lines, stamped={'SER': '004417'})` a riveted plate;
  `sticker(lines, header='CAUTION', symbol='voltage', code='bar')`; `stencil('BAY 4', cap_mm=45)`;
  `handwriting('PUMP 2 U/S', tape_mm=(70, 19))`; `legends(['pump', 'valve'], 12, seed=3)` plausible legends.
- Resolution rule, `ppmm(cap_mm, seen_m)`: two texels for every pixel of a 3840 frame at that distance through a
  35 mm lens on 36 mm (24.9 texels/mm at 0.3 m, 7.5 at 1 m), at least 24 texels in a capital, longest side 8192.
  A nearer camera or a longer lens sees soft type. A word the font cannot set is refused with a sentence.

**Controls** (a root with real parts; `set_state(c, 'up', frame=40)` keys a throw, `drive(c, channel, above=)`
follows data): `toggle` (6.35 mm bushing, 8 mm nut, 12 mm lever; `size='standard'`: 12 mm bushing), `rocker`
(12 x 18), `push` (16 mm hole; `lit=`, `text=`), `guarded` (toggle under a hinged cover), `rotary(positions=)`,
`breaker(rating=)` (a white band when tripped), `key(travel_deg=90)`, `lamp(color, lens='dome'|'flat')` (12 mm),
`knob` (19 mm, 6.35 mm shaft), `slider(travel_mm=60)`, `socket(style='banana'|'bnc'|'jack'|'circular')`.
`panel(layout, size_mm=, title=, groups=, finish='black'|'grey'|'cream'|'green'|'alu')`: a 2 mm plate with a real
hole for every item, legends under them, `ends=('ON', 'OFF')`, group lines, screws (`parts.screw` if `parts.py`
lies beside this file), and behind it bodies, terminals, wires and a tied loom. `root['pn_items']`: the names.

**Read-outs** `display(kind, channels, ...)`, kinds `seg7` (`fmt='{:5.1f}', digits=5`; 14.2 mm digits;
`tech='led'|'lcd'|'vfd'`), `matrix` (`fmt=`, 5 x 7 dots), `lcd` (`fmt=[rows]`, 16 x 2), `bar`, `screen` (320 x 240
pixels on 70 x 53 mm; `page=[...]`: see `help(panels._display_screen)`; painted in the order written, so write a
digit after the band it stands on), `gauge` (52 mm; `response_hz`, `zeta`, `glow=`), `counter` (drums), `clock`.
Alone a read-out stands on the surface in its own housing; in `panel` it is sunk into the plate.
`channels`: `(values, rate)` (row 0 is second 0) or `(values, rate, t0)` (a simulation's data: `(values, D.rate, D.t0)`), a name with `data=channels.load(folder)` or `data=folder`
(`'pose[2]'`: one column), or a list or dict of those (a format names them: `'P {p:4.1f}'`).
- Time: frame f of a shot with B frames of earlier shots before it is second `(B + f - 1) / fps`. Where the shot
  is known give `shot=channels.shot(out, sid)`: its frames and handles must be covered by the data or the call is
  refused. A set made before its shot gives nothing and gets every frame the data covers; each later shot's
  module then calls `panels.settle(shot=channels.shot(out, sid))` once. Before every save panels bakes again what
  no longer fits the scene's frames a second and shutter, and prints `PANELS: ...` for what it could not.
- Truth: a frame without data is never baked: its cells are dark and `read_back` raises. Digits, bars and lamps
  show the last step of the data at or before their moment (`between='line'`: a straight line between steps, as
  needles, drums and knobs take it). `seg7` and `matrix` take a reading 5 times a second and `lcd` 4, so they
  stand up to a refresh behind the channel, as real ones do; `refresh_hz=0`, the default of the other kinds,
  shows every frame's own moment: use it where the film must agree with the data frame by frame (and
  `response_s=0` on an LCD, whose crystal else fades over 0.1 s). A change while the shutter is open leaves
  both glyphs in the frame, by their shares of the open time.
- `read_back(d, frame)` says what the keys in the file show: where a cell holds two glyphs, the one with most of
  the frame (`blend=True`: also the other and the share). It does not look at the picture. `stale(scene, handle=,
  shot=)` lists what was baked for another time than the scene's (`check` raises with it). Assert both in the build.
- Brightness: with no word a read-out or a lamp sits at a fixed value on film (screens and lamps 1.0, LED digits
  1.15): panels turns it by the scene's exposure (`view_settings.exposure`) at every frame change, render and
  save of the build, so it neither glows in a dark place nor dies in a bright one. `level=` is a scene value
  instead; `nits=` is cd/m2 against `panels.PAPER_NITS`, the cd/m2 of scene value 1.0 (a colour screen 300 to
  1000, LED digits 1500, a lamp 2000).

**Real sizes** (do not guess)
- Legends: capitals of 2.3 mm at the least under 0.5 m, 4.7 mm for 0.5 to 1 m, 9.4 mm for 1 to 2 m, 18 mm for 2
  to 4 m; stroke 1/6 to 1/8 of the height, half a height between lines (FAA Human Factors Design Standard, 2003,
  6.1.2.3). The default here is 2.5 mm, for arm's length.
- Spacing, edge to edge (MIL-STD-1472F, 1999, table VII): toggles 19 mm apart (50 best), push buttons 13 mm,
  knobs 25 mm; toggle to knob 19 mm. A toggle's lever is 13 to 50 mm long and throws 30 to 80 degrees.
