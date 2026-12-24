# fitout.md: the made detail of a working interior, and what a place without it looks like

**What this is.** `~/kit/fitout/` fits out any place where people work with machines: a cockpit, a plant room, a
workshop wall. `parts.py` makes the manufactured detail in real sizes, one call each; where installed, `panels.py`
makes the surfaces (`~/kit/fitout/CARD_panels.md`) and `wear.py` ages it (`~/kit/fitout/CARD_wear.md`).

    import sys; sys.path.insert(0, "/home/c2v/kit"); from fitout import parts; from fitout.parts import via
A part lies on its own XY plane, +Z out of the surface: `at=point, normal=surface normal, turn=degrees`; sizes are
real metres (never scale a part), paths world points. In a region set `parts.COLLECTION = collection` and
`parts.NAMES = 'ID_'` first: all a call adds, clips, bolts and instance sources too, goes there under that prefix.

**How much there is in a real place.** Per m2 in view, estimated by eye on photographs of working interiors: 16 to
30 fastener heads, 3 to 6 runs of cable or hose with 5 to 10 ties, clips and plugs, 2 to 4 pieces of webbing, 8 to
15 bought things. A modelled interior with 5 made things per m2 looks like a toy: count yours.

**Fasteners.** `parts.bolt('M6', .02, 'hex' | 'cap' | 'button' | 'csk' | 'pan')`, `screw`, `nut(kind='nyloc')`,
`washer`, `rivet('4.0')`, `quarter_turn()`, `clip(kind, d)`, `tie(at, axis, radius)`: sizes from `parts.SIZES` (M3
to M12, #6 to 1/2 inch). `parts.fasten(panel, 'corners' | 'edge' | 'row' | 'ring' | 'grid' | [(u, v), ...],
size='M5', head='button', spacing=.07)` puts a row on its real surface (its +Z face; a sheet that stands: its free
face, or `face='-X'`), each seated its own way, as one object; rivets: `part=parts.rivet('4.0')`. A sunk head
needs its hole: `plate(holes=[(x, y, d, 'csk')])`, then `fasten(plate, [(x, y)], head='csk', sunk=True)`.

**Frames and sheet.** `parts.tube_frame(nodes, members, .038, finish='bare' | 'paint', weld='tig' | 'mig',
feet=[...], gussets=[...], tabs=[...])`: one mesh; three points bend a tube, one that lands on another is notched
and welded by hand; bare steel shows temper colours. `parts.on_tube(frame, point)` finds one for `tube_clamp(...)`
and `padding(path, .038, ties=3)` (`section='arch'`: a flat block beside a head). `plate(size, holes=[(x, y, d,
'swage')])`, `bracket`, `sheet(size, ribs=3)` (moulded: `material=('plastic', 'black')`), `sealer`.

**Lines.** `parts.cable(path, d, color, ends=('connector', 'eye'))`, `hose(path, d, 'braid' | 'rubber' |
'corrugated')`, `loom(path, wires=9, wrap='sleeve' | 'tape' | 'ties' | 'spots' | 'spiral' | 'conduit')` (sleeved
or taped as most are: bare wires read as colour in a dark frame), `pipe(path, d, 'copper')` (rigid: `p` and
`saddle` clips only). A path is points and places: `via('p' | 'saddle' | 'base' | 'tie' | 'tape' | 'grommet', at,
normal)`, or `parts.on_frame(frame, points, side)` for ties along a tube. A flexible line hangs with `slack`,
keeps its least bend radius, stays out of its clips and above `floor`, and is led round a thing of
`avoid=[objects]` in its way. A line of `FITOUT WARNING` names what could not be fitted (a kink, a line inside a
thing, a missed clip or joint, a bare panel): move the places.

**Lines that move.** In the shot, when range and motion are final and each line is a child of what carries it:
`parts.swing([cable, lead, tail], frames=(first, last), every=2, loose={name: 'end'}, follow={name: obj})`,
handles included: held points ride with the parent, the rest lags and swings, a `loose` end hangs free, a `follow`
end goes with another object. Shape keys every second frame, more where a knock would be missed (`miss`).
`cable(..., follow=obj)` does it for a line whose end rides on `obj`, as a child of what `obj` hangs on (or
`base=carrier`): it travels and shakes with the place. Where nothing moves yet, nothing is stored and a line says
so: a region asks (`later=True`, or `follow=`), the shot calls `parts.settle(frames)`.

**Soft goods.** `parts.strap(path, .05, color=color, ends=('bracket', buckle), over=[seat], keep='tape')` with
`parts.buckle('cam' | 'ladder' | 'slide' | 'side' | 'latch' | 'rotary')` (`points=6`): sewn ends carry the box
and cross, a strap through a buckle leaves a tail (`keep` tapes or ties it along its strap). `seam`, `zipper`,
`hook_loop`, `pad(size, thick, piping=True)`, `net(size, over=[...])`, `cover(over)` (shaped; `sim.drape` falls).

**Printed things.** `parts.mark('label' | 'sticker' | 'wrap' | 'marker' | 'legend', text, at, normal)`: a woven
label, a warning sticker (`header='CAUTION'`), a paper label round a bottle (`around=d, axis=`), a cable sleeve,
silk-screened words; `panels.py` sets the type (blank without it); lay it a millimetre above what carries it.
**Bought things.** `parts.stock(kind, at, normal)`: handle, latch, hinge, gas_strut (`to=`), grommet,
blanking_plug, bulkhead_fitting, breather_filter, catch_bottle, extinguisher, fire_bottle (plumbed, labelled),
pull_handle, nozzle, relay, fuse_block, first_aid, torch, bottle, ballast, horn, tape_roll, knob, toggle, meter.

**What it costs (triangles, measured).** An M6 x 20 with thread 2,100, at `lod=1` (fasteners, frames) 190; a head
alone 240 to 530. A painted frame of 8 tubes and 20 welds 26,000, bare 3.6 times that. Per metre: cable 8,000,
loom of 9 wires 30,000, curly cord 29,000. A swung line: its mesh per shape, 15 to 170 MB over 960 frames.

**Three mistakes that make an interior look modelled.**
1. *Nothing holds anything.* A box with no screws, a cable that touches nothing, a bottle beside its bracket.
   Give each panel its row (`fasten`), each line a clip every 15 to 30 cm, each loose thing a strap.
2. *Everything is straight, alike and new.* Leave `turn=True` in `fasten`, give lines 3 to 10 % slack, use `wear`.
3. *The detail stops where the camera was not expected.* Fit out all a lens can see; far off use `lod=1`.

**What still gives these parts away.** All is new (`wear`'s work); a swinging line passes through what it would
hit; webbing lies too flat; a free cable settles centimetres off its shape where its place trembles.
