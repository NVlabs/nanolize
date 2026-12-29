"""H • one internal reflection of the first bead.

The entire ghost, including the broken shoulder and the displaced colour,
is a single additive pupil.  Local +Y points away from the optical axis.
The modifier projects CONTACT_UNIT through the active camera so it follows
later changes of camera, aim, roll or shift. All radiance profiles live on
the mesh and are sampled at build time. _return_keys controls the recorded level.
"""
import math
from dataclasses import dataclass

import bpy
import numpy as np

import base


# Deterministic area quadrature over one pupil. No random seeds.
SPOKES, RINGS = 112, 84                # radiance mesh
VANES, ANGLES_PER_VANE, RADIAL_SAMPLES = 9, 12, 18
BATCH = 288
LAYER_Z = .040                         # in front of Hsun.contact
# Transverse magnification, defocus radius on the 36 mm gate (mm)
LONG = (-1.68, .80)
WIDE = (-.51, .667)
PROFILE = "LIFE_Pupil"
# The cell is off centre. Sample at several field angles from its projected
# centre in mm on the gate. This affects the pupil, never its placement.
CELL_OFFSET = .85
# With the long lens, the cell rapidly clips the off-axis bundle just
# before it reaches the limb. These limits are gate distances in mm.
ENTRY_FIELD = (.72, 1.71)           # horizontal ray offset in mm
TELESCOPE_FIELD = (3.395, 3.855)
TRACKING_FIELD = (4.00, 5.93)


def _return_keys():
    """Sample the shared Bead curve into ordinary H-time socket keys.

    The effect rises off the toe of the print over two beats after C3.
    Compress the long lens's return as the source grows. Hold the other
    lens at full Bead and let the changing field do the fading in S4.
    """
    cut = base.START['S4']
    end = base.START['S5']
    frames, values = zip(*base.BEAD_KEYS)
    full = next(h for h, b in base.BEAD_KEYS if b >= 1.)
    keys = [(1, 0.), (base.C3, 0.)]
    for h in sorted(set(range(base.C3+2, full, 2)) | {cut-1, cut, full}):
        bead = float(np.interp(h, frames, values))
        if h < cut:
            rise = min(1., (h-base.C3)/28.)
            toe = rise*rise*(3.-2.*rise)
            level = .091 * toe * bead**2 / (.162 + bead**2)
        else:
            level = .0226 * bead * (.87 + .13*bead)
        if h == cut:
            # Keep both half-frame exposures clear of the switch.
            keys += [(cut-.7, keys[-1][1]), (cut-.3, level)]
        keys.append((h, level))
    return keys + [(end-1, keys[-1][1]), (end, 0.)]


@dataclass(frozen=True)
class Coating:
    """Relative RGB response across the glass, measured in pupil units."""
    centre: tuple
    curvature: tuple
    outer: tuple
    lift: tuple


# An off-centre bundle survives the stop. Its response is narrower across
# the long lens, with a weaker red return at the edge of the tracking lens.
LONG_COAT = Coating((-.157, -.112), (6.4, 11.), (.83, .89, .96), (.735, .661, .487))
WIDE_COAT = Coating((.009, -.22), (5., 17.), (.69, .786, .94), (1.20, .64, .148))


@dataclass(frozen=True)
class Pupil:
    """Approximate aberration and coating parameters, in pupil units."""
    rotation: float
    field_turn: float
    baffle: tuple
    coma: float
    spherical: float
    stretch: tuple
    sigma: float
    tint: tuple
    coat: Coating
    throughput: float = 1.

    @property
    def telescope(self):
        return self.coat is LONG_COAT


# The stop is fixed in each lens as the ray sweeps round the field.
# field_turn is the rotation in radians of the cell relative to the ray.
# Reversing coma in the 830 mm lens puts the bright side towards open sky.
PUPILS = {
    "Entering": Pupil(.19, -.39, (-.18, .71), .102, .643, (1.055, 1.01), .153,
                      (.685, .618), LONG_COAT),
    "Telescope": Pupil(.19, .016, (.255, .94), .144, .695, (1.108, .989), .134,
                       (.655, .605), LONG_COAT),
    "Grazing": Pupil(.19, .24, (.41, 1.23), .178, .615, (1.217, .912), .195,
                     (.715, .832), LONG_COAT, .29),
    "Tracking": Pupil(-.08, -.21, (-.356, -.848), -.107, .643, (1.170, .966), .138,
                      (1.628, .57), WIDE_COAT),
    "Oblique": Pupil(-.08, .20, (.392, -1.092), -.138, .677, (1.168, .916), .178,
                     (1.60, .699), WIDE_COAT, .68),
}


def _aperture(p):
    """Equal azimuth steps with area weights, round-ended iris blades.
    u runs across the field, +v points away from the optical axis.
    """
    n = VANES * ANGLES_PER_VANE
    theta = (np.arange(n) + .5) * (math.tau/n)
    phi = theta % (math.tau/VANES) - math.pi/VANES
    stop = .38 + .62 * np.cos(math.pi/VANES) / np.cos(phi)
    theta += p.rotation + p.field_turn
    rho = ((np.arange(RADIAL_SAMPLES)[:, None] + .5) / RADIAL_SAMPLES) * stop
    u = rho * np.cos(theta)
    v = rho * np.sin(theta)
    # A decentered rear baffle loses part of the outermost bundle.
    rim = np.hypot(u + p.baffle[0], v + p.baffle[1])
    visible = .5 + .5*np.tanh((1.365 - rim) / .10)
    # The opposite boundary is the soft shadow of the cell. Only one
    # sector of the marginal bundle meets it, interrupting the caustic.
    side = math.copysign(1., p.coma)
    c, s = math.cos(p.field_turn), math.sin(p.field_turn)
    cell = np.hypot(u*c + v*s - .42, v*c - u*s - side*.38)
    vignette = .5 + .5*np.tanh((1.36 - cell) / .078)
    area = rho * stop * visible * vignette
    return u.ravel(), v.ravel(), area.ravel()


def _image(u, v, p, band):
    """Third-order coma and astigmatism, residual spherical aberration.
    Marginal rays bunch into a shallow shoulder on part of the rim.
    """
    r2 = u*u + v*v
    radial = 1. + p.spherical*r2 - (p.spherical - .018)*r2**2
    # Lateral colour and slight change in focus, in pupil radii.
    radial += (-.045, 0., .020)[band]
    x = p.stretch[0] * u * (radial + 2.*p.coma*v)
    y = p.stretch[1] * (radial*v + p.coma*(r2 + 2.*v*v - .82))
    # Weak trefoil on the surviving side. Use the gradient of the
    # threefold wavefront term to deflect each ray.
    angle = 3*(p.rotation + p.field_turn)
    c, s = .032*math.cos(angle), .032*math.sin(angle)
    x += c*(u*u-v*v) + s*2.*u*v
    y += s*(u*u-v*v) - c*2.*u*v
    if p.telescope:
        # A shallow polishing zone on the long lens refracts a strip
        # of the pupil across the warm centre. Sample its wavefront
        # slope, so its two sides bend in opposite directions.
        du, dv = u+.33, v+.14-.39*p.field_turn
        t = (np.hypot(du, dv)-.26) / .115
        slope = -.193*t*np.exp(-.5*t*t)
        x += du*slope
        y += dv*slope
    y += (-.066, 0., .014)[band]
    return x, y


def _coating(u, v, p):
    """Pale core with cooler grazing rays. The two lenses differ in tint."""
    r2 = u*u + v*v
    falloff = np.exp(-1.10*r2) * (1. - .24*u - .18*v)
    red = 1. - .59*r2**2
    green = p.tint[0] + .24*r2
    blue = p.tint[1] + .62*r2
    coat = p.coat
    du, dv = u-coat.centre[0], v-coat.centre[1]
    # Centre the coating on the element. Marginal rays return a little
    # more blue-green through the second face.
    zone = np.exp(-coat.curvature[0]*du*du - coat.curvature[1]*(dv+.21*du)**2)
    response = np.array(coat.outer)[:, None] + np.array(coat.lift)[:, None]*zone
    grazing = np.clip(r2*(1.-.47*u-.26*v), 0., 1.4)**2
    response *= 1. + np.array([.075, .39, .31])[:, None]*grazing
    if p.telescope:
        # A small part of the lower rim escapes the cell.
        shoulder = np.exp(-((u+.19+1.15*p.field_turn)/.33)**2)
        falloff *= 1. - (.87 - .654*shoulder)*r2**1.78
    else:
        # As the field turns, the projected rim sweeps across the
        # front element. The coated face leaves a cooler shoulder.
        overlap = .5 + .5*np.tanh((u-.51*v+.08-1.54*p.field_turn)/.22)
        falloff *= (1. - (.642 - .533*overlap)*r2**2) * (.81+.28*overlap)
    return falloff * response * np.array([red, green, blue])


def _integrate(x, y, p):
    """Deposit ray bundles with a smoothly varying focal spread, once at build."""
    u, v, area = _aperture(p)
    # Tie the fine side of the blur and the coating gradient to the
    # surviving edge of the stop. Keep v itself for ray projection.
    across = math.copysign(1., p.coma) * v
    sigma = p.sigma * (1. + .31*u + .49*across + .27*u*across)
    # A narrow bundle from one side comes close to its tangential
    # focus. It leaves a short, soft limb on an otherwise diffuse image.
    strip = across + .08*u - .18*u*u
    focus = np.exp(-((strip+.945)/.25)**2 - ((u-.23)/.55)**2)
    if p.telescope:
        # The best focus crosses the inner field obliquely.
        sigma *= 1. - .32*np.exp(-((u+.17)/.58)**2 - ((v+.105-.38*u)/.26)**2)
        sigma *= 1. - .245*focus
    else:
        sigma *= 1. - .50*focus
        # Coma and the slightly tilted stop leave one edge closer to focus.
        sigma *= 1. - .38*np.exp(-((across+.27-.61*u)/.24)**2 - (u/.53)**2)
    sigma = np.maximum(.044, sigma)
    response = []
    for channel, intensity in enumerate(_coating(u, across, p)):
        px, py = _image(u, v, p, channel)
        variance = (sigma * (1.08, .97, 1.06)[channel])**2
        weight = area * intensity / variance
        # Gaussian footprint per ray. Bound temporary memory.
        image = np.empty_like(x)
        for i in range(0, len(x), BATCH):
            s = slice(i, i+BATCH)
            d2 = (x[s, None] - px)**2 + (y[s, None] - py)**2
            image[s] = np.sum(weight * np.exp(-.5*d2/variance), axis=1)
        response.append(image)
    rgb = np.column_stack(response)
    return rgb * p.throughput / rgb[:, 0].max()


def _wide_source(rgb, x, y, radii, p):
    """Include the unresolved length of the white segment on the 830 mm.

    The first and second neighbours open at +.098 and -.152 radians.
    In this lens even those offsets fit inside one return. Sample the same
    defocused pupil at the reversed offsets, with the weaker openings
    grouped by side. Relative energies approximate the shared slit gates.
    """
    field = np.vstack((np.tile(rgb[0], (SPOKES, 1)), rgb[1:])).reshape(-1, SPOKES, 3)
    # The meridional axis rotates with the chief ray. Project the limb's
    # tangent onto it at the two sampled image heights.
    angle = base.CONTACT_ANGLE + math.pi/2 - (.83 if p.field_turn < 0 else .44)
    scale = WIDE[0] * base.LENS['S4'] * base.SOLAR_R / (base.SKY_D * WIDE[1])
    flux = rgb.copy()
    for a, strength in ((.098, .12), (-.152, .093), (-.061, .09), (.055, .07)):
        d = scale * 2 * math.sin(.5*a)
        u = x + d*math.sin(angle+.5*a)
        v = y - d*math.cos(angle+.5*a)
        r = np.interp(np.hypot(u,v), np.r_[0., radii], np.arange(RINGS+1))
        t = np.arctan2(v,u) * (SPOKES/math.tau)
        i = np.minimum(r.astype(int), RINGS-1)
        j = np.floor(t).astype(int)
        dr, dt = (r-i)[:, None], (t-j)[:, None]
        near = field[i,j]*(1.-dt) + field[i,j+1]*dt
        far = field[i+1,j]*(1.-dt) + field[i+1,j+1]*dt
        flux += strength * (near*(1.-dr) + far*dr)
    return flux * p.throughput / flux[:, 0].max()


def _pupil():
    # Densest samples at the aperture and its rolled shoulder.
    r = np.interp(np.linspace(0.,1., RINGS+1)[1:],
                  [0., .29, .73, 1.], [0., .67, 1.26, 2.32])
    theta = np.arange(SPOKES) * (math.tau/SPOKES)
    x = np.r_[0., np.outer(r, np.cos(theta)).ravel()]
    y = np.r_[0., np.outer(r, np.sin(theta)).ravel()]
    vertices = np.column_stack((x, y, np.zeros_like(x)))
    a = np.arange(RINGS*SPOKES).reshape(RINGS, SPOKES) + 1
    b = np.roll(a, -1, axis=1)
    faces = [(0, int(i), int(j)) for i, j in zip(a[0], b[0])]
    faces.extend(np.stack((a[:-1], a[1:], b[1:], b[:-1]), -1).reshape(-1,4).tolist())
    mesh = bpy.data.meshes.new("LIFE_Defocused stop")
    mesh.from_pydata(vertices.tolist(), [], faces)
    for name, pupil in PUPILS.items():
        rgb = _integrate(x, y, pupil)
        if not pupil.telescope:
            rgb = _wide_source(rgb, x, y, r, pupil)
        rgb[-SPOKES:] = 0.
        field = mesh.attributes.new('LIFE_' + name, 'FLOAT_VECTOR', 'POINT')
        field.data.foreach_set("vector", rgb.astype("f").ravel())
    mesh.update()
    return mesh


def _material():
    mat = bpy.data.materials.new("LIFE_EMIT_Internal reflection")
    mat.use_nodes = True
    mat.cycles.emission_sampling = 'NONE'
    tree = mat.node_tree
    tree.nodes.clear()

    def node(kind, name, x, y):
        n = tree.nodes.new("ShaderNode" + kind)
        n.name = n.label = "LIFE_" + name
        n.location = x, y
        return n

    field = node("Attribute", "Exit pupil", -470, 200)
    field.attribute_name = PROFILE
    level = node("Value", "Return", -470, -75)
    source = node("Emission", "Coated glass", -215, 180)
    tr = node("BsdfTransparent", "Clear", -215, -100)
    tr.inputs[0].default_value = (1., 1., 1., 1.)
    add = node("AddShader", "Superpose", 25, 120)
    out = node("OutputMaterial", "Negative", 220, 120)
    link = tree.links.new
    link(field.outputs["Vector"], source.inputs["Color"])
    link(level.outputs[0], source.inputs["Strength"])
    link(source.outputs[0], add.inputs[0])
    link(tr.outputs[0], add.inputs[1])
    link(add.outputs[0], out.inputs["Surface"])
    action = base.hkey(level.outputs[0], "default_value", _return_keys())
    action.name = "LIFE_Return after contact"
    return mat


def _track(ob):
    """Camera slopes -> reversed slopes -> intersection with our solar plane.

    All distances here in object space (solar radii). The parent already
    tracks the camera in translation. Account for the separate .012 and .040
    depths when computing both the outgoing angle and the final intersection.
    """
    g = bpy.data.node_groups.new("LIFE_Pupil projection", 'GeometryNodeTree')
    g.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    def node(kind, title, x, y, **settings):
        n = g.nodes.new(kind)
        n.name = "LIFE_" + title
        n.label = title
        n.location = (x, y)
        n.width = 185
        for k, v in settings.items():
            setattr(n, k, v)
        return n

    def wire(n, *values):
        for i, val in enumerate(values):
            if val is None:
                continue
            if isinstance(val, bpy.types.NodeSocket):
                g.links.new(val, n.inputs[i])
            else:
                n.inputs[i].default_value = val
        return n.outputs[0] if n.outputs else None

    def vec(op, a, b, name, x, y):
        n = node('ShaderNodeVectorMath', name, x, y, operation=op)
        if op == 'SCALE':
            return wire(n, a, None, None, b)
        return wire(n, a, b)

    def z(v, name, x, y):
        n = node('ShaderNodeSeparateXYZ', name, x, y)
        wire(n, v)
        return n.outputs["Z"]

    def rotate(v, r, name, x, y):
        return wire(node('FunctionNodeRotateVector', name, x, y), v, r)

    def scalar(a, b, name, x, y, op='MULTIPLY'):
        return wire(node('ShaderNodeMath', name, x, y, operation=op), a, b)

    camera = node('GeometryNodeInputActiveCamera', "Active lens", -2320, 470).outputs[0]
    eye = node('GeometryNodeObjectInfo', "Lens in solar frame", -2075, 660,
               transform_space='RELATIVE')
    wire(eye, camera)
    pos, rot = eye.outputs['Location'], eye.outputs['Rotation']
    optic = node('GeometryNodeCameraInfo', "Focal length", -2075, 110)
    wire(optic, camera)
    f = optic.outputs['Focal Length']
    long = scalar(f, math.sqrt(base.LENS["S3"]*base.LENS["S4"]),
                   "Long lens", -1840, -425, 'GREATER_THAN')
    k = wire(node('GeometryNodeSwitch', "Lateral return", -570, 1005, input_type='VECTOR'),
             long, (WIDE[0], WIDE[0], 1.), (LONG[0], LONG[0], 1.))
    mm = wire(node('GeometryNodeSwitch', "Radius on film", -1375, -430, input_type='FLOAT'),
              long, WIDE[1], LONG[1])

    inverse = wire(node('FunctionNodeInvertRotation', "Into camera", -1840, 415), rot)
    rel = vec('SUBTRACT', (0., 0., base.CONTACT_UNIT.z-LAYER_Z), pos, "Ray to contact", -1840, 750)
    ray = rotate(rel, inverse, "Contact in camera", -1600, 570)
    # Shift uses fractions of the horizontal sensor. Normally zero here.
    # Honour a reframing done with a gate offset instead of a tracking tilt.
    depth = z(ray, "Depth of bead", -1370, 350)
    scale = scalar(depth, scalar(f, -1., "Signed focal length", -1610, 80),
                    "Radii per mm", -1120, 315, 'DIVIDE')
    width = wire(node('ShaderNodeSeparateXYZ', "Gate width", -1610, -180), optic.outputs['Sensor'])
    gate = vec('SCALE', optic.outputs['Shift'], width, "Gate shift in mm", -1370, -90)
    origin = vec('SCALE', gate, scale, "Frame axis", -870, 205)
    relative = vec('SUBTRACT', ray, origin, "Centred ray", -585, 560)
    # Reverse transverse slopes, preserving camera-space depth.
    mirrored = vec('MULTIPLY', relative, k, "Internal ray", -335, 610)
    ghost = vec('ADD', mirrored, origin, "Through gate", -90, 870)
    d = rotate(ghost, rot, "Outgoing direction", 150, 840)
    slope = scalar(z(pos, "Camera Z", 385, 1150), z(d, "Ray Z", 385, 970),
                    "Intersect solar plane", 625, 1075, 'DIVIDE')
    travel = vec('SCALE', d, slope, "Projection distance", 865, 980)
    center = vec('SUBTRACT', pos, travel, "Pupil centre", 1100, 975)
    # +Y is meridional. Turn the asymmetric part of the stop with the ray.
    radial = vec('MULTIPLY', mirrored, (1.,1.,0.), "Field direction", -90, 490)
    y_axis = rotate(radial, rot, "Across the plate", 165, 475)
    orient = wire(node('FunctionNodeAxesToRotation', "Meridional axis", 405, 490,
                       secondary_axis='Y'), (0., 0., 1.), y_axis)
    radius = scalar(mm, scale, "Solar radius scale", 660, 290)

    def attribute(key, x, y):
        return wire(node('GeometryNodeInputNamedAttribute', key + " profile", x, y,
                         data_type='FLOAT_VECTOR'), "LIFE_" + key)

    # Blend field samples by actual image height on each lens.
    # The vignetting and coma therefore follow retakes and new camera paths.
    offset = vec('SCALE', (-CELL_OFFSET, 0., 0.), scale, "Cell decentring", -870, -145)
    bundle = vec('ADD', relative, offset, "Field at the cell", -585, -65)
    xy = vec('MULTIPLY', bundle, (1.,1.,0.), "Off-axis vector", -330, -65)
    length = node('ShaderNodeVectorMath', "Off-axis distance", -90, -65, operation='LENGTH')
    wire(length, xy)
    height = scalar(length.outputs['Value'], scale, "Image height in mm", 165, -70, 'DIVIDE')

    transverse = wire(node('ShaderNodeSeparateXYZ', "Across cell", -300, -930), relative)
    mm_x = scalar(transverse, scale, "Transverse mm", -65, -930, 'DIVIDE')
    off = wire(node('ShaderNodeMath', "Field width", -65, -1130, operation='ABSOLUTE'), mm_x)

    def field_sample(first, last, limits, y, axis=height, start=None, x=405):
        curve = node('ShaderNodeMapRange', first + " vignetting", x, y,
                     clamp=True, interpolation_type='SMOOTHSTEP')
        weight = wire(curve, axis, *limits)
        blend = node('ShaderNodeMix', first + " across stop", x+255, y, data_type='VECTOR')
        if start is None:
            start = attribute(first, x, y-320)
        wire(blend, weight, None, None, None, start, attribute(last, x, y-540))
        return blend.outputs[1]

    tracking = field_sample("Tracking", "Oblique", TRACKING_FIELD, -65)
    early = field_sample("Entering", "Telescope", ENTRY_FIELD, -1550, off, x=-100)
    scope = field_sample("Telescope", "Grazing", TELESCOPE_FIELD, -890, start=early)
    pupil = wire(node('GeometryNodeSwitch', "Return by lens", 907, -80, input_type='VECTOR'),
                 long, tracking, scope)
    geom = node('NodeGroupInput', "Sampled stop", 892, 1430).outputs[0]
    shaded = wire(node('GeometryNodeStoreNamedAttribute', "Lens on plate", 1110, 1440,
                       data_type='FLOAT_VECTOR', domain='POINT'), geom, True, PROFILE, pupil)
    projected = wire(node('GeometryNodeTransform', "Project pupil", 1370, 920),
                     shaded, center, orient, radius)
    use = scalar(f, .5*base.LENS["S4"], "Solar lenses only", 1380, 250, 'GREATER_THAN')
    active = wire(node('GeometryNodeSwitch', "Lens fitted", 1620, 880, input_type='GEOMETRY'),
                  use, None, projected)
    wire(node('NodeGroupOutput', "Result", 1860, 860), active)
    ob.modifiers.new("LIFE_Follow the returning point", 'NODES').node_group = g


def build():
    group = bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(group)
    mesh = _pupil()
    mesh.materials.append(_material())
    ob = bpy.data.objects.new("LIFE_Internal return", mesh)
    group.objects.link(ob)
    ob.parent = base.solar()
    ob.location = (base.CONTACT_UNIT.x, base.CONTACT_UNIT.y, LAYER_Z)
    ob.visible_shadow = ob.visible_glossy = ob.visible_diffuse = False
    ob.visible_transmission = ob.visible_volume_scatter = False
    _track(ob)
    # Exclude even a clear surface during the approach to contact.
    action = base.hkey(ob, "hide_render", [(1, True), (base.C3+.5, False),
                                            (base.START['S5']-.5, True)], 'CONSTANT')
    action.name = "LIFE_Clear gate"
