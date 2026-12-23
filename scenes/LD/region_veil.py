"""High ice, photographed from below in four widely separated fields.

flight_sky supplies the mean cirrostratus, the sky radiance and all illumination.
These thin displaced shells contribute only the extra slant depth of the ice
streaks. Each patch has a sheared underside. In S1, S2 and S4 additional
swaths follow falling ice from its release to sublimation in drier air.
Distances are in metres and angles in radians.

For revised cameras, adjust the breaks in bank(), fringe() or thread()
around the marks in base. THREAD_OFFSET moves the S4 crest relative to the
clear opening. Changing BOUNDS also resamples the underlying flow field.
TAU adjusts visibility independently of flow, lighting and shape.
"""
import math
import numpy as np
import bpy
from mathutils import Vector
import base as b
import shared as s
import craft
import sky

SEED = 16071969
FIELD_SEED_STEP = 101
FLOW_SEED_OFFSET = 61
BANKS = ('S1', 'S2')
FIELDS = BANKS + ('S3', 'S4')
# Each high cloud has a separate sample through its sheared underside.
DEPTH = dict(S1=410., S2=410., S3=82., S4=47.)
BANK_STEPS = (124, 236)
EDGE_STEPS = (88, 158)
# Horizontal extents from the cloud mark in its local tangent frame.
BOUNDS = {'S1': (-780, 4650, -15000, 18200),
          'S2': (-5900, 990, -18000, 23500),
          'S3': (-110, 220, -174, 565),
          'S4': (-214, 102, -174, 167)}
# Retained horizontal wind fraction and settling speed below the crest.
LOWER_WIND = .80
ICE_FALL = (.21, .38)
# Right and forward in the local tangent chart, metres.
THREAD_OFFSET = (13., 14.)
# Wind-frame centre, radius and angle of the folds in the final crest
# as the flow parts and rolls back over the drier air below.
ROLLS = ((-40., 13., 19., .54), (-48., 34., 19., -.50),
         (-23., -17., 24., .39), (-20., 6., 15., -.26))
# Typical distance along a streamline and ratio to crosswind spacing.
PITCH = dict(S1=481., S2=546., S3=36., S4=23.)
ASPECT = dict(S1=1.27, S2=1.17, S3=3.24, S4=2.73)
# Eddy radius in multiples of the ice patch scale, orientation, strain.
EDDIES = ((6.8,1.46,.39), (4.3,-.20,.35), (2.9,.82,-.29),
          (1.8,-.6,.28), (1.25,.31,.23), (.86,1.39,-.23), (.57,-.17,.16))
# Slant optical depth per unit of residual ice column.
TAU = dict(S1=.083, S2=.049, S3=.039, S4=.041)
# Diffuse radiance including the foreground air, before direct sun.
DIFFUSE = dict(S1=(.278, .356, .444), S2=(.256, .337, .421),
               S3=(.166, .234, .334), S4=(.081, .142, .229))


def ramp(x, lo, hi):
    t = np.clip((x-lo)/(hi-lo), 0., 1.)
    return t*t*(3.-2.*t)


def wave(x, y, dx, dy, rng):
    """Smooth nonperiodic normal field with separate correlation lengths."""
    u, v = x/dx+rng.random(), y/dy+rng.random()
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    a, d = ramp(u-i, 0, 1), ramp(v-j, 0, 1)
    i -= i.min()
    j -= j.min()
    w = rng.normal(size=(j.max()+2, i.max()+2))
    return ((1.-d)*((1.-a)*w[j,i]+a*w[j,i+1]) +
            d*((1.-a)*w[j+1,i]+a*w[j+1,i+1]))


def gaussian(v):
    return np.exp(-v*v)


def lift_pockets(sid, x, y, r, lift, rng):
    """Cross-ripples where a local updraught chills saturated air.

    Small, oblique trains of billows are carried by the parent bank.
    Displace the sheet and its sheared ice paths together. The hollows
    lose a little more ice to sublimation than the crests gain.
    """
    folds = ((714., -3530., 647., 1590., .44),
             (541.,  2530., 630., 1100., -.78),
             (911.,  6950., 550., 1690., .17)) if sid=='S1' else (
             (1500., -5720., 1260., 2400., .36),
             (1240., -1190., 975., 1180., -.48),
             (2740., 2650., 920., 1180., .72))
    rising = np.zeros_like(x)
    for cx, cy, rx, ry, tilt in folds:
        u = x-cx
        v = y-cy+u*tilt
        patch = gaussian(u/rx)*gaussian(v/ry)
        eddy = wave(u+.52*v-156.*r,v-.71*u+99.*lift,227.,585.,rng)
        rising += patch*np.tanh(1.14*eddy+.32*lift)
    return rising


def fallstreaks(x, y, h, rise, g, rng, first):
    """Older crystals below the bank. Incomplete curtains in drier air.

    The fall distance through the shear changes along the bank. A variable
    lateral offset keeps the hanging strands from tracing its upper lip.
    """
    spread = wave(x, y, 1180., 2350., rng)
    bend = .00031*(x-1240.)**2 + 295.*g
    along = y + (1.03 if first else -.22)*x + bend - 780.*h
    w = wave(x+108.*g, along, 390., 480., rng)
    dry = wave(x-157.*w, along-117.*rise, 725., 1210., rng)
    gap = ramp(.61*rise+.39*w-.27*g-dry, -.89, .68)
    skirt = gaussian((along-410.*spread+430.)/1890.)
    strand = gaussian((along+675.*w-3150.)/980.)
    return gap*(.52*skirt+.32*strand)*(.97+.27*w+.14*g)


def bank(sid, x, y, rng, lower):
    """Two unequally lit patches of the high sheet. x points out of the gap."""
    first = sid == 'S1'
    side = 1 if first else -1
    x = x*side
    # Long cross-wind trough with a ragged edge and a thin interrupted run
    # beneath. Weather in the two fields is seen at different azimuths.
    h = wave(x, y, 3100, 3300, rng)
    r = wave(x, y, 1400, 1450, rng)
    z = 76*h+28*r
    u = x+270*h+112*r
    v = y+(.65 if first else .46)*x-830*h+155*r
    rise = wave(u, v, 1800, 590, rng)
    g = wave(u, v+172*rise, 720, 227, rng)
    lift = wave(u, v+95*g, 330, 152, rng)
    edge = ramp(x, -296, 505)*ramp(u+302*rise+134*g, -630, 1000)
    if not first:
        # Last trace at the dry eastern lip, where the view opens to blue.
        edge *= ramp(x,-102.,189.)
    if lower:
        older = fallstreaks(u, y, h, rise, g, rng, first)
        # Lifting air on the lower side of the bank. Patches of cloud join
        # here, crossed by two dry channels, then fall away in fragments.
        slope = 1.37 if first else -.83
        fold = y+slope*x+326.*h+163.*rise-188.*lift
        crest = gaussian((fold+2630.)/1420.)+.77*gaussian((fold-5460.)/1780.)
        return edge*(older+.44*crest*ramp(rise+.52*g+.23*lift,-.86,.85)), z*.65
    # Variations in the lower margin over an eroded blue hollow
    curve = (u-970.)**2/2900.
    trough = gaussian((v+curve-1220.-343*rise+126*g)/1230.)
    hollow = 1.-.94*trough
    pearl = gaussian((v-400.+curve+100*g)/1320.) * (.46+.22*rise)
    crossing = gaussian((v+(1100 if first else 700))/3830.)
    rear = gaussian((v-5720.+1.7*u)/4370.)
    density = (.16+.34*crossing+.25*rear+pearl)*hollow
    # The denser folds split into patches wherever the layer dries.
    dry = wave(u+.36*v+135*lift, v-.74*u, 920, 655, rng)
    wet = ramp(.39*rise+.57*g+.46*lift-dry, -1.04, .52)
    flakes = (.96+.16*r+.16*rise+.14*g+.09*lift)*(.42+.81*wet)
    # Dry slots in the two broad folds. The lift is heterogeneous even
    # in a single rising region, especially at the windward crest.
    gust = ramp(.84*rise+.57*g+.45*r+.27*lift,-1.38,.94)
    rising = lift_pockets(sid, x, y, r, lift, rng)
    mass = density*flakes*edge*(.57+.62*gust)
    # Dry air mingling in the lee of the fold cuts shorter gaps across
    # the wind-aligned fibres, most visible in the dense sunlit crests.
    pockets = wave(u-.28*v+71.*lift, v+.64*u+225.*g, 245., 463., rng)
    mix = ramp(pockets+.38*lift+.22*rising,-.81,.98)
    mass *= .54+.83*mix
    return mass*(1.+.36*rising-.18*abs(rising)), z+24.*rising


def fringe(x, y, h, a, rng, lower):
    """A thin scallop seen past the stack just before the pressure cue."""
    v = y-.42*x-18*h+4*a
    g = wave(x, v, 34, 10, rng)
    k = wave(x, v, 10, 3, rng)
    # The wind-scoured edge runs close to the direction of camera travel.
    # Drift across a trough in the ice so that a break of blue also passes
    # across the pan. Give the underside its own curl and shorter reach.
    d = x+.36*y
    margin = ramp(d,58.,83.)*ramp(d+10*h+5*g, 42., 81.)
    line = v-258.-14.*np.tanh((x+16.)/22.)+5.*g
    if lower:
        line += .42*x-24.
    gap = 1.-.86*gaussian((line-43.+6.*k)/31.)
    crest = gaussian(line/(34.+9.*np.tanh(a)))
    sheet = gaussian((y-285.+24*a)/129.)
    crystals = (.65*sheet+.94*crest)*(.97+.19*h+.18*a+.13*g+.06*k)
    # A fold of falling ice peels away into the dry channel. A few metres
    # of width suffice in this field. Feather it out before the collar.
    curl = 6.*np.tanh((x+32.)/10.) - 4.*np.tanh((x+9.)/7.)
    fold = y-263.-.34*x+curl+3.7*g+1.9*k
    if lower:
        fold += 18.+.53*(x+24.)
    trough = gaussian((x+21.)/36.) * ramp(d,58.,73.)
    rim = (1.1+.39*np.tanh(g+.71*a)) * gaussian(fold/(11.+2.*np.tanh(a)))
    rim += .43*gaussian((fold-16.-2.*k)/7.)
    return (margin*gap*crystals + trough*rim)*ramp(y,169.,242.)


def thread(x, y, h, a, rng, lower):
    """Twisted edge seen in the foreground as the jet begins to open."""
    # The front curls from across the wind into the last patch of ice.
    # Crystals that fell into the drier air hang back at a different angle.
    # Keep the wind-scoured break fixed when repositioning the strand.
    d = -(x+THREAD_OFFSET[0])-.715*(y+THREAD_OFFSET[1])
    v = y+25.-.34*(x+38.)+6.*h+3.8*a+8.*np.tanh((x+44.)/15.)
    v += 17.*gaussian((x-7.)/21.)-9.*gaussian((x+38.)/16.)
    if lower:
        v += .33*(x+58.)+18.
    g = wave(x, v, 26, 9, rng)
    k = wave(x, y-.58*x, 12, 4, rng)
    lip = wave(x+.35*y, y+.64*x, 22, 14, rng)
    line = v-4.*g+1.7*k
    neck = 1.22-.53*ramp(lip+.47*k,.03,1.09)
    fold = neck*gaussian(line/(13.+5.*np.tanh(a)))
    tip = .38*gaussian((line+21.+5.*g)/8.4)
    fold += .34*gaussian((line-17.*lip-9.+4.*k)/13.)*ramp(lip+.27*g,-1.,.65)
    breakup = np.clip(.94+.25*a+.23*g+.16*k, 0, 1.25)
    margin = ramp(d, 40., 53.)*ramp(d+5*h+6*g, 24., 49.)
    fade = ramp(x+6*g,-143.,-72.)*ramp(x+9*h,60.,-14.)
    ice = fade*(fold+tip+.17*gaussian(line/36.))*breakup
    if lower:
        # The falling lip unravels as it curls backwards into the dry slot.
        # Leave a discontinuous trailing edge, several metres deep. It is
        # swept out of view last, at the far left of the ground lens.
        arc = d - 61. + 6.8*np.tanh((x-25.)/11.) - 3.*lip + 4.*k
        ice += (.61+.48*ramp(a+.41*k,-.9,.9))*gaussian((x-22.)/48.) * (
            1.06*gaussian(arc/8.6) + .35*gaussian((arc-13.-4.*a)/6.))
    return margin*ice


def ice_edge(sid, x, y, rng, lower):
    """A fringe above the Mach view and the last thread in front of S4."""
    if sid == 'S4':
        x, y = x-THREAD_OFFSET[0], y-THREAD_OFFSET[1]
    h = wave(x, y, 80, 98, rng)
    a = wave(x, y, 37, 28, rng)
    z = 3.8*h + 1.4*a
    if sid == 'S3':
        return fringe(x, y, h, a, rng, lower), z
    return thread(x, y, h, a, rng, lower), z*.57


def curled_tip(a, c, pitch):
    """Backtrack through the two pairs of eddies shedding off the lip."""
    for x, y, radius, angle in ROLLS:
        u, v = a-x/pitch, c-y/pitch
        theta = angle*np.exp(-(u*u+v*v)*(pitch/radius)**2)
        ct, st = np.cos(theta), np.sin(theta)
        a, c = x/pitch+u*ct-v*st, y/pitch+v*ct+u*st
    return a, c


def air_paths(sid, east, north, seed, lower):
    """Reconstruct air paths in the ice layer.

    Split the horizontal flow into shears. Each step displaces material
    normal to a gradient, so the deformation preserves horizontal area.
    Backtrack to find the tracer coordinates, and retain local velocity
    deviations for the few seconds we see these parcels.
    """
    wx, wy, _ = b.HIGH_WIND
    inv_speed = 1./math.hypot(wx,wy)
    pitch = PITCH[sid]*(.62 if lower and sid not in BANKS else 1.)
    a = (east*wx+north*wy)*inv_speed/pitch
    c = (north*wx-east*wy)*inv_speed/pitch
    if sid == 'S4' and not lower:
        a, c = curled_tip(a, c, pitch)
    rng = np.random.default_rng(seed+FLOW_SEED_OFFSET)
    vel = np.zeros((*a.shape,3))
    for scale, tilt, strain in EDDIES:
        # Random stream directions in the local wind frame.
        angle = tilt+rng.uniform(-.25,.25)
        ca, sa = math.cos(angle), math.sin(angle)
        t = (a*ca+c*sa)/scale + rng.uniform(.1,.9)
        i = np.floor(t).astype(int)
        u = t-i
        i -= i.min()
        waves = rng.normal(size=i.max()+4)
        # Cubic B-spline interpolation of sheet velocity.
        shear = (waves[i]*(1.-u)**3 + waves[i+1]*(4.-6.*u*u+3.*u**3)
                 +waves[i+2]*(1.+3.*u+3.*u*u-3.*u**3)+waves[i+3]*u**3)/6.
        a -= sa*strain*scale*shear
        c += ca*strain*scale*shear
        speed = shear*strain*scale**(1./3.)
        vel[:,:,0] += speed*(sa*wx+ca*wy)*inv_speed
        vel[:,:,1] += speed*(sa*wy-ca*wx)*inv_speed
    # Higher, colder air can carry slightly more of the horizontal wind.
    vel *= .88 if sid in BANKS else .57
    vel[:,:,2] = .13*wave(a,c,2.,3.,rng)
    aspect = ASPECT[sid]
    if lower and sid not in BANKS:
        # Falling aggregates are less strongly aligned with the wind.
        aspect *= .60
        c += .24*a
    level = np.full_like(east, rng.uniform(-13.,13.))
    if sid in BANKS:
        # At low elevation a metre of height projects like several metres
        # of range. Sample the ice through the undulations of the sheet.
        level += .52*wave(a,c,1.08,1.6,rng) + .19*wave(a,c,.53,.96,rng)
        if lower:
            c += (.51 if sid == 'S1' else -.64)*a
            aspect *= 1.17*.54
    elif sid == 'S4':
        level += .39*wave(a,c,.91,.58,rng) + .20*wave(a,c,.37,.22,rng)
    field = np.stack([a, c*aspect, level],axis=-1)
    return field, vel


def streamlines(sid, east, north, z, flow, lower):
    """Finer fallout swept along the local wind over a warped ice surface.

    Use a continuous metric for fibre spacing, independent of tessellation.
    At ground angles 30 to 70 m between streaks projects to a few pixels.
    Turbulent displacement comes from the same flow as the parent bank.
    Older crystals are combed obliquely by slower air at the lower level.
    """
    wx, wy, _ = b.HIGH_WIND
    theta = math.atan2(wy,wx)
    if lower:
        theta += math.radians(-19. if sid in ('S2','S3') else 17.)
    along = east*math.cos(theta) + north*math.sin(theta)
    across = north*math.cos(theta) - east*math.sin(theta)
    pitch = PITCH[sid]
    a, c, level = np.moveaxis(flow,-1,0)
    # A second, nonparallel family of tightly stretched streamlines passes
    # through the broader air paths. Spacing narrows at zones of convergence.
    band = (.32*across/pitch + .68*c/ASPECT[sid] + .46*level)
    if lower and sid in BANKS:
        # The lower layer has more crosswind structure at rising folds.
        band = .61*band + .39*across/pitch + .43*z/pitch
    band += (.98 if sid in BANKS else .42)*z/pitch
    return np.stack((along/pitch+.25*a, band*8.1, .51*level),axis=-1)


def shear_keys(o, sid, ref, name, verts, vel):
    """Local motion about the mean drift, linear over the exposure series."""
    o.shape_key_add(name='VEIL_Rest')
    key = o.shape_key_add(name='VEIL_Air_motion')
    keys = o.data.shape_keys
    keys.name = 'VEIL_'+name+'_Shear'
    key.data.foreach_set('co', (verts+4.*vel).astype(np.float32).ravel())
    key.slider_min = -1.
    for frame in (-2, b.N[sid]+3):
        key.value = (b.time_at(sid,frame)-b.time_at(sid,ref))*.25
        key.keyframe_insert(data_path='value',frame=frame)
    linear(keys)


def linear(owner):
    for curve in craft.curves(owner):
        for k in curve.keyframe_points:
            k.interpolation = 'LINEAR'


def filaments(new, link, ice, sid):
    """Fine streaks in the column, resolved below the displacement grid."""
    bank_view = sid in BANKS
    pos = new('Attribute', 'Downwind and crosswind', -2590, -65)
    pos.attribute_name = 'VEIL_tracer'
    wide = new('TexNoise', 'Cloud ripples', -2350, -60)
    wide.inputs['Scale'].default_value = .87 if bank_view else 1.12
    wide.inputs['Detail'].default_value = 3.12
    wide.inputs['Roughness'].default_value = .57
    wide.inputs['Distortion'].default_value = 1.17 if bank_view else .97
    link(pos.outputs['Vector'], wide.inputs['Vector'])
    small = new('TexNoise', 'Wind-combed ice', -2350, -550)
    small.inputs['Scale'].default_value = 5.6 if bank_view else 5.05
    small.inputs['Detail'].default_value = 2.45
    small.inputs['Roughness'].default_value = .52
    small.inputs['Distortion'].default_value = .82 if bank_view else .64
    link(pos.outputs['Vector'], small.inputs['Vector'])
    comb = new('Math', 'Parting of strands', -1810, -160)
    comb.operation = 'MULTIPLY_ADD'
    link(small.outputs[0], comb.inputs[0])
    comb.inputs[1].default_value = .62 if bank_view else .57
    link(wide.outputs[0], comb.inputs[2])
    density = new('MapRange', 'Relative concentration', -1280, -20)
    density.inputs['From Min'].default_value = .54 if bank_view else .51
    density.inputs['From Max'].default_value = 1.08 if bank_view else 1.06
    density.inputs['To Min'].default_value = .09 if bank_view else .14
    density.inputs['To Max'].default_value = 1.91 if bank_view else 1.86
    link(comb.outputs[0], density.inputs[0])
    # Filament structure in the moving ice, at two finer octaves. The slow
    # change in the transverse cut follows settling through the shear.
    fibres = new('Attribute', 'Crystal paths', -2580, -1070)
    fibres.attribute_name = 'VEIL_fibre'
    strata = new('VectorMath', 'Settling through the fold', -2340, -1070)
    strata.operation = 'ADD'
    link(fibres.outputs['Vector'], strata.inputs[0])
    layer = strata.inputs[1]
    for f in (-2, b.N[sid]+3):
        t = b.time_at(sid, f)-b.time_at(sid, 1)
        layer.default_value = (0.,0.,t*(.021 if bank_view else .046))
        layer.keyframe_insert('default_value', frame=f)
    linear(layer.id_data)
    combed = new('TexNoise', 'Sheared crystals', -1580, -780)
    combed.inputs['Scale'].default_value = .83 if bank_view else .64
    combed.inputs['Detail'].default_value = 2.4
    combed.inputs['Roughness'].default_value = .51
    combed.inputs['Distortion'].default_value = 1.16 if bank_view else .65
    path = strata.outputs[0]
    if bank_view:
        # Smaller eddies draw ends out of alignment. Sample continuously
        # below the vertex spacing so there are no grid-sized steps.
        # Independent directions of the same turbulence. Vary the depth
        # sampled in the layer more slowly than the transverse distortion.
        entrain = new('VectorMath', 'Entrainment', -2100, -552)
        entrain.operation = 'MULTIPLY_ADD'
        link(wide.outputs['Color'], entrain.inputs[0])
        entrain.inputs[1].default_value = (1.38,3.98,.78)
        link(small.outputs['Color'], entrain.inputs[2])
        warp = new('VectorMath', 'Local turn', -1870, -800)
        warp.operation = 'ADD'
        link(path, warp.inputs[0])
        link(entrain.outputs[0], warp.inputs[1])
        path = warp.outputs[0]
    link(path, combed.inputs['Vector'])
    separation = new('MapRange', 'Channels of clear air', -1300, -860)
    separation.inputs['From Min'].default_value = .34
    separation.inputs['From Max'].default_value = .66
    separation.inputs['To Min'].default_value = .34
    separation.inputs['To Max'].default_value = 1.64
    link(combed.outputs[0], separation.inputs[0])
    ice_mass = new('Math', 'Residual ice fraction', -1050, -75)
    ice_mass.operation = 'MULTIPLY'
    link(separation.outputs[0], ice_mass.inputs[0])
    link(density.outputs[0], ice_mass.inputs[1])
    op = new('Math', 'Ice mass', -820, 160)
    op.operation = 'MULTIPLY'
    link(ice, op.inputs[0])
    link(ice_mass.outputs[0], op.inputs[1])
    return op.outputs[0]


def daylight(sid, vertices, sight):
    """First-scattering estimate at the tracked cloud.

    Use the existing Sun. At these ranges the change in its direction
    over a take is negligible. Account for oblique paths and the angular
    variation of forward scatter. The diffuse part includes lower haze.
    """
    # Match shared.set_flight_sky at the cloud crossing. In an assembly
    # with all four fields the live Sun carries only the first take's keys.
    # Evaluating the ENU angles here keeps the data identical to --shot.
    t = b.time_at(sid, b.CLOUD_MARKS['VEIL'][sid][0][0])
    step = s._ease(t/159.)
    az, el = (math.radians(low+(high-low)*step)
              for low,high in zip(s.PAD_SUN, s.HIGH_SUN))
    light = (math.sin(az)*math.cos(el), math.cos(az)*math.cos(el), math.sin(el))
    high = s._ease((t-49.)/62.)
    solar = (2.75+.94*high)*np.array((1.,.877+.057*high,.735+.118*high))
    rays = vertices + np.asarray(sight)
    rays /= np.linalg.norm(rays,axis=1,keepdims=True)
    mu = rays @ np.asarray(light)
    # Henyey-Greenstein term with a broad diffuse component for ice.
    g = .53
    phase = (1.-g*g)/(1.+g*g-2.*g*mu)**1.5
    air = np.exp(-.11/rays[:,2])
    direct = air*(.78*phase+.22)/(4.*math.pi)
    color = np.array(DIFFUSE[sid])+direct[:,None]*solar
    slant = np.clip(sight.normalized().z/rays[:,2], .76, 1.22)
    return color, slant


def transfer(sid, name):
    """Thin-shell transfer L = T * background + (1 - T) * source.

    Camera rays only. The source term represents scattered daylight in
    the layer at the ENU Sun angle. It neither lights nor shadows the set.
    """
    m = bpy.data.materials.new('VEIL_EMIT_'+name)
    m.use_nodes = True
    m.cycles.emission_sampling = 'NONE'
    tree = m.node_tree
    tree.nodes.clear()
    def new(typ, label, x, y):
        n = tree.nodes.new('ShaderNode'+typ)
        n.name = n.label = label
        n.location = (x,y)
        return n
    link = tree.links.new
    ice = new('Attribute', 'Slant ice column', -1260, 265)
    ice.attribute_name = 'VEIL_column'
    tau = new('Math', 'Optical depth', -435, 230)
    tau.operation = 'MULTIPLY'
    tau.inputs[1].default_value = -TAU[sid]
    link(filaments(new, link, ice.outputs['Fac'], sid), tau.inputs[0])
    t = new('Math', 'Transmission', -222, 230)
    t.operation = 'EXPONENT'
    link(tau.outputs[0], t.inputs[0])
    tr = new('BsdfTransparent', 'Unscattered light', -223, -227)
    src = new('Emission', 'Daylight through ice', -223, -10)
    sky_light = new('Attribute', 'East sunlight and sky', -476, -29)
    sky_light.attribute_name = 'VEIL_radiance'
    link(sky_light.outputs['Vector'], src.inputs[0])
    mix = new('MixShader', 'Single scattering', 23, 150)
    link(t.outputs[0], mix.inputs[0])
    link(src.outputs[0], mix.inputs[1])
    link(tr.outputs[0], mix.inputs[2])
    out = new('OutputMaterial', 'View', 251, 150)
    link(mix.outputs[0], out.inputs[0])
    return m


def drift(o, sid, p, ref, lower):
    wind = Vector(b.HIGH_WIND)*(LOWER_WIND if lower else 1.)
    wind.z -= ICE_FALL[int(lower)]
    for f in (-2, b.N[sid]+3):
        o.location = p+wind*(b.time_at(sid,f)-b.time_at(sid,ref))
        o.keyframe_insert(data_path='location', frame=f)
    linear(o)


def shell(collection, sid, lower=False):
    f, u, v, altitude = b.CLOUD_MARKS['VEIL'][sid][0]
    if lower:
        altitude = b.VEIL_MSL - DEPTH[sid]
    p = b.sightline(sid, f, u, v, altitude)
    pos = p+b.origin(sid)
    ray = pos-b.station(sid, f)
    right = Vector((ray.y, -ray.x, 0.)).normalized()
    forward = Vector((-right.y, right.x, 0.))
    seed = SEED+FIELD_SEED_STEP*FIELDS.index(sid)+int(lower)
    rng = np.random.default_rng(seed)
    nx, ny = EDGE_STEPS if lower else BANK_STEPS
    left, right_edge, front, back = BOUNDS[sid]
    x, y = np.meshgrid(np.linspace(left,right_edge,nx+1), np.linspace(front,back,ny+1))
    if sid in BANKS:
        ice, z = bank(sid, x, y, rng, lower)
        label = 'Shear' if lower else 'Bank'
    else:
        ice, z = ice_edge(sid, x, y, rng, lower)
        label = 'Fringe' if sid == 'S3' else 'Thread'
        if lower:
            label += '_Fall'
            ice *= .45 if sid == 'S4' else .51
        else:
            ice *= .75
    # Taper optical depth to zero at the boundary in the local tangent plane.
    ice = np.maximum(0., ice)*ramp(x,left,left+.17*(right_edge-left))
    ice *= ramp(x,right_edge,right_edge-.15*(right_edge-left))
    ice *= ramp(y,front,front+.17*(back-front))*ramp(y,back,back-.14*(back-front))
    # Local sag relative to the marked tangent point of the spherical shell.
    dx, dy = x*right.x+y*forward.x, x*right.y+y*forward.y
    z -= (dx*(dx+2.*pos.x)+dy*(dy+2.*pos.y))/(2.*(sky.R_EARTH+altitude))
    verts = np.stack((dx,dy,z),axis=-1).reshape(-1,3)
    cells = np.arange((nx+1)*(ny+1)).reshape(ny+1,nx+1)[:-1,:-1]
    faces = cells.reshape(-1,1)+np.array((0,1,nx+2,nx+1))
    flow, vel = air_paths(sid, dx, dy, seed, lower)
    fibres = streamlines(sid, dx, dy, z, flow, lower)
    return surface(collection,sid,label,seed,p,ray,altitude,f,lower,
                   verts,faces,ice.ravel(),vel.reshape(-1,3),
                   flow.reshape(-1,3),fibres.reshape(-1,3))


# Ice released from broken strips of saturated air. Each row gives the
# number of short source regions, tangent x and y, depth of the region,
# residence time in seconds, veer across the fall and peak relative mass.
RELEASES = {
    'S1': ((5,  678.,-5920., 488., 435., -.27, .37),
           (7,  480.,-3930., 459., 438.,  .97, .33),
           (4, 1050.,-1590., 332., 338.,  .17, .31),
           (8,  310., -410., 706., 628., -.62, .35),
           (6,  834., 2160., 327., 478.,  .32, .38),
           (8,  309., 5300., 788., 707., 1.11, .36),
           (5, 1014., 9010., 486., 450., -.39, .43)),
    'S2': ((5, -1150.,-7060., 508., 502.,  .24, .51),
           (8, -2120.,-5120., 611., 636., -.72, .55),
           (5,  -631.,-2850., 363., 559.,  .37, .45),
           (6, -1480.,  -90., 504., 612.,  .61, .34),
           (4,  -482., 3040., 523., 712., 1.12, .59),
           (6, -2510., 5040., 700., 584., -.16, .43)),
    # The lens at +90 sees only a few seconds of fallout below the edge.
    'S4': ((5,   -9.,  -52.,  13.,  22., -.45, .46),
           (6,   32., -134.,   9.,  29.,  .53, .42),
           (6,   76., -169.,  17.,  33.,  .87, .62),
           (3,   95., -211.,  12.,  22., -.27, .44)),
}


def curtains(collection, sid):
    """Fallstreaks below the broad sheet.

    Follow a narrow swath of crystals through the shear as a function
    of age. All ages are present at the same time. Wind velocities relative
    to the generating level give the shape. Absolute velocities animate it.
    Distances are in the same local ENU frame as the parent bank.
    """
    f, u, v, altitude = b.CLOUD_MARKS['VEIL'][sid][0]
    p = b.sightline(sid,f,u,v,altitude)
    pos = p+b.origin(sid)
    ray = pos-b.station(sid,f)
    right = Vector((ray.y,-ray.x,0.)).normalized()
    forward = Vector((-right.y,right.x,0.))
    wind = Vector(b.HIGH_WIND)
    wx, wy = wind.dot(right), wind.dot(forward)
    seed = SEED+FIELD_SEED_STEP*FIELDS.index(sid)+8
    rng = np.random.default_rng(seed)
    scale = .042 if sid=='S4' else 1.
    n, w = 31, 9
    t, j = np.meshgrid(np.linspace(0.,1.,n), np.linspace(-1.,1.,w))
    cells = np.arange(n*w).reshape(w,n)[:-1,:-1].reshape(-1,1)
    quads = cells+np.array((0,1,n+1,n))
    fields = [[] for i in range(6)]
    for count, cx, cy, spread, life, veer, load in RELEASES[sid]:
        for _ in range(count):
            lifetime = life*rng.uniform(.61,1.27)
            step = lifetime/(n-1)
            reach = ramp(t,0.,rng.uniform(.28,.84))
            drag = rng.uniform(.025,.073)+rng.uniform(.125,.212)*reach
            # Pockets of quicker descent make small hooks where the air
            # slows. The warmer underside spreads and loses the crystals.
            shear = wave(t,j,.31,1.92,rng)
            eddy = wave(t,j,.17,1.3,rng)
            vx = -wx*drag
            vy = -wy*drag + veer*(1.73*reach-.48) + .32*shear
            vz = -rng.uniform(.31,.54) + .127*shear + .083*eddy
            # The small separation of crystals across a source limits
            # differential descent. Let the sheet bend without folding
            # over onto itself and creating a bright, hair-thin caustic.
            vy = .26*vy+.74*vy[w//2]
            vz = .09*vz+.91*vz[w//2]-.195+.29*reach
            origin_x = cx + rng.normal(0., 139.*scale)
            origin_y = cy + rng.normal(0., spread*.56)
            base = rng.uniform(-122.,76.)*scale
            breadth = rng.uniform(96.,263.)*(1.+.76*t+.12*shear[w//2])*scale
            def integrate(speed):
                return step*(np.cumsum(speed,axis=1)-.5*(speed+speed[:,0:1]))
            x = origin_x + integrate(vx)
            y = origin_y + integrate(vy) + j*breadth
            z = base + integrate(vz) + (2.8*eddy+4.3*eddy[w//2])*scale
            dx = x*right.x + y*forward.x
            dy = x*right.y + y*forward.y
            z -= (dx*(dx+2.*pos.x)+dy*(dy+2.*pos.y))/(2.*(sky.R_EARTH+altitude))
            vertices = np.stack((dx,dy,z),axis=-1)
            velocity = np.stack((vx*right.x+vy*forward.x,
                                 vx*right.y+vy*forward.y, vz+ICE_FALL[0]),axis=-1)
            # Turbulent entrainment unravels the edge before sublimation.
            c = j+.21*eddy
            wet = wave(t,c,.22,.64,rng)
            tau = load*rng.uniform(.48,1.53)*gaussian(c/.54)
            tau *= ramp(t,0.,rng.uniform(.13,.43))*ramp(t,1.,rng.uniform(.38,.73))
            tau *= ramp(abs(j),1.,.55)*(.11+1.32*ramp(wet+.25*shear,-1.,1.))
            if sid=='S4':
                tau *= ramp(-x-.715*y+z,44.,59.)
            else:
                tau *= ramp(x,-858.,-518.) if sid=='S1' else ramp(x,-163.,-495.)
            # The tracers follow the curving path of the falling swath.
            broad = np.stack((3.*t,j+.18*eddy,.24*shear),axis=-1)
            fine = np.stack((2.*t,5.6*c,.3*wet),axis=-1)
            phase = rng.uniform(-31.,31.,3)
            data = (vertices.reshape(-1,3), quads+len(fields[0])*n*w, tau.ravel(),
                    velocity.reshape(-1,3), (broad+phase).reshape(-1,3),
                    (fine+phase).reshape(-1,3))
            for field,item in zip(fields,data):
                field.append(item)
    verts, faces, ice, vel, flow, fibres = (np.concatenate(q) for q in fields)
    return surface(collection, sid, 'Fallstreaks', seed, p, ray, altitude, f,
                   False, verts, faces, ice, vel, flow, fibres)


def surface(collection,sid,label,seed,p,ray,altitude,f,lower,
            verts,faces,ice,vel,flow,fibres):
    # Cull empty quads and compact all fields with the same indices.
    faces = faces[np.any(ice[faces] > 1.e-5,axis=1)]
    used, idx = np.unique(faces.ravel(),return_inverse=True)
    verts,ice,vel,flow,fibres = (q[used] for q in (verts,ice,vel,flow,fibres))
    name = sid+'_'+label
    mesh = bpy.data.meshes.new('VEIL_'+name)
    mesh.from_pydata(verts.tolist(), [], idx.reshape(-1,4).tolist())
    mesh.update()
    column = mesh.attributes.new(name='VEIL_column', type='FLOAT', domain='POINT')
    color, path = daylight(sid, verts, ray)
    column.data.foreach_set('value',(ice*path).astype(np.float32))
    solar = mesh.attributes.new(name='VEIL_radiance',type='FLOAT_VECTOR',domain='POINT')
    # Sunlit ice is slightly less blue in the denser crests.
    sunlit = ramp(ice, .22, 1.1)
    color *= 1. + sunlit[:,None]*np.array((.048,.024,-.008))
    solar.data.foreach_set('vector',color.astype(np.float32).ravel())
    axis = mesh.attributes.new(name='VEIL_tracer',type='FLOAT_VECTOR',domain='POINT')
    axis.data.foreach_set('vector', flow.astype(np.float32).ravel())
    fine = mesh.attributes.new(name='VEIL_fibre',type='FLOAT_VECTOR',domain='POINT')
    fine.data.foreach_set('vector', fibres.astype(np.float32).ravel())
    mesh.materials.append(transfer(sid, name))
    o = bpy.data.objects.new('VEIL_'+name, mesh)
    o['VEIL_altitude_msl'] = altitude
    o['VEIL_seed'] = seed
    collection.objects.link(o)
    o.parent = b.air(sid)
    for flag in ('shadow', 'diffuse', 'glossy', 'transmission', 'volume_scatter'):
        setattr(o, 'visible_'+flag, False)
    drift(o, sid, p, f, lower)
    shear_keys(o, sid, f, name, verts, vel)
    return o


def build():
    for sid in b.views(*FIELDS):
        with b.package('VEIL', sid) as collection:
            shell(collection, sid)
            shell(collection, sid, lower=True)
            if sid in RELEASES:
                curtains(collection, sid)
