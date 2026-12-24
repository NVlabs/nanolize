# CARD_wear.md: the materials of a place that is used, and age where it belongs

`~/kit/fitout/wear.py`: eighteen materials built from nodes at real scale, age as layers that follow geometry and
use, repairs as small meshes, a pane that is never clean. No file is loaded; it renders with Python off.

    import sys; sys.path.insert(0, "/home/c2v/kit"); from fitout import wear
    top.data.materials.append(wear.material('flock'))            # wear.kinds(): flock suede carbon glassfibre anodised
    rail_m = wear.material('steel', finish='brushed')            #   steel powdercoat enamel abs polycarbonate softtouch
    wear.material('anodised', color='blue', finish='machined')   #   rubber foam aramid nylon leather glass clearplastic
    used = wear.age(place, years=10, care='working', floor=0.0, edge_mm=9)   # kept | working | neglected | abused
    wear.touch([rail], [((x0, y, z), (x1, y, z), .03)], 'hand', .6)          # hand | foot | tool | strap | seat
    wear.swing([door], latch, .058, 200, 290, axis=(1, 0, 0))                # the arc a latch scratches
    wear.clear(pane, 'glass', age=.4, inside=camera, mist=.3, sweeps=[dict(pivot=p, reach=(.1, .66), angles=(10, 95))])
    wear.on_clear(lens_or_cover, .5)                             # dust, prints, scratches on a clear cover over a lamp
    wear.tape(a, b, onto=[panel]); wear.sealant(points); wear.witness(c, d, onto=[nut]); wear.tie(c, axis, r)
    wear.newer([panel]); wear.mismatch(screws); wear.residue([door], centre, size); wear.heat([tube], [weld_line])
    wear.remove(objs, 'dust'); wear.layers(mat)                  # every effect is ONE group node `WEAR:<effect>`
    bad = wear.too_big(); assert not bad, bad                    # LAST, before saving: materials that would be BLACK

1. **Every effect is a dial**: an amount 0..1 (0 leaves what is there; `remove()` takes off) and a seed;
   `Amount` and `Mask` stay open on its group node. `age()` sets six effects from years and care and returns
   the amounts; `zones=[(places, factor)]` corrects by place, `dust=.1` overrides one. Any order of calls.
2. **Scale the reach to the thing.** `edge_mm` (how far wear comes in from an edge) and `reach` (how far dirt
   comes out of a corner): 3 and .01 for a thing on a bench, 8 to 15 and .04 for a room; else a room shows nothing.
3. **What each material needs from light**, or it reads as a grey box. Flock, suede, foam, rubber have no
   highlight: a soft key from the side and something bright to fall off against; a low light from behind (10
   to 25 degrees over the surface) tells the matt blacks apart. Carbon, brushed and machined metal, nylon: a
   small or long light that MOVES across them, or a camera that does (`direction_deg` turns the grain). Enamel,
   polycarbonate, panes: something with edges to mirror. Anodised colour and heat tint: a neutral light.
4. **Where age goes, and why.** Outer edges and corners lose their cover: they get rubbed. Dust lies on what
   faces up (thin on what is dark and matt), deeper in inner corners, not where a cloth or a hand goes. Grime
   stays where no cloth reaches: inner corners, round what is screwed on, the splash zone over a floor. Runs
   hang under the places water gets in: name them (`runs(where=[...])`). Hands polish: matt goes shiny, gloss
   dull, paint goes to primer, then to metal. Name where hands and feet go, or a room is only evenly old.
5. **A pane mirrors what is in front of it.** To keep that: no Transparent BSDF or alpha in its place,
   `visible_glossy` on, glossy bounces 2 or more, and LIGHT what stands in front of it: a pale top lays a veil
   over the view, a flocked black one almost none. Square-on a pane mirrors 8 percent, at 60 degrees 17, at 75
   degrees 41. A wiped pane's streak lies on the line from the light to the pivot and needs a sun or a lamp
   beyond the pane. A pane of one sheet of faces must be `thin=True`. Old film stays outside the blades' field
   and as arcs in it (`film=`; `angles` in degrees from the pane's level axis towards its top); `mist=` fogs it
   from the edges, least where `handled`. With `kit/wet.py`: keep this material on the pane, give `wet.pane()`
   the same pivots (its water is geometry before the outer face), then `wear.wet_state(pane, 1.0, swept)`: no
   dry dust or film under water, none of the outer face's dirt where a blade just went (swept 1). A pane the
   camera looks through: mark it `pane['c2v_clear'] = 1`, or the lock's count of what the camera sees (`must_see`,
   near and far) stops at the glass.
6. **Costs.** Age is paid in shading, per sample: a 4K frame at 128 samples took 13 s plain, 82 s aged, 40 s
   with `wear.thrift(objs)` (every ray but the camera's gets a plain twin; measured by a review); a corner of
   46 materials 33 s new, 92 s at ten years, file 12 and 71 MB. Nothing is baked: age what the shot shows near.
7. **Three mistakes that make a place look rendered.** *The same age everywhere* is a filter: give door, rail
   and floor their own `touch()`, spare what is behind a cover (`zones`), make one panel `newer()`. *Marks at
   the wrong size*: a scratch is 0.1 mm wide; raised until it shows from 2 m it ruins the close shot: far off,
   age is dust and polish. *No history*: a place that works is mended: tape, sealant, one zinc screw, a witness.
8. **Skipped, shared, refused.** What emits, and a picture or dial of `panels`, is never aged: its cover or
   lens is (`on_clear`; `age()` calls it). A thing that BENDS (armature, cloth, keyed shape keys) is left alone
   with a printed line: age would swim on it. A material other objects use too is aged for the call's objects
   only. Places are fixed to the FIRST object of a call: objects that move apart are refused; one call each.
9. **A material that renders BLACK** was too big for Cycles (what counts is how many values wait at once in
   it, not how many effects). An effect that would do that is REFUSED with a sentence (Cycles is asked from
   the seventh effect on, for long lists of places, for each pane; `wear.CHECK = False` skips it), `thrift()`
   leaves such a material alone, the shot lock asks `wear.too_big()` again. Then take the least seen effect off.
Limits: weaves read within 2 m; relief is a tilted normal, nothing is displaced: a chip casts no shadow.
