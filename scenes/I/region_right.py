"""Pilot's unruled window, scene I. All coordinates are LM local.

Only the lower face of the crash bar, the glass and two narrow strips of
the pressure return reach the S6 lens. Keep the glazing, the nominal clear
opening and the bar axis shared with J. The camera in this assembly is
hardware. CAM_S6 belongs to base. No keys or lighting are created here.

velvet() sets how much of the moving surface the bar picks up. The
roll has an opaque backing and a thin bed of cut fibres. PILE_CROWN
keeps the half-tone silhouette on the 15 mm radius at the splice.
SEAL_PROFILE sets the pressure return. The factory glazing is unchanged.
"""
from math import pi, tau, sin, cos, exp, radians
from mathutils import Vector, Quaternion, Matrix
import bpy
import random
import base
import shared

# NUT_ANGLES gives offsets from each original socket's rotation.
# The two COIL_CLIPS values and WRAP_STATIONS are fractions along the
# lead and the beam respectively. Polar lap angles are in radians.
SEED = 1024425
CORNER_PRESS = (.68, 0., 1.)
CORNER_STEPS = 14
EDGE_STEPS = (93, 89, 22)
# Skived ends of the velvet meet along a bias on the sloping sill. Extra
# cross sections are offsets in millimetres from the edge of the overlap.
JOIN_STATION = 57
JOIN_LOFT = (-4.7, -3.2, -2., -1.1, -.60, -.35, -.20, -.112, -.056, 0.,
             .043, .099, .151, .219, .38, .59, .88, 1.4, 2.19, 3.1, 4.65)
NUTS_PER_EDGE = 12
NUT_ANGLES = (7, -13, 20)
COIL_CLIPS = (.372, .840)
COIL_STEPS = 560
COIL_PHASE = .915*192  # angle at the end of the shared lead
COIL_SAG = .009
SCREW_HALF_PITCH = (.033, .010)
WRAP_RADIUS = .015
PILE_DEPTH = .00080   # full nap from backing to outer tips
PILE_CROWN = .000172
LAP_ANGLES = (2.712, 2.712 + pi)
WRAP_SIDES = 112
WRAP_LENGTHS = 108
NAP_GROUPS = 1240
FIBRES_PER_TUFT = 7
WRAP_STATIONS = (.17, .85)
Z = Vector((0, 0, 1))
EYE = Vector(base.RIGHT_EYE)
CORNERS = tuple(Vector((-x, y, z)) for x, y, z in base.LM_WINDOW)
CENTRE = sum(CORNERS, Vector()) / 3
N = (CORNERS[1] - CORNERS[0]).cross(CORNERS[2] - CORNERS[0]).normalized()
if N.dot(EYE - CENTRE) < 0:
    N.negate()
A, B = map(Vector, base.LM_BAR)
AXIS = (B - A).normalized()
ROT = AXIS.to_track_quat("Z", "Y")


# Profile of the inside pressure return, millimetres from the inner pane.
# First coordinate is the inset from the nominal edge, second is lift toward
# the pilot. The 17.7 mm rounded toe leaves the outer seal's edge visible.
SEAL_PROFILE = (
    (4.42, .08), (16.20, .08), (16.78, .23), (17.31, .60), (17.61, 1.06),
    (17.72, 1.53), (17.70, 1.94), (17.57, 2.36), (17.38, 2.76),
    (17.02, 3.15), (16.63, 3.37), (16.36, 3.43), (16.19, 3.45),
    (16.06, 3.43), (16.02, 3.41), (15.93, 3.39), (15.79, 3.39),
    (15.63, 3.43), (15.56, 3.49), (15.32, 3.54), (15.05, 3.56),
    (14.55, 3.58), (13.82, 3.63), (9.36, 3.87), (8.39, 4.03),
    (7.7, 4.32), (7.19, 4.73), (6.65, 5.83), (6.12, 8.96),
    (5.76, 10.18), (5.23, 10.74), (3.92, 11.22), (1.84, 11.51),
    (-3.25, 11.56), (-3.25, 4.31), (3.70, 4.08), (4.42, 3.83)
)
INNER = tuple(EYE.lerp(p, base.LM_LPD_PANES[-1]) for p in CORNERS)
EDGES = tuple((INNER[(i+1)%3] - p).normalized() for i, p in enumerate(INNER))
RADIAL = tuple(N.cross(t) for t in EDGES)
WIPE_CENTRE = INNER[0].lerp(INNER[1], .559) + RADIAL[0]*.0127 + N*.00374
SEAL_UV = 'RIGHT_F.Bias'

# Construction helpers


def stock(name):
    return bpy.data.objects['RIGHT_W.' + name]


def turned(profile, sides, *, hollow=False):
    """Axial profile in millimetres. Return vertices and faces in metres."""
    verts = [(r*.001*cos(i*tau/sides), r*.001*sin(i*tau/sides), z*.001)
             for r, z in profile for i in range(sides)]
    faces = []
    for i in range(len(profile) if hollow else len(profile)-1):
        p = i*sides
        q = (p+sides)%len(verts)
        for j in range(sides):
            t = (j+1)%sides
            faces.append((p+j, p+t, q+t, q+j))
    if not hollow:
        faces.append(tuple(reversed(range(sides))))
        faces.append(tuple(range(len(verts)-sides, len(verts))))
    return verts, faces


def turned_ring(k, parent, name, p, q, profile, sides, mat):
    verts, faces = turned(profile, sides, hollow=True)
    part = k.mesh(name, verts, faces, mat, parent, smooth=True)
    part.location = p
    part.rotation_mode = 'QUATERNION'
    part.rotation_quaternion = q
    return part


def _new(tree, kind, label, x, y):
    node = tree.nodes.new("ShaderNode" + kind)
    node.location = x, y
    node.label = label
    return node


def _noise(tree, coord, label, pos, scale, detail):
    node = _new(tree, 'TexNoise', label, *pos)
    node.inputs['Scale'].default_value = scale
    node.inputs['Detail'].default_value = detail
    tree.links.new(coord, node.inputs['Vector'])
    return node.outputs['Fac']


def _range(tree, source, label, pos, low, high, start=.28, end=.72):
    scale = _new(tree, 'MapRange', label, *pos)
    for i, f in enumerate((start, end, low, high), 1):
        scale.inputs[i].default_value = f
    tree.links.new(source, scale.inputs[0])
    return scale.outputs[0]


def _elliptical_spot(tree, coord, label, centre, axes, size):
    # A soft elliptical smudge in object space. No decals on the glass.
    origin = _new(tree, 'VectorMath', label, -1420, -180)
    origin.operation = 'SUBTRACT'
    origin.inputs[1].default_value = centre
    link = tree.links.new
    link(coord, origin.inputs[0])
    join = _new(tree, 'CombineXYZ', 'Footprint', -915, -260)
    for j, (vec, r) in enumerate(zip(axes, size)):
        nd = _new(tree, 'VectorMath', '', -1180, -170-j*175)
        nd.operation = 'DOT_PRODUCT'
        nd.inputs[1].default_value = vec / r
        link(origin.outputs[0], nd.inputs[0])
        link(nd.outputs['Value'], join.inputs[j])
    dist = _new(tree, 'VectorMath', '', -750, -260)
    dist.operation = 'LENGTH'
    link(join.outputs[0], dist.inputs[0])
    return _range(tree, dist.outputs['Value'], 'Soft edge', (-550, -245), 1., 0., .22, 1.)


def finishes(k):
    return dict(
        alloy=bpy.data.materials['RIGHT_W.Bus'],
        boot=bpy.data.materials['RIGHT_W.Velvet'],
        black=k.mat('Stoved black', '272829', .33, .36, noise=290, bump=.00003),
        eye=k.mat('Coated optic', '131D24', .51, .086),
        web=k.mat('Support', '9E9A89', .49, .38, noise=142, bump=.000045),
        roll=k.mat('Velvet wrap', '18191C', .01, .56),
        rubbed=k.mat('Handled', '99978C', .87, .26, noise=346, bump=.000017),
        pile=k.mat('Nap', '242425', .02, .62, noise=1250, bump=.000055),
        housing=k.mat('Black anodised', '464643', .63, .38, noise=320, bump=.000027)
    )

# Window hardware and the pressure return


def captive_nuts(k, root, m):
    # One socket and one cupped washer, linked all around the frame.
    heads = [o for o in root.children if o.name.startswith('RIGHT_W.Captive nut')]
    assert len(heads) == 3*NUTS_PER_EDGE
    old = heads[0].data
    verts, faces = turned(((4.91, -5.5), (5.2, -5.17), (5.2, 5.02), (4.77, 5.5),
                        (2.83, 5.5), (2.50, 5.13), (2.50, 3.76), (2.25, 3.56)), 8)
    metal = k._geo('Captive head', verts, faces, m['alloy'], False)
    metal.materials.append(m['black'])
    for face in metal.polygons:
        if face.index >= 40:
            face.material_index = 1
    verts, faces = turned(((6.8, 2.1), (7.18, 2.4), (7.18, 3.82), (6.9, 4.04),
                        (5.05, 4.09), (4.86, 3.81), (4.86, 2.1)), 16, hollow=True)
    washer = k._geo('Cup washer', verts, faces, m['black'], True)
    rng = random.Random(SEED+1)
    for ob in heads:
        ob.data = metal
        ob.rotation_quaternion @= Quaternion(Z, radians(rng.choice(NUT_ANGLES)))
        k._obj('Seat', washer, (0, 0, 0), (0, 0, 0), ob)
    if not old.users:
        bpy.data.meshes.remove(old)


def rebate_surface(k):
    m = k.mat('Glare return', '18191B', .018, .68)
    tree = m.node_tree
    link = tree.links.new
    bs = tree.nodes.get('Principled BSDF')
    bs.location = (100, 260)
    inp = bs.inputs
    inp['Specular IOR Level'].default_value = .37
    inp['Specular Tint'].default_value = (.87, .93, 1., 1.)
    inp['Sheen Tint'].default_value = (.561, .684, .842, 1.)
    inp['Sheen Roughness'].default_value = .52
    coord = _new(tree, 'TexCoord', 'Inner rebate', -1700, 300).outputs['Object']
    patch = _noise(tree, coord, 'Brushing', (-1400, 470), 84, 3.5)
    # Nap on the return is combed along the window edge. Use metres
    # along and across the actual seal profile, also at the folded joint.
    direction_uv = _new(tree, 'UVMap', 'Cut of velvet', -1840, -28)
    direction_uv.uv_map = SEAL_UV
    nap = _new(tree, 'VectorMath', 'Lay of fibres', -1630, 0)
    nap.operation = 'MULTIPLY'
    nap.inputs[1].default_value = (.345, 1., 1.)
    link(direction_uv.outputs['UV'], nap.inputs[0])
    grain = _noise(tree, nap.outputs[0], 'Flock', (-1400, 150), 3450, 2.15)
    slant = Quaternion(N, .167)
    wipe = _elliptical_spot(tree, coord, 'Wiped dust', WIPE_CENTRE,
                            (slant@EDGES[0], slant@RADIAL[0], N), (.0104, .00265, .00159))
    contrast = _new(tree, 'MixRGB', 'Pressure', -1090, 380)
    contrast.inputs[0].default_value = .755
    link(patch, contrast.inputs[1])
    link(grain, contrast.inputs[2])
    tint = _new(tree, 'MixRGB', 'Black velvet paint', -320, 680)
    link(_range(tree, contrast.outputs[0], 'Pockets', (-535, 690), 0, 1, .32, .65), tint.inputs[0])
    tint.inputs[1].default_value = shared._rgba('1C212A')
    tint.inputs[2].default_value = shared._rgba('2D3138')
    # Directional polish along the rebate. Sweep the pile without putting
    # a stain or an extra reflecting surface in the pilot's field of view.
    drag = _new(tree, 'VectorMath', 'Across wipe', -1160, 755)
    drag.operation = 'DOT_PRODUCT'
    drag.inputs[1].default_value = slant@RADIAL[0]
    link(coord, drag.inputs[0])
    fine = _noise(tree, drag.outputs['Value'], 'Fine brushing', (-925, 762), 1050, 2.)
    streak = _new(tree, 'Math', 'Nap pressed by cuff', -654, 958)
    streak.operation = 'MULTIPLY'
    link(fine, streak.inputs[0])
    link(wipe, streak.inputs[1])
    mark = _new(tree, 'MixRGB', 'Burnish', -92, 843)
    link(_range(tree, streak.outputs[0], 'Sweep', (-363, 1030), 0., 1., .01, .93), mark.inputs[0])
    link(tint.outputs[0], mark.inputs[1])
    mark.inputs[2].default_value = shared._rgba('484D54')
    link(mark.outputs[0], inp['Base Color'])
    direction = _new(tree, 'Math', 'Lay flat', -340, 40)
    direction.operation = 'MULTIPLY_ADD'
    link(wipe, direction.inputs[0])
    direction.inputs[1].default_value = -.154
    link(contrast.outputs[0], direction.inputs[2])
    link(_range(tree, direction.outputs[0], 'Soft nap', (-131, 210), .077, .254, .30, .69), inp['Sheen Weight'])
    link(_range(tree, direction.outputs[0], 'Thumb polish', (-131, 460), .325, .77, .21, .66), inp['Roughness'])
    bump = _new(tree, 'Bump', 'Nap', -135, -190)
    bump.inputs['Distance'].default_value = .000073
    bump.inputs['Strength'].default_value = .54
    link(grain, bump.inputs['Height'])
    link(bump.outputs['Normal'], inp['Normal'])
    return m


def section_ring(u, z):
    # Follow the rounded corners of this slightly scalene triangle. The
    # mitres move with the inset so that even the tight corner never folds.
    corners = []
    for j, p in enumerate(INNER):
        left, right = RADIAL[j-1], RADIAL[j]
        corners.append(p + (left+right)*(u/(1.+left.dot(right))) + N*z)
    for j, p in enumerate(corners):
        end = corners[(j+1)%3]
        c0 = p.lerp(corners[j-1], .057)
        c1 = p.lerp(end, .057)
        for i in range(CORNER_STEPS+1):
            t = i/CORNER_STEPS
            compressed = CORNER_PRESS[j]*sin(t*pi)**2
            yield c0.lerp(p, t).lerp(p.lerp(c1, t), t) - compressed*(.28*z*N+.026*u*RADIAL[j])
        c2 = end.lerp(p, .057)
        for t, lap in seal_stations(j, u, z, 1000.*(c2-c1).length):
            pt = c1.lerp(c2, t)
            wave = sin(t*pi)**2 * (sin(22*t+j) + .63*cos(59*t-2*j) + .17*cos(122*t))
            raised = .000043*wave
            roll = .000029*wave
            # Bias-cut joint, depressed at its bed with the pile standing
            # up either side. Almost flat where tucked back against glass.
            if lap is not None:
                relief = (.213*exp(-((lap+.26)/.34)**2) - .143*exp(-((lap-.06)/.139)**2)
                          + .081*exp(-((lap-.49)/.54)**2) + .050*exp(-((lap+1.)/1.89)**2))
                outer = min(1., z/.0035)*max(0., min(1., (u-.0048)/.004))
                raised += .001*relief*outer
                roll -= .000112*outer*exp(-((lap-.30)/1.54)**2)
            elif j == 0:
                # Shallow pressure mark under the short wipe.
                d = (pt-WIPE_CENTRE).dot(EDGES[0])
                flat = exp(-(d/.0087)**2 - ((u-.0127-.17*d)/.0038)**2)
                raised -= .000095*flat*min(1., z/.0034)
                roll -= .000099*flat
            if j == 1:
                # On the sloping sill the inner lip is crimped behind the
                # shared 19 mm seal. Its tangent at the pane is only 11 mm
                # inboard. Keep that sight line clear across the splice.
                tuck = min(1., t/.20, (1.-t)/.20)
                roll -= max(0., u-.0034)*.536*tuck*tuck*(3.-2.*tuck)
            yield pt + raised*N + roll*RADIAL[j]


def seal_stations(j, u, z, run_mm):
    for i in range(1, EDGE_STEPS[j]):
        t = i/EDGE_STEPS[j]
        if j == 1 and i == JOIN_STATION:
            # A slight waviness in the cut across the roll.
            w = .054*sin(843*u + 256*z) + .035*cos(1934*u+91*z)
            for mm in JOIN_LOFT:
                yield t+(mm+w)/run_mm, mm
        else:
            yield t, None


def pressure_seal(k, root, m):
    # Preserve the compressed stock gasket underneath the lip.
    seal = stock('Seal').data.splines[0]
    for i, p in enumerate(seal.points):
        p.radius = 1.-.082*CORNER_PRESS[i//10]*sin(pi*(i%10)/9)
    verts, faces = [], []
    for u, z in SEAL_PROFILE:
        verts.extend(section_ring(.001*u, .001*z))
    count = len(verts)//len(SEAL_PROFILE)
    for i in range(len(SEAL_PROFILE)):
        j = i*count
        q = (i+1)*count % len(verts)
        for a in range(count):
            b = (a+1)%count
            faces.append((j+a, q+a, q+b, j+b))
    lip = k.mesh('Seal welt', verts, faces, rebate_surface(k), root, smooth=True)
    lay_of_velvet(lip.data, verts, count)
    lip.data.materials.append(m['boot'])
    for f in lip.data.polygons:
        if f.index//count == 15:  # floor of the pressed channel
            f.material_index = 1


def lay_of_velvet(mesh, verts, count):
    # Unroll the pressure return along its centreline. Measure the small
    # distances across the channel too, without stretching around the toe.
    import numpy as np
    profile = np.asarray(SEAL_PROFILE) * .001
    xyz = np.asarray(verts).reshape(len(profile), count, 3)

    def distances(curve):
        closed = np.vstack((curve, curve[0]))
        length = np.linalg.norm(np.diff(closed, axis=0), axis=1)
        return np.r_[0., length.cumsum()]

    # Use the same winding as pressure_seal(). Split the last loop in
    # each direction so the UVs continue forward over the closing quad.
    uv = mesh.uv_layers.new(name=SEAL_UV)
    grid = np.stack(np.meshgrid(distances(xyz[21]), distances(profile)), axis=-1)
    loops = np.stack((grid[:-1, :-1], grid[1:, :-1], grid[1:, 1:], grid[:-1, 1:]), axis=2)
    uv.data.foreach_set('uv', loops.astype('f').ravel())


def flush_head(k, root, basis, pos, roll, metal, bed):
    """Slotted 3 mm heads set in a shallow black swage. The slot is open."""
    q = basis @ Quaternion(Z, radians(roll))
    k.cyl('Swage', pos, .00184, .000286, bed, root, q, n=32, bevel=.000088)
    # A shallow depression under the two halves reads dark through the cut.
    turned_ring(k, root, 'Rim', pos, q, (
        (1.535,.096), (1.694,.095), (1.762,.122), (1.751,.187),
        (1.687,.227), (1.632,.234), (1.542,.19)), 32, metal)
    verts, faces = [], []
    for sign in (-1,1):
        p = len(verts)
        n = 21
        for height, rad in ((.082,1.44),(.223,1.443),(.374,1.288)):
            for i in range(n):
                a = .151 + (pi-.302)*i/(n-1)
                verts.append((sign*rad*.001*cos(a), sign*rad*.001*sin(a),height*.001))
        for j in range(2):
            for i in range(n):
                a = p+j*n+i
                b = p+j*n+(i+1)%n
                faces.append((a,b,b+n,a+n))
        faces.append(tuple(range(p+2*n,p+3*n)))
        faces.append(tuple(reversed(range(p,p+n))))
    cap = k.mesh('Retainer head', verts, faces, metal, root, bevel=.000027)
    cap.location = pos
    cap.rotation_mode = 'QUATERNION'
    cap.rotation_quaternion = q


def aged_alloy(k, title, low, high, rough):
    """Change the reflection width where the retaining strip was drawn
    through the die. Isolated rubs reach the satin surface under the dye.
    """
    mat = k.mat(title, low, .69, rough)
    tree = mat.node_tree
    inp = tree.nodes['Principled BSDF'].inputs
    link = tree.links.new
    coord = _new(tree, 'TexCoord', 'Keeper coordinates', -1280, 203).outputs['Object']
    axis = _new(tree,'VectorMath','Brush along keeper',-1095,230)
    axis.operation = 'MULTIPLY'
    axis.inputs[1].default_value = (.102, 1., 1.)
    link(coord,axis.inputs[0])
    rubbed = _noise(tree,coord,'Finger rub',(-852, 482),184.,3.1)
    drawn = _noise(tree,axis.outputs[0],'Drawn satin',(-852, 169),4360.,2.25)
    mod = _new(tree,'MixRGB','Turn marks',-602,301)
    mod.inputs[0].default_value = .57
    link(rubbed,mod.inputs[1])
    link(drawn,mod.inputs[2])
    colour = _new(tree,'MixRGB','Dye',-196,470)
    tint = _range(tree,mod.outputs[0],'Worn areas',(-400,535),0.,1.,.472,.74)
    link(tint,colour.inputs[0])
    colour.inputs[1].default_value = shared._rgba(low)
    colour.inputs[2].default_value = shared._rgba(high)
    link(colour.outputs[0],inp['Base Color'])
    gloss = _range(tree,mod.outputs[0],'Interrupted satin',(-414,183),rough+.126,rough-.119,.30,.68)
    link(gloss,inp['Roughness'])
    relief = _new(tree,'Bump','Die marks',-161,-184)
    relief.inputs['Strength'].default_value = .32
    relief.inputs['Distance'].default_value = .000019
    link(drawn, relief.inputs['Height'])
    link(relief.outputs[0],inp['Normal'])
    return mat


def keeper_strips(k, root):
    """Short blackened metal keepers pressed into the exposed velvet behind
    the rounded inner lip. Mounted on the return only, clear of the panes.
    """
    metal = k.mat('Satin heads', '858888', .76, .39, noise=690, bump=.000017)
    dark = aged_alloy(k,'Anodised keeper','30393D','586065',.398)
    silver = aged_alloy(k,'Keeper lower','828B8E',shared.DURAL,.32)
    steel = k.mat('Seat lower', 'CDD0CC', .71, .30, noise=581, bump=.000026)
    bed = k.mat('Swaged seat', '101519', .16, .63)
    # Edge, midpoint, offset across welt (mm), length, clamp station, screw roll.
    for j, t, u, length, delta, roll in ((0,.522,12.86,36.1,11.4,28),
                                         (0,.608,12.22,44.2,-10.9,-11),
                                         (1,.610,15.09,27.3,-2.2,73)):
        body = silver if j else dark
        edge = EDGES[j]
        if j:
            # Seat on the inclined land of the stock seal. Keep both
            # corners inside the tangent from the camera to the gasket.
            across = (.581*RADIAL[j]-.814*N).normalized()
            center = CORNERS[j].lerp(CORNERS[j+1], t)+RADIAL[j]*(u*.001)+N*.02490
        else:
            across = (RADIAL[j]-.054*N).normalized()
            center = (INNER[j].lerp(INNER[j+1], t) + RADIAL[j]*(u*.001) +
                      N*((3.63 + .054*(13.82-u))*.001))
        normal = edge.cross(across)
        q = Matrix((edge,across,normal)).transposed().to_quaternion()
        v, f = [], []
        section = ((-2.51,-.19), (2.57,-.19), (2.57,.21), (2.52,.331),
                   (2.41,.403), (2.30,.429), (2.19,.439), (2.05,.413),
                   (1.91,.376), (1.71,.371), (-1.65,.365), (-2.04,.355),
                   (-2.32,.318), (-2.45,.252), (-2.51,.143))
        n = len(section)
        for i,(dx, scale, h) in enumerate(((-length/2,.76,-.33),(-length/2+.27,.90,-.16),
                (-length/2+.56,.97,-.063),(-length/2+1.14,1.,-.017),
                (-length/2+2.5,1.,0.),(delta,1.,-.012),
                (length/2-2.5,1.,0.),(length/2-1.31,1.,-.006),
                (length/2-.72,.967,-.032),(length/2-.31,.89,-.16),(length/2,.748,-.33))):
            for ii,(y,z) in enumerate(section):
                v.append((dx*.001, (y*scale+sin(458*t+dx*.45)*.014)*.001, (z+h)*.001))
                if i:
                    a = (i-1)*n+ii
                    b = (i-1)*n+(ii+1)%n
                    f.append((a,b,b+n,a+n))
        f.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
        ret = k.mesh('Keeper', v, f, body, root, smooth=True)
        ret.location = center
        ret.rotation_mode = 'QUATERNION'
        ret.rotation_quaternion = q
        if j:
            # Rolled edge tucked just under the turned-down lip.
            # A slight flattening in the crimp over the head.
            vec = [(x*.001, .00222, .000313-.000036*exp(-((x-delta)/2.1)**2))
                   for x in range(-12,13)]
            wire = k.tube('Rolled edge', vec, .000229, steel, ret, res=3)
            for idx in (0, -1):
                wire.data.splines[0].points[idx].radius = .36
        flush_head(k, root, q, center+delta*.001*edge+.00039*normal,
                   roll, steel if j else metal, bed)


def heater_buses(k):
    # The outer conductor lies just inside its glass and the inner one
    # bears on the inner seating. Neither sits on the hull's heater track.
    wire = stock('Wire')
    wire.location = N*.0239
    for j, ob in enumerate((stock('Heater'), stock('Heater.001'))):
        ob.location = N*(.0011 if not j else .0016)
        pts = ob.data.splines[0].points
        a = Vector(pts[j*10 + 9].co[:3])
        b = Vector(pts[j*10 + 10].co[:3])
        edge = (b-a).normalized()
        spot = a.lerp(b, .247 if not j else .715)
        mat = k.mat('Strip '+str(j+1), shared.DURAL, .84, .268)
        ob.active_material = mat
        tree = mat.node_tree
        tex = _new(tree, 'TexCoord', 'Strip coordinates', -1650, 130).outputs['Object']
        bruise = _elliptical_spot(tree, tex, 'Dull spot', spot, (edge, N.cross(edge), N), (.012, .007, .008))
        bs = tree.nodes.get('Principled BSDF')
        tree.links.new(_range(tree, bruise, 'Satin', (-325, 120), .268, .472, .0, 1.), bs.inputs['Roughness'])

# The crash bar and its velvet sleeve


def ferrules(k, root, m):
    for j, pt in enumerate((A, B)):
        towards = AXIS if not j else -AXIS
        rot = towards.to_track_quat('Z', 'Y')
        k.cyl('Socket', pt+towards*.009, .021, .039, m['black'], root, rot, bevel=.0016)
        k.cyl('Flange', pt+towards*.024, .0222, .0048, m['alloy'], root, rot, bevel=.00064)
        foot = (CORNERS[0].lerp(CORNERS[1], .293) if not j else
                CORNERS[1].lerp(CORNERS[2], .922))
        foot = CENTRE.lerp(foot, 1.115) + N*.05
        k.rod('Pillar', foot, pt+towards*.012, .0127, m['web'], root, n=24)
        k.cyl('Pin', pt+towards*.012 + N*.018, .0062, .006, m['alloy'],
              root, N.to_track_quat('Z', 'Y'), n=6, bevel=.00032)
    k.box('Clamp flat', A+AXIS*.008+ROT@Vector((-.0199, 0, 0)),
          (.0033, .017, .022), m['rubbed'], root, ROT, .0011)


def blind_stitch(k, grip, length):
    """Short, slightly sunken stitches in the folded edge of the sleeve.
    In the turned-down end of the seam the thread sinks into the pile.
    """
    rng = random.Random(SEED+33)
    thread = k.mat('Waxed cotton', '38383B', .033, .49, noise=1750, bump=.000034)
    inp = thread.node_tree.nodes['Principled BSDF'].inputs
    inp['Sheen Weight'].default_value = .23
    inp['Sheen Tint'].default_value = (.62,.67,.81,1)
    v, f = [], []
    z = .527*length
    while z < .761*length:
        pitch = rng.uniform(.00305, .00360)
        span = pitch - rng.uniform(.00031, .0008)
        slope = rng.uniform(-.011, .011)
        a0 = LAP_ANGLES[0]+rng.uniform(.049, .073)+.0035*cos(186*z)
        flatten = rng.uniform(.80, 1.03)
        depth = rng.uniform(-.000024, .000021)
        # The overlap tents slightly at one pulled stitch. Pressing
        # against the bar has buried a few of its neighbours.
        depth -= .000097 * exp(-((z/length-.667)/.018)**2)
        depth += .000095 * exp(-((z/length-.619)/.012)**2)
        depth -= .000081 * exp(-((z/length-.595)/.011)**2)
        run = len(v)
        for j,u in enumerate((0., .036, .112, .238, .457, .66, .839, .938, .982, 1.)):
            t = (z+span*u)/length
            a, relief = lap_section(t, a0+slope*u+.0024*sin(u*5+z*433))
            radial = Vector((cos(a), sin(a), 0.))
            arc = Z.cross(radial)
            sink = .00031 * (2.*u-1.)**8
            r = wrap_section(t,a)+relief+depth-sink+.000013*cos(11*u)
            center = radial*r+Z*(length*(t-.5))
            for h in range(7):
                angle = tau*h/7
                v.append(center+radial*(.000091*cos(angle)*flatten) + arc*(.000119*sin(angle)))
                if j:
                    i = run+(j-1)*7
                    q = i+(h+1)%7
                    f.append((i+h, q, q+7, i+h+7))
        z += pitch
    k.mesh('Recessed stitching', v, f, thread, grip, smooth=True)


def burnished_edge(tree, tex, gloss, bs):
    """A narrow band of polished binder beyond the fold can pick up the
    moving terrain at grazing angles. All reflections come from the set.
    """
    link = tree.links.new
    side = _new(tree, 'VectorMath', 'Downward turn', -1125, -602)
    side.operation = 'DOT_PRODUCT'
    side.inputs[1].default_value = (cos(4.46), sin(4.46), 0.)
    link(tex,side.inputs[0])
    zone = _range(tree, side.outputs['Value'], 'Burnished edge', (-875,-602), 0.,1.,.01307,.01478)
    zone.node.interpolation_type = 'SMOOTHSTEP'
    coat = _new(tree, 'MixRGB', 'Folded under', -270, 110)
    link(zone, coat.inputs[0])
    link(gloss, coat.inputs[1])
    coat.inputs[2].default_value = (.70,.70,.70,1)
    link(coat.outputs[0], bs.inputs['Coat Weight'])
    # Only the short nap bends light at the polished fold.
    clear = _range(tree, zone, 'Glazed fold', (-270,-475),.235,.064,.0,1.)
    link(clear, bs.inputs['Coat Roughness'])


def velvet(mat):
    # Two scales of pile. Squeeze marks flatten some fibres, exposing the
    # binder. A weak, smoother lobe catches the real moving terrain, mainly
    # on the downward-facing grazing edge. No animated texture or extra lamp.
    tree = mat.node_tree
    link = tree.links.new
    bs = tree.nodes.get('Principled BSDF')
    bs.location = (0, 200)
    inp = bs.inputs
    inp['Specular IOR Level'].default_value = .24
    inp['Coat IOR'].default_value = 1.42
    inp['Sheen Tint'].default_value = (.61, .72, .83, 1)
    inp['Sheen Roughness'].default_value = .51
    tex = _new(tree, 'TexCoord', 'Sleeve, metres', -1690, 300).outputs['Object']
    lay = _new(tree, 'VectorMath', 'Rub around the tube', -1480, 380)
    lay.operation = 'MULTIPLY'
    lay.inputs[1].default_value = (.76, 1.2, 2.2)
    link(tex, lay.inputs[0])
    wear = _noise(tree, lay.outputs[0], 'Polished nap', (-1230, 420), 61., 4.0)
    pile = _noise(tree, tex, 'Tufts', (-1230, -100), 2880., 2.)
    press = _new(tree, 'MixRGB', 'Flattened islands', -985, 120)
    press.inputs[0].default_value = .53
    link(wear, press.inputs[1])
    link(pile, press.inputs[2])
    v = press.outputs[0]
    sheen = _range(tree, v, 'Ruffled', (-530, -440), .017, .098, .36, .63)
    link(sheen, inp['Sheen Weight'])
    polish = _range(tree, wear, 'Burnished', (-530, 85), .176, .019, .255, .586)
    burnished_edge(tree, tex, polish, bs)
    link(_range(tree, v, 'Flock', (-530, 410), .358, .780, .34, .67), inp['Roughness'])
    dye = _new(tree, 'MixRGB', 'Charcoal in the shadows', -275, 570)
    dye.inputs[1].default_value = shared._rgba('17191E')
    dye.inputs[2].default_value = shared._rgba('2D3137')
    link(_range(tree, v, 'Carbon', (-530, 695), 0., 1., .37, .61), dye.inputs[0])
    link(dye.outputs[0], inp['Base Color'])
    grain = _new(tree, 'Bump', 'Cut pile', -245, -210)
    grain.inputs['Strength'].default_value = .37
    grain.inputs['Distance'].default_value = .000042
    link(pile, grain.inputs['Height'])
    link(grain.outputs['Normal'], inp['Normal'])
    fibre_coverage(tree, bs)


def fibre_coverage(tree, bs):
    # Approximate the coverage of the pile on each side of the cylinder
    # as the line of sight approaches tangency. The dark backing
    # underneath the wrap stays opaque. With Blend .5, Facing is
    # 1 - abs(cos incidence). Near tangency the depth reached in the
    # pile is approximately radius * cos(incidence)**2 / 2.
    layer = _new(tree, 'LayerWeight', 'Nap at grazing incidence', -390, -775)
    layer.inputs['Blend'].default_value = .5
    reach = (2*PILE_DEPTH / WRAP_RADIUS)**.5
    alpha = _range(tree, layer.outputs['Facing'], 'Density through pile', (-150, -762),
                   1., 0., 1.-reach, 1.)
    alpha.node.interpolation_type = 'SMOOTHSTEP'
    air = _new(tree, 'BsdfTransparent', 'Between fibres', 158, -645)
    mix = _new(tree, 'MixShader', 'Cut velvet', 472, 30)
    output = tree.nodes.get('Material Output')
    output.location = (738, 30)
    link = tree.links.new
    link(alpha, mix.inputs[0])
    link(air.outputs[0], mix.inputs[1])
    link(bs.outputs[0], mix.inputs[2])
    link(mix.outputs[0], output.inputs[0])


def wrap_section(t, a):
    """Polar cross section in sleeve coordinates. t is axial position [0,1]."""
    wav = sin(11*t + a) + .51*sin(37*t-3*a) + .25*cos(113*t+2*a)
    radius = WRAP_RADIUS + PILE_CROWN - .000033 + .000017*wav
    for th, u, length in ((3.25, .515, .043), (3.53, .43, .029), (2.45, .78, .06)):
        radius -= .00015 * exp(-((t-u)/length)**2 - 4*(1.-cos(a-th)))
    return radius


def lap_section(t, angle):
    # Two long overlapped edges. The outer wrap has lifted slightly where
    # a glove has tugged across the hem. The opposite lap is pressed flat.
    u, width = (.617, .029)
    lifted = exp(-((t-u)/width)**2)
    for j, seam in enumerate(LAP_ANGLES):
        d = angle - seam
        if abs(d) < .17:
            a = angle + (.009*sin(19*t) + .003*cos(84*t) +
                .002*sin(257*t) - .013*lifted) * (1 - (abs(d)/.17)**2)**2
            h = (.000133 + (0 if j else .000226*lifted)) * exp(-((d-.02)/.029)**2)
            h -= .000102*exp(-((d+.010)/.013)**2)
            h -= .000026*exp(-((d-.076)/.023)**2)
            return a, h
    return angle, 0.


def wrap(k, grip, m):
    """Retain the original grip object, axis and end stations. Roll the hems."""
    velvet(m['roll'])
    L = (B-A).length * (WRAP_STATIONS[1]-WRAP_STATIONS[0])
    vr, faces = [], []
    angles = [tau*i/WRAP_SIDES for i in range(WRAP_SIDES)]
    for seam in LAP_ANGLES:
        angles = [a for a in angles if abs(a-seam) > .129]
        angles.extend(seam + q for q in (-.11, -.08, -.05, -.031, -.019, -.013, -.01,
                       -.006, -.003, .002, .009, .022, .04, .062, .077, .094, .11))
    angles.sort()
    count = len(angles)
    hem = [(0., .00186), (.00014, .0011), (.00036, .0006), (.00086, .00019),
           (.00131, .000046), (.00185, 0.)]
    rings = (hem + [(.002 + (L-.004)*i/WRAP_LENGTHS, 0.) for i in range(1, WRAP_LENGTHS)]
             + [(L-z, r) for z, r in reversed(hem)])
    for i, (z, fold) in enumerate(rings):
        for j, th in enumerate(angles):
            a, relief = lap_section(z/L, th)
            r = wrap_section(z/L, a) + relief - fold
            vr.append((r*cos(a), r*sin(a), z-.5*L))
            if i:
                p = (i-1) * count
                q = p + (j+1)%count
                faces.append((p+j, q, q+count, p+j+count))
    faces.extend((tuple(reversed(range(count))), tuple(range(len(vr)-count, len(vr)))))
    old = grip.data
    grip.data = k._geo("Grip sleeve", vr, faces, m["roll"], True)
    grip.data.polygons[-1].use_smooth = False
    grip.data.polygons[-2].use_smooth = False
    if not old.users:
        bpy.data.meshes.remove(old)
    k.cyl('Cotton backing', (0, 0, 0), WRAP_RADIUS + PILE_CROWN - PILE_DEPTH,
          L-.0019, m['boot'], grip, n=96)
    return L


def flock(k, grip, m, L):
    # Backlit bundles rooted into the cloth on the underside. Cut towards
    # the same end as the cloth. One mesh for all the fibre tips.
    rng = random.Random(SEED)
    U = rng.uniform
    vr, faces = [], []
    for _ in range(NAP_GROUPS):
        a0 = U(4.33, 4.69)
        t0 = U(.266, .80)
        lean = U(-.52, .59)
        length = U(.000268, .000447)
        for _ in range(FIBRES_PER_TUFT):
            a = a0 + U(-.059, .059)
            t = t0 + U(-.00095, .00095)
            r = wrap_section(t, a)
            axis = Vector((cos(a), sin(a), 0))
            tangent = Vector((-sin(a), cos(a), 0))
            p = axis*(r-PILE_DEPTH-.000034) + Z*((t-.5)*L)
            length1 = length*U(.71, 1.23) + PILE_DEPTH-.000443
            tip = p + length1*(axis + Z*(lean+U(-.26, .34)) + tangent*U(-.22, .44))
            half = U(.000008, .000015)*(Z+tangent*U(-.48, .59))
            i = len(vr)
            vr.extend((p-half, p+half, tip+half*.35, tip-half*.35))
            faces.append((i, i+1, i+2, i+3))
    k.mesh('Raised pile', vr, faces, m['pile'], grip)


def hem_tape(k, side, grip, z):
    """Rubbed black binding. The thumb and finger wear different ends."""
    mat = k.mat('Binding '+str(side+1), '272627', .045, .41)
    tree = mat.node_tree
    link = tree.links.new
    inp = tree.nodes['Principled BSDF'].inputs
    tex = _new(tree, 'TexCoord', 'Local binding', -1640, 240).outputs['Object']
    angle, delta = ((2.76, .0032), (3.57, -.0036))[side]
    rad = Vector((cos(angle), sin(angle), 0))
    roll = Z.cross(rad)
    q = Quaternion(rad, (-.31, .157)[side])
    spot = _elliptical_spot(tree, tex, 'Glove contact', rad*.01529+Z*delta,
                        (q@roll, q@Z, rad), (.0049, .00186, .00155))
    scratch = _noise(tree, tex, 'Tiny abrasions', (-1150, 320), 2260, 2.6)
    wear = _new(tree, 'Math', 'Broken burnish', -346, 90)
    wear.operation = 'MULTIPLY'
    link(spot, wear.inputs[0])
    link(scratch, wear.inputs[1])
    shade = _new(tree, 'MixRGB', 'Exposed binding', -160, 380)
    shade.inputs[1].default_value = shared._rgba('222224')
    shade.inputs[2].default_value = shared._rgba('655F55')
    link(wear.outputs[0], shade.inputs[0])
    link(shade.outputs[0], inp['Base Color'])
    link(_range(tree, wear.outputs[0], 'Rub', (-160, 64), .42, .188, .0, .69), inp['Roughness'])
    profile = ((14.62, -5.12), (14.99, -5.12), (15.21, -4.93), (15.29, -4.69),
             (15.29, 4.69), (15.21, 4.93), (14.99, 5.12), (14.62, 5.12))
    turned_ring(k, grip, 'Wrap end', (0, 0, z), Quaternion(), profile, 48, mat)


def crash_bar(k, m):
    beam = stock('Crash bar')
    dural = k.mat('Drawn Dural', shared.DURAL, .84, .293)
    tree = dural.node_tree
    tex = _new(tree, 'TexCoord', 'Tube coordinates', -1350, 320)
    stretch = _new(tree, 'VectorMath', 'Drawn along beam', -1130, 220)
    stretch.operation = 'MULTIPLY'
    stretch.inputs[1].default_value = (1., 1., .029)
    tree.links.new(tex.outputs['Object'], stretch.inputs[0])
    grain = _noise(tree, stretch.outputs[0], 'Brushing', (-830, 210), 3150, 2.)
    inp = tree.nodes['Principled BSDF'].inputs
    tree.links.new(_range(tree, grain, 'Satin', (-450, 150), .241, .381), inp['Roughness'])
    beam.active_material = dural
    grip = stock('Grip')
    L = wrap(k, grip, m)
    flock(k, grip, m, L)
    blind_stitch(k, grip, L)
    for side in range(2):
        hem_tape(k, side, grip, (2*side-1)*(.5*L-.0059))

# Fixed data camera and power lead


def recessed_camera(k, root, m):
    # The shared mount and Objective origins, the bracket station and
    # the scene camera remain fixed. The factory cylinder reaches through
    # both panes. Recess the barrel into a sloping face clear of the bus.
    body = stock('Camera mount')
    normal = body.rotation_euler.to_matrix().transposed() @ N
    depth = (body.location-CORNERS[0]).dot(N)
    for vertex in body.data.vertices:
        if vertex.co.y < 0:
            vertex.co.y = (.071-depth-normal.x*vertex.co.x-normal.z*vertex.co.z)/normal.y
    body.data.update()
    body.modifiers[0].width = .0042
    body.modifiers[0].segments = 3
    body.active_material = m['black']

    # Low rectangular film back with a lid and retainer. The lens
    # points down the same bearing as the documented right-window view.
    k.box('Cassette joint', (0, .0503, -.002), (.092, .003, .106),
          m['boot'], body, bevel=.00095)
    k.box('Magazine', (0, .065, -.002), (.089, .028, .103),
          m['housing'], body, bevel=.0045)
    k.box('Lid', (0, .0795, -.002), (.082, .0034, .094),
          m['black'], body, bevel=.00138)
    k.box('Catch', (-.042, .077, .024), (.011, .009, .024),
          m['rubbed'], body, bevel=.0016)
    k.box('Release', (-.043, .081, .019), (.008, .005, .012), m['web'], body, bevel=.001)
    for sign in (-1, 1):
        k.box('Hinge tab', (.044, .067, .031*sign), (.006, .02, .013), m['black'], body, bevel=.0012)
        k.cyl('Hinge', (.045, .076, .031*sign), .0036, .014, m['rubbed'], body, n=16, bevel=.0004)

    barrel = stock('Objective')
    aft = (EYE-Vector(base.RIGHT_AIM)).normalized()
    rot = aft.to_track_quat('Z', 'Y')
    local = barrel.rotation_euler.to_matrix().transposed() @ rot.to_matrix()
    profile = ((14.2, 15), (14.7, 15.15), (15, 15.7), (15, 22.7), (16.8, 23.2),
             (17.1, 23.6), (17.1, 32), (16.6, 32.35), (16.25, 33), (16.25, 43),
             (17.4, 44), (17.9, 44.5), (17.9, 58), (17.4, 58.6), (17, 59))
    verts, faces = turned(profile, 48)
    old = barrel.data
    barrel.data = k._geo('Lens barrel', [local@Vector(v) for v in verts], faces, m['black'], True)
    barrel.data.polygons[-1].use_smooth = False
    barrel.data.polygons[-2].use_smooth = False
    if not old.users:
        bpy.data.meshes.remove(old)
    origin = barrel.location
    turned_ring(k, root, 'Focus ring', origin, rot,
           ((16, 33.2), (17, 33.2), (17.42, 33.7), (17.42, 40.7), (17, 41.2), (16, 41.2)),
           48, m['housing'])
    turned_ring(k, root, 'Lens cell', origin, rot,
           ((11, 13.8), (14.6, 13.8), (15, 14.2), (15, 17.6), (14.85, 17.8),
            (14.2, 17.8), (13.8, 14.9), (10.4, 14.85), (10.4, 14.4)),
           48, m['boot'])
    k.cyl('Stop ring', origin+aft*.0425, .01685, .0015, m['rubbed'],
          root, rot, n=48, bevel=.00021)
    dome = k.ball('Front element', origin+aft*.01506, .01045, m['eye'], root, (1, 1, .182), n=36)
    dome.rotation_mode = 'QUATERNION'
    dome.rotation_quaternion = rot


def bracket(k, m):
    # High shoe seated under the crown, with four captive heads across the
    # flanges, two runners and a mechanical end stop. No recording lights.
    camera = stock('Camera mount')
    k.box('Bracket', (0, .039, .087), (.091, .013, .11), m['web'], camera, bevel=.0024)
    k.box('Slide', (0, .046, .079), (.047, .014, .059), m['black'], camera, bevel=.002)
    k.box('Stop', (0, .053, .084), (.048, .019, .011), m['alloy'], camera, bevel=.0013)
    k.box('Stop lining', (0, .054, .0776), (.046, .012, .0028), m['boot'], camera, bevel=.0006)
    for sign in (-1, 1):
        k.box('Runner', (.018*sign, .0535, .07), (.006, .004, .029), m['rubbed'], camera, bevel=.00091)
        for dz in (-SCREW_HALF_PITCH[1], SCREW_HALF_PITCH[1]):
            p = (sign*SCREW_HALF_PITCH[0], .047, .077+dz)
            bolt = k.cyl('Bracket bolt', p, .0053, .005, m['alloy'], camera,
                       (-pi/2, 0, 0), n=6, bevel=.00037)
            k.box('Slot', (0, 0, .00254), (.0078, .00084, .00012), m['black'], bolt, (0, 0, sign*.418+dz*39))


def coil_path(t, p0, p1, u, v):
    """The high lead is retained between two clips. Free ends straighten
    into the glands. The few turns behind the high bracket lift over it.
    """
    a = t * COIL_PHASE
    high = sin(pi*min(1., t/.355))**2
    us = min(1., t/.217, (1.-t)/.056)
    radius = .012 * us*us*(3.-2.*us)
    sag = COIL_SAG * sin(pi*t)**2
    bent = .0031*exp(-((t-.51)/.019)**2)
    return (p0.lerp(p1, t) - v*.025*high - u*.012*high - Z*sag +
            u*(radius*cos(a) + bent) + v*radius*sin(a))


def cleats(k, root, m, center, direction):
    """Formed clamps spring around the turns, with a foot on the rim."""
    top = CENTRE.lerp(CORNERS[0], 1.115) + N*.062
    for i, t in enumerate(COIL_CLIPS):
        pt = center(t)
        q = direction.to_track_quat('Z', 'Y') @ Quaternion((0, 1, 0), .047*i)
        turned_ring(k, root, 'Cable clamp', pt, q, ((16.21, -9.8), (16.8, -9.7),
               (17.2, -9.38), (17.2, 9.38), (16.8, 9.7), (16.21, 9.8), (15.84, 9.56),
               (15.84, -9.56)), 24, m['web'])
        foot = top+EDGES[2]*((pt-top).dot(EDGES[2])+i*.0021)
        start = pt+(foot-pt).normalized()*.0166
        middle = (start+foot)*.5
        dz = foot-start
        travel = dz.normalized()
        right = travel.cross(direction).normalized()
        frame = Matrix((right.cross(travel), right, travel)).transposed().to_quaternion()
        k.box('Clip tab', middle, (.014, .004, dz.length+.002), m['web'], root, frame, bevel=.00075)
        k.cyl('Clip foot', foot, .0108, .012, m['web'], root, N.to_track_quat('Z', 'Y'), n=16, bevel=.0013)
        k.cyl('Clip stud', foot+N*.0067, .0052, .002, m['rubbed'], root,
              N.to_track_quat('Z', 'Y'), n=6, bevel=.00031)


def lead(k, root, m):
    ob = stock('Lead')
    points = ob.data.splines[0].points
    p0 = Vector(points[0].co[:3]) - Vector((0, .012, 0))
    p1 = Vector(points[-1].co[:3]) - Vector((0, .012*cos(COIL_PHASE), .012*sin(COIL_PHASE)))
    p1 += N*.013  # Outboard strain relief above the cheek
    axis = (p1-p0).normalized()
    u = (N-axis*N.dot(axis)).normalized()
    v = axis.cross(u)

    def center(t):
        return p0.lerp(p1, t)-Z*(COIL_SAG*sin(pi*t)**2)

    points.add(COIL_STEPS+1-len(points))
    for i, pt in enumerate(points):
        pt.co = (*coil_path(i/COIL_STEPS, p0, p1, u, v), 1.)
    ob.data.bevel_resolution = 2
    ob.data.bevel_depth = .00385
    cleats(k, root, m, center, axis)
    # Short strain reliefs at both ends. The outboard plug sits on a
    # dogleg back to the rim, never in the optical path.
    camera = stock('Camera mount')
    connection = camera.location+camera.rotation_euler.to_matrix()@Vector((.036, .003, .057))
    k.rod('Grommet', connection, p0, .0086, m['black'], root, n=20, r2=.0058)
    k.cyl('Connector', p0, .0068, .016, m['rubbed'], root, axis.to_track_quat('Z', 'Y'), n=12, bevel=.00076)
    top = CENTRE.lerp(CORNERS[0], 1.115)+N*.054
    foot = top+EDGES[2]*((p1-top).dot(EDGES[2])+.026)
    k.rod('Feedthrough', foot, p1, .0087, m['web'], root, n=16, r2=.011)
    k.cyl('Cable gland', p1, .0115, .022, m['black'], root, axis.to_track_quat('Z', 'Y'), n=12, bevel=.0009)

# Assembly


def build():
    with base.collection('RIGHT'):
        root = shared.lm_window('RIGHT_W', left=False)
        k = shared._Kit('RIGHT_F')
        m = finishes(k)
        heater_buses(k)
        pressure_seal(k, root, m)
        keeper_strips(k, root)
        captive_nuts(k, root, m)
        crash_bar(k, m)
        ferrules(k, root, m)
        recessed_camera(k, root, m)
        bracket(k, m)
        lead(k, root, m)
