"""Mesh shaders for the S1 camera in linear Rec.709. The road lattice uses the course's metric s, d coordinates."""

import bpy
import mesh_helpers as m


def c(r, g, b):
    return tuple((x / 255 / 12.92 if x <= 10 else ((x / 255 + 0.055) / 1.055) ** 2.4) for x in (r, g, b))


def make_group(role, width):
    g = bpy.data.node_groups.new("RallyBlue_" + role, "ShaderNodeTree")
    g.interface.new_socket(name="Shader", in_out="OUTPUT", socket_type="NodeSocketShader")

    def obj(kind, **kw):
        return m.new(g, "ShaderNode" + kind, kind, **kw)

    def mm(op, a, b=None):
        return m.math(g, op, a, b)

    def mul(a, b):
        return mm("MULTIPLY", a, b)

    def add(a, b):
        return mm("ADD", a, b)

    def mix(t, a, b):
        return m.colour(g, t, a, b)

    def ramp(x, a, b, p=0.0, q=1.0):
        return m.ramp(g, x, a, b, p, q)

    def xyz(v):
        n = obj("SeparateXYZ")
        g.links.new(v, n.inputs[0])
        return n.outputs

    def show(v):
        n = obj("Emission")
        g.links.new(v, n.inputs[0])
        end = m.new(g, "NodeGroupOutput", "out")
        g.links.new(n.outputs[0], end.inputs[0])
        return g

    geo = obj("NewGeometry")
    distance = obj("CameraData").outputs["View Distance"]
    nx, ny, nz = xyz(geo.outputs["Normal"])
    sky = c(112, 155, 187)
    if role == "road":
        u, v, z = xyz(obj("TexCoord").outputs["UV"])
        # Set the spacing on the curved asphalt itself; the shared UVs are measured in metres.
        pitch = 0.134

        def edge(x):
            t = mm("ABSOLUTE", mm("SUBTRACT", mm("FRACT", add(mul(x, 1 / pitch), 0.5)), 0.5))
            return mul(pitch, t)

        a = edge(v)
        b = edge(add(mul(0.8660254, u), mul(0.5, v)))
        d = edge(add(mul(0.8660254, u), mul(-0.5, v)))
        val = mm("MINIMUM", a, mul(0.66, mm("MINIMUM", b, d)))
        edgewidth = ramp(distance, 3.0, 17.0, 0.00295, 0.0090)
        dist = mm("DIVIDE", val, edgewidth)
        coverage = ramp(dist, 0.5, 1.35, 1.0, 0.0)
        shade = mix(coverage, c(26, 48, 64), c(116, 185, 213))
        shade = mix(ramp(distance, 3.65, 16.3), shade, c(78, 132, 158))
        return show(mix(ramp(distance, 19, 88, 0, 0.83), shade, sky))
    if role == "forest":
        illum = ramp(nz, -0.25, 1.0, 0.0, 0.75)
        soil = mix(illum, c(10, 25, 34), c(22, 44, 53))
        haze = mm("POWER", ramp(distance, 5, 109), 0.89)
        return show(mix(haze, soil, sky))
    # dark pigment, illuminated faces, steel wire, density limit, line width at 1920
    settings = {
        "cabin": ((5, 12, 23), (34, 55, 74), (75, 111, 136), 0.086, 0.80),
        "shell": ((1, 5, 11), (22, 38, 49), (63, 92, 110), 0.050, 0.64),
        "helmet": ((8, 18, 32), (53, 82, 100), (95, 132, 152), 0.078, 0.81),
        "glove": ((24, 41, 65), (71, 106, 128), (101, 141, 168), 0.064, 0.74),
        "wheel": ((9, 21, 38), (46, 69, 89), (100, 145, 171), 0.079, 0.76),
        "metal": ((7, 16, 26), (44, 71, 94), (121, 166, 199), 0.103, 0.83),
        "amber": ((68, 36, 9), (180, 108, 27), (243, 182, 85), 0.089, 0.89),
        "blade": ((2, 9, 16), (21, 38, 50), (88, 114, 132), 0.062, 0.76),
        "barrier": ((9, 22, 29), (29, 45, 58), (91, 132, 148), 0.084, 0.86),
        "ground": ((10, 25, 32), (33, 53, 67), (48, 73, 89), 0.055, 0.59),
        "cable": ((23, 43, 57), (65, 91, 109), (116, 159, 186), 0.07, 0.88),
    }
    dark, lit, line, limit, thick = settings[role]
    facing = obj("LayerWeight").outputs["Facing"]
    # Top of dash, upwards-facing controls, and glove knuckles catch the sky.
    light = (
        mul(0.82, ramp(nz, 0.02, 0.94)) if role in ("cabin", "shell") else mul(0.77, ramp(nz, -0.68, 0.83))
    )
    light = add(light, mul(0.18 if role in ("cabin", "shell") else 0.23, mm("SUBTRACT", 1.0, facing)))
    base = mix(light, c(*dark), c(*lit))
    wire = obj("Wireframe", use_pixel_size=True)
    wire.inputs[0].default_value = thick * width / 1920.0
    u, v, z = xyz(geo.outputs["Parametric"])
    edge = mm("MINIMUM", mm("MINIMUM", u, v), mm("SUBTRACT", mm("SUBTRACT", 1.0, u), v))
    strength = mul(wire.outputs[0], ramp(edge, 0.0, limit, 1.0, 0.0))
    if role in ("cabin", "shell", "helmet"):
        strength = mul(strength, add(0.55, mul(0.45, light)))
    if role == "cabin":
        linecol = mix(ramp(nz, 0.05, 0.90), c(72, 103, 128), c(109, 151, 175))
    else:
        linecol = c(*line)
    face = mix(strength, base, linecol)
    if role in ("ground", "barrier"):
        face = mix(mm("POWER", ramp(distance, 4, 95), 0.9), face, sky)
    return show(face)
