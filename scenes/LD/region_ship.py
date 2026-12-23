"""AS-506 in powered flight | Scene D, shots S1–S5.

shared.saturn owns the flight articles, stations, legends, adhesion fields and
pivots. All dressing is attached in their local frames. +Z points forward and
the centre bell lip is z=0. base.bind_stack keys the mask thresholds along
with attitude. The eroding surface uses the same range clock as the masks.
"""
import math
from math import cos, sin, pi, tau, radians
import bpy
import numpy as np
from mathutils import Euler

import base
import shared


# Frame, counts and repeatable variation
PREFIX = 'SHIP_V'
R1, R3 = base.DIAM / 2, base.III_D / 2
SLA_JOINT = shared.SV_CUTS[3]
QUADRANTS = 4
FIN_IDS = 'ABCD'
BELLS = len(base.F1_XY)
DRAIN_PAIRS = 6
APRON_PANELS = 8
COWL_STUDS = 17
SEAL_PANELS = 18
JACKET_GORES = 16
JACKET_VENTS = ((5, 2), (15, 17), (5, 66), (15, 81))  # row and first face
STRAPS = (.09, .18, 1.46, 1.62, 1.91, 2.52, 3.18, 3.86, 4.28)
TINT_SEED, QUILT_SEED, EDGE_SEED = 5061969, 6901001, 39957
RIME_FLOW_SEED = 66703
COMPACTION_SEED = 39014

# Width corrections for the broad, nearly monoline transfer lettering (L10).
INK_WIDTH = dict(S=1.268, E=1.154, N=.963, D=.965, U=1.04, T=.899, A=.931)

# Each entry names a factory ice mesh, its substrate, grid rows, and the
# number of deep bites into its aft and forward margins. Keep paired with
# base.FROST. The shed threshold and adhesion field remain factory values.
RIME = (('SIC', R1, 216, (2, 2)), ('SII', R1, 40, (1, 1)),
        ('SIVB', R3, 40, (1, 1)))

# Heights of three circumference joints and lengths of their rain tracks.
WASH = ((18.71, 2.21), (64.603, 3.71), (81.96, 2.53))
CHASE_FINISHES = (('E9E7DC', .56), ('CBCBC5', .335))


# Hardware helpers in the local coordinates of a factory datum


def article(name):
    return bpy.data.objects[PREFIX + '.' + name]


def pigment(name):
    return bpy.data.materials[PREFIX + '.' + name]


def radial(a, r, z):
    return (r*cos(a), r*sin(a), z)


def lathe(k, name, parent, profile, mat, n=96, smooth=True):
    """Small lips. Consecutive (height, radius) pairs follow the section."""
    vv = [radial(j*tau/n, r, z) for z, r in profile for j in range(n)]
    faces = [(u+j, u+(j+1)%n, u+(j+1)%n+n, u+j+n)
             for u in range(0, len(vv)-n, n) for j in range(n)]
    return k.mesh(name, vv, faces, mat, parent, smooth=smooth)


def linked(k, prototype, parent, angle=0.):
    """Instance a detail at a common station on its other mountings."""
    return k._obj(prototype.name[len(PREFIX)+1:].split('.')[0], prototype.data, (0,0,0),
                  (0,0,angle), parent)


def rib_grid(k, name, parent, rows, mat, smooth=True):
    """A strip with open ends. Each row is an equal number of 3-D points."""
    n = len(rows[0])
    faces = [(i*n+j, i*n+j+1, (i+1)*n+j+1, (i+1)*n+j)
             for i in range(len(rows)-1) for j in range(n-1)]
    return k.mesh(name, [p for row in rows for p in row], faces, mat, parent, smooth)


# Shader helpers for the existing vehicle materials


def layer(nt, kind, x, y, label=''):
    node = nt.nodes.new('ShaderNode' + kind)
    node.location = (x, y)
    if label:
        node.label = label
    return node


def wire(nt, val, socket):
    if isinstance(val, bpy.types.NodeSocket):
        nt.links.new(val, socket)
    else:
        socket.default_value = val


def arithmetic(nt, op, a, b, x, y):
    node = layer(nt, 'Math', x, y)
    node.operation = op
    wire(nt, a, node.inputs[0])
    wire(nt, b, node.inputs[1])
    return node.outputs[0]


def remap(nt, field, domain, limits, x, y):
    node = layer(nt, 'MapRange', x, y)
    wire(nt, field, node.inputs[0])
    for i, v in enumerate((*domain, *limits), 1):
        node.inputs[i].default_value = v
    return node.outputs[0]


def blend(nt, field, a, b, x, y):
    node = layer(nt, 'MixRGB', x, y)
    for i, inp in enumerate((field, a, b)):
        wire(nt, inp, node.inputs[i])
    return node.outputs[0]


def grain(nt, xyz, scale, x, y, detail=3., label=''):
    node = layer(nt, 'TexNoise', x, y, label)
    wire(nt, xyz, node.inputs['Vector'])
    node.inputs['Scale'].default_value = scale
    node.inputs['Detail'].default_value = detail
    return node.outputs[0]


def principal(mat):
    return mat.node_tree.nodes['Principled BSDF']


def specs(mat, level, metal=None):
    bsdf = principal(mat)
    bsdf.inputs['Specular IOR Level'].default_value = level
    if metal is not None:
        bsdf.inputs['Metallic'].default_value = mat.metallic = metal


def metal(k, name, color, oxide, metallic, roughness, size, bump):
    mat = k.mat(name, color, metallic, roughness, noise=18, bump=bump)
    nt, bsdf = mat.node_tree, principal(mat)
    tc = next(n for n in nt.nodes if n.type == 'TEX_COORD')
    wear = grain(nt, tc.outputs['Object'], size, -807, 603, 3., 'Heat tint')
    wt = remap(nt, wear, (.32, .68), (.02, .72), -550, 593)
    color = blend(nt, wt, mat.diffuse_color, shared._rgba(oxide), -320, 554)
    wire(nt, color, bsdf.inputs['Base Color'])
    return mat


# Paint, flight markings and cold surfaces


def formed_metal(nt, xyz, bsdf):
    """Low-amplitude forming ripples under the dry paint."""
    normal = bsdf.inputs['Normal'].links[0].from_socket
    noise = grain(nt, xyz, 1.53, -746, -595, 2.3, 'Pressed sheet')
    bump = layer(nt,'Bump',-367,-518)
    bump.inputs['Strength'].default_value = .58
    bump.inputs['Distance'].default_value = .011
    wire(nt,noise,bump.inputs['Height'])
    wire(nt,normal,bump.inputs['Normal'])
    wire(nt,bump.outputs[0],bsdf.inputs['Normal'])


def after_rain(nt, xyz):
    """The roll-out left very faint tails under a few lips. No general dirt."""
    z = layer(nt, 'SeparateXYZ', -1780, 1030)
    wire(nt, xyz, z.inputs[0])
    v = arithmetic(nt, 'MULTIPLY', z.outputs[2], .01, -1550, 1040)
    cutoff = layer(nt, 'ValToRGB', -1330, 1130, 'Under three ring welds')
    wire(nt, v, cutoff.inputs[0])
    ramp = cutoff.color_ramp
    ramp.elements[1].color = (0, 0, 0, 1)
    ramp.interpolation = 'EASE'
    for h, length in WASH:
        for d, amount in [(-length, 0.), (-.043, 1.), (.015, 0.)]:
            stop = ramp.elements.new((h+d)*.01)
            stop.color = (amount,)*3+(1.,)
    stretch = layer(nt, 'VectorMath', -1780, 800, 'Gravity')
    stretch.operation = 'MULTIPLY'
    wire(nt, xyz, stretch.inputs[0])
    stretch.inputs[1].default_value = (3.83, 3.83, .235)
    runs = grain(nt, stretch.outputs[0], 1., -1550, 806, 3.3, 'Rain tracks')
    runs = remap(nt, runs, (.492, .655), (0., .49), -1280, 806)
    return arithmetic(nt, 'MULTIPLY', cutoff.outputs[0], runs, -990, 938)


def paint(root, mat, *, black=False):
    """Retain the common pigments. Vary gloss across the sprayed panels.

    Get coordinates from the same launch vehicle even on very small fittings,
    so the texture rolls with the hardware and stays continuous across joins.
    """
    nt, bsdf = mat.node_tree, principal(mat)
    specs(mat, .135 if black else .355, .006 if black else .014)
    tex = layer(nt, 'TexCoord', -2010, 610)
    tex.object = root
    xyz = tex.outputs['Object']
    formed_metal(nt,xyz,bsdf)
    body = grain(nt, xyz, .36, -1550, 454, 4.4, 'Spray overlap')
    # Keep the fine factory grain beneath broader changes in gloss.
    source = bsdf.inputs['Roughness'].links[0].from_node
    avg = .594 if black else .417
    source.inputs[3].default_value = avg-.106
    source.inputs[4].default_value = avg+.106
    coarse = remap(nt, body, (.29, .70), (.136, -.114), -1280, 440)
    gloss = arithmetic(nt, 'ADD', source.outputs[0], coarse, -303, 120)
    # Changes of paint batch live on the original metal, including the flutes.
    # A bare socket reads zero on small fittings, in the middle of the range.
    batches = layer(nt, 'Attribute', -1090, -72, 'Panel / spray pass')
    batches.attribute_name = 'SHIP_Temper'
    batch = batches.outputs['Fac']
    glaze = arithmetic(nt, 'MULTIPLY', batch, -.081, -804, -145)
    gloss = arithmetic(nt, 'ADD', gloss, glaze, -48, 20)
    if black:
        color = blend(nt, body, shared._rgba('131416'),shared._rgba('1C1C1F'),-695,564)
    else:
        rain = after_rain(nt, xyz)
        color = blend(nt, body, tuple(v*.867 for v in mat.diffuse_color[:3])+(1.,),
                      tuple(v*1.076 for v in mat.diffuse_color[:3])+(1.,), -970, 612)
        color = blend(nt, rain, color, (.325, .29, .249, 1.), -675, 663)
        dull = arithmetic(nt, 'MULTIPLY', rain, .44, -716, 947)
        gloss = arithmetic(nt, 'ADD', gloss, dull, -108, 630)
    tint = layer(nt, 'VectorMath',-498,355,'Enamel and binder')
    tint.operation = 'MULTIPLY_ADD'
    wire(nt, batch, tint.inputs[0])
    tint.inputs[1].default_value = (.205,.176,.129) if black else (.117,.093,.056)
    tint.inputs[2].default_value = (1.,1.,1.)
    vary = layer(nt,'VectorMath',-238,347)
    vary.operation = 'MULTIPLY'
    wire(nt,color,vary.inputs[0])
    wire(nt,tint.outputs[0],vary.inputs[1])
    wire(nt,vary.outputs[0],bsdf.inputs['Base Color'])
    wire(nt, gloss, bsdf.inputs['Roughness'])


def welds():
    """Flush painted barrel welds versus the much prouder structural flanges."""
    # In a glancing downrange view a hard bevel on every weld throws an
    # unbroken dark ring. Blend their toes into the adjacent alloy instead.
    for o in bpy.data.objects:
        if not o.name.startswith(PREFIX+'.Strake'):
            continue
        mesh = o.data
        z = mesh.vertices[0].co.z
        dz = mesh.vertices[-1].co.z-z
        if dz > .039 or z > base.IU or z < 12.:
            continue
        r = R1 if z < base.TAPER else R3
        p = np.empty((len(mesh.vertices), 3), np.float32)
        mesh.vertices.foreach_get('co', p.ravel())
        radius = np.linalg.norm(p[:, :2], axis=1)
        # Heat-affected toes vary slightly in height along each pass. Keep
        # their crowns below the transfer film even where two courses meet.
        n = len(p)//4
        theta = np.arange(n)*tau/n
        crown = .0033 + .00145*np.cos(13*z+6*theta) + .0011*np.cos(3*z+theta)
        p[:, :2] *= ((r+np.where(radius > r+.003, np.tile(crown,4), -.001))/radius)[:, None]
        mesh.vertices.foreach_set('co', p.ravel())
        mesh.update()


def panel_temper():
    """Paint lot, sheen and rib returns, using the actual strap and flute faces.

    Longitudinal butt welds divide the sprayed sheets. Preserve flush fields on
    the insulated barrels. Only the stiffeners have a recessed oxidised toe.
    """
    # Axial parent, member, number of sections, fluted, mean spray and scatter
    schedule = (
        ('SIC', 'Thrust skirt', 16, True, -.63,.32),
        ('SIC', 'RP-1',          8, False, .28,.34),
        ('SIC', 'Intertank',    12, True, -.33,.42),
        ('SIC', 'Forward skirt',16, True, -.14,.29),
        ('Ring','Split skirt',  16, True, -.35,.41),
        ('SII', 'Aft skirt',    16, True, -.29,.45),
        ('SII', 'Crossbelt',    16, True, -.18,.31),
        ('SII', 'Tank',         12, False,-.43,.35),
        ('SII', 'Flange',       16, True, -.09,.37),
        ('SII', 'Taper',         8, False,-.61,.44),
        ('SII', 'Taper crown',   8, False,-.51,.44),
        ('SIVB','Hydrogen',      8, False, .20,.37),
        ('SIVB','Forward skirt', 8, True, -.39,.52),
        ('SIVB','Roll band',     8, False,-.35,.31),
        ('SIVB','Instrument unit',8,False,-.64,.36),
        ('SIVB','Collar',        8, False,-.23,.44),
    )
    rng = np.random.default_rng(TINT_SEED+1)
    for stage,name,sectors,ribbed,basecoat,variation in schedule:
        obj = next(o for o in article(stage+'.Datum').children
                   if o.name.split('.')[1]==name)
        me = obj.data
        n = len(me.polygons)
        lots = basecoat + variation*rng.uniform(-1.,1.,sectors)
        fac = np.repeat(lots,n//sectors)
        if ribbed:
            # Alternating folded flanks, crown and valley on the original
            # channels. Darkening at full depth varies along the run.
            fac += np.tile([-.78,.33,-.72,-.23],n//4)
            fac += np.repeat(rng.uniform(-.26,.33,n//4),4)
        a = me.attributes.new('SHIP_Temper','FLOAT','FACE')
        a.data.foreach_set('value',fac.astype(np.float32))


def barrel_joints(k):
    """Dressed weld caps and re-sprayed laps. No black drawn panel lines."""
    pearl = pigment('Enamel')
    silk = pigment('Stringers')
    dull = metal(k,'Alclad contact','B9BBB6','7B756F',.49,.47,3.1,.0007)
    black = pigment('Roll')
    # Narrow rounded beads. Allow widely differing amounts of crown after
    # dressing, with some just visible in glancing light. Positions inferred.
    for part, r, lo, hi, count, angle in (
        ('SIC',  R1, 12.04,18.67,8,0.),
        ('SIC',  R1, 25.43,39.08,8,0.),
        ('SII',  R1, 49.16,64.56,12,0.),
        ('SIVB', R3, 74.72,81.92,8,0.)):
        parent = article(part+'.Datum')
        for i in range(count):
            t = angle+tau*i/count
            if part=='SII' and i%3==0 or part=='SIVB' and i%4==0:
                continue  # behind the protruding line covers
            if part=='SIC' and i%2==0:
                continue  # factory chase, or the station pad
            # On RP-1 the seam is at a paint boundary. Pick up the colour
            # on the nearer side of the lap, as on the quarter checks.
            h = (.006,.012,.004,.0085,.0045)[i%5]
            if lo>25 and part=='SIC': h*=.52
            w = (.066,.055,.041)[i%3]
            mat = black if part=='SIC' and lo<20 else pearl
            rows=[]
            for z,f in ((lo,0.),(lo+.18,1.), (.64*lo+.36*hi,.66),
                        (.62*hi+.38*lo,1.),(hi-.15,.80),(hi,0.)):
                rows.append([radial(t+dw*w/r,r+dh*f*h-.001,z)
                             for dw,dh in ((-1.,-.4),(-.72,.71),(.02,1.),(.8,.41),(1.,-.3))])
            rib_grid(k,'Dressed weld',parent,rows,mat)
    # Narrow oxidised gasket peeking out beneath three stepped forward rings.
    for parent, z, r in (('SII',base.TAPER-.107,5.051),
                         ('SII',base.SHOULDER-.115,3.347),
                         ('SIVB',base.IU-.027,3.326)):
        lathe(k,'Recessed gasket',article(parent+'.Datum'),
              [(z-.049,r-.037),(z-.036,r+.006),(z+.007,r+.006),
               (z+.022,r-.02)],dull if parent=='SII' else pigment('Throat'),160)
    # Landing strips on the upper half of the taper. The casing is straight
    # between stations, tight against the straps immediately above the checks.
    for i in range(8):
        t = i*pi/4
        rows = []
        for z,f in ((69.87,0.),(69.989,.97),(72.355,1.),(72.55,.12)):
            r = R3+(base.SHOULDER-z)*(R1-R3)/(base.SHOULDER-base.TAPER)
            rows.append([radial(t+s/r,r-.006+d*f,z)
                         for s,d in ((-.077,0.),(-.06,.027),(.058,.026),(.075,0.))])
        rib_grid(k,'Taper splice',article('SII.Datum'),rows,silk)


def legends():
    """The red legends have a generous ink stroke on the photographs (L10)."""
    specs(pigment('Legend'), .139, .005)
    sii = next(o for o in article('SII.Datum').children
               if o.name.startswith(PREFIX+'.Tank.') and len(o.data.polygons)==192)
    for o in bpy.data.objects:
        if o.name.startswith(PREFIX+'.Ink'):
            # Preserve each original editable glyph, column, pitch and centre.
            # Paint shares the substrate shadow and casts none of its own.
            o.visible_shadow = False
            second = o.location.z > base.RING_END
            ink = .040 if second else .032
            if o.data.body == 'S': ink -= .006
            if o.data.body == 'A': ink -= .003
            o.data.offset = ink*o.data.size
            o.scale.x *= 1.017*INK_WIDTH.get(o.data.body, 1.)
            o.scale.y *= .919 if second else 1.
            # A flat transfer floats off the edge of the cylinder when seen
            # along a tangent. Keep the editable font and bend the print.
            sub = o.modifiers.new(PREFIX+'.Ink facets', 'SUBSURF')
            sub.subdivision_type = 'SIMPLE'
            sub.levels = sub.render_levels = 2
            wrap = o.modifiers.new(PREFIX+'.Transfer', 'SHRINKWRAP')
            wrap.target = sii if second else article('RP-1')
            wrap.wrap_method = 'PROJECT'
            wrap.use_project_z = True
            wrap.use_positive_direction = False
            wrap.use_negative_direction = True
            wrap.offset = .0075


def channels(k):
    """Two slightly different batches of pale enamel over the cable chases."""
    coatings = [k.mat('Raceway '+str(i+1), c, .12, r, noise=3.1, bump=.00045)
                for i, (c, r) in enumerate(CHASE_FINISHES)]
    for o in bpy.data.objects:
        if o.type != 'MESH' or not o.name.startswith(PREFIX+'.Fairing'):
            continue
        if not o.parent or not o.parent.name.startswith(PREFIX+'.Conduit'):
            continue
        o.data.materials[0] = coatings[int(o.parent.location.x < -.01 or o.parent.location.y < -.01)]


def cold_wall(k):
    """Freshly exposed tank wall. A trace of compacted ice remains on the
    paint. These variations are independent of the flag positions.
    """
    mat = k.mat('LOX enamel', shared.PORCELAIN, .015, .37, noise=5.6, bump=.00042)
    nt, bsdf = mat.node_tree, principal(mat)
    specs(mat,.425)
    tc = next(n for n in nt.nodes if n.type=='TEX_COORD')
    streaks = layer(nt,'VectorMath',-940,635)
    streaks.operation = 'MULTIPLY'
    streaks.inputs[1].default_value = (4.85, 4.85, .61)
    wire(nt,tc.outputs['Object'],streaks.inputs[0])
    frost = grain(nt,streaks.outputs[0],1.,-725,645,4.8,'Granular remnant')
    wt = remap(nt,frost,(.395,.637),(.08,.934),-480,640)
    tint = blend(nt,wt,shared._rgba('C4C8C5'),mat.diffuse_color,-236,683)
    wire(nt,tint,bsdf.inputs['Base Color'])
    rough = bsdf.inputs['Roughness'].links[0].from_socket
    dry = remap(nt,wt,(0.,1.),(-.195,.265),-415,931)
    gloss = arithmetic(nt,'ADD',rough,dry,-176,941)
    wire(nt,gloss,bsdf.inputs['Roughness'])
    article('Oxygen').data.materials[0]=mat


def ice_edge(rng, n, bites):
    """Scour the boundary inward. All mask weights and their keys survive."""
    t = np.arange(n) / n
    d = np.zeros(n)
    for m, h in ((21, .049), (59, .030), (173, .020)):
        line = rng.normal(size=m)
        d += h*np.interp(t, np.arange(m+1)/m, np.r_[line, line[0]])
    d = np.maximum(d + .069, 0.)
    for i in range(bites):
        at = (rng.random()+i)/bites
        span = rng.uniform(.014, .044)
        dt = abs((t-at+.5) % 1. - .5) / span
        d += rng.uniform(.14, .35) * np.maximum(0., 1.-dt)**.65
    return d


def ice_density(cold, grid, n):
    """Compaction on three scales, periodic around the tank seam."""
    mass = np.zeros((len(grid),n),dtype=np.float32)
    for nx,ny,amp in ((11,5,.85),(33,14,.44),(80,31,.18)):
        field = cold.normal(size=(ny+1,nx))
        s = np.arange(n)*nx/n
        x = s.astype(int)
        t = grid*(ny-.0001)
        y = t.astype(int)
        dx, dy = s-x, t-y
        j = (x+1)%nx
        mass += amp*((1-dy)*((1-dx)*field[y,x]+dx*field[y,j]) +
                    dy*((1-dx)*field[y+1,x]+dx*field[y+1,j]))
    return np.clip(.42+.55*mass,0,1)


def ice_relief(ice, xyz, r, thick, compact, shoulder, ripple):
    """Feather the old cracks rather than extruding every plate equally.

    Adhesion is the original shared field. Its ridges keep a porous crust.
    Low adhesion and scoured strips expose hard, flatter compacted frost.
    Etch away a few millimetres of these ridges with flight time, independently
    of the tongues that actually let go via the original mask modifier.
    """
    me = ice.data
    hold = np.fromiter((v.groups[0].weight for v in me.vertices),
                       np.float32, len(me.vertices)).reshape(xyz.shape[:2])
    def sm(a,axis):
        return (.5*a+.25*np.roll(a,1,axis)+.25*np.roll(a,-1,axis))
    firm = sm(sm(sm(hold,0),1),0)
    # A high patch can be dense or aerated. At a weak edge its apparent
    # thickness drops to an icy veneer. Keep the printed stars buried.
    beds = np.clip((firm-.23)*1.95,0.,1.)
    powder = np.clip(.21+.53*compact+.39*beds+.32*(hold-firm),.0,1.)
    h = thick*(.385+(.34+.56*beds)*powder*shoulder)
    h += (ripple-ripple.mean())*(.13+.36*powder)
    h += thick*np.clip((firm-hold)*1.6,-.12,.25)
    h = np.clip(h,.412*thick,1.45*thick)
    # Abrasion takes the most off the proud faces near a free edge.
    scrape = (h-.406*thick)*np.clip(.69-1.5*(firm-.41), .07,.72)
    xy = xyz[:,:,:2]
    xy *= ((r+h)/np.linalg.norm(xy,axis=2))[:,:,None]
    me.vertices.foreach_set('co',xyz.ravel())
    a = me.attributes.new('SHIP_Compact','FLOAT','POINT')
    a.data.foreach_set('value',powder.astype(np.float32).ravel())
    me.update()
    # Close every fracture back into the substrate even on a high patch.
    broken = ice.modifiers[PREFIX+'.Broken edges']
    broken.thickness = 1.48*thick
    broken.material_offset_rim = 1
    ice.shape_key_add(name='SHIP_Original',from_mix=False)
    eroded = ice.shape_key_add(name='SHIP_Scoured',from_mix=False)
    xy *= (1.-scrape/(r+h))[:,:,None]
    eroded.data.foreach_set('co',xyz.ravel())
    for f,t in base.samples(bpy.context.scene['D_shot'], pre=3,post=2):
        eroded.value = min(1.,max(0.,(shared.frost_loss(t)-.24)/.22))
        eroded.keyframe_insert('value',frame=f)


def rime(k):
    """Press the blanket down to the cold wall. No decal-aware placement."""
    rng = np.random.default_rng(EDGE_SEED)
    wind = np.random.default_rng(RIME_FLOW_SEED)
    cold = np.random.default_rng(COMPACTION_SEED)
    fracture = k.mat('Fractured ice','D4DEDE',.0,.61,noise=11,bump=.003)
    # Printed stars lie within the thickness of the decal. Seat them close
    # enough to the blue that none protrude through even the thinnest ice.
    for flag in bpy.data.objects:
        if flag.name.startswith(PREFIX+'.Flag') and flag.type == 'MESH':
            v = np.empty((len(flag.data.vertices), 3), dtype=np.float32)
            flag.data.vertices.foreach_get('co', v.ravel())
            v[np.linalg.norm(v[:, :2], axis=1) > R1+.008, :2] *= (R1+.0055)/(R1+.011)
            flag.data.vertices.foreach_set('co',v.ravel())
            flag.data.update()
    for (stage, r, rows, bites), (lo, hi) in zip(RIME, base.FROST):
        ice = article(stage+'.Ice')
        mesh = ice.data
        n = len(mesh.vertices)//(rows+1)
        xyz = np.empty((rows+1, n, 3), dtype=np.float32)
        mesh.vertices.foreach_get('co', xyz.ravel())
        # Map margin damage into the existing sheet. Avoid a vertical wall
        # by narrowing and lowering the last few centimetres of the plate.
        z = xyz[:, :, 2]
        u = np.clip((z-lo)/(hi-lo), 0., 1.)
        # Keep the ragged margins inside the station limits, reducing axial
        # jitter to avoid folding the smallest faces near a steep notch.
        aft, fore = [ice_edge(rng,n,count) for count in bites]
        grid = np.linspace(0., 1., rows+1)[:, None]
        if stage == 'SIC':
            u = .74*u + .26*grid
            z[:] = lo + (hi-lo)*u + (1.-u)**4*aft - u**4*fore
        else:
            # These two shorter skirts compress the shared adhesion pattern.
            # Shear it locally around the cylinder while preserving its keys.
            u = .45*u + .55*grid
            drift = np.zeros(n)
            for span, amount in ((19,.45),(51,.245),(81,.166)):
                values = wind.uniform(-1.,1.,span)
                drift += amount*np.interp(np.arange(n)/n, np.arange(span+1)/span,
                                          np.r_[values, values[0]])
            u += u*(1.-u)*drift
            z[:] = lo + aft + (hi-lo-aft-fore)*u
        # Crosswind and disbonding fracture the sheet along short slanted
        # runs. Retain vertex order, adhesion weights and the animated mask.
        shear = np.zeros(rows+1)
        for pitch, amt in ((1.37,.171),(.39,.045)):
            count = max(2, round((hi-lo)/pitch))
            shear += np.interp(grid[:,0], np.linspace(0,1,count+1),
                               cold.uniform(-amt,amt,count+1))
        xy = xyz[:, :, :2]
        dist = np.linalg.norm(xy, axis=2)
        angle = np.arctan2(xy[:,:,1],xy[:,:,0])
        angle += shear[:,None]/r * np.cos(4*angle)
        # Air dragged aft drags long tapered scars between short breaks.
        # Distort the placement smoothly, never the density of the flags.
        lane = np.zeros(n)
        for span,amp in ((16,.37),(53,.16),(128,.054)):
            rg = wind.uniform(-amp,amp,span)
            lane += np.interp(np.arange(n)/n,np.arange(span+1)/span,np.r_[rg,rg[0]])
        z += lane*4.*grid*(1.-grid)*min(1.,(hi-lo)*.143)
        # Round the shortest axial kinks across adjacent columns so the
        # steepest wind cuts can't fold back through the solidified rim.
        z[:] = .4*z + .30*(np.roll(z,1,1)+np.roll(z,-1,1))
        a,b = np.cos(angle), np.sin(angle)
        dense = ice_density(cold,grid,n)
        shoulder = np.clip(np.minimum(z-lo, hi-z)*3.7, 0., 1.)
        layer_h = ice.modifiers[PREFIX+'.Broken edges'].thickness
        xy[:,:,0],xy[:,:,1] = dist*a, dist*b
        mesh.materials.append(fracture)
        ice_relief(ice,xyz,r,layer_h,dense,shoulder,dist-r)
    mat = pigment('Rime')
    specs(mat, .305)
    nt, bsdf = mat.node_tree, principal(mat)
    tex = next(n for n in nt.nodes if n.type == 'TEX_COORD')
    body = grain(nt, tex.outputs['Object'], 6.85, -743, 618, 3.1, 'Compacted snow')
    powder = remap(nt, body, (.333,.667), (.03,.97), -523, 713)
    attr = layer(nt,'Attribute',-836,894)
    attr.attribute_name = 'SHIP_Compact'
    powder = arithmetic(nt,'ADD',
            arithmetic(nt,'MULTIPLY',powder,.53,-327,666),
            arithmetic(nt,'MULTIPLY',attr.outputs['Fac'],.47,-527,912),-112,696)
    tone = blend(nt, powder, (.748, .798, .806, 1.), (.97, .981, .98, 1.), 88,671)
    wire(nt,tone,bsdf.inputs['Base Color'])


# Five F-1s, silver thermal jackets and the four annular seals


def heat_dose(nt,x,y):
    """Slow dulling of metal and paint near the hot end. An estimate of
    accumulated heat, keyed to range time with a cool start and a plateau.
    """
    heat = layer(nt,'Value',x,y,'Exposure to hot gases').outputs[0]
    for f,t in base.samples(bpy.context.scene['D_shot'],pre=3,post=2):
        heat.default_value = .42 + .58*(1.-math.exp(-max(t,0.)/54.))
        heat.keyframe_insert('default_value',frame=f)
    return heat


def backwash(mat,ref,depth,reach,strength):
    """Slight scorching of the end exposed to flashback at ignition.

    The airflow leaves a cleaner strip behind each step. Use the common
    axial frame so the stain continues from rolled sheet to titanium.
    """
    nt,p = mat.node_tree,principal(mat)
    tc = layer(nt,'TexCoord',-1830,-1186)
    tc.object = ref
    tex = tc.outputs['Object']
    v = layer(nt,'VectorMath',-1605,-1003,'Scouring')
    v.operation='MULTIPLY'
    wire(nt,tex,v.inputs[0])
    v.inputs[1].default_value = (2.4,2.4,.57)
    a = grain(nt,v.outputs[0],1.,-1376,-992,3.7,'Stove marks')
    a = remap(nt,a,(.295,.703),(.19,strength),-1112,-913)
    z = layer(nt,'SeparateXYZ',-1411,-1320)
    wire(nt,tex,z.inputs[0])
    h = remap(nt,z.outputs[2],(depth,reach),(1.,0.),-1181,-1278)
    initial = arithmetic(nt,'MULTIPLY',h,a,-913,-1133)
    wt = arithmetic(nt,'MULTIPLY',initial,heat_dose(nt,-889,-1420),-670,-1112)
    surface = p.inputs['Base Color']
    original = surface.links[0].from_socket if surface.links else mat.diffuse_color
    char = blend(nt,wt,original,shared._rgba('443934'),-447,-1102)
    wire(nt,char,surface)
    finish = p.inputs['Roughness']
    gloss = finish.links[0].from_socket if finish.links else mat.roughness
    dull = arithmetic(nt,'MULTIPLY',wt,.293,-454,-1373)
    wire(nt,arithmetic(nt,'ADD',gloss,dull,-190,-1250),finish)


def tempered_foil(k):
    mat = k.mat('Thrust chamber wrap','BEBBB5',.83,.333,noise=13,bump=.009)
    nt, bsdf = mat.node_tree, principal(mat)
    tc = next(n for n in nt.nodes if n.type == 'TEX_COORD')
    tc.object = article('SIC.Datum')
    # Bake the slack into the panels. A lighter wrinkling of the metal
    # coating distorts the long solar reflection beneath the last straps.
    shrink = layer(nt, 'VectorMath', -890, -463)
    shrink.operation = 'MULTIPLY'
    shrink.inputs[1].default_value = (4.4,4.4,1.7)
    wire(nt,tc.outputs['Object'],shrink.inputs[0])
    noise = grain(nt,shrink.outputs[0],1.,-650,-443,2.,'Wrinkled foil')
    small = bsdf.inputs['Normal'].links[0].from_socket
    bend = layer(nt,'Bump', -272,-462)
    bend.inputs['Strength'].default_value = .84
    bend.inputs['Distance'].default_value = .075
    wire(nt,noise,bend.inputs['Height'])
    wire(nt,small,bend.inputs['Normal'])
    wire(nt,bend.outputs[0],bsdf.inputs['Normal'])
    attr = layer(nt,'Attribute',-931,705)
    attr.attribute_name = 'SHIP_Hem'
    mask = arithmetic(nt,'MULTIPLY',attr.outputs['Fac'],heat_dose(nt,-914,451),-660,548)
    color = blend(nt,mask,mat.diffuse_color,shared._rgba('443731'),-404,626)
    wire(nt,color,bsdf.inputs['Base Color'])
    # Each strip is bent and burnished separately. In particular the turned
    # hem loses some of its broad reflection to many smaller creases.
    rough = bsdf.inputs['Roughness'].links[0].from_socket
    attr = layer(nt,'Attribute',-920,1080)
    attr.attribute_name = 'SHIP_Crimp'
    gloss = arithmetic(nt,'ADD',rough,attr.outputs['Fac'],-525,1025)
    wire(nt,gloss,bsdf.inputs['Roughness'])
    return mat


def blanket_creases(bell, rng, wrap, age):
    """Keep the sixteen welts and the clamping bands taut, ease fabric between.

    Each course pulls into a different diagonal crease. The lower two courses
    are what catch the sunlight in the side-on view.
    """
    quilt = next(o for o in bell.children if o.name.startswith(PREFIX+'.Quilt'))
    mesh = quilt.data
    n = JACKET_GORES
    p = np.empty((len(mesh.vertices), 3), np.float32)
    mesh.vertices.foreach_get('co', p.ravel())
    uv = np.arctan2(p[:,1],p[:,0]) / tau * n + n
    # A vertex on a seam is pinned regardless of the side it rounds to.
    sector = uv.astype(np.int32) % n
    u = uv % 1
    z = p[:,2]
    ring = np.searchsorted(STRAPS, z).clip(1, len(STRAPS)-1)
    heights = np.asarray(STRAPS)
    t = np.clip((z-heights[ring-1])/(heights[ring]-heights[ring-1]), 0., 1.)
    def rand(a, b):
        return rng.uniform(a, b, (n, len(STRAPS)))[sector, ring]
    free = (16.*u*(1.-u)*t*(1.-t))**.72
    fold = (t-rand(.18,.81)+(u-.5)*rand(-.61,.61))/rand(.035,.118)
    pinch = (1.-fold**2)*np.exp(-.5*fold**2)
    d = free*(rand(.004,.034)-rand(.024,.068)*pinch)
    # A deep lengthwise tuck takes up excess width beside the weld.
    # Tension at each clamping band eases the crease back out.
    seam = rand(.18,.82) + rand(-.33,.33)*(t-.5)
    fluting = (u-seam)/rand(.078,.175)
    slack = rand(.021,.056) * np.exp(-.5*fluting**2)
    d += free * (slack-.005)
    # A loose lip alongside each taut welt bends the reflection into two
    # dissimilar facets. Spot welds and straps stay where they were fitted.
    d += np.sin(pi*t)*np.where(u<.14, .021*np.sin(u*pi/.25),0.)
    # Warmth stays in the finish near the return. Longitudinal marks vary
    # from one segment to its neighbours. The lip is never an emitter.
    hem = mesh.attributes.new('SHIP_Hem','FLOAT','POINT')
    stain = age.uniform(.52,1.34,n)[sector] * (.08+.918*np.exp(-z*2.95))
    stain += .285*np.maximum(0.,pinch)+age.uniform(.04,.37,n)[sector]
    stain += .52*np.exp(-((z-1.52)/.19)**2) + .22*np.exp(-((u-.885)/.09)**2)
    hem.data.foreach_set('value',np.clip(stain,0.,1.06).astype(np.float32))
    crimp = mesh.attributes.new('SHIP_Crimp','FLOAT','POINT')
    rough = rand(-.119,.188) + .181*np.exp(-z*2.) + .083*np.abs(pinch)
    crimp.data.foreach_set('value',rough.astype(np.float32))
    mesh.materials[0]=wrap
    # The turned-back foil stands proud of the hem.
    d += np.clip((.17-z)/.11,0.,1.)*4.*u*(1.-u)*rand(.003,.021)
    p[:,:2] *= (1.+d/np.linalg.norm(p[:,:2],axis=1))[:,None]
    mesh.vertices.foreach_set('co', p.ravel())
    mesh.update()
    return p.reshape(-1,128,3)


def welt_returns(k,bell,p,edge,dark,worn,rng):
    """Scalloped binding over the jacket welts below the turbine return.
    Each strip lies on the actual creased skirt. Pinches where the blanket
    has been drawn tight interrupt the dark seam with small silver catches.
    """
    vv, faces, slots = [],[],[]
    # Factory welts at 1/16 turn. The puffy folds change sides along some
    # of the returns. Keep well clear of the z=0 jet interface.
    for j in range(JACKET_GORES):
        course = p[:32,8*j,:]
        t = tau*j/JACKET_GORES
        left, right = rng.uniform(.029,.052,2)
        lateral = rng.uniform(-.022,.022)
        middle = rng.uniform(.5,1.35)
        catch = rng.choice([9,11,14,18,21],2,replace=False)
        for i,(x,y,z) in enumerate(course):
            grip = any(abs(i-c)<1.1 for c in catch)
            pr = math.hypot(x,y)
            wr = lateral*math.exp(-((z-middle)/.225)**2)
            bulge = .015 if grip else rng.uniform(.021,.044)
            width = 1.41 if grip else 1.
            row = ((-left-.02,-.032),(-left,bulge*.58),(-.007,bulge),
                   (right,bulge*.62),(right+.02,-.028))
            a = len(vv)
            for s,d in row:
                vv.append(radial(t+(s*width+wr)/pr,pr+d,z))
            if i==0: continue
            for col in range(4):
                b = a+col
                faces.append((b-5,b-4,b+1,b))
                slots.append(0 if grip and col in (1,2) else
                             1 if col in (0,1) else 2)
    seams = k.mesh('Scalloped binding',vv,faces,edge,bell)
    seams.data.materials.append(dark)
    seams.data.materials.append(worn)
    seams.data.polygons.foreach_set('material_index',slots)


def lapped_seams(k, bell, rr, zz, mats, rng):
    """Bias-cut straps close the inspection flaps on the insulating jacket."""
    _, edge, crease, band = mats
    n = rr.shape[1]
    for side in (-1,1):
        # The grip points are fixed. Slack in the return is hand-fitted.
        defl = rng.uniform(-.09,.09)
        rows = []
        for i in range(12,len(rr)-1):
            h = zz[i,0]
            t = (h-zz[12,0])/(zz[-2,0]-zz[12,0])
            theta = side*(1.06-.837*t+4*t*(1.-t)*defl)
            u = theta*n/tau
            r = np.interp(u % n, np.arange(n+1), np.r_[rr[i],rr[i,0]])
            # Small overhang over the side it laps. Turn both edges under.
            row = [(theta+side*dx/r,r+dr,h) for dx, dr in (
                       (-.057,-.021),(-.045,.028),(.028,.042),(.066,-.037))]
            rows.append([radial(*t) for t in (row if side>0 else row[::-1])])
        ob = rib_grid(k,'Jacket lap',bell,rows,band,False)
        ob.data.materials.append(edge)
        ob.data.materials.append(crease)
        ob.data.polygons.foreach_set('material_index', [2,0,1]*(len(rows)-1))


def upper_jacket(k, bell, rng, mats, fixed):
    """Slung thermal blanket between turbine return and gimbal seal.

    Reconstructed in lobes around the pair of feed ducts in the factory.
    Each segment has a turnover and a narrow line of shadow along the lead.
    The centre engine meets the thrust plate a metre higher.
    """
    foil, edge, shadow, strap = mats
    n = JACKET_GORES*8
    tip = 5.095 if fixed else 4.119
    # z / free radius / extra girth over ductwork / freedom at straps
    stations = [(1.79,1.414,.09,0.),(1.9,1.45,.236,.2),(1.96,1.512,.24,.0),
                (2.04,1.527,.217,.1),(2.13,1.465,.212,.25),(2.28,1.406,.221,.6),
                (2.42,1.376,.202,1.),(2.56,1.31,.20,1.),(2.7,1.284,.183,.92),
                (2.8,1.243,.176,.6),(2.84,1.201,.178,.07),(2.87,1.217,.18,.0),
                (2.936,1.20,.181,.0),(2.956,1.17,.184,.1),(3.04,1.179,.181,.6),
                (3.15,1.119,.225,1.),(3.34,1.103,.255,.95),(3.52,1.081,.25,.8),
                (3.67,1.102,.23,.84),(3.83,1.166,.178,.61)]
    if fixed:
        stations += [(3.977,1.182,.182,.42),(4.06,1.153,.17,.36),
                     (4.26,1.173,.214,.58),(4.6,1.289,.143,.86),(4.78,1.352,.062,.46)]
    stations += [(tip-.19,1.241,.134,.25),(tip-.14,1.298,.096,.03),
                 (tip-.08,1.315,.063,.0),(tip,1.408,.025,.01)]
    j = np.arange(n)[None,:]
    a = j*tau/n
    sector = j//8
    u = (j % 8)/8.
    zz, radius, swell, loose = [v[:,None] for v in np.array(stations).T]
    bulge = np.exp(-((np.cos(a)+.12)/.411)**2)
    bias = rng.uniform(-.027,.029,JACKET_GORES)[sector]
    slope = rng.uniform(-.44,.44,JACKET_GORES)[sector]
    mid = rng.uniform(2.25,2.70,JACKET_GORES)[sector]
    crease = np.exp(-((zz-mid+(u-.5)*slope)/.087)**2)
    fluting = 4*u*(1-u)*(.037+bias) - .023*(u==0) + .022*(u==.125)
    rr = radius + swell*bulge + loose*(fluting - .069*crease +
                    rng.normal(0.,.013,(len(zz),n)))
    z = zz + loose*rng.normal(0.,.014,(len(zz),n))
    p = np.stack([rr*np.cos(a), rr*np.sin(a), z], axis=-1)
    # Vent lips on the return side of each lobe. Fold the raw edges into
    # the cutouts so none of the foil ends at an infinitely thin edge.
    points = p.reshape(-1,3).tolist()
    faces, idx = [], []
    openings = {(row, start+j) for row, start in JACKET_VENTS for j in range(3)}
    for i in range(len(stations)-1):
        lock = i in (2,11,len(stations)-3)
        for j in range(n):
            l, h = i*n+j, i*n+(j+1)%n
            if (i,j) in openings:
                border = (l,h,h+n,l+n)
                for d,adj in enumerate(((i-1,j),(i,j+1),(i+1,j),(i,j-1))):
                    if adj in openings:
                        continue
                    q0, q1 = border[d], border[(d+1)%4]
                    a0,a1 = points[q0],points[q1]
                    q2 = len(points)
                    points.extend((x*.944,y*.944,z) for x,y,z in (a0,a1))
                    faces.append((q0,q1,q2+1,q2))
                    idx.append(2 if d==2 else 3)
                continue
            faces.append((l,h,h+n,l+n))
            idx.append(3 if lock else 1 if j%8 == 0 else 2 if j%8 == 7 else 0)
    vest = k.mesh('Gimbal blanket',points,faces,foil,bell,True)
    for m in mats[1:]:
        vest.data.materials.append(m)
    vest.data.polygons.foreach_set('material_index',idx)
    lapped_seams(k,bell,rr,zz,mats,rng)


def skirt_insulation(k, gasket, burnt):
    """Overlapping scales in the annular heat shield. Inboard edge is rolled."""
    parent = article('F1.1')
    vv, ff, mi = [], [], []
    m = SEAL_PANELS
    rng = np.random.default_rng(QUILT_SEED+13)
    for i in range(m):
        count = 9
        sag = rng.uniform(.025,.082)
        over = rng.uniform(-.026,.012)
        for d in range(count+1):
            a = tau/m * (i+.5 + .022 + .956*d/count)
            # Folded mounting flanges at each end. The cover darkens towards
            # the junction with the flexible engine boot.
            path = [(4.102,1.357),(4.04,1.419),(4.024,1.52),
                    (4.056,1.59),(4.015,1.645),(4.055,1.708),
                    (4.021,1.769),(4.072,1.858),(4.069,2.139),
                    (4.036,2.218),(4.082,2.31),(4.113,2.344)]
            num = len(path)
            for j,(z,r) in enumerate(path):
                t = len(vv)
                edge = d in (0,count)
                relaxed = np.clip((r-1.46)*4.,0.,1.)*np.clip((2.31-r)*4.,0.,1.)
                h = (over-sag*(d/count)*(1.-d/count)*4 + rng.normal(0.,.012))*relaxed
                vv.append(radial(a,r,z+.027*edge+h))
                if d and j:
                    ff.append((t-num-1,t-1,t,t-num))
                    mi.append(1 if j in (1,2,4,7,10) or i in (2,10,17)
                              or d==1 else 0)
    ob = k.mesh('Shield inserts', vv, ff, gasket, parent, True)
    ob.data.materials.append(burnt)
    ob.data.polygons.foreach_set('material_index',mi)
    for i in range(2,BELLS):
        linked(k, ob, article('F1.'+str(i)), (i-1)*tau/m)


def engines(k):
    # Vented, segmented silver jackets. Keep the circular exit unobstructed
    # from z=0 through DARK, including the margin where BAND starts upstream.
    foil = metal(k,'Thermal cloth','C3BFB9','685E54',.74,.409,4.7,.009)
    edge = metal(k,'Bright binding','E2DFD3','AAA99E',.86,.29,7.1,.002)
    gasket = metal(k,'Shield seam','48423E','292522',.72,.535,3.3,.003)
    char = metal(k,'Compression boot','201E1D','392F2B',.63,.632,3.64,.004)
    specs(char,.19)
    darker = metal(k,'Folded edge','777777','3D3836',.69,.52,4.6,.004)
    lip = metal(k,'Hot rim','847E76','584335',.78,.359,2.6,.0021)
    ties = np.random.default_rng(QUILT_SEED+36)
    rng = np.random.default_rng(QUILT_SEED)
    wrap,age = tempered_foil(k),np.random.default_rng(TINT_SEED)
    for i in range(1, BELLS+1):
        bell = article('F1.'+str(i))
        folded = blanket_creases(bell,rng,wrap,age)
        welt_returns(k,bell,folded,edge,darker,lip,ties)
        upper_jacket(k,bell,rng,(foil,edge,darker,lip),i==BELLS)
        if i == 1:
            retainer = lathe(k,'Jacket return',bell,[(.026,base.LIP_D/2),(.036,1.858),
                    (.055,1.883),(.075,1.895),(.097,1.88)],lip,n=112)
            # Dark flexible inner edge of the boot, rolled back behind the
            # blanket tongue, at the four gimballed engines only.
            boot = lathe(k,'Boot bead',bell,[(4.083,1.311),(4.014,1.36),
                    (3.944,1.39),(3.958,1.441),(4.017,1.475),(4.05,1.501)],char,112)
        else:
            linked(k, retainer, bell)
            if i != BELLS:
                linked(k, boot, bell)
    skirt_insulation(k,gasket,char)
    backwash(foil,article('SIC.Datum'),1.84,3.75,.82)


# Fairings, fins and the underside of the thrust structure


def shroud_r(z):
    """Shared cowl profile at the fin landing, before clamps and cover strip."""
    return float(np.interp(z, [4.1, 4.18, 5.52, 9.32, 11.77, 12.,12.09],
                              [2.44,2.44,2.124,1.25,.655,.53,.417]))


def fin_brackets(k, fairing, root, cap):
    """Two return flanges let a dull doubler turn from fin onto cowl."""
    pair = []
    for side in (-1, 1):
        rows = []
        for z, xlimit in [(4.922,9.),(5.12,9.),(5.4,9.),(5.55,9.),
                          (6.61,8.),(7.62,7.),(8.17,6.57),(8.39,6.26),(8.5,6.115)]:
            y = .114-(z-4.89)*.0195
            width = min(.278, (8.65-z)*.5)
            row=[]
            for dr, dy in [(-.02,width),(.014,width),(.024,.073),(.049,.036),
                           (.106,.018),(.355,.006),(.386,-.015)]:
                aty = y+dy
                x = shared.SV_F1_RING + math.sqrt(shroud_r(z)**2-aty**2)
                row.append((min(x+dr,xlimit),side*aty,z))
            rows.append(row if side<0 else row[::-1])
        obj = rib_grid(k,'Fin root angle', fairing, rows, root)
        pair.append(obj)
    # Retaining bolts share one batched mesh across the four fins. A long
    # bearing strip takes the concentrated load near each end of the root.
    vv, ff = [], []
    for z in (5.067,5.303,5.656,5.82,6.248,6.63,7.045,7.489,7.83,8.074,8.219):
        x = shared.SV_F1_RING + shroud_r(z) + .19
        y = .114-.0195*(z-4.89)
        for face in (-1,1):
            n = len(vv)
            for t,d in ((.033,.001),(.033,.025),(.026,.031)):
                for j in range(6):
                    a = j*tau/6
                    vv.append((x+t*cos(a), face*(y+d), z+face*t*sin(a)))
            for d in (n,n+6):
                ff.extend((d+j,d+6+j,d+6+(j+1)%6,d+(j+1)%6) for j in range(6))
            ff.append(tuple(range(n+17,n+11,-1)))
    pair.append(k.mesh('Fin root locks',vv,ff,cap,fairing))
    return pair


def fairing_apron(k, parent, mat, burnish, gasket):
    """Segmented thermal plates from fin heels down to the circular seal."""
    vv, ff, indices = [], [], []
    for i in range(APRON_PANELS):
        # Deliberately preserve straight machined edges and tiny expansion gaps.
        lo, hi = pi*((i+.012)/APRON_PANELS-.5), pi*((i+.988)/APRON_PANELS-.5)
        for j in range(8):
            a = lo+(hi-lo)*j/7
            for row,(z,add) in enumerate(((4.171,-.002),(4.207,.019),(4.3,.014),
                                  (5.04,.013),(5.36,.018),(5.418,-.004))):
                r = shroud_r(z)+add-.01*(j in (0,7))
                t = len(vv)
                vv.append((shared.SV_F1_RING+r*cos(a),r*sin(a),z))
                if j and row:
                    ff.append((t-7,t-1,t,t-6))
                    indices.append(2 if j==1 and row<3 else
                                   1 if row in (1,5) or i in (1,6) else 0)
    shell = k.mesh('Cowl apron', vv, ff,mat,parent,True)
    for m in (burnish,gasket): shell.data.materials.append(m)
    shell.data.polygons.foreach_set('material_index',indices)
    return shell


def cowling_joints(k, parent, warm, dull):
    """Narrow returns where the split cowl meets the fluted thrust skirt.

    Fit the sheet back to the circular skirt at each height. Keep the black
    and white sectors continuous over the fastenings. Locations inferred.
    """
    parts = []
    for sign,painted in ((-1,pigment('Roll')), (1,pigment('Stringers'))):
        def at(z, inset, dr):
            r, x = shroud_r(z), shared.SV_F1_RING
            phi = math.acos(((R1+.012)**2-r*r-x*x)/(2*x*r))
            phi = sign*(phi-inset/r)
            return (x+(r+dr)*cos(phi),(r+dr)*sin(phi),z)
        rows = []
        for z in np.linspace(5.55,11.89,48):
            row = [at(z,t,h) for t,h in ((-.042,-.018),(.015,.029),(.136,.026),
                                           (.156,.018),(.178,-.009))]
            rows.append(row if sign<0 else row[::-1])
        parts.append(rib_grid(k,'Shroud join',parent,rows,painted))
        # Flush heads tucked into the returns. Batch one run for all four bays.
        vv, ff = [], []
        for z in np.linspace(5.79,11.63,COWL_STUDS):
            start = len(vv)
            for radius,h in ((.033,.016),(.026,.038)):
                for i in range(8):
                    a = i*pi/4
                    vv.append(at(z+radius*sin(a),.079-sign*radius*cos(a),h))
            for i in range(8):
                j = (i+1)%8
                ff.append((start+i,start+j,start+j+8,start+i+8))
            ff.append(tuple(range(start+8,start+16)))
        parts.append(k.mesh('Shroud retainers',vv,ff,dull,parent))

        # Lower titanium skin changes to a heat-stained shoe behind the spar.
        # Match the two triangles of the thin wedge on the common fin.
        rows = []
        for z,extra in ((5.123,.001),(5.166,.012),(5.323,.011),(5.382,.001)):
            row=[]
            for x in (6.9,7.04,7.65,8.46,9.21,9.56,9.586):
                y = .114-(x-6.26)*.046/3.34-(z-4.89)*.050/1.46
                row.append((x,sign*(y+extra),z))
            rows.append(row if sign<0 else row[::-1])
        parts.append(rib_grid(k,'Fin heel',parent,rows,warm))
    return parts


def fins(k):
    label = k.mat('Fin marking',shared.CARBON,.005,.61)
    specs(label,.125)
    root = metal(k,'Fin doubler','5A5E5B','3B3029',.42,.634,2.45,.00076)
    skin = metal(k,'Ti cladding','868783','58585A',.75,.479,1.19,.0011)
    heat = metal(k,'Heat tiles','827B74','473C37',.73,.428,3.8,.0024)
    satin = metal(k,'Silicate seal','A89F90','63564A',.71,.368,1.76,.0008)
    sic = article('SIC.Datum')
    backwash(skin,sic,4.92,6.71,.68)
    backwash(heat,sic,4.21,5.46,.85)
    backwash(pigment('Enamel'),sic,5.46,8.60,.494)
    # The common skins are very shallow wedges. Lay the identification panel
    # flush with the local slope at the middle of each face.
    straps = []
    for index, letter in enumerate(FIN_IDS):
        parent = article('Fairing.'+letter)
        article('Fin.'+letter).data.materials[0] = skin
        for o in parent.children:
            if o.name.startswith((PREFIX+'.ID patch', PREFIX+'.Letter')):
                j = 1 if o.location.y>0 else -1
                tilt = Euler((.025*j, 0., -.012*j)).to_matrix()
                o.rotation_euler = (tilt @ o.rotation_euler.to_matrix()).to_euler()
                o.location.y = (.070 if o.type=='FONT' else .0575)*j
                if o.type=='FONT':
                    o.data.offset = .025
                    o.scale.y *= .985
                    o.data.materials[0] = label
                    o.visible_shadow = False
            if o.name.startswith(PREFIX+'.Trailing strip'):
                o.data.materials[0] = satin
        if index == 0:
            straps = fin_brackets(k,parent,root,satin)
            straps.append(fairing_apron(k,parent,heat,satin,root))
            straps.extend(cowling_joints(k,parent,satin,root))
        else:
            for part in straps: linked(k,part,parent)
    for o in bpy.data.objects:
        if o.type=='FONT' and o.name.startswith(PREFIX+'.Station'):
            o.data.offset=.015
            o.scale.x *= .912


def shield(k):
    """Dark honeycomb cover plates between the five engines (outline inferred)."""
    hot = metal(k,'Base shield','433E39','272322',.59,.552,2.1,.0032)
    joint = metal(k,'Base gussets','706863','423D39',.79,.496,4.3,.0018)
    datum = article('SIC.Datum')
    v, f, mi = [], [], []
    # One quarter, with clearance for the gimbal openings on its two sides.
    span, margin = shared.SV_F1_RING, 2.15
    for i in range(8):
        for j in range(9):
            a = pi/2*((i+.018+.964*j/8)/8-.5)
            dist = pi/4-abs(a)
            lim = margin**2-(span*sin(dist))**2
            edge = min(4.985, span*cos(dist)-math.sqrt(lim)) if lim >= 0 else 4.985
            for d, (z,r) in enumerate(((5.085,1.423),(4.994,1.494),
                    (4.97,1.623),(4.987,edge-.153),(4.94,edge-.104),(5.083,edge))):
                l = len(v)
                v.append(radial(a,r,z+.017*(j in (0,8))))
                if d and j:
                    f.append((l-7,l-1,l,l-6))
                    mi.append(1 if d in (2,4) or j==8 else 0)
    ob = k.mesh('Thrust web insulation',v,f,hot,datum)
    ob.data.materials.append(joint)
    ob.data.polygons.foreach_set('material_index',mi)
    for i in range(1,QUADRANTS):
        linked(k,ob,datum,i*pi/2)


# First through third stage, including the attached interstage


def seams(k):
    """Narrow exposed skirt joint beads at the first two separation planes."""
    mat = metal(k,'Joint facing','B2B1A7','6C5A4E',.69,.527,3.7,.001)
    for name, h in [('SIC.Datum',base.CUT),('Ring.Datum',base.RING_END)]:
        lathe(k,'Mating flange',article(name),[(h-.048,5.065),(h-.034,5.087),
              (h-.012,5.087),(h-.003,5.054)],mat,192)
        # Tool contact along the two outer split flanges. The varnish is
        # worn back on the locks in short runs rather than in one orbit.
        points,faces,slot=[],[],[]
        rng = np.random.default_rng(int(h*1000))
        for j in range(112):
            phi = (j+.5)*tau/112
            faded = (j//5)%7 in (0,2)
            for row,(dh,d,w) in enumerate(((-.106,5.063,.041),(-.087,5.094,.049),
                                           (-.036,5.097,.049),(-.023,5.076,.036))):
                for s in (-1.,-.72,.72,1.):
                    a = len(points)
                    points.append(radial(phi+w*s/R1,d-.027*(abs(s)==1.),h+dh))
                    if s>-1. and row:
                        faces.append((a-5,a-4,a,a-1))
                        slot.append(0 if s==.72 and faded else
                                    2 if row==2 and s==-.72 and rng.random()<.53 else 1)
        locks=k.mesh('Joint locks',points,faces,pigment('Stringers'),article(name))
        locks.data.materials.append(mat)
        locks.data.materials.append(pigment('Seam'))
        locks.data.polygons.foreach_set('material_index',slot)


def end_clips(k, parent, name, r, bottom, top, flutes, mat):
    """Folded runouts over groups of four stringers, tucked under the bands."""
    vv, ff = [], []
    width = .088 if r>4 else .071
    for i in range(0, flutes, 4):
        a = tau*(i+.225)/flutes
        for z,side in [(bottom,1),(top,-1)]:
            for rise, dr, w in ((.042,-.01,width),(.069,.036,width),
                                 (.203,.028,width*.83),(.252,-.009,width*.47)):
                row = [radial(a+j*w/r,r+dr+(-.034 if abs(j)==1 else 0.),z+side*rise)
                       for j in (-1,-.75,.75,1)]
                l = len(vv)
                vv.extend(row if side>0 else row[::-1])
                if rise > .042:
                    ff.extend((l+j-4,l+j-3,l+j+1,l+j) for j in range(3))
    feet=k.mesh(name,vv,ff,mat,parent)
    feet.data.materials.append(pigment('Titanium'))
    feet.data.polygons.foreach_set('material_index',
            [0,1,0,0,0,1,0,0,0]*(len(ff)//9))
    return feet


def intertank(k):
    sic = article('SIC.Datum')
    off, metal = pigment('Stringers'), pigment('Titanium')
    end_clips(k,sic,'Intertank stringer feet',R1+.018,18.77,base.FROST[0][0],216,off)
    # Small points visible in the rollout photography. Inspections and drains
    # are inboard of the stiffeners, as opposed to the faces of the clips.
    for i in range(DRAIN_PAIRS):
        a = (i+.38)*tau/DRAIN_PAIRS
        for j in (0,1):
            t = a+.069*j
            z = 21.585+.009*j
            k.rod('Recess surround',radial(t,5.016,z),radial(t,5.072,z),
                  .087,off,sic,n=16)
            k.rod('Drain',radial(t,5.066,z),radial(t,5.077,z),
                  .052,pigment('Inboard'),sic,n=12)
    # Three small bright fasteners on the black sectors level with the station
    # marks. See L10 and L23.
    for i in range(QUADRANTS):
        t = (i+.25)*pi/2
        for d in (-.031,0,.031):
            k.rod('RP fitting',radial(t+d,R1-.009,12.604),
                  radial(t+d,R1+.022,12.604),.064,metal,sic,n=16,r2=.051)
            k.rod('Flush cap',radial(t+d,R1+.021,12.604),
                  radial(t+d,R1+.032,12.604),.044,off,sic,n=12)


def chase(k, name, parent, t, r, w, profile, mat):
    """(station, proud height) along a shallow faired channel."""
    rows = []
    for z, height in profile:
        row = []
        for side, factor in [(-1.,0.),(-.79,.79),(-.55,1.),(.55,1.),(.79,.79),(1.,0.)]:
            dr = (height+.02)*factor-.02
            row.append(radial(t+side*.5*w/r, r+dr,z))
        rows.append(row)
    return rib_grid(k,name,parent,rows,mat)


def saddles(k):
    ring, ii = article('Ring.Datum'), article('SII.Datum')
    china, porcelain = pigment('Stringers'), pigment('Enamel')
    # Short cover over the run above each interstage motor. Stop at both cuts.
    for i in range(QUADRANTS):
        a = i*pi/2
        if i == 0:
            bridge = chase(k,'Interstage trough',ring,0.,R1,.246,[
                           (44.991,.021),(45.187,.112),(45.273,.093),
                           (47.301,.093),(47.53,.056),(47.592,.02)],china)
        else:
            linked(k,bridge,ring,a)
        # Bands sit proud of the cover midway along the fluted casing.
        for h in (45.275,46.793,47.445):
            k.box('Trough saddle',radial(a,R1+.083,h),(.072,.259,.064),
                  china,ring,(0.,0.,a),bevel=.009)
        # The pale plate next to the S-II raceway has paired sockets in
        # the L10 rollout view. It interrupts a small part of the dark belt.
        b = a-.167
        mount = k.empty('Twin pad',radial(b,R1+.024,48.478),(0,0,b),ii)
        k.box('Pad seal',(0.,0.,0.),(.046,.552,.561),pigment('Seam'),mount,bevel=.018)
        k.box('Check insert',(.022,0.,0.),(.05,.505,.544),porcelain,mount,bevel=.024)
        for dy in (-.112,.112):
            k.rod('Twin coupling',(.031,dy,.083),(.065,dy,.083),
                  .073,pigment('Titanium'),mount,n=16)
            k.rod('Blanking plug',(.062,dy,.083),(.068,dy,.083),
                  .053,pigment('Throat'),mount,n=12)
    # Low continuation of the existing S-II feed line at front and rear.
    for i in (1,3):
        a = i*pi/2+.055
        if i == 1:
            rail = chase(k,'Feed cover',ii,a,R1,.183,
                         [(51.579,.038),(51.81,.096),(52.16,.072),
                          (64.38,.072),(64.63,.047),(64.84,.008)], porcelain)
        else:
            linked(k,rail,ii,pi)
        for z in (52.86,57.23,61.09,64.27):
            k.box('Feed join',radial(a,R1+.053,z),(.097,.202,.076),china,
                  ii,(0,0,a),bevel=.013)
        # Low taped lap with a short jog alongside the upright transfer.
        # L11 shows two offsets in the insulation on the S-II barrel.
        for z,hand,lift in ((55.33,-1,-1.55),(59.96,1,1.27)):
            start = a+(.056 if hand>0 else -.44)
            stop = a+(.235 if hand>0 else -.087)
            # Small radii at the changes in direction, as on bent tubing.
            arc = [radial(t,R1+.009,z) for t in np.linspace(start,stop,16)]
            if hand<0: arc.reverse()
            t = start if hand>0 else stop
            path = [radial(t-.083*hand,R1+.007,z+lift),
                    radial(t-.03*hand,R1+.007,z+lift),
                    radial(t-.017*hand,R1+.009,z+lift*.946),
                    radial(t-.017*hand,R1+.009,z+lift*.083),
                    radial(t-.013*hand,R1+.009,z+lift*.023)]+arc
            k.tube('Insulation lap',path,.027,porcelain,ii)
            for pt in (path[1],path[-1]):
                tang = math.atan2(pt[1],pt[0])
                k.box('Lap end',pt,(.041,.113,.093),china,ii,(0,0,tang),.012)


def crown_channels(k):
    """Folded metal on the cone and forward skirt (L11, L13, L23).

    L11 is the preceding flight. Its resolved pitch suggests about 144
    flutes on the cone. On the black band continue the *factory* white
    stringers up to the smooth IU. Preserve the exact factory roll sectors.
    """
    enamel,carbon = pigment('Enamel'),pigment('Roll')
    layouts = (
        ('SII',144,((base.TAPER,R1,.005),(67.019,4.998,.026),
                    (69.86,4.148,.025),(72.499,3.358,.024),
                    (72.605,3.326,.012))),
        ('SIVB',152,((83.399,3.30,.019),(83.513,3.30,.024),
                     (84.68,3.30,.024),(84.762,3.30,.007))))
    for part,count,levels in layouts:
        vv,ff,idx,tint = [],[],[],[]
        for j in range(count):
            # The bent returns die into the cylinder below the paint.
            start = len(vv)
            for i,(z,r,h) in enumerate(levels):
                for off,d in ((0.,-.24),(.12,.91),(.18,1.),(.30,1.),(.36,.91),(.45,-.24)):
                    vv.append(radial((j+off)*tau/count,r+h*d,z))
                if i:
                    dark = part=='SIVB' or z<=69.861 and 4<=8*j/count<7
                    for c,v in enumerate((-.53,-.08,.25,-.1,-.47)):
                        l = start+(i-1)*6+c
                        ff.append((l,l+1,l+7,l+6))
                        idx.append(int(dark))
                        tint.append(v+(-.46 if part=='SII' else -.38))
        o = k.mesh('Crown channels',vv,ff,enamel,article(part+'.Datum'))
        me=o.data
        me.materials.append(carbon)
        me.polygons.foreach_set('material_index',idx)
        me.attributes.new('SHIP_Temper','FLOAT','FACE').data.foreach_set('value',tint)


def forward_fittings(k):
    """Light instrument panels, sockets and cover fastenings. Angular
    positions reconstructed from L11 and opposite views L13 and L23.
    """
    white,thread = pigment('Stringers'),pigment('Titanium')
    inside,seal = pigment('Throat'),pigment('Seam')
    ii,iii = article('SII.Datum'),article('SIVB.Datum')
    for i in (1,3):
        a = i*pi/2
        # Plate descends from the lower edge of the closed adapter. Two
        # outer channels marry it to the IU. The stepped corners meet
        # the cylindrical skin instead of floating at the tangents.
        profile = [(84.837,.416,.01),(84.882,.465,.047),
                   (85.583,.466,.045),(85.69,.423,.024)]
        rows = [[radial(a+f*w/R3,R3+h-(.031 if abs(f)==1 else 0.),z)
                 for f in (-1.,-.944,-.55,0.,.55,.944,1.)] for z,w,h in profile]
        rib_grid(k,'IU face',iii,rows,white)
        for side in (-1,1):
            k.box('IU lip',radial(a+side*.127,3.368,85.314),
                  (.037,.034,.677),thread,iii,(0,0,a+side*.127),.008)
        for x,z,r in ((.0,85.075,.083),(-.065,85.417,.033),(.065,85.417,.033)):
            t = a+x/R3
            k.rod('IU recessed socket',radial(t,3.338,z),radial(t,3.371,z),
                  r*1.3,thread,iii,n=16,r2=r*1.18)
            k.rod('IU connector',radial(t,3.366,z),radial(t,3.379,z),r,inside,iii,n=16)
        # Two close-set covers in the darker ribs and a shallow hinge in
        # the lower cone. Reference L11 resolves the little offset squares.
        for sign in (-1,1):
            t = a+sign*.344
            mount = k.empty('Shoulder insert',radial(t,3.482,72.16),
                            (0,-math.atan(.2994),t),ii)
            for side in (-1,1):
                k.box('Recessed plate',(.022,side*.125,side*.111),
                      (.035,.206,.212),seal,mount,bevel=.008)
                k.box('Access face',(.043,side*.125,side*.111),
                      (.018,.177,.18),inside,mount,bevel=.007)
        k.box('Catch seat',radial(a,3.322,87.568),(.118,.432,.259),white,iii,(0,0,a),.021)
        k.box('Recess',radial(a,3.381,87.558),(.026,.247,.173),seal,iii,(0,0,a),.009)
        k.rod('Pivot',radial(a-.041,3.396,87.55),radial(a+.041,3.396,87.55),
              .035,thread,iii,n=16)


def shoulder(k):
    ii, iii = article('SII.Datum'), article('SIVB.Datum')
    white, thread = pigment('Stringers'), pigment('Titanium')
    crown_channels(k)
    forward_fittings(k)
    end_clips(k,iii,'Lower skirt cleats',R3+.024,base.SHOULDER,74.61,152,white)
    end_clips(k,iii,'Upper skirt cleats',R3+.024,81.955,83.41,152,white)
    slope = (R1-R3)/(base.SHOULDER-base.TAPER)
    def r_at(z):
        return R3 + (base.SHOULDER-z)*slope
    # Forward-facing motors in the factory. Land their reaction loads in the
    # tapered interstage. The fittings stop short of the S-IVB skirt.
    for i in range(QUADRANTS):
        a = (i+.5)*pi/2
        for z in (70.192,71.913):
            k.box('Retro seat',radial(a,r_at(z)+.035,z),(.129,.448,.262),
                  white,ii,(0,-math.atan(slope),a),.026)
            k.rod('Retro clamp',radial(a,r_at(z-.049)+.155,z-.049),
                  radial(a,r_at(z+.049)+.155,z+.049),.196,thread,ii,n=24)
    # Short pale covers against the dark taper, based on L26.
    for i in (1,3):
        a = i*pi/2-.09
        z = 68.56
        mount = k.empty('Taper boss',radial(a,r_at(z),z),(0,-math.atan(slope),a),ii)
        k.box('Cover plate',(.013,0,0),(.065,.248,.63),white,mount,bevel=.025)
        k.box('Cover blister',(.047,0,.043),(.102,.159,.41),pigment('Enamel'),
              mount,bevel=.047)
        k.box('Port shade',(.044,0,-.212),(.015,.114,.062),pigment('Seam'),mount)
    # Pale mounting shoes behind the side-facing APS jets and the access door.
    for obj in list(bpy.data.objects):
        if not obj.name.startswith(PREFIX+'.Auxiliary unit'):
            continue
        for z in (-.636,.598):
            k.box('APS seat',(.047,0,z),(.17,.958,.211),thread,obj,bevel=.042)
        for h in (-.325,.159):
            k.box('APS cover latch',(.545,.123,h),(.025,.159,.075),white,obj,bevel=.009)


# Closed adapter, service drum, boost cover and escape system


def adapter(k):
    """Cover straps on the four closed SLA joints. Stay on the hinge frames."""
    tape=metal(k,'Seal tape','B1AEA5','9E998C',.36,.526,4.31,.0007)
    guides = []
    for door in range(1,QUADRANTS+1):
        panel = article('Door'+str(door)).children[0]
        # Local -Y points out of the centre of each door. One cover strip
        # belongs to each edge shared by two doors. It stops before the hinge.
        def corner(z, angle, dr):
            r = R3 - (R3-shared.CSM_DIAMETER*.5)*z/(base.SM-SLA_JOINT)
            return ((r+dr)*sin(angle), -(r+dr)*cos(angle), z)
        if door == 1:
            rows = [[corner(z,pi/4+a,d) for a,d in
                     ((-.024,-.002),(-.02,.012),(.02,.012),(.024,-.002))]
                    for z in (.196,.245,6.26,6.368)]
            strap = rib_grid(k,'Adapter joint seal',panel,rows,pigment('Stringers'))
            rows = [[corner(z,pi/4+a,d) for a,d in
                     ((-.018,.009),(-.012,.026),(.012,.026),(.018,.009))]
                    for z in (.053,.195,5.79,6.405)]
            bead = rib_grid(k,'Panel break',panel,rows,tape)
        else:
            linked(k,strap,panel)
            linked(k,bead,panel)
        for h in (.226,1.572,4.669,6.128):
            k.box('Seal keeper',corner(h,pi/4,.023),(.138,.043,.076),
                  pigment('Enamel'),panel,(-.205,0,pi/4),.009)
        for s in (-1,1):
            # Reinforcing saddles around the existing spring ends.
            a = s*10*pi/128.
            k.box('Spring saddle',corner(.242,a,.004),(.271,.038,.426),
                  pigment('Stringers'),panel,(-.205,0,a),.017)
            # The curved dark rim at the foot of each saddle is visible on
            # the launch negative. Leave the white spring cap visible inside.
            if door==1:
                arc = [corner(.132,a+.042,.02)]
                for u in np.linspace(0,pi,13):
                    arc.append(corner(.277+.163*sin(u),a+.042*cos(u),.023))
                arc.append(corner(.132,a-.042,.02))
                guides.append(k.tube('Saddle edge',arc,.024,pigment('Seam'),panel))
                guides.append(k.tube('Saddle foot',[corner(.157,a+d,.03)
                              for d in (-.044,-.019,0.,.019,.044)],.027,tape,panel))
        if door!=1:
            for guide in guides:
                linked(k,guide,panel)


def service_module():
    """Satin drum with brushed axial grain, white radiator banks left intact."""
    for name, low, high, aniso in [('Brushed shell','636A68','ACACA7',.49),
                                    ('Anodized sheet','474B4D','8A908E',.36)]:
        m = pigment('CSM.'+name)
        specs(m, .44, .921)
        nt, p = m.node_tree, principal(m)
        v = layer(nt,'VectorTransform',-622,-549,'Brush direction')
        v.convert_from, v.convert_to = 'OBJECT','WORLD'
        v.vector_type = 'VECTOR'
        v.inputs[0].default_value = (0.,0.,1.)
        wire(nt,v.outputs[0],p.inputs['Tangent'])
        p.inputs['Anisotropic'].default_value = aniso
        tex = next(n for n in nt.nodes if n.type=='TEX_COORD')
        stroke = layer(nt,'VectorMath',-806,684)
        stroke.operation='MULTIPLY'
        stroke.inputs[1].default_value=(5.6,5.6,.73)
        wire(nt,tex.outputs['Object'],stroke.inputs[0])
        brush = grain(nt,stroke.outputs[0],1.,-578,681,3.6,'Brushing')
        weight = remap(nt,brush,(.27,.72),(.115,.619),-359,630)
        color = blend(nt,weight,shared._rgba(low),shared._rgba(high),-141,618)
        wire(nt,color,p.inputs['Base Color'])


def escape(k):
    """Protect the open silhouettes of the X truss and the dark probe."""
    top = article('LES.Datum')
    ivory, dull = pigment('Enamel'), pigment('Stringers')
    seal = k.mat('Probe finish',shared.CARBON,.02,.62)
    specs(seal,.105)
    for name in ('Q-ball','Pressure tip'):
        article(name).data.materials[0] = seal
    # Pressure head joint and lap where the white fairing turns into the probe.
    z = base.HEIGHT-.233
    lathe(k,'Probe seat',top,[(z-.033,.12),(z-.029,.131),
            (z-.003,.125),(z+.005,.11)], seal, n=48)
    # Dark pressure port collar and a glint on its rolled seat. The tip and
    # cone are the factory parts. See the relative black area in look_04.
    lathe(k,'Probe ferrule',top,[(z-.09,.149),(z-.08,.16),
            (z-.053,.145),(z-.025,.131)],seal,n=48)
    lathe(k,'Seat shoulder',top,[(z-.109,.158),(z-.103,.171),
            (z-.088,.164),(z-.085,.153)],pigment('Titanium'),n=48)
    # Escape motor cable cover. The shadow is narrower than the cable.
    a = radians(-48.)
    cover = [(104.46,.343), (104.62,.381),(109.05,.381),(109.29,.338)]
    rows = []
    for z,r in cover:
        rows.append([radial(a+d,r+dr,z) for d,dr in
                     ((-.164,-.052),(-.143,-.011),(-.103,0.),(.103,0.),
                      (.143,-.011),(.164,-.052))])
    rib_grid(k,'Motor tunnel',top,rows,ivory)
    for z in (104.82,107.73,108.71):
        k.box('Tunnel joint',radial(a,.361,z),(.055,.129,.04),dull,top,(0,0,a),.005)
    # Terminal sleeves and short gussets at the upper and lower joints.
    for i in range(QUADRANTS):
        a = pi/4+i*pi/2
        def point(z):
            return radial(a,1.03-.093*(z-100.532),z)
        k.rod('Leg shoe',point(100.57),point(100.97),.128,dull,top,n=20,r2=.082)
        k.rod('Leg face',point(100.715),point(100.779),.137,ivory,top,n=16)
        k.rod('Top socket',point(103.772),point(103.982),.064,dull,top,n=20,r2=.098)
        k.rod('Leg joint',point(102.21),point(102.303),.068,dull,top,n=16)
        b = i*pi/2
        k.rod('Nozzle brow',radial(b,.546,103.747),radial(b,.523,103.799),
              .262,pigment('Seam'),top,n=32,r2=.248)
        k.box('Fairing shoe',radial(a,.431,104.39),(.076,.095,.133),dull,top,
              (0,-.54,a),.013)
    # The raised lower hem and access discs sit on the straight boost cover.
    bpc = article('CSM.BPC')
    cloth = pigment('CSM.Glass cloth')
    for i in range(8):
        rows=[]
        a = (i+.5)*pi/4-pi/2
        for h,d in ((4.672,0.),(4.81,.046),(5.87,.029),(6.35,.033),
                    (7.314,.024),(7.449,0.)):
            r = 1.994-.54*(h-4.68)
            rows.append([radial(a+s/r,r+d*f-.004,h) for s,f in
                         ((-.067,-.06),(-.042,.63),(.007,1.),(.046,.69),(.063,-.08))])
        rib_grid(k,'Cover tape',bpc,rows,cloth)
    lathe(k,'Blanket flange',bpc,[(4.581,1.975),(4.598,2.018),
          (4.683,2.013),(4.71,1.970)],dull,112)
    for a in (radians(70),radians(159),radians(249),radians(335)):
        z = 4.917
        r = 1.994-.54*(z-4.68)
        k.cyl('Cloth disc',radial(a,r,z),.133,.032,dull,bpc,(0,math.atan2(1.,.54),a),
              n=32,bevel=.009)


# Assembly


def build():
    """Build once per physical set, irrespective of the requested view."""
    with base.package('SHIP'):
        v = shared.saturn(PREFIX, frost=True)
        base.bind_stack(v)
        # The kit caches identical fasteners, cylinders, saddles and panels.
        k = shared._Kit(PREFIX)

        paint(v, pigment('Enamel'))
        paint(v, pigment('Roll'), black=True)
        panel_temper()
        welds()
        barrel_joints(k)
        rime(k)
        cold_wall(k)
        legends()
        channels(k)

        engines(k)
        fins(k)
        shield(k)
        seams(k)
        intertank(k)
        saddles(k)
        shoulder(k)

        adapter(k)
        service_module()
        escape(shared._Kit(PREFIX+".LES"))
