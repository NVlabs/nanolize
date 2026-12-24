"""The ford, from the driver's shoulder to the windscreen.

Use the shot's original keyed wiper, GN water population, wiper pass maps,
packed water thickness fields, run meshes and ballistic spray in car space.

Water is shaded as a photographer would light it: a dark sweep with softboxes
just outside the frame. Every wet surface bends or mirrors the view into that
one studio, so highlights follow the real slope and are never drawn outlines.
"""

import math, film, roll, flight
import bpy
from mathutils import Euler, Quaternion

INWARD = (-0.7240975, 0, -0.6896976)  # windscreen normal, facing the cabin
IMPACT = 24.40863


class Surface:
    def __init__(self, name):
        self.m = bpy.data.materials.new("Ford | " + name)
        self.m.use_nodes = True
        if hasattr(self.m.cycles, "emission_sampling"):
            self.m.cycles.emission_sampling = "NONE"
        self.g = self.m.node_tree
        self.g.nodes.clear()
        self.out = self.node("OutputMaterial")
        self.geo = self.node("NewGeometry")
        self.clear = self.node("BsdfTransparent").outputs[0]

    @classmethod
    def extend(cls, tree):
        """The same helpers on an existing node tree."""
        s = object.__new__(cls)
        s.g = tree
        return s

    def node(self, typ):
        return self.g.nodes.new("ShaderNode" + typ)

    def put(self, a, b):
        if isinstance(a, bpy.types.NodeSocket):
            self.g.links.new(a, b)
        else:
            b.default_value = a

    def calc(self, op, *args):
        n = self.node("Math")
        n.operation = op
        for a, b in zip(args, n.inputs):
            self.put(a, b)
        return n.outputs[0]

    def vec(self, op, a, b=None):
        n = self.node("VectorMath")
        n.operation = op
        self.put(a, n.inputs[0])
        if b is not None:
            self.put(b, n.inputs[1])
        return n.outputs["Value" if op in ("DISTANCE", "DOT_PRODUCT", "LENGTH") else "Vector"]

    def attr(self, key, out="Fac"):
        n = self.node("Attribute")
        n.attribute_name = key
        return n.outputs[out]

    def smooth(self, x, lo, hi):
        n = self.node("MapRange")
        n.interpolation_type = "SMOOTHSTEP"
        self.put(x, n.inputs[0])
        n.inputs[1].default_value = lo
        n.inputs[2].default_value = hi
        return n.outputs[0]

    def band(self, x, a, b, c, d):
        """Soft box window: rises over a..b and falls over c..d."""
        return self.calc("MULTIPLY", self.smooth(x, a, b), self.calc("SUBTRACT", 1, self.smooth(x, c, d)))

    def ramp(self, x, colors):
        n = self.node("ValToRGB")
        self.put(x, n.inputs[0])
        r = n.color_ramp
        r.interpolation = "EASE"
        r.elements.remove(r.elements[-1])
        for i, (pos, rgb) in enumerate(colors):
            e = r.elements.new(pos) if i else r.elements[0]
            e.position = pos
            e.color = (*rgb, 1)
        return n.outputs["Color"]

    def dial(self, value=0.0):
        n = self.node("Value")
        n.outputs[0].default_value = value
        return n.outputs[0]

    def emit(self, color, strength=1.0):
        n = self.node("Emission")
        self.put(color, n.inputs[0])
        self.put(strength, n.inputs[1])
        return n.outputs[0]

    def see(self, color):
        n = self.node("BsdfTransparent")
        self.put(color, n.inputs[0])
        return n.outputs[0]

    def mix(self, fac, a, b):
        n = self.node("MixShader")
        for v, s in zip((fac, a, b), n.inputs):
            self.put(v, s)
        return n.outputs[0]

    def add(self, a, b):
        n = self.node("AddShader")
        self.put(a, n.inputs[0])
        self.put(b, n.inputs[1])
        return n.outputs[0]

    def done(self, shader):
        self.put(shader, self.out.inputs[0])
        return self.m


def studio(s, d, boxes=True):
    """Radiance of the set in world direction d. The banks sit outside the
    angles seen directly through the glass, so only bent rays find them."""
    axis = s.node("SeparateXYZ")
    s.put(d, axis.inputs[0])
    y, z = axis.outputs[1], axis.outputs[2]
    base = s.ramp(
        s.calc("MULTIPLY_ADD", z, 0.9, 0.32),
        [
            (0, (0.017, 0.036, 0.050)),
            (0.27, (0.046, 0.094, 0.123)),
            (0.5, (0.021, 0.047, 0.068)),
            (0.75, (0.008, 0.018, 0.028)),
            (1, (0.004, 0.009, 0.015)),
        ],
    )
    if not boxes:
        return base
    split = s.smooth(s.calc("ABSOLUTE", s.calc("ADD", y, 0.06)), 0.018, 0.055)
    top = s.calc("MULTIPLY", s.band(z, 0.45, 0.55, 0.70, 0.80), split)
    low = s.band(z, -0.56, -0.49, -0.41, -0.34)
    side = s.band(s.calc("ABSOLUTE", y), 0.70, 0.79, 0.88, 0.95)
    light = s.vec(
        "ADD",
        s.vec("MULTIPLY", top, (2.75, 3.15, 3.30)),
        s.vec("ADD", s.vec("MULTIPLY", low, (0.62, 1.02, 1.16)), s.vec("MULTIPLY", side, (0.72, 1.12, 1.26))),
    )
    return s.vec("ADD", base, light)


def bent(s, dev, gain):
    """Thin-prism refraction: the view ray turned by the surface tilt."""
    ray = s.vec("MULTIPLY", s.geo.outputs["Incoming"], (-1, -1, -1))
    return s.vec("NORMALIZE", s.vec("ADD", ray, s.vec("MULTIPLY", dev, (gain, gain, gain))))


def mirrored(s, n):
    # Incoming points at the viewer, so REFLECT returns the opposite ray.
    return s.vec("MULTIPLY", s.vec("REFLECT", s.geo.outputs["Incoming"], n), (-1, -1, -1))


def glints(s, n):
    """Two long strips above the dash, mirrored by the cabin side."""
    axis = s.node("SeparateXYZ")
    s.put(mirrored(s, n), axis.inputs[0])
    x = axis.outputs[0]
    return s.calc("ADD", s.band(x, 0.28, 0.33, 0.41, 0.47), s.band(x, -0.67, -0.61, -0.52, -0.46))


def lens(name, power):
    """Drops and runs attached to the glass. Flat parts are clear; the curved
    shoulder carries a displaced image of the studio."""
    s = Surface(name)
    n = s.geo.outputs["Normal"]
    dev = s.vec("SUBTRACT", n, INWARD)
    tilt = s.vec("LENGTH", dev)
    image = s.vec("MULTIPLY", studio(s, bent(s, dev, 0.95)), (0.80 * power, 0.95 * power, power))
    body = s.mix(
        s.calc("MULTIPLY", 0.92, s.smooth(tilt, 0.03, 0.27)), s.see((0.84, 0.93, 0.95, 1)), s.emit(image)
    )
    spec = s.calc("MULTIPLY", glints(s, n), s.smooth(tilt, 0.04, 0.16))
    return s.done(s.add(body, s.emit((0.72, 0.91, 1.0, 1), s.calc("MULTIPLY", spec, 0.42 * power))))


def airborne(name, power):
    """Closed ballistic sheets, ligaments and beads outside the glass."""
    s = Surface(name)
    n = s.geo.outputs["Normal"]
    inc = s.geo.outputs["Incoming"]
    edge = s.calc("SUBTRACT", 1, s.calc("ABSOLUTE", s.vec("DOT_PRODUCT", inc, n)))
    through = studio(s, bent(s, s.vec("SUBTRACT", n, inc), -0.80))
    through = s.vec("MULTIPLY", through, (0.62 * power, 0.84 * power, 0.90 * power))
    fresnel = s.calc("MULTIPLY_ADD", s.calc("POWER", edge, 4), 0.55, 0.045)
    sky = s.vec("MULTIPLY", studio(s, mirrored(s, n)), fresnel)
    # A little aerated body holds the moving mass together.
    colour = s.vec("ADD", s.vec("ADD", through, sky), (0.013, 0.030, 0.036))
    solid = s.calc("MULTIPLY_ADD", s.smooth(edge, 0.12, 0.72), 0.60, 0.32)
    return s.done(s.mix(solid, s.see((0.74, 0.90, 0.93, 1)), s.emit(colour)))


def vapour():
    s = Surface("Torn spray")
    face = s.calc("ABSOLUTE", s.vec("DOT_PRODUCT", s.geo.outputs["Incoming"], s.geo.outputs["Normal"]))
    return s.done(
        s.mix(s.calc("MULTIPLY", 0.042, s.calc("POWER", face, 2)), s.clear, s.emit((0.26, 0.41, 0.47, 1)))
    )


def flow(wiper):
    """The simulated thickness field, in millimetres, as a clear liquid film."""
    s = Surface("Wash")
    h = s.attr("wet_h")
    time = s.dial()
    lead = s.dial(1.0)
    push = s.dial(1.0)

    # Metric windscreen coordinates, drawn up the glass by the airflow.
    pos = s.geo.outputs["Position"]
    gx = s.vec("DOT_PRODUCT", pos, (0, 1, 0))
    gy = s.vec("DOT_PRODUCT", s.vec("SUBTRACT", pos, (0.8, 0, 0.763)), (-0.6896976, 0, 0.7240975))
    at = s.node("CombineXYZ")
    s.put(s.calc("MULTIPLY", gx, s.calc("MULTIPLY_ADD", gy, -0.5, 1.25)), at.inputs[0])
    s.put(s.calc("MULTIPLY", 0.38, s.calc("MULTIPLY_ADD", time, -0.45, gy)), at.inputs[1])

    def wave(scale, detail, rate, twist):
        n = s.node("TexNoise")
        n.noise_dimensions = "4D"
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Distortion"].default_value = twist
        s.put(at.outputs[0], n.inputs["Vector"])
        s.put(s.calc("MULTIPLY", time, rate), n.inputs["W"])
        return s.calc("SUBTRACT", n.outputs["Fac"], 0.5)

    swell = wave(19, 1.2, 2.2, 0.55)
    chop = wave(62, 1.6, 3.6, 0.35)
    fine = wave(170, 1.0, 5.0, 0)

    # Continuous blade coordinates. Positive 'ahead' is the side being pushed.
    coord = s.node("TexCoord")
    coord.object = wiper
    xy = s.node("SeparateXYZ")
    s.put(coord.outputs["Object"], xy.inputs[0])
    ahead = s.calc("MULTIPLY", xy.outputs[0], lead)
    radial = s.calc("ABSOLUTE", s.calc("SUBTRACT", xy.outputs[1], 0.385))
    beyond = s.smooth(radial, 0.207, 0.235)
    q = s.calc("DIVIDE", s.calc("SUBTRACT", ahead, 0.021), 0.012)
    roll = s.calc("EXPONENT", s.calc("MULTIPLY", s.calc("MULTIPLY", q, q), -1))
    roll = s.calc("MULTIPLY", roll, s.calc("SUBTRACT", 1, beyond))
    roll = s.calc("MULTIPLY", roll, s.calc("MULTIPLY_ADD", chop, 1.8, 0.95))
    roll = s.calc("MULTIPLY", s.calc("MULTIPLY", roll, push), s.smooth(h, 0.015, 0.07))
    # Water reaches the leading rubber but is absent just behind it. This
    # also hides the discrete last-pass cells of the cache.
    contact = s.calc(
        "MAXIMUM", s.smooth(ahead, 0.002, 0.008), s.smooth(s.calc("MULTIPLY", ahead, -1), 0.010, 0.030)
    )
    contact = s.calc("MAXIMUM", contact, beyond)

    depth = s.calc("MULTIPLY", h, s.calc("MULTIPLY_ADD", chop, 0.8, 1.0))
    depth = s.calc("MULTIPLY_ADD", roll, 1.4, depth)
    wet = s.calc("MULTIPLY", s.smooth(depth, 0.018, 0.085), contact)
    mass = s.smooth(depth, 0.025, 0.36)

    # Metres of optical relief, added to the true displaced surface slope.
    relief = s.calc("MULTIPLY", swell, 0.0110)
    relief = s.calc("MULTIPLY_ADD", chop, 0.0032, relief)
    relief = s.calc("MULTIPLY_ADD", fine, 0.0007, relief)
    relief = s.calc("MULTIPLY", relief, mass)
    relief = s.calc("MULTIPLY_ADD", wet, 0.0009, relief)
    relief = s.calc("MULTIPLY_ADD", roll, 0.0045, relief)
    bump = s.node("Bump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 1.0
    s.put(relief, bump.inputs["Height"])
    n = bump.outputs["Normal"]
    dev = s.vec("SUBTRACT", n, INWARD)
    tilt = s.vec("LENGTH", dev)

    # Bulk absorption separates the wet glass from the clean wiped sector.
    tint = s.ramp(
        s.calc("MULTIPLY", s.calc("DIVIDE", depth, 1.6), wet),
        [(0, (1, 1, 1)), (0.16, (0.68, 0.85, 0.89)), (0.48, (0.40, 0.67, 0.74)), (1, (0.19, 0.41, 0.49))],
    )
    image = s.vec("MULTIPLY", studio(s, bent(s, dev, 2.4)), tint)
    cover = s.calc("MULTIPLY", wet, s.calc("MULTIPLY_ADD", s.smooth(tilt, 0.04, 0.28), 0.65, 0.25))
    body = s.mix(cover, s.see(tint), s.emit(image))
    shine = s.calc(
        "MULTIPLY",
        s.calc("MULTIPLY", glints(s, n), 0.48),
        s.calc("MULTIPLY", wet, s.smooth(tilt, 0.03, 0.12)),
    )
    skin = s.done(s.add(body, s.emit((0.74, 0.92, 1.0, 1), shine)))
    return skin, (time, lead, push)


def background():
    s = Surface("Midnight sweep")
    ray = s.vec("MULTIPLY", s.geo.outputs["Incoming"], (-1, -1, -1))
    rgb = studio(s, ray, boxes=False)
    mesh = bpy.data.meshes.new("Midnight sweep")
    mesh.from_pydata([(5, -22, -12), (5, -22, 12), (5, 22, 12), (5, 22, -12)], [], [(0, 1, 2, 3)])
    mesh.materials.append(s.done(s.emit(rgb)))
    o = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.scene.collection.objects.link(o)
    o.visible_shadow = False
    o.visible_diffuse = False
    o.visible_glossy = False


def trim_trails(ob):
    # The source kit generates many overlapping thin ribbon segments. As in
    # the original film they stay hidden. Drop before instancing to save BVH.
    g = ob.modifiers["WET_pane"].node_group
    cut = next(n for n in g.nodes if n.bl_idname == "GeometryNodeDeleteGeometry")
    sel = cut.inputs["Selection"]
    old = sel.links[0].from_socket
    attr = g.nodes.new("GeometryNodeInputNamedAttribute")
    attr.data_type = "INT"
    attr.inputs["Name"].default_value = "wet_kind"
    track = g.nodes.new("ShaderNodeMath")
    track.operation = "COMPARE"
    g.links.new(attr.outputs["Attribute"], track.inputs[0])
    track.inputs[1].default_value = 5
    track.inputs[2].default_value = 0.1
    either = g.nodes.new("ShaderNodeMath")
    either.operation = "MAXIMUM"
    g.links.new(old, either.inputs[0])
    g.links.new(track.outputs[0], either.inputs[1])
    g.links.new(either.outputs[0], sel)


def dress(c, o, mat):
    """Paint an object, including materials assigned inside its GN modifier."""
    c.paint(o, mat)
    for mod in o.modifiers:
        if mod.type != "NODES" or mod.node_group is None:
            continue
        setters = [n for n in mod.node_group.nodes if n.bl_idname == "GeometryNodeSetMaterial"]
        if not setters:
            continue
        if mod.node_group.users > 1:
            mod.node_group = mod.node_group.copy()
        for n in mod.node_group.nodes:
            if n.bl_idname == "GeometryNodeSetMaterial":
                for link in list(n.inputs["Material"].links):
                    mod.node_group.links.remove(link)
                n.inputs["Material"].default_value = mat


def residue(mat, wiper):
    """Keep the keyed fan, but as fine concentric trickles, not a haze."""
    nt = mat.node_tree
    s = Surface.extend(nt)
    out = next(node for node in nt.nodes if node.type == "OUTPUT_MATERIAL")
    fac = nt.nodes["GLASS_fac"].outputs[0]
    coord = s.node("TexCoord")
    coord.object = wiper
    radius = s.vec("LENGTH", s.vec("MULTIPLY", coord.outputs["Object"], (1, 1, 0)))
    grain = s.node("TexNoise")
    grain.noise_dimensions = "1D"
    grain.inputs["Scale"].default_value = 210
    grain.inputs["Detail"].default_value = 2
    s.put(radius, grain.inputs["W"])
    streak = s.smooth(grain.outputs["Fac"], 0.52, 0.70)
    veil = s.emit(
        (0.085, 0.142, 0.165, 1), s.calc("MULTIPLY", fac, s.calc("MULTIPLY_ADD", streak, 0.95, 0.10))
    )
    s.put(s.add(veil, s.see((1, 1, 1, 1))), out.inputs["Surface"])
    mat.cycles.emission_sampling = "NONE"


def setup(c):
    wiper = c.obj["RIG_wiper"]
    bead = lens("Crown", 0.80)
    run = lens("Runnel", 0.68)
    spray = airborne("Bow wave", 0.95)
    mist = vapour()
    skin, c.water_dials = flow(wiper)
    s = Surface("Clear")
    transparent = s.done(s.clear)
    trim_trails(c.obj["GLASS_water"])
    c.water_motion = c.obj.get("RIG_water_motion")
    c.water_waves = []
    waves = []
    smears = set()
    for o in list(c.obj):
        n = o.name
        if n.startswith(("SHELL_camera_", "SHELL_mount_")):
            c.show(o, False)
        elif n == "DASH_top":
            c.paint(o, "rubber")
        elif n.startswith("GLASS_pools_"):
            c.paint(o, run)
            o.data.materials.append(transparent)
            for polygon in o.data.polygons:
                if polygon.normal.z < -0.80:
                    polygon.material_index = 1
        elif n.startswith("GLASS_blade_smear_"):
            # Keep the original angular velocity keys and ragged fan.
            mat = o.data.materials[0]
            if mat.name not in smears:
                smears.add(mat.name)
                residue(mat, wiper)
        elif n.startswith("GLASS_water_cap_"):
            # The flat feet of the caps lie on the glass. Only their
            # optically curved outer surfaces bend the studio.
            o.data.materials.clear()
            o.data.materials.append(bead)
            o.data.materials.append(transparent)
            o.data.polygons[-1].material_index = 1
        elif n == "GLASS_water_skin":
            o.data.materials[0] = skin
            o.data.materials[1] = transparent
        elif n == "GLASS_water_runs":
            c.paint(o, run)
        elif n == "GLASS_water":
            c.show(o)
        elif n.startswith("GLASS_blade_water_"):
            c.paint(o, run)
        elif n == "GLASS_wiper":
            for idx, key in enumerate(("mid", "metal", "rubber", "dark")):
                o.data.materials[idx] = c.mat[key]
        elif n in ("GLASS_frit", "GLASS_sealant", "GLASS_scuttle", "GLASS_seal"):
            c.paint(o, "rubber")
        elif n.startswith("GLASS_"):
            c.show(o, False)
        elif n.startswith("RAIN_wave_"):
            keep = c.water_motion is not None and n in (
                "RAIN_wave_L",
                "RAIN_wave_R",
                "RAIN_wave_L_sheet",
                "RAIN_wave_R_sheet",
                "RAIN_wave_L_mist",
                "RAIN_wave_R_mist",
            )
            c.show(o, keep)
            if keep:
                if n.endswith("_sheet"):
                    dress(c, o, spray)
                elif n.endswith("_mist"):
                    dress(c, o, mist)
                o.visible_shadow = False
                waves.append(o)
        elif n in ("RAIN_wash_drop", "RAIN_tongue"):
            # Instancing prototypes keep their own render visibility.
            c.paint(o, spray)
        elif n == "RAIN_puff":
            c.paint(o, mist)
        elif n.startswith("RAIN_"):
            c.show(o, False)
    # A sheet parented to its wave already follows it into car space.
    for o in waves:
        parent = o.parent
        while parent is not None and parent not in waves:
            parent = parent.parent
        if parent is None:
            c.water_waves.append((o, o.matrix_world.copy()))
    background()
    for ob in waves:
        if ob.name.endswith("_sheet"):
            c.show(ob, False)
    bpy.context.scene.cycles.transparent_max_bounces = 40
    c.cam.data.dof.use_dof = False
    film.setup(c)
    roll.setup(c)
    flight.setup(c, airborne)


def blade_rate(o, f):
    """Signed blade speed in radians per frame from its keys; positive turns
    the blade towards its local -x. A pure function of the source frame."""
    action = o.animation_data.action if o.animation_data else None
    curves = list(getattr(action, "fcurves", ())) if action else []
    quat = o.rotation_mode == "QUATERNION"
    path = "rotation_quaternion" if quat else "rotation_euler"
    keyed = {k.array_index: k for k in curves if k.data_path == path}
    if keyed and o.rotation_mode != "AXIS_ANGLE":

        def pose(t):
            rest = getattr(o, path)
            v = [keyed[i].evaluate(t) if i in keyed else rest[i] for i in range(len(rest))]
            return (Quaternion(v).normalized() if quat else Euler(v, o.rotation_mode)).to_matrix()

        d = 0.08
        turn = pose(f - d).transposed() @ pose(f + d)
        return math.atan2(turn[1][0], turn[0][0]) / (2 * d)
    return 0.1 if 581 < f < 601 or f > 620.6 else -0.1


def update(c, u, f):
    # A wide look over both hands, then a restrained slide forward. The
    # header, pillars and scuttle stay near the frame edge so that the front
    # and the blade are always read against the whole windscreen.
    ease = u * u * (3 - 2 * u)
    v = 0.28 * u + 0.72 * ease
    dt = (f - 1) / 24 - IMPACT
    kick = 0.010 * math.exp(-max(0, dt) * 8) * math.sin(max(0, dt) * 29)
    turn = min(1.0, max(0.0, (u - 0.64) / 0.36))
    turn = turn * turn * (3.0 - 2.0 * turn)
    start = (1.0 - min(1.0, u / 0.42)) ** 2
    eye = (
        -0.443 + 0.270 * v - 0.064 * start,
        -0.175 + 0.083 * v + 0.062 * turn + 0.033 * start,
        1.125 - 0.065 * v + kick - 0.010 * turn,
    )
    target = (0.555, 0.068 - 0.133 * v + 0.120 * turn + 0.045 * start, 1.010 + 0.092 * v - 0.022 * turn)
    c.aim(eye, target, lens=23.4 + 0.50 * v, roll=0.024 - 0.045 * v + kick * 0.45)

    time, lead, push = c.water_dials
    rate = blade_rate(c.obj["RIG_wiper"], f)
    time.default_value = dt
    lead.default_value = -1.0 if rate > 0 else 1.0
    push.default_value = min(1.0, abs(rate) / 0.035)

    if c.water_waves:
        inverse = c.water_motion.matrix_world.inverted_safe()
        for ob, m in c.water_waves:
            ob.matrix_world = inverse @ m

    film.update(c, u, f)
    roll.update(c, u, f)
    flight.update(c, u, f)
