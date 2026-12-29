"""S2, The discrepancy. Construct the right hand around the point of an HB.

Coordinates
    Geometry arrays use millimetres. mesh() and shape() convert to metres.
    PENCIL_Check follows base.sheet and base.PENCIL_KEYS. Its +x runs from
    the graphite to the wrist and +y toward the far fingers. PENCIL_Roll
    puts local +z along the pencil. Cloth is relative to base.LOG_C.

Editing
    Match one GRIP_KEYS row per PENCIL_KEYS pose. Pressure and rotation
    are separate so the thumb can relax with the pencil still planted.
    LANDMARKS and DORSAL describe the finger sweeps. PROXIMAL describes
    the five roots and the palm. Keep the order of CUT and PROXIMAL.
    The open loops are joined in stitch() and relaxed together in hand().
    Test contact at 1, 34, 43, 57 and 70 if changing the grip.

All motion is stored as object transforms, shape keys and material keys.
One small procedurally cut die, packed on creation. No runtime dependencies.
"""
import math
from math import sin, cos, pi, radians, tau
import numpy as np
import bpy
from mathutils import Vector, Matrix
import base, shared, craft

PREFIX = 'PENCIL_'
SEED = 19730630
N_FACETS, STAVE_SAMPLES = 6, 22
KNIFE_PLANES = ((.075, .891), (.878, .872), (1.592, .923), (2.171, .935), (4.14,.914))
PAINT_CHIPS = ((.78, .107, 1.28), (1.68, .104, .84))
LACQUER = '#385E5A'
CEDAR = (.685, .393, .178)
PRESS_MARK = -.083  # bottom of the worn face relative to the keyed tip, mm
R_FLAT, LENGTH = 3.28, 149.6
ELEVATION = radians(48)
GRIP_KEYS = ( # frame, azimuth, barrel roll, finger flexion, thumb ease
    ( 1, -47.5, -2.4, -.35, .32),
    ( 9, -44.3, -1.8, -.22, .13),
    (15, -40.2, -0.5, -.07, .04),
    (21, -38.8, -1.0, -.10, .10),
    (29, -32.9,  0.0,  .04, .02),
    (34, -31.7,  0.6,  .00, .00),
    (43, -31.3,  2.4,  .02, .36),
    (49, -31.0,  5.4,  .11, .89),
    (57, -29.3,  6.2,  .52, 1.00),
    (65, -27.5,  4.8,  .93, .82),
    (70, -27.2,  4.1, 1.00, .76),
)
# The hand checks itself briefly before the decision to lift.
# Small pad compression comes a moment later than the wrist's change of speed.
PINCH = ((1,0.),(10,.12),(17,.39),(22,-.1),(28,-.06),(31,.13),
         (35,.67),(38,1.),(41,.45),(45,.045),(49,0.),(70,0.))
# Yaw about the loaded edge of the little finger, in degrees. Quiet at
# each of the eleven landmarks. No oscillation added after lift-off.
SETTLE = ((1,0.),(9,0.),(12,.076),(15,0.),(17,-.081),(21,0.),(25,-.078),
          (29,0.),(31,.092),(34,0.),(36,-.227),(39,.119),(41,-.049),
          (43,0.),(46,.039),(49,0.),(70,0.))
# Radius to the planted ulnar side of the hand.
PIVOT = 134.
AXIS = np.array([cos(ELEVATION), 0, sin(ELEVATION)])
RADIAL = np.array([-sin(ELEVATION), 0, cos(ELEVATION)])
FRONT = np.array([0., -1., 0.])
Z = np.array([0., 0., 1.])
# skin sampling ring counts and longitudinal subdivisions by digit
RES = {'Thumb':(164, 294), 'Index':(146, 262), 'Middle':(72, 152),
       'Ring':(48, 86), 'Little':(44, 78)}
NAIL_RES = 56
CUTICLE_RES = (8, 94)
HAIR_RES = (8, 5)
BUTTON_RES = 32
PALM_START = 75.
GRID_STEP = 1.12
SEAM_COUNT = 2
SLEEVE_RINGS, SLEEVE_RES = 86, 64
CLOTH_STITCHES = 86
DOWN = {'Index':((29, 46, 22), (55, 70, 24)), 'Thumb':((35, 47, 19),)}
FOLLICLES = 75


# Geometry and animation helpers
# ------------------------------
def norm(a):
    return a/np.maximum(1e-9, np.linalg.norm(a, axis=-1, keepdims=True))


def S(a, b, x):
    q = np.clip((x-a)/(b-a), 0, 1)
    return q*q*(3.-2.*q)


def G(x):
    return np.exp(-x*x)


def grid(n, m, loop=True, flip=False, cap=False):
    """n rings of m points, positive around the ring, then along axis."""
    x = np.arange(n*m, dtype=np.int32).reshape(n, m)
    a = x[:-1,:m if loop else m-1].ravel()
    b = np.roll(x, -1, axis=1)[:-1,:m if loop else m-1].ravel()
    f = np.stack((a, b, b+m, a+m), axis=1)
    if flip: f = f[:,::-1]
    f = f.tolist()
    if cap: f.extend([x[0,::-1].tolist(), x[-1].tolist()])
    return f


def add_obj(name, data=None, parent=None):
    ob = bpy.data.objects.new(PREFIX+name, data)
    bpy.data.collections['PENCIL'].objects.link(ob)
    if parent: ob.parent = parent
    if data is None: ob.empty_display_size = .005
    return ob


def attr(me, name, values):
    a = me.attributes.new(PREFIX+name, 'FLOAT_VECTOR', 'POINT')
    a.data.foreach_set('vector', np.asarray(values, dtype=np.float32).ravel())


def mesh(name, pts, faces, mat, parent=None, colors=None, aux=None, smooth=True):
    v = np.asarray(pts).reshape(-1, 3)
    me = bpy.data.meshes.new(PREFIX+name)
    me.from_pydata((v*.001).tolist(), [], faces)
    if smooth: me.polygons.foreach_set('use_smooth', np.ones(len(faces), bool))
    if colors is not None: attr(me, 'Tint', colors)
    if aux is not None: attr(me, 'Aux', aux)
    if isinstance(mat, list):
        for m in mat: me.materials.append(m)
    else: me.materials.append(mat)
    me.update()
    return add_obj(name, me, parent)


def shape(ob, name, points, keys):
    if ob.data.shape_keys is None:
        ob.shape_key_add(name='Basis')
        ob.data.shape_keys.name = ob.name+'_forms'
    sk = ob.shape_key_add(name=name, from_mix=False)
    sk.data.foreach_set('co', (np.asarray(points).ravel()*.001).astype(np.float32))
    sk.slider_min = -1
    sk.slider_max = 2
    for f, w in keys:
        sk.value = w
        sk.keyframe_insert(data_path='value', frame=f)
    ob.data.shape_keys.animation_data.action.name = ob.name+'_flex'
    return sk


def spline(ctrl, x):
    """Cubic Hermite, first column stores the station in mm."""
    c = np.asarray(ctrl, dtype=float)
    t, y = c[:,0], c[:,1:]
    dy = np.diff(y, axis=0)/np.diff(t)[:,None]
    m = np.vstack([dy[:1], (dy[1:]+dy[:-1])*.5, dy[-1:]])
    i = np.searchsorted(t[1:-1], x)
    h = (t[i+1]-t[i])[..., None]
    f = (x-t[i])[..., None]/h
    return y[i]+f*f*(3.-2.*f)*(y[i+1]-y[i])+h*f*(1.-f)*((1.-f)*m[i]-f*m[i+1])


# Materials and surface detail
# ----------------------------
def mat(name, col, rough, metal=0., sss=0., tint=False):
    m = bpy.data.materials.new(PREFIX+name)
    m.use_nodes = True
    p = craft.principled(m)
    if isinstance(col, str): col = shared._linear(col)[:3]
    p.inputs['Base Color'].default_value = (*col, 1)
    m.diffuse_color = (*col, 1)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    if sss:
        p.inputs['Subsurface Weight'].default_value = sss
        p.inputs['Subsurface Radius'].default_value = (1., .41, .24)
        p.inputs['Subsurface Scale'].default_value = .00159
        p.inputs['IOR'].default_value = 1.42
    if tint:
        a = m.node_tree.nodes.new('ShaderNodeAttribute')
        a.attribute_name = PREFIX+'Tint'
        m.node_tree.links.new(a.outputs['Vector'], p.inputs['Base Color'])
    return m


def texture(m, scale, amp, detail=3.5, rough_range=.20, grain=.28):
    """Pores/weave/fibres. Object coordinates for the pencil, rest
    coordinates attached to skin when its mesh bends."""
    t = m.node_tree
    p = craft.principled(m)
    def node(name): return t.nodes.new('ShaderNode'+name)
    def wire(a, b): t.links.new(a, b)
    rest = node('TexCoord').outputs['Object']
    if any(k in m.name for k in ('Dermis', 'Keratin', 'Twill', 'Shirting')):
        co = node('Attribute')
        co.attribute_name = PREFIX+'Aux'
        rest = co.outputs['Vector']
    mult = node('VectorMath')
    mult.operation = 'MULTIPLY'
    mult.inputs[1].default_value = scale
    wire(rest, mult.inputs[0])
    noise = node('TexNoise')
    noise.inputs['Scale'].default_value = 1
    noise.inputs['Detail'].default_value = detail
    wire(mult.outputs[0], noise.inputs['Vector'])
    f = noise.outputs['Fac']
    b = node('Bump')
    wire(f, b.inputs['Height'])
    b.inputs['Strength'].default_value = .43
    b.inputs['Distance'].default_value = amp*.001
    wire(b.outputs[0], p.inputs['Normal'])
    r = node('Math')
    r.operation = 'MULTIPLY_ADD'
    r.inputs[1].default_value = rough_range
    r.inputs[2].default_value = p.inputs['Roughness'].default_value-rough_range*.5
    wire(f, r.inputs[0])
    wire(r.outputs[0], p.inputs['Roughness'])
    c = node('Math')
    c.operation = 'MULTIPLY_ADD'
    c.inputs[1].default_value = grain
    c.inputs[2].default_value = 1-grain*.5
    wire(f, c.inputs[0])
    mix = node('MixRGB')
    mix.blend_type = 'MULTIPLY'
    mix.inputs[0].default_value = 1.
    col = p.inputs['Base Color']
    if col.is_linked: wire(col.links[0].from_socket, mix.inputs[1])
    else: mix.inputs[1].default_value = col.default_value
    wire(c.outputs[0], mix.inputs[2])
    wire(mix.outputs[0], col)


def friction_ridges(t, p, noise):
    # The ridges on a writing pad follow a loop, narrow on the flank.
    # Interpolate phase on the surface, then resolve the submillimetre
    # detail per shading point, in the fingers' own rest coordinates.
    a = t.nodes.new('ShaderNodeAttribute')
    a.attribute_name = PREFIX+'Pads'
    xyz = t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(a.outputs['Vector'], xyz.inputs[0])
    def combine(op, x, y=None, z=None):
        m = t.nodes.new('ShaderNodeMath')
        m.operation = op
        for j, arg in enumerate((x, y, z)):
            if arg is None: continue
            if isinstance(arg, float): m.inputs[j].default_value = arg
            else: t.links.new(arg, m.inputs[j])
        return m.outputs[0]
    x = combine('MULTIPLY_ADD', noise.outputs['Fac'], 3.1, xyz.outputs[0])
    v = combine('MULTIPLY', xyz.outputs[1], combine('SINE', x))
    b = t.nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value = .33
    b.inputs['Distance'].default_value = .000032
    t.links.new(v, b.inputs['Height'])
    normal = p.inputs['Normal']
    t.links.new(normal.links[0].from_socket, b.inputs['Normal'])
    t.links.new(b.outputs[0], normal)
    rough = p.inputs['Roughness']
    smoothed = combine('ADD', rough.links[0].from_socket, xyz.outputs[2])
    t.links.new(combine('MULTIPLY_ADD', v, -.066, smoothed), rough)


def pad_field(name, d, a, p):
    k = NAIL[name][-1]
    # Phase, amplitude and local change in roughness.
    tone = mottle(p)
    along = d-12.52-.96*np.cos(k)-1.02*np.sin(a+k)
    side = np.cos(a*.5-.046*np.sin(.42*d))*17.1
    side += .096*tone+.134*np.sin(.92*along+.35*side+k)
    phase = np.sqrt(.68*along**2+side**2+.39)*tau/(.434+.021*np.cos(k))
    mask = S(.74, .14, np.cos(a))*S(21., 14., d)*S(.52, 3., d)
    mask += S(.38, .74, abs(a))*S(1.46, .93, abs(a))*S(9., 2.8, d)*S(.52, 3., d)*.51
    wet = G((d-7.7)/7.1)*G((a-.46)/.81)
    change = -.053*wet+.067*G((d-25.5)/5.8)*G((a+.21)/.81)
    if name=='Index':
        change += .098*G((d-7.2)/5.)*G((a-1.1)/.55)
    if name=='Thumb':
        change += .091*G((d-32.)/5.9)*G((a-.24)/.76)
    change += tone*.095
    return np.stack([phase, mask, change], axis=-1)


def capillaries(m, skin=False):
    """Pressure pales the pads and nail beds. Let colour return a few
    frames after the last tight hold, as the thumb slips up the barrel."""
    t = m.node_tree
    p = craft.principled(m)
    gain = t.nodes.new('ShaderNodeValue')
    gain.label = 'Blood displaced'
    for f, v in ((1, .24), (11, .78), (17, .85), (22, .70), (32, .93),
                (38, 1.), (45, .86), (51, .39), (59, .05), (69, .17)):
        gain.outputs[0].default_value = v
        gain.outputs[0].keyframe_insert('default_value', frame=f)
    t.animation_data.action.name = m.name+'_pressure'
    a = t.nodes.new('ShaderNodeAttribute')
    a.attribute_name = PREFIX+'Pale'
    value = t.nodes.new('ShaderNodeMath')
    value.operation = 'MULTIPLY'
    t.links.new(a.outputs['Fac'], value.inputs[0])
    t.links.new(gain.outputs[0], value.inputs[1])
    add = t.nodes.new('ShaderNodeMixRGB')
    add.blend_type = 'ADD'
    t.links.new(value.outputs[0], add.inputs[0])
    add.inputs[2].default_value = (.076, .087, .056, 1) if skin else (.122, .134, .094, 1)
    color = p.inputs['Base Color']
    t.links.new(color.links[0].from_socket, add.inputs[1])
    t.links.new(add.outputs['Color'], color)
    if not skin: return
    # Small sulci in the surface above the deeper folds, in rest space.
    coord = next(n for n in t.nodes if n.type == 'ATTRIBUTE' and n.attribute_name == PREFIX+'Aux')
    pore = t.nodes.new('ShaderNodeTexVoronoi')
    pore.feature = 'DISTANCE_TO_EDGE'
    pore.inputs['Scale'].default_value = 1490.
    # The papillary pattern is broken by underlying folds, strongest
    # on the back. Warp it with the existing colour texture.
    warp = t.nodes.new('ShaderNodeVectorMath')
    warp.operation = 'MULTIPLY_ADD'
    noise = next(n for n in t.nodes if n.type == 'TEX_NOISE')
    t.links.new(noise.outputs['Color'], warp.inputs[0])
    warp.inputs[1].default_value = (.00043, .00047, .0004)
    t.links.new(coord.outputs['Vector'], warp.inputs[2])
    t.links.new(warp.outputs[0], pore.inputs['Vector'])
    arc = t.nodes.new('ShaderNodeMapRange')
    arc.interpolation_type = 'SMOOTHERSTEP'
    arc.inputs['From Max'].default_value = .151
    t.links.new(pore.outputs['Distance'], arc.inputs['Value'])
    b = t.nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value = .48
    b.inputs['Distance'].default_value = .000031
    t.links.new(arc.outputs[0], b.inputs['Height'])
    normal = p.inputs['Normal']
    t.links.new(normal.links[0].from_socket, b.inputs['Normal'])
    t.links.new(b.outputs[0], normal)
    friction_ridges(t, p, noise)
    # A little absorbed colour in the fine sulci is as important as
    # bump here. At the near side of the thumb they are out of focus.
    depth = t.nodes.new('ShaderNodeMath')
    depth.operation = 'MULTIPLY_ADD'
    t.links.new(arc.outputs[0],depth.inputs[0])
    depth.inputs[1].default_value = .133
    depth.inputs[2].default_value = .901
    tint = t.nodes.new('ShaderNodeMixRGB')
    tint.blend_type = 'MULTIPLY'
    a = t.nodes.new('ShaderNodeAttribute')
    a.attribute_name = PREFIX+'Sulci'
    t.links.new(a.outputs['Fac'],tint.inputs[0])
    t.links.new(color.links[0].from_socket,tint.inputs[1])
    t.links.new(depth.outputs[0],tint.inputs[2])
    t.links.new(tint.outputs[0],color)


def pallor(ob, mask):
    a = ob.data.attributes.new(PREFIX+'Pale', 'FLOAT', 'POINT')
    a.data.foreach_set('value', np.array(mask, dtype=np.float32).ravel())


def palette():
    skin = mat('Dermis', (.427, .231, .155), .475, sss=.332, tint=True)
    texture(skin, (1230, 1490, 1350), .123, 3.2, .48, .56)
    nail = mat('Keratin', (.528, .279, .238), .287, sss=.202, tint=True)
    texture(nail, (367, 2290, 910), .032, 2.6, .33, .342)
    polish(nail,'Surface')
    capillaries(skin, True)
    capillaries(nail)
    wood = mat('Cedar', (.63, .36, .18), .63, tint=True)
    texture(wood, (2360, 3150, 479), .075, 3, .41, 1.09)
    lead = mat('Graphite', (.09, .103, .121), .304, .68, tint=True)
    texture(lead, (3700, 4330, 1660), .012, 2.4, .18, .38)
    polish(lead)
    barrel = mat('Lacquer', LACQUER, .276, tint=True)
    texture(barrel, (1760, 1820, 275), .039, 2.4, .41, .52)
    craft.principled(barrel).inputs['Coat Weight'].default_value = .36
    craft.principled(barrel).inputs['Coat Roughness'].default_value = .246
    polish(barrel)
    grade_die(barrel)
    shirt = mat('Shirting', '#DBD4C2', .68)
    suit = mat('Twill', shared.TEST_RED, .71)
    for m in (shirt, suit):
        craft.principled(m).inputs['Sheen Weight'].default_value = .12
        texture(m, (2200, 2200, 1800), .10)
    return dict(hair=mat('Fine_hairs', '#583627', .54), placket=shirt,
                cord=mat('ButtonThread', '#D0B992', .63), seats=mat('Eyelet', '#53493B', .73),
                skin=skin, nail=nail, wood=wood, lead=lead, barrel=barrel,
                sleeve=suit, cuff=shirt, thread=mat('Topstitch', '#79172B', .75),
                button=mat('ShellButton', '#BFB59D', .30))


# Performance and pencil
# ----------------------
def poses():
    seen = add_obj('Check')
    shaft = add_obj('Roll', parent=seen)
    shaft.rotation_mode = 'QUATERNION'
    basis = Matrix((RADIAL, FRONT, AXIS)).transposed()
    previous = None
    assert len(base.PENCIL_KEYS) == len(GRIP_KEYS)
    for (f, u, v, h), (g, az, roll, flex, ease) in zip(base.PENCIL_KEYS, GRIP_KEYS):
        assert f == g, 'PENCIL needs matching pose frames in base and GRIP_KEYS'
        seen.location = base.sheet(u, v, h)
        seen.rotation_euler = (0, math.asin(h*1000/PIVOT), radians(az))
        seen.keyframe_insert('location', frame=f)
        seen.keyframe_insert('rotation_euler', frame=f)
        # At the neutral flat the basis is a half-turn. Keep consecutive
        # quaternions on one hemisphere even as the roll crosses zero.
        current = (basis@Matrix.Rotation(radians(roll), 3, 'Z')).to_quaternion()
        if previous is not None and previous.dot(current) < 0:
            current.negate()
        shaft.rotation_quaternion = current
        previous = current
        shaft.keyframe_insert('rotation_quaternion', frame=f)
    # Compensate the yaw at the wrist pivot. It is the graphite which
    # settles by a fraction of a millimetre. The hand never bobs in z.
    axis = seen.animation_data.action.fcurves.find('rotation_euler',index=2)
    for f, angle in SETTLE:
        phi = radians(angle)
        pivot = Matrix.Rotation(axis.evaluate(f),3,'Z')@Vector((.073,.013,0))
        seen.delta_location = pivot-Matrix.Rotation(phi,3,'Z')@pivot
        seen.delta_rotation_euler.z = phi
        seen.keyframe_insert('delta_location', frame=f)
        seen.keyframe_insert('delta_rotation_euler', index=2, frame=f)
    return seen, shaft


def polish(m, attribute='Aux'):
    """The finish is rubbed smooth where the fingers return to it."""
    t = m.node_tree
    p = craft.principled(m)
    a = t.nodes.new('ShaderNodeAttribute')
    a.attribute_name = PREFIX+attribute
    add = t.nodes.new('ShaderNodeMath')
    add.operation = 'ADD'
    inp = p.inputs['Roughness']
    t.links.new(inp.links[0].from_socket, add.inputs[0])
    t.links.new(a.outputs['Fac'], add.inputs[1])
    t.links.new(add.outputs[0], inp)


def grade_die(m):
    """A worn brass transfer, specified in millimetres along a single flat.
    The impression remains in the lacquer even where the foil has lifted.
    Only a hardness grade, no trade name. Pack the three scalar plates.
    """
    width, height = 1024, 160
    z, y = np.meshgrid((np.arange(width)+.5)*25.6/width-12.8,
                      (np.arange(height)+.5)*4./height-2.)
    die = np.zeros_like(z)
    def stroke(path, radius):
        for (x0,y0), (x1,y1) in zip(path, path[1:]):
            v, w = x1-x0, y1-y0
            u = np.clip(((z-x0)*v+(y-y0)*w)/(v*v+w*w),0.,1.)
            sd = np.hypot(z-x0-u*v,y-y0-u*w)-radius
            np.maximum(die, S(.038,-.026,sd), out=die)
    # Grade No. 2 and HB. The upper and lower bowls of B are unequal.
    stroke([(-3.88,.54),(-3.76,.8),(-3.48,.96),(-3.08,.96),(-2.81,.80),
            (-2.72,.51),(-2.78,.25),(-2.94,.03),(-3.84,-.8),(-3.88,-.96),
            (-2.68,-.96)],.135)
    stroke([(-1.73,.03),(-1.67,.03)],.156)
    for x in (-.6,.62,1.58):
        stroke([(x,.97),(x,-.97)],.148)
    stroke([(-.6,.045),(.62,.045)],.127)
    stroke([(1.58,.97),(2.41,.97),(2.64,.89),(2.79,.73),(2.81,.46),
            (2.74,.235),(2.57,.1),(2.36,.038),(1.58,.038)],.13)
    stroke([(2.36,.038),(2.67,-.051),(2.84,-.22),(2.88,-.51),
            (2.81,-.76),(2.66,-.90),(2.41,-.97),(1.58,-.97)],.135)
    for x0, x1 in ((-11.9,-5.4),(4.43,11.65)):
        stroke([(x0,-.13),(x1,-.13)],.064)
        stroke([(x0,.18),(x1,.18)],.039)
    # Rubbing over the flat removes foil in islands. Unequal drag at both
    # ends where the press lifted. Never use a noise field in screen space.
    rng = np.random.default_rng(SEED+172)
    def islands(n,h):
        lattice = rng.standard_normal((h+1,n+1))
        x, v = np.meshgrid(np.arange(width)*n/width, np.arange(height)*h/height)
        i, j = x.astype(int), v.astype(int)
        u, v = S(0.,1.,x-i), S(0.,1.,v-j)
        return ((1-u)*lattice[j,i]+u*lattice[j,i+1])*(1-v)+((1-u)*lattice[j+1,i]+u*lattice[j+1,i+1])*v
    wear = .50*islands(28,6)+.44*islands(85,22)+.39*islands(167,53)+.19*islands(477,122)
    wear += .39*G((y-.11*z-.29)/.19)+.27*G((z+7.6)/3.8)+.38*G((z-9.3)/1.83)
    gold = die*S(.48,.22,wear)
    plate = np.stack([gold,die,die*(1.-gold),np.ones_like(die)],axis=-1)
    image = bpy.data.images.new(PREFIX+'Hardness',width=width,height=height,alpha=False,is_data=True)
    image.colorspace_settings.name = 'Non-Color'
    image.pixels.foreach_set(plate.astype(np.float32).ravel())
    image.update()
    image.pack()
    t = m.node_tree
    p = craft.principled(m)
    def node(kind): return t.nodes.new('ShaderNode'+kind)
    wire = t.links.new
    a = node('Attribute')
    a.attribute_name = PREFIX+'Die'
    im = node('TexImage')
    im.image = image
    im.extension = 'CLIP'
    wire(a.outputs['Vector'], im.inputs['Vector'])
    chan = node('SeparateColor')
    wire(im.outputs[0], chan.inputs[0])
    def over(socket, mask, tint):
        mix = node('MixRGB')
        wire(mask, mix.inputs[0])
        wire(socket.links[0].from_socket, mix.inputs[1])
        mix.inputs[2].default_value = (*tint,1)
        wire(mix.outputs[0], socket)
    over(p.inputs['Base Color'],chan.outputs[2],(.032,.062,.048))
    over(p.inputs['Base Color'],chan.outputs[0],(.488,.314,.115))
    metal = node('Math')
    metal.operation = 'MULTIPLY'
    metal.inputs[1].default_value = .55
    wire(chan.outputs[0],metal.inputs[0])
    wire(metal.outputs[0],p.inputs['Metallic'])
    b = node('Bump')
    b.invert = True
    b.inputs['Strength'].default_value = .54
    b.inputs['Distance'].default_value = .000055
    wire(chan.outputs[1], b.inputs['Height'])
    wire(p.inputs['Normal'].links[0].from_socket,b.inputs['Normal'])
    wire(b.outputs[0],p.inputs['Normal'])
    wire(b.outputs[0],p.inputs['Coat Normal'])
    wire(p.inputs['Roughness'].links[0].from_socket,p.inputs['Coat Roughness'])


def pencil(shaft, m):
    """The pencil body is continuous through the wood, lacquer and lead.
    Tool marks run from the graphite joint to the varying cut height.
    Polar angle zero is the top flat, pi/3 faces the camera in S2."""
    n = N_FACETS*STAVE_SAMPLES
    a = np.arange(n)*tau/n
    c, s = np.cos(a), np.sin(a)
    d = (a+pi/6)%(pi/3)-pi/6
    r = R_FLAT/np.cos(d)
    rr = .352
    corner = pi/6-abs(d)
    offset = (R_FLAT-rr)/cos(pi/6)
    contact = pi/6-math.atan((R_FLAT-rr)*math.tan(pi/6)/R_FLAT)
    fillet = offset*np.cos(corner)+np.sqrt(np.maximum(0.,rr**2-(offset*np.sin(corner))**2))
    r = np.where(corner<contact,fillet,r)
    rng = np.random.default_rng(SEED)
    burr = rng.normal(0, 1, n)
    grain = (.026*np.sin(a*12)+.019*np.cos(a*23)+.034*burr)
    # Five little planes left by the knife. Their intersection with
    # the hexagonal barrel gives the scallops along the lacquer.
    def flat(angle, offset):
        return offset/np.maximum(.1, np.cos(a-angle))
    facet = np.minimum.reduce([np.ones(n)]+[flat(*plane) for plane in KNIFE_PLANES])
    ridge = 3.72+(r-.95)/(.185*facet)+.48*np.sin(3*a+.74)+.31*np.sin(7*a)+3.85*grain
    chips = sum(depth*G((a-angle)/width) for angle, width, depth in PAINT_CHIPS)
    ridge += chips
    join = 3.83+.18*np.sin(2*a+.25)+.21*np.cos(4*a)+grain*.93
    join -= .17*G((a-.94)/.22)
    rings, tints, mats, levels, rough = [], [], [], [], []
    wood = np.array(CEDAR)
    jade = np.array(shared._linear(LACQUER)[:3])
    carbon = np.array([.042, .061, .086])
    def ring(z, r, col, kind, wear=0., sm=True):
        rings.append(np.stack((r*c, r*s, np.broadcast_to(z, (n,))), axis=-1))
        tints.append(np.broadcast_to(col, (n, 3)))
        rough.append(np.repeat(np.broadcast_to(wear, (n,))[:,None], 3, axis=1))
        if len(rings) > 1:
            mats.extend([kind]*n)
            levels.extend([sm]*n)
    # Origin at the contact patch. Grind one broad flat on the lead.
    for z, w, k in ((PRESS_MARK, .176, 1.4), (-.027, .217, 1.26), (.074, .246, 1.1)):
        ring((z-w*c*cos(ELEVATION))/sin(ELEVATION), w*(1.+.42*grain), carbon*k, 0)
    ln = np.minimum.reduce([np.ones(n),flat(.42, .854),flat(1.29,.919)])
    # Planed just off axis with a dark facet under the polish.
    facet_lead = .96*G(((a-.51)/.462)**2)-.45*G(((a-1.26)/.33)**2)
    for h, w in ((.44, .316), (.58, .343), (.67,.357), (.74,.376), (.81, .39), (.86, .397),
                (.97, .419), (1.21, .46), (1.36, .49), (1.43, .502), (1.49, .51), (1.58, .535),
                (1.85, .58), (2.01,.607), (2.09,.623), (2.16,.637), (2.24,.652),
                (2.32,.664), (2.4,.682), (2.61, .731), (2.87, .777), (3.05, .8),
                (3.17, .827), (3.27,.85), (join, .936)):
        # One burnished cheek, caught during the roll. The end of
        # the long pass has a shallow step where the blade was lifted.
        wear = G((a-.47+.039*np.sin(h*2.4))/.34)*G((h-2.15)/2.42)
        cut = G(((a-.407)/.38)**2)*S(1.86,2.32,h)*S(2.96,2.37,h)
        skim = G(((a-1.014)/.16)**2)*S(.88,1.58,h)*S(1.93,1.61,h)
        facet_radius = w*ln*(1.+.093*grain)
        facet_radius -= .165*cut+.085*skim
        facet_radius -= .024*G((h-.81)/.08)*G((a-.345)/.22)
        z = h+(.008*np.sin(a*5.+h*.1)+.003*burr)*S(3.56, 3., h)
        graphite = carbon*(1.17+grain*1.58+facet_lead+wear*.71+.41*skim)[:,None]
        ring(z,facet_radius,graphite,0,-.082*wear-.047*skim)
    # Cut face, darkened at the core by graphite, undercut at the paint.
    # The two cedar halves meet in a faint lengthwise glue line.
    scallop = (1.-facet)*12.
    for t, colour in ((.002, .35), (.009, .57), (.024, .81), (.052, .917), (.09, .96),
                     (.18,.99),(.25,1.),(.32,1.),(.405,.98),(.45,1.),(.47,.98),(.538,1.),(.593,.99),(.64,1.),(.68,1.),(.805,.98),(.875,.99),(.91,.97),
                     (.959, .97), (.986, .82), (.997, .74)):
        z = join+(ridge-join)*t
        edge = .93+(.185*(z-3.8)+.09)*facet
        edge = edge*(1.-S(.62, 1, t))+(r-.08)*S(.62, 1, t)
        # Small flakes missing from the lip of the varnish.
        edge -= .045*chips*S(.7, .99, t)
        # Wider knife stop on the facing side, leaving a flat
        # slanted into the darker grain beneath it.
        shave = S(.54,.61,a)*S(1.24,1.145,a)*G((t-.52)/.47)
        edge -= .063*shave
        edge -= .051*G((t-.435-.11*s)/.042)*G((a-.55)/.46)
        edge += grain*.18
        glue = .46*G((np.sin(a-.64-.068*(1-t))*(1+t))/.071)
        # Fibres follow the stave axis. The knife cuts through them
        # obliquely, so the pattern doesn't radiate out of the lead.
        fibre = edge*(c*.45-s*.89)+.017*z
        grainline = np.sin(14.5*fibre+.73*np.sin(8.8*fibre)+.11*z)
        shade = 1.+grain*1.09+.056*np.sin(a*5)-.018*scallop-glue+.106*grainline
        shade += .137*shave-.17*S(1.21,1.31,a)*S(2.44,2.09,a)
        shade -= .19*G((fibre+.778-.019*z)/.071)*G((t-.54)/.36)
        shade += .12*G((fibre+.715-.019*z)/.093)*G((t-.63)/.35)
        shade -= .14*G((fibre+.28+.011*z)/.092)*G((t-.57)/.31)
        shade -= .10*G((fibre+1.26)/.13)*S(.12,.56,t)
        shade -= .062*G((t-.465-.128*c-.023*np.sin(5*a))/.022)
        edge -= .037*G((t-.465-.128*c-.023*np.sin(5*a))/.038)
        # Flecks left by the graphite-soiled blade, traces of the
        # previous cut along the lip and one short scored fibre.
        shade -= .37*G((t-.047+.016*np.sin(23*a))/.069)*G((a-.49)/.38)
        shade -= .59*G((a-.986-.087*t)/.044)*G((t-.278)/.21)
        shade -= .27*G((t-.44-.056*np.cos(4*a))/.032)*G((a-.52)/.22)
        shade += .14*G((t-.465-.056*np.cos(4*a))/.041)*G((a-.52)/.25)
        shade -= .34*G((a-1.51)/.035)*G((t-.85)/.214)
        edge -= .046*G((a-1.52)/.054)*G((t-.82)/.21)
        shade -= .178*G((a-1.33)/.13)*G((t-.73)/.14)
        # Fibres torn across the blade and a graphite drag on the
        # pale bevel, interrupted by a second, much shallower shaving.
        cut = G((t-.71+.18*c-.047*np.sin(5*a))/.048)*G((a-.42)/.72)
        drag = G((t-.11+.06*burr)/.17)*G((a-1.21+.71*t)/.36)
        drag += .78*G((t-.26+.05*burr)/.11)*G((a-.37-.86*t)/.108)
        edge -= .065*cut+.03*drag
        shade -= .17*cut+.17*G((a-1.72)/.29)*G((t-.45)/.56)
        # Fibres torn from the upper cheek at the end of a short cut.
        # One broad, fresher plane catches the lamp and a darker pass
        # underneath meets it along an uneven, slightly raised burr.
        plane = S(.39,.51,a)*S(1.33,1.23,a)
        layer = t-.546-.116*(a-1.03)-.019*np.sin(8.21*a)-.012*burr
        score = G(layer/.044)*G((a-.89)/.41)
        raised = G((layer+.062)/.046)*G((a-.92)/.24)
        edge += .045*raised-.086*score
        shade += .103*plane*S(.94,.47,t)-.116*S(1.22,1.39,a)*S(2.3,1.99,a)
        shade -= .344*score-.18*raised
        splint = G((a-1.166+.272*(t-.79))/.058)*G((t-.78)/.135)
        edge += .092*splint
        shade += .29*splint
        shade -= .43*G((a-1.226+.244*(t-.79))/.044)*G((t-.78)/.139)
        # Thin fibres planed partly free along the face of the cut.
        # Each lifts to one end. The torn side leaves a dark groove.
        for angle, start, length, slope, amount in (
                (.832,.405,.162,-.153,.91), (.301,.731,.206,.083,.66),
                (1.211,.225,.126,-.093,.60), (.712,.864,.104,-.194,.72)):
            along = (t-start)/length
            strand = a-angle-slope*(t-start)+.013*np.sin(14.3*t+angle)
            lift = G(along)*(.83+.33*along)*(.9+grain*1.6)
            filament = G(strand/.043)*lift*amount
            valley = G((strand-.059)/.039)*lift*amount
            edge += .066*filament-.041*valley
            shade += .46*filament-.57*valley
        # Older shaving at the base of the paint. A thin stripe of
        # primer caught between fresh wood and the torn coating.
        remnant = S(.82,.925,t)*G((a-1.35)/.352)
        shade -= .29*remnant
        shade += .29*G((t-.986)/.019)*G((a-.716)/.32)
        col = wood*colour*np.clip(shade,.18,1.58)[:,None]
        # A little soft lead transported by the knife into the porous
        # end grain. Cluster it near the core, leave the long face clear.
        for aa, tt, w, length, amount in (
            (.208,.023,.14,.021,.71),(.76,.055,.057,.019,.69),
            (.625,.088,.052,.038,.57),(1.468,.09,.083,.034,.72),
            (1.615,.051,.058,.037,.79),(1.815,.17,.052,.061,.50),
            (1.25,.251,.057,.037,.49),(.46,.315,.039,.041,.42)):
            drag += amount*G((a-aa)/w)*G((t-tt)/length)
        dust = S(.162,.013,t)*G((a-1.48)/.59)
        fleck = G((t-.157+.073*np.sin(a*6.51))/.023)*G((a-.83)/.12)
        col += (carbon*1.1-col)*np.clip(.59*drag+.47*dust+.65*fleck,0.,1.)[:,None]
        ring(z, edge, col, 1)
    ring(ridge+.027, r-.06, jade*.59, 2)
    ring(ridge+.13, r-.012, jade*.93, 2)
    # Local bruises from a clip and two grazing cuts around the ridge,
    # three older nicks through the paint and a long worn arris. Wear
    # affects both layers of the varnish and hollows the actual wood.
    def varnish(z):
        boundary = pi/6-abs(d)
        bright = G(boundary/.073)
        wear = .58+.19*np.sin(2.1*z+4*a)+.14*np.cos(.64*z-a*15)+1.16*grain
        band = G((z-42+3*c)/20.)+.61*G((z-79)/10.)*G((a-.44)/1.1)
        dent = np.zeros_like(a)
        peel = np.zeros_like(a)
        for station, angle, length, width, lean, depth in (
            (20.19,.574,.92,.107,-.039,.115),
            (18.93,1.228,.61,.082,.067,.074),
            (55.85,.54,1.37,.095,-.051,.126),
            (61.82,1.385,.67,.176,.16,.137),
            (66.43,.207,1.02,.154,.085,.090),
            (71.6,.578,1.94,.102,-.021,.083),
            (92.48,1.49,1.13,.139,.09,.18),
            (101.86,.327,2.54,.081,-.016,.121)):
            u = (z-station+.19*np.sin(20*a)+1.49*grain)/length
            v = (a-angle-lean*u+.29*grain)/width
            q = u*u+v*v
            falloff = np.exp(-q)
            dent += depth*(falloff-.087*G((q-2.24)/.76))
            peel += S(1.7,.22,q)*(.59+.54*wear)
        worn = G((a-.508+.021*np.sin(.58*z))/.063)*G((z-69)/19.8)*wear
        tooth = G((a-1.038-.019*(z-61))/.034)*G((z-60)/4.72)
        graze = G((a-.87-.008*(z-99))/.044)*G((z-100)/6.2)*wear
        worn += tooth*.54+graze*.64
        tint = jade*(1.-.106*band+.066*np.sin(9*a+z*.44)+grain*1.89)[:,None]
        tint += (wood*.69-jade)*np.clip(.14*bright*wear+.32*worn+peel,0.,1.)[:,None]
        # Two fine blade scratches alongside the chip at the grip.
        drag = G((a-.76+.038*(z-21.2))/.038)*G((z-21.27)/2.17)
        drag += .68*G((a-.88+.021*(z-20.8))/.029)*G((z-20.9)/1.43)
        tint += (wood*.61-jade)*(.58*drag*(.55+.66*wear))[:,None]
        # A very shallow crown in the paint breaks the reflection of the
        # opal task lamp. The corner itself is cut to a circular fillet.
        crown = (.023*np.cos(6*d)+.007*np.cos(12*d+.2*z)+.0022*np.cos(21*d+.065*z))*S(0.,.22,boundary)
        scuff = (.138*bright+.097)*wear+.22*peel+.124*worn+.26*drag
        # The reflection broadens over the slightly abraded lacquer
        # beyond the grip. Keep the glossy patch on the rolled edge.
        satin = G((a-1.03+.026*np.sin(.57*z))/.348)*G((z-73.)/24.)
        scuff += .069*satin*(.68+.65*wear)
        rad = r+(crown-.042*worn-.013*bright*wear)*S(ridge+.16,ridge+1.1,z)-dent-.044*drag
        # The clip has rubbed across the upper flat, dulling the varnish
        # over two patches. The rolled edge still catches the rack light.
        across = np.arctan2(s,c)
        track = G((across+.094)/.552)*S(.58,.45,abs(across))
        bite = G((z-103.7+3.72*across+.25*burr)/2.81)
        graze = G((z-112.65-1.16*across+.22*burr)/1.18)
        haze = G((z-107.+6.4*across)/19.2)
        dust = track*(.64+.46*wear)
        dull = G((z-97.62+4.58*across+.26*burr)/2.69)
        scuff += dust*(.376*bite+.245*graze+.090*haze+.19*dull)
        rad -= dust*(.069*bite+.04*graze)
        tint += (wood*.52-jade)*(.077*dust*(bite+graze))[:,None]
        ring(z, rad, tint, 2, scuff-.109*band-.022)
    for t in np.linspace(0, 1, 19):
        varnish((ridge+.21)*(1-t)+24.5*t)
    for z in (26,34,39,48,51,53,54,55,55.5,56,56.5,57,58,59,60.4,61.1,61.6,62.,62.5,63,64,
              65,65.5,66,66.5,67,67.8,69,70,71,71.5,72,72.6,73.2,74,75,76,77,78,80,82,84,
              86,88,89,90.5,91.3,91.8,92.3,92.8,93.3,94,95,97,99,100.5,101.5,102,103,104,
              105,106,107.5,109,110.5,111.6,112.5,113.,114.1,116.,118,133,LENGTH-.72):
        varnish(z)
    ring(LENGTH-.22, r-.13, jade*.91, 2)
    ring(LENGTH-.06, r-.36, jade*1.10, 2)
    ring(LENGTH, r-.56, wood*.63, 1)
    ring(LENGTH+.016, .99, wood*.92, 1)
    ring(LENGTH+.018, .92, carbon*.81, 0)
    ob = mesh('Cedar_HB', rings, grid(len(rings), n, cap=True),
            [m['lead'], m['wood'], m['barrel']], shaft, tints, rough)
    verts = np.asarray(rings)
    lateral = (.8660254*verts[:,:,0]-.5*verts[:,:,1])
    front = (verts[:,:,0]*.5+verts[:,:,1]*.8660254)
    u = .50+(verts[:,:,2]-81.65)/25.6
    v = .50+(lateral+.03*(u-.5)+.058)/4.
    u += 4.*S(2.04,.33,front)
    # Use the face projection only on the front flat. Side and back
    # samples lie outside the clipped die.
    attr(ob.data,'Die',np.stack((u,v,np.zeros_like(u)),axis=-1))
    ob.data.polygons.foreach_set('material_index', np.array(mats+[0, 0], dtype=np.int32))
    ob.data.polygons.foreach_set('use_smooth', np.array(levels+[False, False], dtype=bool))
    return ob


# Finger sections, joints and nails
# ---------------------------------
# Along each digit, from distal pad to metacarpal. Each row is distance,
# centre x/y/z, half breadth, dorsal depth and volar depth. The hand rests
# on its outer edge, so the fan of knuckles is almost upright.
LANDMARKS = {
'Thumb':[
(0, 17.3, -10.6, 29.8, .11, .10, .12),
(.4, 17.7, -10.75, 29.9, 3.3, 2.35, 3.2),
(1.6, 18.8, -11.2, 30.1, 6.02, 4.6, 5.9),
(3.5, 20.6, -11.8, 30.6, 8.21, 6.15, 7.55),
(6.8, 23.6, -12.8, 31.6, 9.93, 7.1, 9.32),
(11, 27.6, -14.05, 32.7, 10.94, 7.52, 10.94),
(16, 32.3, -15.6, 33.7, 11.2, 7.72, 11.70),
(20, 36.1, -16.75, 34.4, 10.96, 8.1, 11.4),
(25, 40.8, -18.04, 35.17, 10.62, 8.84, 10.77),
(29.7, 45.35, -19.02, 36.3, 11.06, 9.73, 10.44),
(34, 49.7, -19.61, 37.25, 11.23, 10.14, 10.65),
(42, 57.55, -20.0, 38.1, 10.71, 9.99, 11.86),
(53, 68.4, -20.7, 39.65, 11.56, 11.1, 13.41),
(61, 76.25, -21.4, 40.31, 13.6, 13.73, 15),
(70, 85.25, -20.6, 40.05, 16.85, 15.1, 17),
(86, 100.4, -15.95, 39.45, 21.5, 16.7, 19.8),
(104, 117.20, -10.3, 39.3, 21., 15.2, 20.15),
(121, 132.6, -4, 39.08, 15, 11, 17),
(130, 141., -2, 39., 5, 4, 6)],
'Index':[
(0, 8.8, 1.75, 21.9, .12, .08, .07),
(.45, 9.03, 1.97, 22.24, 2.83, 2.21, 3.15),
(1.5, 9.59, 2.46, 22.99, 5.34, 4.21, 5.53),
(3.46, 10.68, 3.28, 24.4, 7.14, 5.52, 7.31),
(7, 12.6, 4.8, 26.97, 8.39, 6.04, 8.95),
(11.66, 15.00, 6.63, 30.57, 8.96, 6.47, 9.55),
(16, 17.36, 8.1, 33.9, 8.67, 6.78, 9.15),
(20.1, 19.67, 9.35, 37.09, 8.05, 7.08, 8.06),
(24.0, 22.00, 10.42, 40.02, 8.48, 7.83, 8.42),
(27.22, 24.16, 11.35, 42.30, 8.77, 8.45, 8.78),
(31, 26.86, 12.19, 44.81, 8.56, 8.34, 8.51),
(39, 32.88, 13.48, 49.78, 8.47, 8.22, 9.67),
(45, 37.39, 13.64, 53.84, 9.10, 9.09, 10.03),
(50, 41.44, 13.32, 56.68, 9.92, 10.15, 10.37),
(54, 45.09, 12.84, 58.07, 10.13, 10.62, 10.70),
(59, 49.99, 11.95, 58.94, 9.66, 10.13, 10.56),
(65, 55.92, 10.97, 59.38, 9.38, 9.81, 10.40),
(75, 65.7, 10.3, 60.66, 10.04, 10.34, 11.17),
(85, 75.6, 12.83, 61.78, 10.9, 11.34, 12.9),
(93, 83.47, 11.86, 62.2, 12.94, 12.8, 14.26),
(103, 93.2, 10.24, 60., 13.27, 11.3, 14.52),
(118, 107.44, 7.65, 55.33, 11.7, 9.3, 12.1),
(128, 117.02, 6.09, 52.76, 5., 4., 6.)],
'Middle':[
(0, 29.25, -5.8, 12.0, .12, .12, .08),
(.41, 29.21, -5.4, 12.06, 2.74, 2.1, 3.2),
(1.62, 29.15, -4.2, 12.19, 5.1, 4.15, 5.78),
(4., 29.1, -1.9, 12.52, 7.2, 5.62, 7.9),
(8.4, 29.27, 2.45, 13.28, 8.3, 6.41, 9.65),
(13., 29.9, 6.95, 14.13, 8.97, 6.66, 10.12),
(19., 31.34, 12.6, 15.26, 8.4, 7.3, 8.8),
(25., 34.6, 17.15, 17.38, 8.67, 8.51, 8.53),
(30, 38.2, 20.10, 19.35, 8.84, 8.44, 9.52),
(40, 46., 24.64, 23.5, 8.79, 8.55, 9.9),
(48, 52.2, 28.6, 27.94, 9.3, 9.91, 9.62),
(54, 56.9, 29.1, 31.31, 10.6, 10.64, 10.64),
(61, 62.7, 29.2, 35.07, 9.85, 10.01, 10.28),
(72, 72.0, 30., 40.42, 10.7, 10.62, 11.34),
(89, 87.6, 24.7, 46.44, 12.4, 11.84, 13.18),
(99, 97.3, 22.6, 47.36, 13., 12.6, 13.1),
(120, 117.8, 17.5, 46, 9., 9., 9.)],
'Ring':[
(0, 64.6, -11.0, 20., .15, .14, .1),
(.7, 63.96, -10.8, 19.8, 3.45, 2.6, 3.66),
(3, 61.9, -10.2, 19.01, 6.4, 4.85, 6.8),
(8, 57.52, -8.3, 17.6, 7.84, 6.24, 8.99),
(14, 52.57, -5.44, 15.87, 8.25, 6.51, 9.15),
(19, 48.81, -2.3, 14.22, 8.1, 6.91, 7.99),
(25, 45.72, 2.47, 12.7, 8.42, 7.93, 8.54),
(32, 45.46, 9.31, 12.83, 8.19, 7.93, 8.63),
(43, 51.85, 17.63, 14.9, 8.51, 8.88, 9.38),
(49, 56.7, 20.49, 16.75, 9.5, 9.72, 9.99),
(57, 64.1, 22.7, 18.69, 9.37, 9.61, 9.7),
(73, 79.2, 24.9, 23.3, 9.98, 10.21, 10.8),
(86, 91.48, 24.41, 27.5, 11.56, 10.99, 12.26),
(107, 110.93, 18.04, 31.26, 10.2, 8., 10.)],
'Little':[
(0, 84.65, -12.7, 15.52, .15, .12, .1),
(1, 83.7, -12.6, 15.1, 3.6, 2.85, 4.1),
(3, 81.87, -12.32, 14.3, 5.54, 4.37, 5.78),
(7, 78.28, -11.26, 12.89, 6.65, 5.2, 7.35),
(12, 73.93, -9.47, 11.31, 6.93, 5.6, 7.92),
(18, 68.87, -6.57, 10.27, 6.75, 6.13, 6.78),
(22, 65.95, -3.71, 9.9, 7.02, 6.91, 7.26),
(28, 63.65, 1.71, 8.86, 6.99, 6.69, 7.4),
(37, 66.94, 9.96, 7.8, 7.42, 7.84, 7.58),
(42, 70.86, 13.02, 7.4, 7.95, 8.26, 8.26),
(52, 80.58, 14.88, 8.84, 8.5, 8.43, 8.66),
(68, 96.16, 17.5, 11.31, 9.9, 9.55, 10.12),
(83, 110.46, 14.59, 15.37, 8.7, 8.51, 9.25)],
}
# Approximate dorsal directions, before projection into the moving cross section.
DORSAL = {
'Thumb':[(0, -.34, -.88, .46), (21, -.2, -.84, .56), (43, 0, -.88, .51), (80, .1, -1, .3), (130, .2, -1, 0)],
'Index':[(0, -.85, -.12, .55), (21, -.8, -.11, .6), (46, -.52, .19, .85), (64, -.06, .25, 1), (128, 0, .43, 1)],
'Middle':[(0, -.81, .24, -.35), (28, -.89, .79, -.12), (55, -.4, 1, .5), (120, .23, .72, .45)],
'Ring':[(0, -.34, -.74, -.54), (20, -.83, -.46, -.44), (30, -1, 0, -.38), (47, -.43, 1, -.62), (112, 0, 1, .02)],
'Little':[(0, -.35, -.54, -.76), (19, -.75, -.46, -.66), (30, -1, .18, -.71), (45, -.23, .77, -1), (86, 0, 1, -.23)],
}
# Nail start/end distances, half span on the dorsum in radians, colour phase.
NAIL = {'Thumb':(3.61, 19.33, .634, .76), 'Index':(2.90, 15.92, .685, 2.4),
      'Middle':(2.76, 15.18, .75, 3.14), 'Ring':(2.83, 14.85, .74, 4.6), 'Little':(2.53, 12.68, .71, 5.3)}
JOINTS = {'Thumb':(30.45, 62.5), 'Index':(25.07, 52.2, 94.5), 'Middle':(25.7, 54.4, 95.9),
        'Ring':(26., 49.2, 85.3), 'Little':(22.48, 41., 69.6)}


def nail_plan(name, q):
    a, b, w, k = NAIL[name]
    free = a+1.8*abs(q)**2.44+.53*q*np.sin(k)+.14*np.cos(4*q+k)+.074*np.sin(12*q-k)+(.17 if name == "Thumb" else .018)*G((q+.34)/.067)
    root = b-4.48*abs(q)**2.28+.86*q*np.cos(k)+.08*np.sin(q*8+k)
    root -= .35*G((q-.56)/.18)*np.cos(2*k)
    if name == 'Thumb':
        free += .49*q+.09*np.sin(q*22)+.28*G((q-.52)/.113)
        root -= .43*G((q+.54)/.32)
        free += .42*q*q-.19*G((q-.19)/.35)
    if name == 'Index':
        free += .56*q*q+.29*G((q-.61)/.25)
    return free, root


def span_factor(d):
    return 1.-.035*np.cos((d-4)*.46)-.027*(d-9)/9.


def bed(name, d, a):
    _, end, span, k = NAIL[name]
    q = (a-.029*np.cos(k)-.007*(d-8))/(span*span_factor(d))
    first, last = nail_plan(name, q)
    x = (abs(q)-1)*span*10.
    y = np.maximum(first-d, d-last)
    r = 1.46 if name in ('Thumb', 'Index') else .87
    x += r
    y += r
    dist = np.sqrt(np.maximum(x, 0)**2+np.maximum(y, 0)**2)+np.minimum(np.maximum(x, y), 0)-r
    return dist, d-first, last-d, q


def cradle(name, d, centre):
    if name == 'Middle':
        centre += (1.-S(13., 34., d))[..., None]*np.array([-2.65, -1.15, 1.36])
        centre += G((d-42.)/19.)[..., None]*np.array([-.64, .62, 1.27])
    elif name == 'Ring':
        centre += G((d-29.)/11.)[..., None]*np.array([1.71, -.84, -1.38])
        centre += G((d-49.)/15.)[..., None]*np.array([0., -.67, -1.63])
        centre += G((d-4.)/10.)[..., None]*np.array([-1.78, -.36, .82])
    elif name == 'Little':
        centre += G((d-19.)/14.)[..., None]*np.array([1.97, -.55, -.77])
    return centre


def neighbours(name, points):
    # Share pressure over a flat between two adjoining fingers. Signed
    # distance to the curved bone axis is softly interpolated, so the
    # pressed outline remains smooth through a joint.
    adj = {'Middle':('Ring',), 'Ring':('Middle', 'Little'), 'Little':('Ring',)}
    if name not in adj: return points
    p = points.reshape(-1, 3)
    def axis(n):
        d = np.arange(6.5, CUT[n]+11, 2.25)
        v = spline(LANDMARKS[n], d)
        centres = cradle(n, d, v[:,:3])
        delta = p[:,None,:]-centres[None,:,:]
        r2 = np.einsum('ijk,ijk->ij', delta, delta)
        w = np.exp(-.084*(r2-r2.min(axis=1, keepdims=True)))
        w = w/w.sum(axis=1, keepdims=True)
        nvec = p-w@centres
        return np.linalg.norm(nvec, axis=1)-w@v[:,3], norm(nvec)
    a, u = axis(name)
    for other in adj[name]:
        b, v = axis(other)
        over = .36*np.logaddexp(0, (a-b+.33)/.36)
        move = .55*over*S(79, 67, p[:,0])
        p = p+move[:,None]*norm(v-u)
    return p.reshape(points.shape)


def section(name, d, a):
    """Return the uncompressed finger section and its local normal."""
    ctrl = LANDMARKS[name]
    vals = spline(ctrl, d)
    centre = vals[...,:3]
    breadth, back, pulp = [vals[..., i] for i in (3, 4, 5)]
    t = norm(spline(ctrl, np.minimum(ctrl[-1][0], d+7))[...,:3]-spline(ctrl, np.maximum(0, d-7))[...,:3])
    w = norm(np.cross(t, spline(DORSAL[name], d)))
    dorsal = np.cross(w, t)
    dc = np.cos(a)
    ws = np.sin(a)
    # Fingertip slightly square around a flatter dorsal plate.
    power = .84+.14*S(19, 44, d)
    c = np.sign(dc)*abs(dc)**power
    s = np.sign(ws)*abs(ws)**(.895+.10*S(14, 34, d))
    thick = np.where(dc > 0, back, pulp)
    off = w*(breadth*s)[..., None]+dorsal*(thick*c)[..., None]
    n = norm(w*ws[..., None]+dorsal*dc[..., None])
    # Opposition. The index and thumb flatten into the shaft, which
    # rides just above the middle nail, on the side of the last joint.
    if name == 'Thumb':
        centre[..., 1] += 1.17*(1-S(15, 40, d))
    centre = cradle(name, d, centre)
    return centre+off, n


def flexion(name, d, a):
    # Fine transverse folds change width and branch towards the sides.
    # Keep the deeper flexor creases separate on the palm-facing half.
    crease = np.zeros_like(a)
    red = np.zeros_like(a)
    phase = NAIL[name][-1]
    for i, j in enumerate(JOINTS[name][:2]):
        k = i*2.41+phase
        wide = 1.04 if name == 'Thumb' else .89
        v = (d-j)/wide
        u = v+.73*np.sin(2*a+k*.43)+.21*np.sin(6*a+k)+.08*np.sin(13*a+.35*d)
        dome = np.cos(a)
        lower = S(-.05, -.77, dome)
        volar = G((u-.67)/.665)+.54*G((u+1.67+.75*np.sin(a*4))/.59)
        crease += lower*.49*(volar-.24*G(u/3.6))
        # Paired heads of the joint either side of the extensor tendon.
        lobe = G((a-.76)/.55)+G((a+.72)/.48)
        bone = .45 if name == 'Thumb' else .65
        crease -= bone*lobe*G((v-.9)/4.5)
        red += .67*G(u/5.4)+.30*lower*volar
        for b, amp, weight, half, side in (
            (-5.1, .085, .23, .67, -.25), (-3.94, .13, .37, .71, .07),
            (-2.55, .155, .36, .52, .34), (-1.42, .23, .41, .84, -.23),
            (.17, .20, .33, .95, .13), (1.56, .175, .34, .92, -.18),
            (2.34, .24, .41, .76, .48), (3.47, .095, .36, .69, -.36),
            (5.09, .11, .33, .52, .29)):
            ar = a-side-.19*np.sin(k+b)
            mask = G((ar/half)**2)*(.69+.28*np.sin(7*a+.93*b+k))
            fold = u-b-.69*np.sin(2.6*a+.7*b+k)-.48*ar*np.sin(b+k)-.08*np.sin(15*a+b+2*k)
            l = G(fold/weight)-.42*G((fold-.44)/.65)
            if name == 'Thumb':
                mask *= 1.-.30*G((a-.31)/.49)
            crease += amp*mask*l
            red += mask*l*.34
        # An oblique fold joining two transverse ones under compression.
        fork = G((u-2.7*a-2.45*np.sin(k))/.34)*G((a-.35)/.54)
        crease += (.099 if name == 'Thumb' else .14)*fork
        red += .52*fork
    if name in ('Thumb', 'Index'):
        # Softer on the volar side. Gather skin across the dorsal hood
        # instead, especially along the outside of the distal crease.
        crease *= .84+.54*S(-.34, .62, np.cos(a))
    return crease, red


def compress(pts):
    """Yield to the hard barrel. Keep a slight interference around the
    pressure patch to allow for rolling and soft tissue between flats."""
    p = pts.copy()
    d = np.sum(p*AXIS, axis=-1)
    q = p-d[..., None]*AXIS
    a = np.arctan2(-q[..., 1], np.sum(q*RADIAL, axis=-1))
    r = np.linalg.norm(q, axis=-1)
    f = (a+pi/6)%(pi/3)-pi/6
    target = (R_FLAT-.19)/np.cos(f)
    force = np.maximum(target-r, 0)
    p += norm(q)*(force+.12*G((r-target)/.66))[..., None]
    # Broad flat patches on heel and little finger.
    z = p[..., 2]
    p[..., 2] = .004+np.logaddexp(0., (z-.004)*2.12)/2.12
    return p, force


def mottle(p):
    # Multi-scale variation for warmer knuckles and cooler extensor skin.
    x, y, z = np.moveaxis(p, -1, 0)
    return (.43*np.sin(.67*x+.33*z+.87*np.sin(.71*y))+
            .31*np.cos(.54*y-.62*z+1.77*np.cos(.45*x))+
            .17*np.sin(2.12*y+2.5*np.cos(1.5*x)-.8*z)+
            .16*np.sin(1.34*z+.75*x-2.65*np.cos(.74*y)))


def dorsal_skin(name, d, a, h, wobble):
    """Short folds over moving joints and scattered follicle dimples.
    Root them in rest space to keep the marks stuck to the finger."""
    rng = np.random.default_rng(SEED+(21 if name=='Thumb' else 22))
    colour = np.zeros((*d.shape,3))
    # Creases split and run out into finer lines beside the tendon.
    for joint in JOINTS[name][:2]:
        if joint > CUT[name]: continue
        for i in range(16):
            mid = rng.uniform(-.97,.85) if name == 'Thumb' else rng.uniform(-.22,1.46)
            branch = rng.uniform(-4.,4.)
            u = a-mid
            v = d-joint-rng.uniform(-7.7,6.7)
            v -= branch*u+.21*np.sin(6.7*u+mid*4.)+.14*wobble
            x = rng.uniform(.14,.36)
            y = rng.uniform(.19,.42)
            interrupted = G(u/x)*(.76+.24*np.sin(u*16.+joint*3))
            line = G(v/y)*interrupted
            rim = G((v-.45)/.49)*interrupted
            h += .105*line-.067*rim
            colour -= (line-.56*rim)[...,None]*np.array([.082,.066,.044])
    # Concentrate the small marks on the back and sides of the phalanges.
    thumb = name=='Thumb'
    for i in range(FOLLICLES):
        root = rng.uniform(21 if thumb else 18, CUT[name]-5.)
        angle = rng.uniform(-.96,.71) if thumb else rng.uniform(-.45,1.24)
        s = rng.uniform(.18,.46)
        v = d-root+.115*wobble
        u = (a-angle)*9.69+v*rng.uniform(-.68,.68)
        spot = G(u/(s*.85))*G(v/s)
        h += .031*spot
        pigment = rng.uniform(.034,.11)
        colour -= (pigment*spot)[...,None]*np.array([1.,.72,.48])
    if name == 'Index':
        # Old diagonal nick closing across a crease, slightly raised
        # epithelium with a paler centre. Taper each end into the skin.
        u = (a-.744)*8.7
        v = d-23.08-.76*u-.154*np.sin(1.51*u)+.086*wobble
        mask = S(2.31,1.02,abs(u))*(.86+.19*np.sin(u*4.))
        core = G(v/.318)*mask
        shoulder = G((v+.46)/.52)*mask
        h -= .125*core-.072*shoulder
        colour += core[...,None]*np.array([.183,.172,.096])
        colour -= shoulder[...,None]*np.array([.078,.070,.042])
    return colour


def skin_form(name, d, a):
    p, n = section(name, d, a)
    h, flush = flexion(name, d, a)
    wobble = mottle(p)
    k = NAIL[name][-1]
    # A tendon just off the centre line and thin tissue either side.
    ten = a-.19*np.cos(.085*d+k)
    pull = G(ten/.26)-.42*G((abs(ten)-.41)/.17)
    h -= pull*(.22+.19*G((d-40)/13))*S(14, 27, d)
    if name == 'Thumb':
        h -= .172*G((a+.42)/.41)*G((d-32.)/4.34)
        # Diagonal short folds on the loose skin beyond the nail.
        for u, slope, v, amp in ((21.5, 3.54, -.64, .102), (22.78, 2.26, -.54, .08),
                                  (24.66, .98, -.21, .108), (36.12, -4.78, -.19, .064)):
            cut = d-u-slope*(a-v)+.25*np.sin(7*a+u)-.14*wobble
            line = (G(cut/.36)-.44*G((cut-.59)/.77))*G((a-v)/.28)
            h += amp*line
            flush += .37*line
    if name == 'Index':
        # The flexed proximal joint stretches over the two condyles.
        # Short asymmetric fan on the camera side of the extensor.
        # A little pulp distal to the joint rests against the support.
        h -= .298*G((d-33.8)/7.41)*G((a-2.49)/.52)
        h -= .35*G((d-52.9)/4.4)*G((a-1.05)/.37)
        h += .21*G((d-58.5)/4.1)*G((a-1.11)/.35)
        for start, tilt, span, depth in ((47.2, -2.22, .33, .106), (49.1, -1.41, .51, .15),
                                         (51.8, .84, .41, .102), (53.7, 2.13, .35, .122)):
            cut = d-start-tilt*(a-.8)-.24*np.sin(5*a+start)-.066*wobble
            furrow = (G(cut/.41)-.44*G((cut-.65)/.72))*G((a-.92)/span)
            h += depth*1.36*furrow
            flush += .41*furrow
    h += .048*wobble*S(2., 7., d)
    # The extensor wrinkles run into much shallower forks either side
    # of the joint. Loose on the thumb, taut around the bent index.
    if name in ('Index','Thumb'):
        thumb = name=='Thumb'
        for side, start, tilt, reach, depth, width in (
                (-.35,-5.8, 3.84,.36,.095,.38), (.39,-4.1, -3.6,.28,.144,.34),
                (.22,-2.3, 1.09,.37,.138,.33), (-.27,-.71,-1.56,.29,.09,.32),
                (-.51,1.65,3.1,.32,.155,.405), (.51,2.65, -4.17,.47,.128,.44),
                (.08,4.71, 4.4,.27,.085,.48), (.61,4.9,-1.69,.24,.114,.389)):
            if not thumb and start in (-4.1, -.71, 2.65): continue
            u = a-side-(0. if thumb else .49)
            v = d-JOINTS[name][0]-start-tilt*u-.38*np.sin(6.8*u+k+start)+.251*wobble
            mark = G(u/reach)*(.624+.29*np.sin(u*14.2+start))*(1. if thumb else .68)
            valley = mark*(G(v/width)-.41*G((v-.54)/.55))
            h += depth*valley
            flush += .57*valley
    # Short oblique lines breaking at the edge of the nail folds.
    wrinkle = G((d-12.7+2.6*a-.17*wobble)/.34)*G((a+.72)/.22)
    h += .084*wrinkle
    dist, front, back, q = bed(name, d, a)
    rim = dist+.063*np.sin(d*2.12+a*4.9)+.05*np.sin(11*a+1.33*d)
    sidewall = .331-.084*G((back-.15)/1.85)
    if name == 'Thumb':
        sidewall *= 1.-.36*S(.27,.76,q)*(.81+.26*np.sin(1.58*d))
    raised = (.036+sidewall*S(.07, 3.6, front))*G((rim-.97)/1.16)
    h += .26*S(.36,-.68,rim)+.172*G((rim-.13)/.34)-raised
    # The narrow fluting in the flank ends at a small flap of dry skin.
    rough = G((rim-.91+.22*wobble)/.52)*G((front-6.)/4.)*S(.42,.89,abs(q))
    h += .083*rough*np.sin(d*1.65+a*6.4)
    h -= .129*G((rim-1.34)/.91)*S(.63,1.,abs(q))*G((front-4.)/2.2)
    h -= .035*G((rim-.65)/.45)*G((back+.21)/1.94)
    # A branching vein over the ulnar side of the thumb and the
    # extensor on the index. They barely change the surface normal.
    branch = 0.
    if name in ('Index', 'Thumb'):
        along = .44+.16*np.sin(.215*d+k)+.035*wobble
        vessel = G((a-along)/.114)*G((d-38)/11)
        branch = G((a-along+.07*(d-34))/.079)*G((d-39)/5.)
        branch *= S(34, 37, d)
        h -= vessel*.163+branch*.106
        # The small wing-shaped skin folds on a protracted distal joint.
        slope = (d-20.3-1.84*np.cos(2*a+k)-1.5*a-.14*wobble)
        h += .116*G(slope/.36)*G((a-.77)/.52)
        # Secondary creases fan out along the flank of the first joint.
        if name == 'Index':
            for j,start,tilt,aa in ((0,20.9,1.45,1.13),(1,23.75,-1.45,1.39),
                                    (2,24.86,-2.69,1.12),(3,27.83,1.7,1.51),
                                    (4,31.7,-1.82,.95),(5,36.7,2.6,1.45)):
                v = d-start-tilt*(a-aa)+.15*np.sin(7.7*a)+.07*wobble
                line = (G(v/.356)-.41*G((v-.51)/.75))*G((a-aa)/(.31+.11*np.cos(j*.82)))
                h += .136*line
                flush += .43*line
        h -= .19*G((a-.86)/.68)*G((d-13.2)/5.8)
    surface = dorsal_skin(name, d, a, h, wobble) if name in ('Index','Thumb') else 0.
    p -= n*h[..., None]
    p = neighbours(name, p)
    _, force = compress(p)
    intensity = .94+.06*S(-.46, .74, np.cos(a))
    colour = np.array([.431, .23, .148])*intensity[..., None]
    colour += np.array([.049, .038, .022])*wobble[..., None]+surface
    # Rosy nail sides, white contact, warm joints and distal pad.
    distal = G((d-7.)/8.6)
    flush += distal*.88+.45*G((rim-.56)/1.5)
    colour += np.array([.080, -.028, -.015])*flush[..., None]
    colour *= 1.-np.clip(h, 0., .6)[..., None]*.238
    colour += np.array([.078, .073, .048])*S(.04, 1.25, force)[..., None]
    dry = G((rim-.33)/.44)*S(3, 8, front)
    colour += np.array([.121, .09, .055])*(dry*(.76+.48*np.sin(11*a+d))) [..., None]
    groove = G((rim-.177)/.327)*(.38+.62*S(.04,1.48,front))
    colour *= 1.-(groove*(.80+.16*wobble))[...,None]*np.array([.46,.57,.54])
    colour += rough[...,None]*np.array([.083,.073,.052])
    if name in ('Index','Thumb'):
        # A remnant of carbon under the trimmed edge, grey in the recess
        # and interrupted where the pale keratin has chipped.
        pos = -.04 if name == 'Thumb' else .38
        dirt = G((front+.169-.12*wobble)/.293)*G((q-pos)/.41)
        colour *= 1.-np.clip(dirt*(.58+.42*np.cos(14*q)),0,1)[...,None]*np.array([.65,.61,.53])
    if name == 'Thumb':
        # Thin, paler skin under the dry folded edge.
        ab = G((a-.23)/.65)*G((d-30.5)/6.3)
        colour += ab[..., None]*np.array([.065, .030, .003])
    if name in ('Thumb', 'Index'):
        # Slightly translucent, warm finger pads, cooler sides of the
        # thicker joints and a more neutral strip of extensor skin.
        extensor = G((a-.13)/.61)*G((d-36.)/14.21)
        colour += extensor[...,None]*np.array([.018,.024,.029])
        edge = G((d-5.)/5.1)*G((a-1.5)/.92)
        colour += edge[...,None]*np.array([.069,-.008,.001])
        # Old graphite caught on the outer flank of the pad.
        side = -1.00 if name == 'Thumb' else 1.17
        smudge = G((d-(6.31 if name == 'Thumb' else 8.0))/2.6)*G((a-side)/.32)
        colour *= 1.-.093*(smudge*(1.+.58*wobble))[..., None]
        # A graphite-stained crescent breaks across the friction ridges.
        if name == 'Index':
            k1 = a-1.238-.035*(d-6.5)-.053*wobble
            transfer = G(k1/.072)*G((d-7.12)/3.26)
            transfer += .62*G((k1-.148)/.053)*G((d-6.16)/1.72)
            transfer += .48*G((k1+.105)/.062)*G((d-8.87)/1.44)
        else:
            k1 = a+.94+.095*(d-8.1)-.094*wobble
            transfer = G(k1/.168)*G((d-8.05)/1.37)
            transfer += .57*G((a-.816-.026*d)/.12)*G((d-4.96)/1.61)
        transfer *= (.88+.38*np.sin(11*d+4*a)+.4*wobble)
        ash = np.clip(transfer*.659,0.,.86)[...,None]
        colour += ash*(np.array([.077,.062,.044])-colour)
        colour -= np.array([.043, .011, .002])*(vessel+.75*branch)[..., None]
        # Broken tint over the dry knuckle and the side of the finger.
        stain = G((d-12.6-1.34*a)/.85)*G((a-.84)/.125)
        colour -= np.array([.106, .088, .04])*(stain*(1+wobble))[..., None]
        chalky = G((d-8.5-3.2*a+.41*wobble)/1.37)*G((a+.686)/.214)
        colour += np.array([.113, .076, .024])*(chalky*(.64+.8*wobble))[..., None]
        # Traces of lead dust trapped on the flank nearest the wood.
        smear = G((d-5.-1.5*a-.42*wobble)/.78)*G((a-.91)/.308)
        colour -= np.array([.054, .037, .032])*(smear*(.73+wobble))[..., None]
        # Warmer thin tissue at the joints and alongside the nail.
        warm = G((d-8.4)/6.4)*G((a-1.25)/.52)
        warm += .72*G((d-JOINTS[name][0])/7.8)*G((a-.54)/.78)
        colour += warm[...,None]*np.array([.079,.018,-.008])
        freckles = ( (23.5,.51,.61,.057),(36.6,-.38,.85,.072),(41.3,.22,.5,.062) ) if name == 'Thumb' else (
            (21.58, .26, .55, .078), (33.7, .87, .55, .054), (42.8, .31, .6, .09))
        for along, side, size, angular in freckles:
            speck = G((d-along+.24*wobble)/size)*G((a-side)/angular)
            colour -= np.array([.102, .097, .059])*speck[..., None]
        chalk = G((rim-.24)/.32)*G((a+.21)/.56)*S(5, 9, front)
        colour += np.array([.18, .118, .077])*(chalk*(.75+.55*wobble))[..., None]
    if name in ('Little','Ring'):
        # Carbon rubbed off the previous copy on the outer edge of the
        # little finger and a much shorter patch on the next finger.
        run = S(1., 5., d)*S(40., 28., d)
        track = G((a-.61-.29*np.sin(.27*d)-.19*wobble)/.54)
        paper = np.clip((1.+wobble*.82)*track*run,0.,1.)
        colour *= 1.-paper[...,None]*np.array([.35,.27,.15])*(1. if name=='Little' else .43)
    return p, colour


def flex_keys(ob, name, p, d):
    """Roll the soft pads about the pencil. Bend the joints separately."""
    offsets = {i:np.zeros_like(p) for i in (3,4,5)}
    def pose(turn, bend, key, channel):
        q = p.copy()
        r = (p@AXIS)[..., None]*AXIS
        v = p-r
        s = (radians(turn)*(1.-S(17., 63., d)))[..., None]
        q = r+np.cos(s)*v+np.sin(s)*np.cross(AXIS, v)
        q += bend
        offsets[channel] = q-p
        if ob:
            keys = PINCH if channel == 5 else [(row[0], row[channel]) for row in GRIP_KEYS]
            shape(ob, key, q, keys)
    if name == 'Thumb':
        bend = G((d-35)/22)[..., None]*np.array([.86, -.82, -1.19])
        bend += AXIS*(1.09*(1-S(13, 37, d)))[..., None]
        pose(8.4, bend, 'Ease thumb', 4)
        tighten = G((d-29.)/12.7)[...,None]*np.array([-.25,-.31,.44])
        tighten -= AXIS*(.38*S(28.,10.,d))[...,None]
        pose(-1.74, tighten, 'Take the weight', 5)
        pose(-2.1, G((d-56)/30)[..., None]*np.array([.77, -.31, .84]), 'Oppose', 3)
    elif name == 'Index':
        bend = (G((d-46)/17)*(S(17., 39., d)))[..., None]*np.array([-3.76, 1.55, 1.46])
        pose(-4.3, bend, 'Flex distal and proximal joints', 3)
        release = AXIS*(.40*(1.-S(11., 34., d)))[..., None]
        # Open at the proximal joint a moment before the wrist comes up.
        release += np.array([.88, -.36, -.69])*G((d-48.)/15.)[..., None]
        pose(1.85, release, 'Pressure', 4)
        pinch = np.array([-.71,.23,.47])*(G((d-29.)/13.7)*S(14.,28.,d))[...,None]
        pinch += np.array([-.63,.21,.18])*G((d-49.)/11.2)[...,None]
        pinch += np.array([.02,-.353,-.33])*G((d-34.)/9.63)[...,None]
        pose(1.52, pinch, 'Take the weight', 5)
    elif name == 'Middle':
        pose(-2.3, G((d-46)/16)[..., None]*np.array([-1.13, .23, .48]), 'Cradle', 3)
        # Meet the flexing index with the middle phalanx. Let the
        # terminal pad stay seated against the underside of the barrel.
        take = S(16.,30.,d)*G((d-33.)/11.8)
        pose(0., take[...,None]*np.array([.04,.28,.39]), 'Rise to meet', 5)
    elif name in ('Ring', 'Little'):
        pose(0., (1-S(0, 62, d))[..., None]*np.array([1.37, .18, .54]), 'Fold', 3)
    return offsets


def nail(name, parent, m):
    n = NAIL_RES if name in ('Thumb', 'Index') else NAIL_RES//2
    t, q = np.meshgrid(np.linspace(0, 1, n), np.linspace(-1, 1, n), indexing='ij')
    first, last = nail_plan(name, q)
    d = first+(last-first)*t
    _, _, span, k = NAIL[name]
    a = q*span*span_factor(d)+.029*np.cos(k)+.007*(d-8)
    p, normal = section(name, d, a)
    dist, front, back, u = bed(name, d, a)
    # Translucent plate curving down into the sidewalls, shorter on one side.
    edge = (abs(q)**13+S(1.42, 0, back))
    # Roll into the proximal fold with a nearly flush dry lip. Several
    # irregular striae follow the length of the nail.
    ridges = (.21*np.sin(51*q+3.46*np.sin(12*q+k)+.048*d)
            +.15*np.sin(86*q-k+.097*d)+.098*np.sin(117*q+1.9*np.cos(22*q)+.023*d))
    ridges += .27*G((q+.38+.001*d)/.037)-.21*G((q-.19-.004*d)/.025)
    # The uneven clipped plate stands proud of the fingertip. Two
    # growth ridges have little ash trapped in the valley between them.
    rib = G((q+.204-.0018*d)/.071)-.71*G((q+.11-.002*d)/.066)
    rib += .94*G((q-.48+.007*d)/.092)-.63*G((q-.56+.007*d)/.085)
    rib *= G((d-9.1)/6.43)
    lip = .102+.132*G(front/1.74)-.162*edge-.105*S(.57, 0, front)
    lip += (.029 if name=='Thumb' else .018)*rib
    lip += .113*G((d-10)/5.8)*(1.-q**2)
    # A low asymmetric crown. Roll the clipped corners down into
    # the two lateral grooves, leaving less white at the sides.
    if name in ('Thumb','Index'):
        crown = G((q+.15-.018*d)/.57)*S(.35,4.,front)*S(.19,4.2,back)
        lip += (.086 if name=='Thumb' else .042)*crown
        lip -= (.275*G(front/3.1)+.086)*S(.56,1.,abs(q))
    else:
        lip -= .10*G(front/1.51)+.112*S(.48,.99,abs(q))
    lip += .022*ridges+.045*np.sin(q*8.+k)*G((d-10.)/6.4)
    lip -= .064*G((dist+.04)/.29)
    p += normal*lip[..., None]
    p = neighbours(name, p)
    p, _ = compress(p)
    margin = {'Thumb':.78, 'Index':.66, 'Middle':.51, 'Ring':.36, 'Little':.285}[name]
    pale = margin*(1.+.29*np.sin(3*q+k)+.18*np.sin(8*q+k)+.14*np.sin(q*17)+.22*G((q-.54)/.16))
    white = S(pale+.23, pale-.18, front)*S(.97, .71, abs(q))
    # The lunula is a crescent behind the nail, partly obscured
    # under the lateral folds. Its two horns die away at different rates.
    root_arc = 2.96-1.42*q*q-.43*q+.20*np.sin(9*q+.35*k)+.14*np.sin(18*q)
    growth = {'Thumb':.79, 'Index':.53, 'Middle':.47, 'Ring':.32, 'Little':.26}[name]
    root_arc *= growth
    moon = S(root_arc+.55, root_arc-.39, back)*S(.91, .37, abs(q+.079))
    rose = G((front-1.94-.29*np.sin(q*6+k))/.95)+.41*G((abs(q)-.81)/.17)
    tint = np.array([.511, .245, .191])+white[..., None]*np.array([.193, .276, .198])
    tint += moon[..., None]*np.array([.117, .155, .122])*growth
    capillary = G((back-3.86-.84*q)/1.4)*G((q+.12)/.76)
    tint += capillary[...,None]*np.array([.019,-.024,-.008])
    # The pink bed shows through a little more at the distal arch.
    tone = G((front-pale-1.18-.36*np.sin(5*q))/.85)*G((q+.28)/.8)
    tint += tone[..., None]*np.array([.025, -.022, -.009])
    # Thin flakes at the clipped corner and a small trapped graphite fleck.
    if name == 'Thumb':
        flake = G((front-.87+.8*q)/.47)*G((q-.4)/.19)
        tint += flake[..., None]*np.array([.128, .127, .093])
        tint -= (G((q-.48)/.107)*G((front-.15)/.26))[..., None]*np.array([.31, .26, .19])
        # Small cloudy mark in the plate and an interrupted dry edge.
        cloud = G((front-7.55+1.85*q)/.34)*G((q+.35)/.109)
        cloud += .65*G((front-8.48-.88*q)/.58)*G((q+.46)/.074)
        tint += cloud[...,None]*np.array([.158, .146, .12])
        tint += (G((q-.91)/.115)*G((d-10.6+.29*np.sin(d))/1.61))[...,None]*np.array([.14, .123, .092])
    tint += G((back-.69)/.54)[..., None]*np.array([.042, -.018, -.016])
    tint -= rose[..., None]*np.array([.006, .046, .038])
    tint += ridges[..., None]*np.array([.032, .028, .019])+rib[...,None]*np.array([.022,.018,.012])
    snag = G((q+.32+.037*front)/.042)*G((front-.38)/.54) if name == "Thumb" else np.zeros_like(q)
    tint -= snag[..., None]*np.array([.143, .172, .097])
    bloom = G((q+.37+.042*front)/.057)*G((front-.87)/.78) if name == "Thumb" else np.zeros_like(q)
    tint += bloom[..., None]*np.array([.155, .141, .078])
    tint += mottle(p)[..., None]*np.array([.046, .036, .024])
    fleck = G((q-.39)/.074)*G((front-4.3-k*.6)/.36)
    tint += fleck[..., None]*np.array([.133, .115, .085])
    tint *= 1-.145*edge[..., None]
    tint -= G((abs(q)-.875)/.084)[...,None]*np.array([.106,.093,.068])
    tint *= 1.-.156*G((back-.23)/.28)[..., None]
    dry = G((back-.39+.14*np.sin(q*14)+.055*np.sin(q*42))/.295)*(.70+.49*np.sin(q*8+k))
    tint += dry[..., None]*np.array([.212, .165, .136])*(1. if name in ('Thumb','Index') else .3)
    # Pressure at one side blanches the nail bed. A short irregular
    # graphite streak catches below the trimmed margin.
    pale_zone = G((front-2.6)/3.8)*G((q+.46)/.38)
    tint += pale_zone[..., None]*np.array([.047, .058, .039])
    line = G((front-.123)/.281)*G((q-.37*np.sin(k))/.36)
    tint -= line[..., None]*np.array([.107, .091, .066])
    if name in ('Thumb','Index'):
        crescent = G((front-.111)/.349)*S(.89,.44,abs(q-.157))
        crescent *= .34+.23*np.cos(11.*q+3.*k)+.092*np.sin(33.*q-2.4*k)
        tint += (np.array([.122,.086,.061])-tint)*crescent[...,None]
    arc = G((front-pale-.41)/.36)
    tint -= arc[..., None]*np.array([.05, .041, .031])

    # The translucent pink-brown boundary where the free edge
    # starts. One small step where the thumbnail has split obliquely.
    if name in ('Thumb','Index'):
        hyponychium = G((front-pale-.286+.12*np.cos(10*q+k))/.394)*S(.92,.43,abs(q))
        tint -= np.array([.039,.072,.063])*hyponychium[...,None]
    if name=='Thumb':
        v = front-.48+3.12*(q+.43)+.097*np.sin(23*q)
        split = G(v/.274)*G((q+.47)/.213)
        flake = G((v-.437)/.37)*G((q+.44)/.154)
        tint += flake[...,None]*np.array([.121,.122,.1])-split[...,None]*np.array([.217,.172,.101])
        p -= (.102*split-.064*flake)[...,None]*normal
        # Parched, ragged cuticle where the lateral fold lifts.
        u = q-.866-.037*np.sin(.94*d+.72)
        peel = G(u/.078)*G((d-13.7)/1.94)*(.86+.35*np.sin(5.38*d))
        tint += peel[...,None]*np.array([.219,.218,.153])
        p += (.085*peel)[...,None]*normal

    # Follow the nail bed with the underside and close the perimeter
    # around the turned edge and trimmed margin.
    lower = p-(.533+.052*G((front-3.)/1.67))[..., None]*normal
    faces = grid(n, n, loop=False)
    origin = n*n
    faces += ((np.asarray(faces)[:,::-1]+origin).tolist())
    rim = np.arange(origin).reshape(n, n)
    loop = np.r_[rim[0,:-1], rim[:-1, -1], rim[-1,:0:-1], rim[:0:-1, 0]]
    nxt = np.roll(loop, -1)
    faces.extend(np.stack((nxt, loop, loop+origin, nxt+origin), axis=1).tolist())
    body = np.vstack((p, lower))
    colours = np.vstack((tint, tint*.69))
    coords = np.stack((d,q*span*9.42,lip),axis=-1)
    ob = mesh(name+'_nail', body, faces, m['nail'], parent, colours, np.vstack((coords,coords))*.001)
    # Chips and dry skin interrupt the travelling reflection of the rack.
    worn = G((q+.20-.012*d)/.55)*G((front-8.)/5.51)
    abrasion = .16*S(2.,.43,front)+.12*S(1.72,.28,back)+.11*S(.61,.96,abs(q))
    rub = .066 if name=='Thumb' else .032
    rough = abrasion-rub*worn+.041*ridges+.078*mottle(p)
    attr(ob.data, 'Surface', np.repeat(np.vstack((rough,rough))[...,None],3,axis=2))
    if name in ('Thumb', 'Index'):
        white = (.17+.87*G((q+.31)/.52))*G((front-2.24-.79*q)/3.59)
        pallor(ob, np.vstack((white, white)))
    flex_keys(ob, name, body, np.vstack((d, d)))
    return ob


# Palm and wrist
# --------------
# Fit the five little rings of the fingers to one swept palm. Each root
# is an ellipse in the yz plane. A sixth, rotated ellipse describes the
# broad palm, a seventh the slope between thumb and forefinger.
CUT = {'Thumb':49.4, 'Index':74.8, 'Middle':64.2, 'Ring':57.5, 'Little':38.9}
PROXIMAL = {
 # x, y, z, y radius, z radius, roll of y axis in degrees.
 'Thumb':[(75, -21, 40.4, 12.8, 13.85, -19), (81, -20.7, 40.0, 14, 15.75, -17),
          (90, -19.25, 39.4, 14.32, 17.51, -24), (103, -15.24, 38, 15.76, 21.44, -19),
          (119, -9.64, 38.4, 14.5, 22.9, -14), (138, -9., 38.4, 11.8, 19.1, -15), (158, -8.4, 37.8, 4., 8., 0)],
 'Index':[(75, 10.4, 62., 10.92, 11.44, 7), (83, 10.06, 62.4, 12.04, 12.75, 4),
          (92, 9.68, 61.46, 12.47, 12.41, 2), (108, 6.7, 59.7, 10.88, 12.55, 0),
          (124, 4.34, 56.9, 9.17, 11.74, 0), (153, 1., 51., 5.2, 6.1, 0)],
 'Middle':[(75, 30.5, 42., 10.1, 9.6, -17), (85, 28.94, 45.5, 11.25, 11.35, -16),
           (95, 25.6, 46.36, 11.4, 12.33, -10), (112, 21.21, 44.86, 11.46, 12.28, -8),
           (134, 16.55, 41.1, 8.4, 8.55, 0), (160, 9., 39.6, 5., 3.5, 0)],
 'Ring':[(75, 25.44, 21.46, 9.5, 9., 13), (87, 25.1, 25.46, 10.66, 10.8, 10),
         (96, 22.62, 27.3, 11.43, 11.42, 7), (121, 15.2, 29.8, 10.53, 11.5, 0),
         (148, 12., 32., 7.3, 10., 0), (164, 8., 35., 6., 8., 0)],
 'Little':[(75, 12.1, 7.85, 7.85, 7.8, 20), (87, 15.66, 9.55, 8.98, 9.01, 20),
           (96, 16.08, 11.77, 9.97, 9.67, 15), (116, 12.5, 15.71, 10.66, 13.1, 5),
           (132, 8., 17., 9., 13.6, 0), (161, 2., 24., 4., 6., 0)],
 'Pad':[(79, 10, 37., 17., 27., -4), (84, 9.01, 38.5, 19., 28.8, -3),
        (94, 7.43, 38., 20.94, 30.44, -4), (108, 4.66, 37., 24.31, 34.11, -6),
        (120, 2.17, 35.45, 24.63, 36.81, -10), (130, .84, 35.9, 23.97, 36.34, -11),
        (143, -.33, 37., 22.36, 33.32, -11), (157, -3.3, 38.32, 22.79, 30.91, -8),
        (166, -7.4, 39.9, 23., 30.5, -9), (183, -15., 40.6, 23.96, 30.72, -9), (190, -17., 41.47, 24.62, 31.04, -9)],
 'Web':[(77, -4.8, 51., 21., 6.25, 40), (81, -4.4, 51.71, 21.12, 8.73, 42),
        (88, -4.21, 51.49, 23.18, 11.5, 42), (101, -4.3, 50.62, 21.95, 13.54, 38),
        (119, -4., 49., 14.5, 12., 30), (149, 0., 43., 10, 9., 30)]}


def net(field, origin, step):
    """Dual mesh from edge crossings. Surface vertices are the average
    intersection per cell. Open at both ends for lofting into the digits."""
    dims = np.array(field.shape)-1
    def box(a, b, c):
        return field[a:a+dims[0], b:b+dims[1], c:c+dims[2]] < 0
    mask = box(0, 0, 0)
    active = np.zeros_like(mask)
    for i in range(1, 8):
        active |= mask != box(i&1, (i>>1)&1, (i>>2)&1)
    ids = np.full(active.shape, -1, np.int32)
    ids[active] = np.arange(active.sum(), dtype=np.int32)
    vert = np.zeros((active.sum(), 3))
    count = np.zeros(active.sum())
    faces = []
    for i in range(3):
        j, k = (i+1)%3, (i+2)%3
        e = np.eye(3, dtype=int)
        a = np.moveaxis(field, i, 0)
        x, y, z = np.nonzero((a[:-1] < 0) != (a[1:] < 0))
        xyz = np.insert(np.stack([y, z], axis=1), i, x, axis=1)
        v = field[tuple(xyz.T)]
        w = field[tuple((xyz+e[i]).T)]
        pos = xyz+(v/(v-w))[:,None]*e[i]
        quad = []
        for ofs in (-e[j]-e[k], -e[k], e[i]*0, -e[j]):
            c = xyz+ofs
            valid = np.all((c >= 0)&(c < dims), axis=1)
            ind = np.full(len(c), -1, np.int32)
            ind[valid] = ids[tuple(c[valid].T)]
            q = ind[valid]
            vert[q] += pos[valid]
            count[q] += 1
            quad.append(ind)
        quad = np.stack(quad, axis=1)
        quad[v >= 0] = quad[v >= 0,::-1]
        faces.append(quad[np.all(quad >= 0, axis=1)])
    p = origin+step*vert/count[:,None]
    return p, np.concatenate(faces, axis=0), np.argwhere(active)


def palm_surface():
    step = GRID_STEP
    origin = np.array([PALM_START-step/2, -49., -9.7])
    x = np.arange(origin[0], 186., step)
    y = np.arange(origin[1], 49., step)[None,:,None]
    z = np.arange(origin[2], 89., step)[None, None,:]
    field = np.ones((len(x), y.shape[1], z.shape[2]))*1e3
    for name, ctrl in PROXIMAL.items():
        u = np.clip(x, ctrl[0][0], ctrl[-1][0])
        cy, cz, wy, wz, roll = spline(ctrl, u).T[:,:,None, None]
        R = roll*pi/180
        Y = (y-cy)*np.cos(R)+(z-cz)*np.sin(R)
        Z = (z-cz)*np.cos(R)-(y-cy)*np.sin(R)
        dist = (np.sqrt((Y/wy)**2+(Z/wz)**2)-1)*np.minimum(wy, wz)
        # Fade the pad and web in from just behind the joining plane.
        if name in ('Web', 'Pad'):
            cap = (ctrl[0][0]-x)[:,None, None]
            dist = np.maximum(dist, cap)+np.maximum(0, 4.8-abs(cap-dist))**2/19.2
        dist += np.maximum(x-u, 0)[:,None, None]*1.5
        blend = (.02+S(75., 97., x)*(12.0 if name in ('Pad', 'Web') else 7.6))[:,None, None]
        field = np.minimum(field, dist)-np.maximum(0, blend-abs(field-dist))**2/(4*blend)
    # Connect the two inner corners of any ambiguous saddle cell.
    for _ in range(4):
        for k in range(3):
            plane = np.moveaxis(field, k, 0)
            a, b, c, d = plane[:,:-1,:-1], plane[:,1:,:-1], plane[:,1:,1:], plane[:,:-1, 1:]
            conflict = ((a < 0) == (c < 0))&((b < 0) == (d < 0))&((a < 0) != (b < 0))
            for s, u in ((a, c), (b, d)):
                loc = conflict&(s > 0)
                lo = loc&(s <= u)
                s[lo] = -.18
                u[loc&~lo] = -.18
    field[1] = field[0]
    field[-1] = field[-2]
    pts, faces, cells = net(field, origin, step)
    front = np.where(cells[:,0] == 0)[0]
    rings = {}
    dist = []
    for name in CUT:
        _, cy, cz, wy, wz, roll = PROXIMAL[name][0]
        dist.append(np.linalg.norm((pts[front, 1:]-np.array([cy, cz]))/[wy, wz], axis=1))
    group = np.argmin(dist, axis=0)
    for i, name in enumerate(CUT):
        rings[name] = front[group == i]
    end = np.where(cells[:,0] == cells[:,0].max())[0]
    cen = pts[end].mean(axis=0)
    da = pts[end]-cen
    end = end[np.argsort(np.arctan2(da[:,2], da[:,1]))]
    # Fair the surface, leaving the cuff opening and joining loops intact.
    a = faces.ravel()
    b = np.roll(faces, 1, axis=1).ravel()
    n = np.bincount(a, minlength=len(pts)).clip(min=1)
    for _ in range(4):
        avg = np.stack([np.bincount(a, weights=pts[b, i], minlength=len(n))/n for i in range(3)], axis=1)
        delta = .48*(avg-pts)
        delta[front] = delta[end] = 0
        pts += delta
    return pts, faces.tolist()+[end.tolist()], rings


def stitch(pts, old, new):
    """Zip two irregular loops in ascending azimuth about +x."""
    def polar(ids):
        d = pts[ids]-pts[ids].mean(axis=0)
        angles = np.arctan2(d[:,2], d[:,1])
        idx = np.argsort(angles)
        ids = ids[idx]
        return np.r_[ids, ids[:1]], np.r_[angles[idx], angles[idx[0]]+tau]
    a, t = polar(old)
    b, u = polar(new)
    faces = []
    i = j = 0
    while i+1 < len(a) or j+1 < len(b):
        if j+1 == len(b) or (i+1 < len(a) and t[i+1] < u[j+1]):
            faces.append([a[i], a[i+1], b[j]])
            i += 1
        else:
            faces.append([a[i], b[j+1], b[j]])
            j += 1
    return faces


def cuticle(name, parent, m):
    """The frayed edge where the proximal nail fold rides over the plate."""
    q0 = -.56 if name == 'Thumb' else .36
    rows, cols = CUTICLE_RES
    u, q = np.meshgrid(np.linspace(0., 1., rows), np.linspace(-.919, .937, cols), indexing='ij')
    _, root = nail_plan(name, q)
    _, _, span, k = NAIL[name]
    dry = G((q-q0)/.108)
    growth = .32+.16*np.sin(q*10+k)+.09*np.sin(21*q-k)+.071*np.sin(q*51+2*k)
    growth += dry*.91+.096*np.sin(q*39+5*k)+.091*np.sin(q*74+k)
    d = root-growth*(1.-u)+.83*u
    a = q*span*span_factor(d)+.029*np.cos(k)+.007*(d-8)
    p, n = section(name, d, a)
    lift = -.029+.288*G((u-.39)/.40)-.31*G((u-1)/.24)
    lift += .22*dry*G((u-.33)/.27)-.45*abs(q)**11
    lift += .064*np.sin(22*q+3*k)*G((u-.27)/.27)
    lift -= .27*G(u/.25)
    if name == 'Index':
        lift -= .042
    p += n*lift[..., None]
    c = (.51+.049*np.sin(11*q+3*k)+.24*dry)*(.8+.25*G((u-.27)/.45))
    tint = c[..., None]*np.array([1.06, .689, .463])
    ob = mesh(name+'_cuticle', p, grid(rows, cols, loop=False), m['nail'], parent, tint, p*.001)
    attr(ob.data, 'Surface', np.full_like(p,.192))
    flex_keys(ob, name, p, d)


def down(parent, m, pts, curl, ease, pinch, samples, quads):
    """Sparse, curved hairs on the proximal phalanges and back of hand.
    Each is built on three neighbouring material points of the skin."""
    rng = np.random.default_rng(SEED+7)
    roots, sizes, aim = [], [], []
    for name, (start, d, a) in samples.items():
        res, n = RES[name]
        for lo, hi, count in DOWN[name]:
            for _ in range(count):
                dd = rng.uniform(lo, hi)
                aa = rng.uniform(-.43, 1.22) if name == 'Index' else rng.uniform(-1.04, .55)
                row = np.argmin(abs(d[:,0]-dd))
                col = np.argmin(abs(a[0,:]-aa))
                root = start+res*row+col
                roots.append([root, root+1, root+res])
                aim.append(rng.normal(.18, .47))
                sizes.append((rng.uniform(2.2,5.83),rng.uniform(.022,.046),rng.uniform(.60,1.64),rng.uniform(-.85,.84)))
    # A few near-flat hairs on the back of the hand, anchored to
    # the oriented palm quads with a bias toward the base of the thumb.
    x,y,z = pts[quads[:,0]].T
    on_back = (x>75.)&(x<90.)&(y< -24.)&(z>34.)&(z<56.)
    patch = quads[on_back]
    for a,b,_,c in rng.permutation(patch)[:14]:
        roots.append([a,b,c])
        t = norm(pts[c]-pts[a])
        n = norm(np.cross(pts[b]-pts[a],t))
        s = norm(np.cross(t,n))
        aim.append(math.atan2(s[0],t[0])+rng.normal(.03,.38))
        sizes.append((rng.uniform(3.08,6.3),rng.uniform(.026,.05),rng.uniform(.45,1.24),rng.uniform(-.89,.74)))
    v = np.asarray(roots, dtype=int)
    length, radius, height, wave = np.transpose(sizes)[:,:,None]
    aim = np.array(aim)[:,None]
    nseg, sides = HAIR_RES
    def strands(points):
        x = points[v[:,0]]
        t = norm(points[v[:,2]]-x)
        n = norm(np.cross(points[v[:,1]]-x, t))
        b = norm(np.cross(t, n))
        way = t*np.cos(aim)+b*np.sin(aim)
        u = np.linspace(0., 1., nseg)[None,:]
        co = x[:,None,:]+way[:,None,:]*(u*length)[..., None]
        co += n[:,None,:]*(-.104+height*(np.sin(u*2)+.11*u))[..., None]
        co += b[:,None,:]*(wave*np.sin(u*3.2))[..., None]
        cross = norm(np.cross(way, n))
        phi = np.arange(sides)[None, None,:,None]*tau/sides
        rad = (radius*(1-u**2)+.0021)[..., None, None]
        return co[:,:,None,:]+rad*(n[:,None, None,:]*np.cos(phi)+cross[:,None, None,:]*np.sin(phi))
    faces = grid(nseg, sides)
    faces = np.array(faces)[None,:,:]+(nseg*sides*np.arange(len(v)))[:,None, None]
    ob = mesh('Vellus', strands(pts), faces.reshape(-1, 4).tolist(), m['hair'], parent)
    shape(ob,'Follow pressure',strands(pts+pinch),PINCH)
    for shift, i in ((curl, 3), (ease, 4)):
        shape(ob, 'Follow %d'%i, strands(pts+shift), [(r[0], r[i]) for r in GRIP_KEYS])


def fulcrum(ob, pts, curl, ease):
    """Re-seat the long side of the index against the rolling shaft.
    Give the hard hex priority over the soft tissue as the joint flexes.
    Sample above the first knuckle only, leaving the three pads alone.
    """
    z = pts@AXIS
    i = (z > 58.) & (z < 107.) & ((np.sum(pts*pts, axis=1)-z*z) < 100.)
    w = S(58., 67., z[i])*S(107., 97., z[i])
    for idx, weights in (
            (0, ((1, 1.), (9, .48), (15, .13), (21, .21), (29, 0.))),
            (7, ((34, 0.), (43, .29), (49, 1.), (57, .62), (65, 0.))),
            (10, ((49, 0.), (57, .48), (65, .94), (70, 1.)))):
        frame, _, roll, bend, slip = GRIP_KEYS[idx]
        q = pts[i]+bend*curl[i]+slip*ease[i]
        v = q-(q@AXIS)[:,None]*AXIS
        phi = np.arctan2(-v[:,1], v@RADIAL)-radians(roll)
        edge = (R_FLAT-.171)/np.cos((phi+pi/6)%(pi/3)-pi/6)
        press = .074*np.logaddexp(0, (edge-np.linalg.norm(v, axis=1))/.074)
        pose = pts.copy()
        pose[i] += norm(v)*(press*w)[:,None]
        shape(ob, 'Index support %02d'%frame, pose, weights)


def skin_slide(name, d, a, p, offsets):
    """Slide the skin along the tendon as it tensions. Leave the
    nail bed and any contact with the lacquer fully constrained."""
    is_thumb = name=='Thumb'
    delta = d-JOINTS[name][0]
    # Orthonormal frame on the resting phalanx.
    centre, normal = section(name, d, a)
    toward = norm(np.gradient(centre, axis=0))
    side = norm(np.cross(toward,normal))
    tissue = G((a-(.19 if is_thumb else .75))/.98)
    tissue *= S(20.35 if is_thumb else 16.8,23.5 if is_thumb else 19.8,d)
    tissue *= S(7.,11.,np.linalg.norm(np.cross(p.reshape(*d.shape,3),AXIS),axis=-1))
    # The strain is shared across a short length of loose skin.
    # One side bunches toward the joint while the other goes taut.
    run = (delta-.81*np.sin(3.9*a))*.209
    pleat = run*G(run*.83)
    bulge = G((delta-.6)/5.15)*(.31+.11*np.cos(5.11*a))
    shear = G((delta-.8)/6.92)*(.17-.31*np.sin(1.47*a))
    if is_thumb:
        tighten = toward*(1.24*pleat-.28*G(run))[...,None]
        release = toward*(-.81*pleat+.58*G(run*.71))[...,None]
    else:
        tighten = toward*(.89*pleat+.24*G(run))[...,None]
        release = toward*(-1.07*pleat-.4*G(run*.69))[...,None]
    for ch, v, amt in ((5,tighten,1.),(4,release,-.73)):
        slide = v+amt*(bulge[...,None]*normal+shear[...,None]*side)
        offsets[ch] += (tissue[...,None]*slide).reshape(-1,3)


def hand(parent, m):
    pts, faces, rings = palm_surface()
    # All skin is a single mesh. Fair the short joins with a one-ring
    # relaxation after connecting them to the finger sweeps.
    x, y, z = pts.T
    tone = np.broadcast_to(np.array([.431, .23, .148]), pts.shape).copy()
    curl = G((x-132)/34)[:,None]*np.array([-.85, -1.6, 1.1])
    ease = G((x-78)/23)[:,None]*S(-4, -22, y)[:,None]*np.array([.21, -.16, -.38])
    pinch = np.zeros_like(pts)
    seams = []
    samples = {}
    fields = [np.zeros_like(pts)]
    sulci = [np.full(len(pts),.63)]
    for name, end in CUT.items():
        res, n = RES[name]
        steps = np.linspace(0, 1, n)
        u = np.interp(steps, [0, .085, .49, .7, 1], [.01, 3.25, 20.5, 32.8, end])
        d, a = np.meshgrid(u, np.arange(res)*tau/res-pi, indexing='ij')
        p, tints = skin_form(name, d, a)
        fields.append(pad_field(name, d, a, p).reshape(-1, 3))
        dorsal = S(-.51,.85,np.cos(a))*S(3.,12.,d)
        knuckle = G((d-JOINTS[name][0])/9.)+G((d-JOINTS[name][1])/9.)
        strength = (.32+.47*dorsal+.31*knuckle+.19*mottle(p))
        sulci.append(np.clip(strength,.14,1.).ravel())
        p = p.reshape(-1, 3)
        tints = tints.reshape(-1, 3)
        tints += (np.array([.431, .23, .148])-tints)*S(end-13., end, d.ravel())[:,None]
        offsets = flex_keys(None, name, p, d.ravel())
        if name in ('Thumb','Index'):
            skin_slide(name, d, a, p, offsets)
        count = len(pts)
        faces.extend((np.asarray(grid(n, res))+count).tolist())
        faces.append(list(range(count+res-1, count-1, -1)))
        pts = np.vstack([pts, p])
        tone = np.vstack([tone, tints])
        curl = np.vstack([curl, offsets[3]])
        ease = np.vstack([ease, offsets[4]])
        pinch = np.vstack([pinch, offsets[5]])
        old = np.arange(len(pts)-res, len(pts))
        faces.extend(stitch(pts, old, rings[name]))
        seams.extend(np.r_[old, rings[name]])
        nail(name, parent, m)
        if name in DOWN:
            samples[name] = (count, d, a)
            cuticle(name, parent, m)
    # Diffuse the spacing change near the joins, keeping creases intact.
    verts = np.unique(np.asarray(seams, dtype=int))
    tri = np.array([f for f in faces if len(f) == 3])
    quads = np.array([f for f in faces if len(f) == 4])
    src = np.r_[tri.ravel(), quads.ravel()]
    dst = np.r_[np.roll(tri, 1, axis=1).ravel(), np.roll(quads, 1, axis=1).ravel()]
    edges = (src,dst)
    active = np.zeros(len(pts))
    active[verts] = 1.
    for _ in range(6):
        np.maximum.at(active, src, active[dst]*.76)
    use = active[src] > .03
    src, dst = src[use], dst[use]
    den = np.bincount(src, minlength=len(pts)).clip(min=1)
    for data in [pts, curl, ease, pinch]:
        for _ in range(11):
            avg = np.stack([np.bincount(src,weights=data[dst,i],minlength=len(pts))/den for i in range(3)],axis=1)
            data += .54*active[:,None]*(avg-data)
    # Heel and fifth digit bear the weight. Flatten a small patch on
    # the folded page and let it roll onto the hypothenar as the tip lifts.
    x, y, z = pts.T
    ulnar = S(-8., 9., y)*S(35., 54., x)
    pad = ulnar*G((x-70)/15.)*G((y-12)/12.)*S(16, 5, z)
    pts[:,2] -= 2.45*pad
    # Hollow the web slightly as the thumb opposes the index. Raise
    # the long adductor and the tendon going into the wrist.
    web = G((x-78)/12.5)*G((y+6)/16.)*G((z-51)/21.)
    pts[:,0] -= web*(6.8+.18*(z-53))
    gather = G((x-72)/13.5)*G((z-51.)/9.3)*G((y+13.2)/8.4)
    pts[:,0] -= gather*7.3
    pts[:,1] -= gather*1.05
    # Flare the base of the first finger into the first dorsal
    # interosseous. A rounded fold of loose skin lives between the
    # index and thumb. Its underside closes up as the grip tightens.
    flank = G((x-67.4)/8.9)*G((y-3.38)/5.7)*G((z-52.27)/6.9)
    lip = G((x-69.)/6.1)*G((y+1.25)/6.2)*G((z-54.61)/6.5)
    pts[:,2] -= 1.98*flank+.58*lip
    pts[:,1] -= 1.77*flank+.64*lip
    pts[:,0] -= 2.16*lip
    # The palm skin rolls under the proximal joint as it crosses it.
    rounding = G((x-67.43)/4.1)*G((y+1.21)/4.2)*G((z-52.9)/4.77)
    pts[:,0] -= 1.39*rounding
    pts[:,2] -= 1.02*rounding
    # A fold running into the adductor and fading to either side. The
    # topological continuation is on the palm side of the same mesh.
    u = z-52.3-.62*(y+12.2)+.38*np.sin(.72*x)
    bridge = G((x-70.)/10.2)*G((y+10.)/11.7)*G((z-54.)/10.)
    crease = bridge*(G((u+1.4)/.89)-.56*G((u-.64)/1.86)+.43*G((u-2.7)/1.21))
    pts[:,0] += .42*crease
    pts[:,1] += .49*crease
    tone -= crease[:,None]*np.array([.055,.041,.027])
    # The loose edge turns under the overlapping first finger. Carry
    # the little membrane distally at the fold so the two phalanges
    # meet in a rounded crotch as the thumb begins to roll away.
    v = z+.85*y-51.9
    membrane = G((x-66.1)/6.5)*G((y+2.85)/4.46)*G((z-54.)/5.3)*S(-3.45,1.25,v)
    pts[:,0] -= 3.3*membrane
    pts[:,2] -= .35*membrane
    # Round the fold where the index meets the web. Spread the
    # excess skin over the neighbouring rings before adding the
    # shallower compression lines, including during thumb motion.
    join = G((x-65.)/6.9)*G((y+4.6)/6.3)*G((z-52.)/6.2)
    pts[:,0] -= 1.85*join
    pts[:,2] -= 1.28*join
    edge,near = edges
    keep = join[edge]>.012
    edge,near = edge[keep],near[keep]
    idx,inv,num = np.unique(edge,return_inverse=True,return_counts=True)
    rate = .71*join[idx,None]/num[:,None]
    for data in (pts, ease, curl, pinch):
        for _ in range(18):
            move = data[near]-data[edge]
            data[idx] += rate*np.stack([np.bincount(inv,weights=m) for m in move.T],axis=1)
    pinch[:,0] -= .47*join
    ease[:,0] += .58*join
    # Carry the loose web round the inner radius of the index.
    # u follows the membrane across the hand, v runs through it.
    u = .811*(y+5.)+.585*(z-51.)
    v = .811*(z-51.)-.585*(y+5.)
    inner = G((u-3.1)/4.24)*G((v+.71)/4.93)*G((x-64.)/7.83)
    lip = G((u-.66)/6.34)*G((v-2.73)/1.87)*G((x-65.)/4.24)
    pts[:,0] -= 2.06*inner+.28*lip
    pts[:,1] -= .79*inner+.26*lip
    pts[:,2] -= 1.09*inner-.06*lip
    tone += lip[:,None]*np.array([.047,-.006,-.012])
    for _ in range(9):
        move = pts[near]-pts[edge]
        pts[idx] += rate*np.stack([np.bincount(inv,weights=m) for m in move.T],axis=1)
    # The thumb web gathers under the adductor. One compression
    # line fans into two shorter ones before the skin goes taut.
    v = z-57.4-.71*(x-68.)-.24*(y+6.)+.27*np.sin(.77*x)
    pinch_fold = G((x-70.)/6.6)*G((y+4.)/9.8)*G((z-58.4)/10.6)
    fold = G(v/.94)-.43*G((v-1.48)/1.38)
    branch = v-2.32-.38*(x-73.)
    fold += .64*(G(branch/.77)-.33*G((branch-1.19)/1.64))*G((x-71.)/4.2)
    fold += .56*G((v+3.-.23*(x-73.))/.96)*G((x-72.8)/5.48)
    fold *= pinch_fold
    pts[:,1] += .41*fold
    pts[:,2] -= .19*fold
    tone -= fold[:,None]*np.array([.081,.067,.043])
    # The tension comes off the fold as the thumb opens.
    ease[:,1] -= .155*fold
    ease[:,2] += .077*fold
    ease[:,1] += .68*bridge
    ease[:,2] -= .49*flank
    ridge = G((z-49.-.115*(x-90))/3.45)*G((x-103)/27)*S(-14, -28, y)
    pts[:,1] -= ridge*1.12
    tone -= np.array([.022, .008, .004])*ridge[:,None]
    warm = G((x-84.)/10)*G((z-46)/11.)*S(-12, -24, y)
    tone += warm[:,None]*np.array([.046, -.012, -.01])
    # Shallow fork of the dorsal venous network, just above the
    # long thumb tendon. The main vessel fades into the wrist.
    path = z-47.7-.21*(x-67.)+.94*np.sin(.297*x)+.47*np.sin(.51*x)
    run = G((x-87.)/23.)*S(-11, -23, y)
    vein = run*G(path/(1.61+.33*np.sin(.49*x)))
    vein += .68*G((x-84.)/8.91)*S(-6, -20, y)*G((path+.74*(x-91.2)-.65*np.sin(.35*x))/1.42)
    pts[:,1] -= .87*vein
    pts[:,2] += .38*vein
    tone -= vein[:,None]*np.array([.045,.003,.002])
    # Root of the thumb, lifting into the palm with a flexed knuckle.
    head = G((x-77.)/7.63)*G((z-43.)/9.21)*S(-23,-31,y)
    pts[:,1] -= .95*head
    tone += head[:,None]*np.array([.025,.012,.011])
    tone += mottle(pts)[:,None]*np.array([.051, .036, .021])*S(53., 78., x)[:,None]
    # Sparse pigment and paler shallow folds around the base of the thumb.
    dorsal = G((x-79.)/15.3)*S(-12.,-25.,y)*G((z-47.)/13.)
    for k in range(6):
        u = (x-72.4-1.79*k+.19*(z-46.)+.84*np.sin(.502*z+.48*k))
        v = (z-43.8-1.75*np.sin(5.*k)+.18*(x-74.))
        line = (G(u/.79)-.64*G((u-.98)/.95))*G(v/(6.3+2.11*np.sin(2*k)))*dorsal
        pts[:,1] += .22*line
        tone -= line[:,None]*np.array([.077,.046,.039])
    tone += dorsal[:,None]*np.array([.036,-.012,-.004])
    # Short, fine buff marks over the saddle, with a little pigment
    # visible through thinner skin near the interosseous.
    for along,high,sz in ((70.1,48.6,.88),(71.43,46.95,.58),(76.67,51.8,1.05),
                          (83.6,48.1,.92),(85.3,47.1,.86),(87.8,49.3,1.31)):
        spot = G((x-along+.09*(z-high))/sz)*G((z-high)/(.82*sz))*S(-19.,-24.,y)
        tone -= np.array([.091,.099,.064])*spot[:,None]
    # Thin, broken palmar creases at the base of the raised thumb.
    for start,slope,reach,width,depth in (
            (68.7,-.28,5.8,.64,.29),(71.9,.67,4.7,.66,.31),
            (77.3,-.39,8.1,.79,.42),(80.4,-.56,5.1,.58,.36)):
        u = z-47.+2.36*np.cos(start)
        v = x-start+slope*u+.58*np.sin(.61*z+start)
        fold = (G(v/width)-.51*G((v-1.03)/1.14))*G(u/reach)*S(-19.,-25.,y)
        pts[:,1] += depth*fold
        tone -= np.array([.095,.062,.039])*fold[:,None]
        ease[:,1] -= depth*.68*fold
    # Round the fold between the two tucked joints. A straight seam
    # here lets a sliver of the lit paper flash through at the head.
    pts[:,2] += .92*G((x-52.)/9.2)*G((y-21.5)/3.37)*G((z-22.5)/5.2)
    # Continue this fold behind the first transverse crease so the
    # background cannot flash between the tucked digits at the tail.
    inside = G((x-55.)/6.4)*G((y-20.4)/2.25)*G((z-26.45)/2.19)
    pts[:,1] -= .62*inside
    pts[:,2] -= .39*inside
    # During the early reach the long finger bears against the
    # folded ring finger slightly farther up the same crease.
    press = G((x-57.3)/4.65)*G((y-21.15)/2.62)*G((z-26.92)/1.86)
    pts[:,1] -= .59*press
    pts[:,2] -= .42*press
    pts, _ = compress(pts)
    x, y, z = pts.T
    toe = ulnar*G((x-70)/21.)*G((y-12)/19.)*S(18, 6, z)
    heel = S(107, 124, x)*S(158, 141, x)*S(23, 3, z)
    curl[:,2] *= (1.-toe)
    curl[:,2] -= 1.41*heel
    curl[:,2] += 5.3*S(120, 154, x)*S(1., 12., z)
    neutral, reach, lift = fit_wrist(pts, curl, ease)
    pts += neutral
    # The curled little finger opens slightly as the index rises.
    # Use the same interpolation as the tip to pin the skin to the
    # sheet, releasing it only after the graphite is clear.
    bear = pts.copy()
    brace = (1.-x/PIVOT)*toe
    bear[:,2] -= 22.*brace
    retreat = pts.copy()
    retreat[:,2] += 20.7*brace

    down(parent, m, pts, curl, ease, pinch, samples, quads)
    ob = mesh('Right_hand', pts, faces, m['skin'], parent, tone, pts*.001)
    load = G((x-21)/7)*G((z-31)/9.)*S(-6, -13, y)+.71*G((x-12)/6)*G((z-26)/7.)*S(13, 0, y)
    pallor(ob, load)
    attr(ob.data, "Pads", np.vstack(fields))
    pore = ob.data.attributes.new(PREFIX+'Sulci','FLOAT','POINT')
    pore.data.foreach_set('value',np.concatenate(sulci).astype(np.float32))
    fulcrum(ob, pts, curl, ease)
    shape(ob, 'Test pressure', pts+pinch, PINCH)
    shape(ob, 'Rock over little finger', bear, [(f, h/.022) for f, u, v, h in base.PENCIL_KEYS])
    shape(ob, 'Retreat', retreat, [(56, 0.), (57, .006), (61, .43), (65, .868), (70, 1.)])
    shape(ob, 'Wrist extension', pts+reach, [(r[0], max(0., (-r[1]-31.7)/15.8)) for r in GRIP_KEYS])
    shape(ob, 'Wrist lift', pts+lift, [(r[0], max(0., r[3])) for r in GRIP_KEYS])
    shape(ob, 'Settle and flex', pts+curl, [(row[0], row[3]) for row in GRIP_KEYS])
    shape(ob, 'Release pads', pts+ease, [(row[0], row[4]) for row in GRIP_KEYS])
    return ob


def fit_wrist(pts, curl, ease):
    """Reorient the proximal cross-sections into the sleeve as the
    fingertips sweep around the heel. Resolve against the inside of the
    cuff in its own frame. Three poses suffice over this small arc."""
    x, y, z = pts.T
    u = S(119., 167., x)*S(.8, 12., z)
    off = spline(PROXIMAL['Pad'], np.clip(x, 120., 186.))
    def correction(i):
        f, az, roll, flex, light = GRIP_KEYS[i]
        _, a, b, h = base.PENCIL_KEYS[i]
        pitch = math.asin(h*1000/PIVOT)
        R = np.array(Matrix.Rotation(radians(az), 3, 'Z')@Matrix.Rotation(pitch, 3, 'Y'))
        tip = 1000*np.array(base.sheet(a, b, h)-base.LOG_C)
        anchor = wrist_pose(i)
        w = (anchor-tip)@R
        direction = norm(np.array(base.ENGINEER_ELBOW-base.LOG_C)*1000-anchor)
        lateral = norm(np.cross(Z, direction))
        up = np.cross(direction, lateral)@R
        axis = direction@R
        normal = lateral@R
        rest = pts+flex*curl+light*ease
        target = (w+(x-150.)[:,None]*axis+(y-off[:,0])[:,None]*normal*.97+
                (z-off[:,1])[:,None]*up*.922)
        pos = rest+(target-rest)*u[:,None]
        station = np.sum((pos-w)*axis, axis=1)
        radial = pos-w-station[:,None]*axis
        limit = 30.36+1.2*S(3, 17, station)
        pinch = .69*np.logaddexp(0., (np.linalg.norm(radial, axis=1)-limit)/.69)
        return pos-rest-norm(radial)*(pinch*S(-14., -2., station)*S(.2, 7., z))[:,None]
    neutral = correction(5)
    return neutral, correction(0)-neutral, correction(10)-neutral


def wrist_pose(i):
    f, u, v, h = base.PENCIL_KEYS[i]
    _, az, _, flex, ease = GRIP_KEYS[i]
    angle = radians(az)
    pitch = math.asin(h*1000/PIVOT)
    R = Matrix.Rotation(angle, 3, 'Z')@Matrix.Rotation(pitch, 3, 'Y')
    centre = base.sheet(u, v, h)-base.LOG_C
    wrist = 1000*np.array(centre)+np.array(R@Vector((150., -1.5-flex, 39.+6.3*flex)))
    return wrist


# Sleeve, cuff and button
# -----------------------
def drape(i):
    """Outer sleeve lags the tab. The elbow can slide inside the last fold."""
    f = GRIP_KEYS[i][0]
    wrist = wrist_pose(i)
    follow = wrist_pose(max(0, i-1))
    tension = GRIP_KEYS[i][3]
    a = wrist+.16*(follow-wrist)
    b = np.array(base.ENGINEER_ELBOW-base.LOG_C)*1000
    t = norm(b-a)
    side = norm(np.cross(Z, t))
    up = np.cross(t, side)
    # Allow the elbow to follow the reach instead of stretching the arm.
    # The rounded end still surrounds the supplied elbow point.
    L = np.linalg.norm(wrist_pose(5)-b)
    def profile(x, angle, cuff, extra=0.):
        s, c = np.sin(angle), np.cos(angle)
        if cuff:
            r = 1.4*np.sin(2*angle+.07*x+tension*.6)+1.26*np.sin(5*angle-.07*x)
            r += 1.31*np.sin(3*angle-.18*x+.45*tension)*G((x-15)/21)
            tug = G((angle-2.12)/.48)*G((x-13.)/16.)
            r += tug*(.74*np.cos(16*angle+.11*x)-1.73)
            r += .65*np.sin(8*angle-.16*x)+.33*np.sin(.34*x-12*angle)
            press = G(((angle-2.12)/.26)**2)*G(((x-12.)/8.)**2)
            r = r*(1.-press)-.86*press-10.4*S(25.7, 35., x)
            # The button draws the cloth up. There is room at the
            # underside of the rolled edge for the flexing wrist.
            r += 1.11*G((angle-4.66)/.36)*G((x-1.)/9.1)
            r -= 1.49*G((angle-5.94)/.38)*G((x-25.)/5.3)
            r -= .71*G((angle-4.81)/.35)*G((x-26.)/5.8)
            w, h = 33.81+.06*x+r, 35.23+.058*x+r
        else:
            r = 2.6*np.sin(5*angle-.024*x)+1.8*np.cos(3*angle+.011*x)
            u = x-19*np.sin(2*angle+.5)+5*tension
            r += 5.3*np.sin(.147*u+.17*np.sin(.39*u))*G((x-69)/45)
            r += 3.5*np.sin(7*angle+.028*x)*G((x-92)/90)
            r += 4.25*np.sin(.104*x-4*angle+tension)*G((x-L+57)/54)
            r += .9*np.sin(11*angle+.068*x)*G((x-46)/49)
            r += .25*np.sin(27*angle+.177*x)*G((x-34)/21.)
            r -= 1.87*G((angle-2.04-.0027*x)/.091)
            r += 1.4*G((angle-5.94)/.375)*G((x-25.)/12.6)
            w, h = 42.3+13*x/L+r, 42.4+8*x/L+r
        p = a+x[..., None]*t+side*(c*(w+extra))[..., None]+up*(s*(h+extra))[..., None]
        low = .53 if cuff else 1.2
        p[..., 2] = low+np.logaddexp(0, (p[..., 2]-low)*.43)/.43
        return p
    res = SLEEVE_RES
    def tube(xs, ex, cuff):
        x, angle = np.meshgrid(xs, np.arange(res)*tau/res, indexing='ij')
        x = x+2.3*np.cos(2*angle)+.9*np.sin(5*angle)
        return profile(x, angle, cuff, np.asarray(ex)[:,None])
    def stitches():
        # Two slightly rippled rows of lock stitch, with small spaces.
        vertices = []
        faces = []
        for j in range(SEAM_COUNT):
            for z in range(CLOTH_STITCHES):
                ang0 = tau*z/CLOTH_STITCHES
                x, theta = np.meshgrid([0, .30, .75, 1], np.arange(4)*pi/2, indexing='ij')
                ang = ang0+.054*x
                xs = 32.5+j*4+2.3*np.cos(2*ang)+.9*np.sin(5*ang)+.36*np.sin(7*ang)
                p = profile(xs+.21*np.cos(theta), ang, False, .032+.18*np.sin(theta)-.23*np.cos(tau*x))
                faces.extend((np.array(grid(4, 4))+len(vertices)).tolist())
                vertices.extend(p.reshape(-1, 3))
        return np.asarray(vertices), faces
    # Turn the cloth back under the cuff and the sleeve, forming a closed
    # roll at each hem even from low across the desk.
    cuff = tube([28., 20., 12., 7., 1., -.2, .45, 1.9, 2.8, 3.3, 4.1, 6., 9., 11., 14., 17., 19., 22., 27., 31., 38., 44.],
              [-10., -2.6, -1.9, -1.8, -1.61, -.98, -.38, .06, 0, -.25, .02, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], True)
    sleeve = tube(np.r_[48.,36.,32.,26.,25.1,25.63,27,30,32.5,34.4,36.5,39,np.linspace(41.,L,SLEEVE_RINGS),L+9,L+21,L+32],
                np.r_[-18,-3.8,-3.4,-2.9,-1.3,-.43,.0,.23,-.18,.21,-.21,.06,np.zeros(SLEEVE_RINGS),-1,-6,-23],False)
    # The overlap of the white cuff is drawn up under the button.
    x, ang = np.meshgrid(np.linspace(1.6, 34, 21), np.linspace(1.81, 2.48, 19), indexing='ij')
    x += 2.3*np.cos(2*ang)+.9*np.sin(5*ang)
    tab = profile(x, ang, True, -.78+1.62*S(1.81, 1.99, ang)*S(2.48, 2.396, ang))
    pos = profile(np.array(12.), np.array(2.12), True, .83)
    axis = cos(2.12)*side+sin(2.12)*up
    yy = np.cross(axis, t)
    angle = np.arange(BUTTON_RES)*tau/BUTTON_RES
    button = np.stack([pos+axis*k+t*(np.cos(angle)*r)[:,None]+yy*(np.sin(angle)*r)[:,None]
                     for r, k in ((4.25, -.31), (4.98, .18), (5.05, .52), (5., 1.4), (4.62, 1.78),
                                  (4.19, 1.93), (3.86, 1.82), (3.53, 1.62), (3.2, 1.20), (2.65, 1.18))])
    # Recessed thread seats with a slightly skewed bridge of ivory cotton.
    along = t*.962+yy*.273
    across = np.cross(axis, along)
    angle = np.arange(16)*tau/16.
    recess = np.stack([pos+axis*k+along*(np.cos(angle)*r+v)[:,None]+across*(np.sin(angle)*r)[:,None]
                      for v in (-1.5, 1.5) for r, k in ((.79, 1.035), (.67, 1.21), (.53, 1.235))])
    seat = grid(3, 16, cap=True)
    seats = seat+[[v+48 for v in face] for face in seat]
    thread = []
    for off in (-.18, .13):
        u, phi = np.meshgrid(np.linspace(-1, 1, 9), np.arange(6)*tau/6, indexing='ij')
        thread.append(pos+(u*1.51)[...,None]*along+across*(off+.14*np.cos(phi)+.08*np.sin(u*6))[...,None]
                      +axis*(1.54+.15*np.sin(phi)-.39*u**4)[..., None])
    th = grid(9, 6)
    return {'cuff':(cuff, grid(len(cuff), res)), 'sleeve':(sleeve, grid(len(sleeve), res, cap=True)),
            'thread':stitches(), 'button':(button, grid(len(button), BUTTON_RES, cap=True)),
            'placket':(tab, grid(21, 19, loop=False)), 'seats':(recess, seats),
            'cord':(np.array(thread), th+[[v+54 for v in face] for face in th])}


def cloth_curve(ob, form, frames, j):
    """Interpolate successive cloth poses with shared velocities.
    A simple crossfade would stop the sleeve at every pose. Centered
    tangents let the heavier folds coast through each passing pose.
    """
    samples = range(max(0, j-2), min(j+3, len(frames)))
    keys = [(frames[k], float(k == j)) for k in samples]
    sk = shape(ob, 'Fold %02d'%frames[j], form, keys)
    act = ob.data.shape_keys.animation_data.action
    curve = act.fcurves.find(sk.path_from_id('value'))
    for point, i in zip(curve.keyframe_points, samples):
        point.handle_left_type = 'FREE'
        point.handle_right_type = 'FREE'
        u, v = point.co
        before = frames[i-1] if i else u-1.
        after = frames[i+1] if i+1 < len(frames) else u+1.
        slope = 0.
        if 0 < i < len(frames)-1 and abs(j-i) == 1:
            slope = (j-i)/(after-before)
        left = (u-before)/3.
        right = (after-u)/3.
        point.handle_left = (u-left, v-slope*left)
        point.handle_right = (u+right, v+slope*right)
    curve.update()


def clothing(m):
    frames = [row[0] for row in GRIP_KEYS]
    poses = [drape(i) for i in range(len(frames))]
    for part, (p, faces) in poses[0].items():
        ob = mesh(part, p, faces, m[part], aux=p*.001 if part in ('sleeve', 'cuff', 'placket') else None)
        ob.location = base.LOG_C
        for j, pose in enumerate(poses[1:], 1):
            cloth_curve(ob, pose[part][0], frames, j)


def build():
    coll = bpy.data.collections.new('PENCIL')
    bpy.context.scene.collection.children.link(coll)
    colours = palette()
    root, shaft = poses()
    pencil(shaft, colours)
    hand(root, colours)
    clothing(colours)
