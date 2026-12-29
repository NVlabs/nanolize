from math import exp
from stage import ball, cos, empty, line, mat, mesh, pi, sin, tau
from random import Random


def mm(v):
    return tuple(0.001 * x for x in v)


def fade(x):
    return min(max(x, 0.0), 1.0)


def gauss(t):
    return exp(-t * t)


def loft(label, rows, m, root, shape=None, N=96, steps=3):
    table = [rows[0], *rows, rows[-1]]
    rings = []
    for i in range(1, len(table) - 2):
        for j in range(steps):
            t = j / steps
            rings.append(
                tuple(
                    b
                    + 0.5
                    * t
                    * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * b - 3 * c + d - a)))
                    for a, b, c, d in zip(*table[i - 1 : i + 3])
                )
            )
    rings.append(rows[-1])
    v = []
    f = []
    for k, (z, cx, rx, ry) in enumerate(rings):
        for i in range(N):
            a = tau * i / N
            x = cx + rx * cos(a)
            y = ry * sin(a)
            v.append(mm(shape(x, y, z, a) if shape else (x, y, z)))
            if k:
                b = N * (k - 1)
                u = b + i
                w = b + (i + 1) % N
                f.append((u, w, w + N, u + N))
    f.extend([tuple(range(N))[::-1], tuple(range(len(v) - N, len(v)))])
    return mesh(label, v, f, m, root, True)


def surface(m, scale, height, distance):
    nt = m.node_tree
    link = nt.links.new
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = 3.0
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Distance"].default_value = distance
    b.inputs["Strength"].default_value = height
    link(n.outputs["Fac"], b.inputs["Height"])
    link(b.outputs[0], nt.nodes["Principled BSDF"].inputs["Normal"])
    return m


def head(name, p, parent=None, crew=False):
    h = empty(name, p, parent)
    skin = surface(
        mat("Warm skin", (0.22, 0.098, 0.054) if crew else (0.087, 0.041, 0.024), 0.55),
        95,
        0.18,
        0.00044,
    )
    root = mat("Whisker", (0.047, 0.016, 0.008), 0.59)
    dark = mat("Espresso", (0.008, 0.004, 0.0025), 0.66)
    hair = surface(mat("Chestnut", (0.023, 0.011, 0.006), 0.63), 72, 0.22, 0.0012)
    bronze = mat("Old nickel", (0.125, 0.097, 0.066), 0.32, 0.83)
    fabric = surface(mat("Worsted", (0.013, 0.026, 0.042), 0.69), 164, 0.27, 0.001)
    # The sagittal profile is a single surface, including the nasal bridge, philtrum and lips.
    rows = [
        (-101, 62, 3, 6),
        (-98, 61, 21, 23),
        (-93, 49, 40, 34),
        (-87, 39, 54, 42),
        (-80, 30, 64, 47),
        (-71, 22, 69, 53),
        (-64, 16, 77, 56),
        (-60, 12, 82, 58),
        (-56, 9, 84, 60),
        (-52, 5, 91, 61),
        (-48, 2, 93, 63),
        (-41, -1, 94, 65),
        (-36, -3, 94, 66),
        (-30, -4, 96, 68),
        (-24, -5, 98, 69),
        (-18, -5, 98, 70),
        (-10, -7, 100, 72),
        (-3, -7, 99, 73),
        (6, -8, 98, 75),
        (13, -8, 99, 76),
        (21, -8, 101, 77),
        (29, -8, 102, 78),
        (39, -9, 101, 78),
        (50, -9, 100, 78),
        (70, -10, 94, 74),
        (90, -10, 80, 64),
        (105, -10, 60, 45),
        (115, -12, 38, 30),
        (119, -12, 14, 12),
        (120, -12, 2, 2),
    ]

    def shaped(x, y, z, a):
        q = abs(y)
        face = fade((cos(a) - 0.15) * 2)
        nose = 25 * gauss((z + 17) / 13) + 10 * gauss((z - 1) / 19)
        nose *= 1 - 0.77 * gauss((z + 31) / 5)
        dx = nose * gauss(q / (9 + 5 * gauss((z + 21) / 10))) + 8 * gauss((q - 11) / 6) * gauss(
            (z + 25) / 5
        )
        dx += -8 * gauss((q - 31) / 18) * gauss((z - 5) / 13) + 4 * gauss((q - 30) / 22) * gauss(
            (z - 19) / 7
        )
        dx += 5 * gauss((q - 41) / 17) * gauss((z + 16) / 13) - 5 * gauss((q - 46) / 13) * gauss(
            (z + 49) / 17
        )
        dx += 3 * gauss(q / 27) * (gauss((z + 51) / 3) + gauss((z + 59) / 3)) - 5 * gauss(
            (z + 55) / 1.9
        ) * gauss(q / 29)
        return (x + face * dx, y, z + gauss((z + 82) / 20) * fade((-cos(a) + 0.4) * 0.7) * 11)

    loft("Profile", rows, skin, h, shaped, 160, 4)
    rng = Random(47)

    def curve(tag, path, r, m):
        return line(tag, [mm(q) for q in path], r * 0.001, m, h)

    for s in (-1, 1):
        ball("Concha", mm((0, s * 73, -10)), mm((15, 9, 29)), skin, h)
        ball("Ear hollow", mm((2, s * 81, -9)), mm((9, 2, 17)), root, h)
        curve(
            "Helix",
            [
                (12, s * 79, 1),
                (8, s * 81, 13),
                (-2, s * 82, 17),
                (-10, s * 82, 13),
                (-14, s * 83, 5),
                (-12, s * 82, -16),
                (-6, s * 80, -30),
                (2, s * 79, -34),
            ],
            2.2,
            skin,
        )
        curve(
            "Fold",
            [(6, s * 82, -20), (-3, s * 83, -10), (-6, s * 83, 2), (1, s * 83, 7)],
            2.1,
            skin,
        )
        ball("Ala", mm((99, s * 11, -24)), mm((7, 6, 5)), skin, h)
        ball("Naris", mm((102, s * 9, -28)), mm((3, 4, 2)), dark, h)
        # Shadowed lid slit and swept brows
        curve(
            "Lid",
            [(82, s * 19, 4), (81, s * 27, 6), (79, s * 32, 6), (75, s * 38, 5), (70, s * 45, 4)],
            1.45,
            root,
        )
        curve(
            "Brow",
            [
                (94, s * 14, 17),
                (91, s * 24, 21),
                (86, s * 34, 22),
                (79, s * 43, 21),
                (70, s * 51, 17),
            ],
            2.8,
            hair,
        )
        ball("Temple", mm((21, 69 * s, 22)), mm((20, 9, 31)), hair, h)
    curve(
        "Lip seam",
        [(91 - 10 * (i / 27) ** 2, i, -55 + 0.0018 * i * i) for i in range(-27, 28, 2)],
        0.83,
        root,
    )

    def surface_hair(t, a):
        front = fade((cos(a) + 0.4) / 1.4)
        start = -0.56 + 1.30 * front - 0.25 * gauss((abs(a) - 1.17) / 0.14) + 0.065 * sin(4 * a)
        lat = start + t * (pi / 2 - start)
        d = 1 + 0.015 * sin(38 * a + 13 * t) + 0.013 * cos(22 * a + 11 * t)
        return (
            -10 + 109 * cos(a) * cos(lat) * d,
            85 * sin(a) * cos(lat) * d,
            13 + 115 * sin(lat) + 4 * cos(a),
        )

    v = []
    faces = []
    N = 160
    for j in range(25):
        for i in range(N):
            a = tau * i / N - pi
            v.append(mm(surface_hair(j / 24, a)))
            if j:
                b = (j - 1) * N
                u = b + i
                w = b + (i + 1) % N
                faces.append((u, w, w + N, u + N))
    mesh("Combed hair", v, faces, hair, h, True)
    for j in range(330 if not crew else 110):
        a = rng.uniform(-pi, pi)
        t0 = rng.uniform(-0.035, 0.26)
        curve(
            "Locks",
            [surface_hair(t0 + 0.55 * i / 9, a + 0.42 * (i / 9) ** 1.4) for i in range(10)],
            rng.uniform(0.23, 1.1),
            hair if j % 3 else root,
        )
    if crew:
        loft(
            "Cap band",
            [(40, -7, 108, 84), (44, -7, 110, 86), (65, -7, 109, 85), (71, -7, 106, 83)],
            fabric,
            h,
        )
        loft(
            "Crown",
            [
                (65, -5, 110, 86),
                (81, -11, 131, 105),
                (95, -15, 134, 107),
                (111, -10, 125, 98),
                (125, 1, 100, 74),
                (133, 10, 58, 40),
                (135, 10, 1, 1),
            ],
            fabric,
            h,
            lambda x, y, z, a: (x, y, z + sin(a + 0.5) * 5 + cos(5 * a) * 3),
        )
        bill = ball("Visor", mm((83, 0, 36)), mm((86, 83, 6)), dark, h)
        bill.rotation_euler.y = 0.22
        curve(
            "Cap cord",
            [
                (109 * cos(a) - 5, 87 * sin(a), 51 + 3 * sin(a) ** 2)
                for a in [i / 20 for i in range(-28, 29)]
            ],
            1.6,
            bronze,
        )
        for s in [-1, 1]:
            ball("Stud", mm((16, 86 * s, 55)), mm((6, 2, 6)), bronze, h)
    else:
        for s in (-1, 1):
            curve(
                "Wire rim",
                [
                    (104 - 7 * sin(t), s * (34 + 27 * cos(t)), 5 + 22 * sin(t))
                    for t in [tau * i / 48 for i in range(49)]
                ],
                1.22,
                bronze,
            )
            curve(
                "Earpiece",
                [
                    (104, s * 61, 7),
                    (77, s * 70, 10),
                    (25, s * 78, 13),
                    (0, s * 79, 13),
                    (-10, s * 78, 5),
                ],
                1.55,
                bronze,
            )
        curve("Bridge", [(105, -9, 9), (105, 0, 14), (105, 9, 9)], 1.35, bronze)
    return h
