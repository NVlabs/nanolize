"""Build a closed volume in aircraft coordinates for one C.S1 exposure."""

import bpy
from math import cos, pi, sin
from .field import Field, exp, mix, node, noise, op, param, plug, reset, smooth, split

FILL, STEP = .28, .09  # multiple-scatter light, march step (about 0.3 m)
SEED = 4.7  # moves where the breaks fall
NAMES = ('amp', 'size', 'tear', 'rag', 'shock', 'flow')
# local frame: density, opening, tearing. Film frame = local frame + 720.
BELL = {
    90: (0, 0.18, 0.53),
    91: (0.012, 0.2, 0.51),
    92: (0.024, 0.25, 0.5),
    93: (0.045, 0.32, 0.47),
    94: (0.1, 0.42, 0.44),
    95: (0.2, 0.54, 0.415),
    96: (0.48, 0.77, 0.39),
    97: (1.0, 1.0, 0.37),
    98: (0.84, 1.0, 0.405),
    99: (0.54, 0.99, 0.44),
    100: (0.26, 0.96, 0.50),
    101: (0.10, 0.91, 0.54),
    102: (0.05, 0.86, 0.53),
    103: (0.018, 0.82, 0.55),
    104: (0.008, 0.78, 0.59),
    105: (0.003, 0.76, 0.61),
    106: (0, 0.74, 0.64),
}

# The longer-lived sheet at the wing root has its own temporal envelope.
SHEET = {
    **BELL,
    95: (0.25, 0.5832, 0.3818),
    96: (0.552, 0.8085, 0.3627),
    98: (0.8568, 1.0, 0.38475),
    99: (0.621, 0.9702, 0.374),
    100: (0.364, 0.8832, 0.35),
    101: (0.19, 0.7644, 0.324),
    102: (0.1, 0.6192, 0.2862),
}

# The outer fringe travels aft. Key all six channels, including the lead-in
# and tail outside the exposed frames, to keep the shutter interpolation.
FRINGE = {
    95: (0.26, 0.80, 0.55, 3.0, 43.6, -10.0),
    96: (0.55, 0.94, 0.47, 4.0, 44.4, -5.0),
    97: (1.13, 1.00, 0.41, 5.2, 45.4, 0.0),
    98: (1.07, 1.02, 0.425, 7.0, 47.0, 6.0),
    99: (0.98, 1.04, 0.445, 8.8, 49.2, 12.8),
    100: (0.88, 1.06, 0.475, 10.4, 52.0, 20.6),
    101: (0.70, 1.075, 0.515, 11.4, 55.2, 29.5),
    102: (0.38, 1.09, 0.56, 11.9, 58.8, 39.5),
}


def apply(sc, plane, layer):
    keys = {"bell": BELL, "sheet": SHEET, "fringe": SHEET}[layer]
    detached = layer == "fringe"
    # Peak half-width, upper and lower heights, and nose-to-lip length in metres.
    if detached:
        span, top, below, length = 17., 15.8, 8.6, 20.
        sections = ((17., .50), (39., 1.39), (72., 1.39))
        decay = (67., 71.)
        density, scale, breakup, rim, boost = .25, 3.4, .50, 3.2, .25
    else:
        span, top, below, length = 15.4, 12.6, 7., 17.
        sections = ((24.5, .27), (43., 1.19), (48.8, 1.19))
        decay = (47.4, 48.7)
        density, scale, breakup, rim, boost = .20, 2.8, .31, 4.5, .42

    # Closed 12-sided hull in aircraft-local metres, clear of the vapour on every side.
    ring = [(span*cos(k*pi/6), (top if k < 7 else below)*sin(k*pi/6)) for k in range(12)]
    verts = [(X, Y*s, Z*s - 1.) for X, s in sections
             for Y, Z in ring]
    faces = [tuple(range(11, -1, -1)), tuple(range(24, 36))]
    faces += [(r + k, r + (k + 1) % 12, r + 12 + (k + 1) % 12, r + 12 + k)
              for r in (0, 12) for k in range(12)]
    me = bpy.data.meshes.new('Wing condensation')
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new('Wing condensation', me)
    sc.collection.objects.link(ob)
    ob.parent = plane
    mat = bpy.data.materials.new('Wing condensation')
    me.materials.append(mat)
    mat.cycles.volume_step_rate = STEP / sc.cycles.volume_step_rate
    mat.cycles.volume_sampling = 'DISTANCE'

    reset(mat)
    amp, size, tear, rag, shock, flow = [param(k) for k in NAMES]
    x, y, z = split(node('TexCoord').outputs['Object'])
    h = z + 1.  # height above the wing plane
    wide = size**.5  # low and wide first, then it punches upward
    v = y/(wide*span)
    u = (op('MAXIMUM', h, 0.)/top + op('MINIMUM', h, 0.)/below)/size
    rr = v*v + u*u  # 1 at the lip
    d = shock + (rr*3.2 if detached else rr) - x  # metres ahead of the curved shock
    t = op('MAXIMUM', d, 0.)/(wide*length)  # 0 at the lip, 1 at the nose of the bell

    # Streaks converge on the nose of the bell and run aft along its wall with the air.
    g = 1. + t*1.4
    a, b, s = v*g, u*g, (x - flow)*.04
    n = noise(s, a*scale + SEED, b*scale, 3., .55)
    n = n + noise(s*.7, a*1.2 + SEED, b*1.2, 1., .5)*.8 - .4  # mean stays .5
    d = d + (n - .5)*rag  # dense streaks trail aft, thin ones are cut back
    ahead = op('MAXIMUM', d, 0.)
    q = op('MAXIMUM', rr**.75 + t + (.5 - n)*breakup, rr*.85)  # 1 on the outer wall

    wall = smooth(.5, .95, q)  # hollow inside
    lip = smooth(.8, .98, q)*exp(ahead*-.8)
    # Thinnest where the near side crosses the cabin, lighter on the pressure side.
    side = 1. - smooth(.3, 1., v*.75 + u*.55)*.60 - smooth(0., .9, -u)*.15
    hole = tear + .19 - wall*.09 - side*.1  # interior and near side tear first
    cover = smooth(hole - .08, hole + .14, n)
    cut = smooth(-.72 - rag*.12, .97, d)*(1. - smooth(*decay, x))  # evaporates at the shock
    skin = 1. - smooth(1. - t*.35, 1.08, q)  # crisp at the lip, soft towards the nose
    body = wall*exp(ahead*-.13)*.9 + exp(ahead*-.45)*.4 + lip*rim
    # Lighter shadow density stands in for strong forward scattering by droplets.
    shade = 1. - Field(node('LightPath').outputs['Is Shadow Ray'])*.5
    veil = smooth(.08, .4, u)*smooth(.0, .3, v)*(1. - smooth(.64, .94, q))
    # Maintain the sunlit density. Strengthen the shaded underside and let a thin
    # continuous near-side sheet join both across the delta toward the shock.
    underside = smooth(-.2, .72, v*.79 - u*.66)
    forward = smooth(-.12, .78, u*.76 + v*.63)
    pressure = 1. + underside*boost
    join = forward*smooth(.20, .82, rr)*exp(-.22*ahead)
    join = join*smooth(.16, .83, amp)*(.14 + .17*n)
    core = body*cover*side*pressure
    den = amp*density*skin*cut*shade*(core + (join*.7 if detached else join) + veil*.16*(.65 + n*.7))

    # Low fill replaces missing multiple scattering, scaled to the scene's own sun.
    # Sunlit lip is brightest, the wall is dimmer, the interior stays cool.
    light = smooth(-.75, .85, u*.79 - v*.61)*(.1 + wall*.2 + lip*.7)
    suns = [o.data.energy for o in sc.objects
            if o.type == 'LIGHT' and o.data.type == 'SUN' and not o.hide_render]
    fill = FILL*max(suns, default=3.)/pi/(1. + .5*sc.cycles.volume_bounces)
    vol = node('VolumePrincipled')
    for k, val in (('Color', mix(light, (.87, .93, 1., 1.), (1., 1., 1., 1.))),
                   ('Density', den), ('Anisotropy', .1),
                   ('Emission Strength', den*(.45 + light*1.9)*fill),
                   ('Emission Color', mix(light, (.73, .83, 1., 1.), (1., .97, .93, 1.)))):
        plug(vol, k, val)
    plug(node('OutputMaterial'), 'Volume', vol.outputs[0])

    for f, vals in keys.items():
        k = f - 97
        # Raggedness, shock station and airflow in metres: the shock snaps aft, then creeps.
        moves = (1.42 + 1.26*max(k, 0), 44. + (.12*k if k > 0 else -.1*k*k), 4.*k)
        values = FRINGE.get(f, vals + moves) if detached else vals + moves
        for name, val in zip(NAMES, values):
            s = mat.node_tree.nodes[name].outputs[0]
            s.default_value = val
            s.keyframe_insert('default_value', frame=f)
    # Fractional keys keep the whole shutter interval of f91 and f105 visible.
    for f, hide in ((64, True), (90.4, False), (105.6, True)):
        ob.hide_render = hide
        ob.keyframe_insert('hide_render', frame=f)
    return ob
