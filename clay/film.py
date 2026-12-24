"""C. Moving impact fronts over the original measured wet field, evaluated in glass space.
Spatial units are metres, thickness data are in millimetres. Independent of evaluation order."""

import bpy, numpy as np
from paths import CHANNELS


def fade(x, a, b):
    u = np.clip((x - a) / (b - a), 0.0, 1.0)
    return u * u * (3.0 - 2 * u)


def tri(q):
    return np.exp(-q * q)


def lookup(g, x, y, hermite=False):
    x = np.clip(x, 0.0, g.shape[1] - 1.001)
    y = np.clip(y, 0.0, g.shape[0] - 1.001)
    i = x.astype("i")
    j = y.astype("i")
    u = x - i
    v = y - j
    if hermite:
        u = u * u * (3.0 - 2.0 * u)
        v = v * v * (3.0 - 2.0 * v)
    if g.ndim == 3:
        u = u[..., None]
        v = v[..., None]
    return (1.0 - v) * (g[j, i] * (1.0 - u) + g[j, i + 1] * u) + v * (
        g[j + 1, i] * (1.0 - u) + g[j + 1, i + 1] * u
    )


def mat():
    m = bpy.data.materials.new("Glaze | aerated sheet")
    m.use_nodes = True
    g = m.node_tree
    g.nodes.clear()
    N = g.nodes.new
    L = g.links.new
    at = N("ShaderNodeAttribute")
    at.attribute_name = "glint"
    a = N("ShaderNodeAttribute")
    a.attribute_name = "opacity"
    clear = N("ShaderNodeBsdfTransparent")
    emit = N("ShaderNodeEmission")
    L(at.outputs["Color"], emit.inputs[0])
    mix = N("ShaderNodeMixShader")
    L(a.outputs["Fac"], mix.inputs[0])
    L(clear.outputs[0], mix.inputs[1])
    L(emit.outputs[0], mix.inputs[2])
    L(mix.outputs[0], N("ShaderNodeOutputMaterial").inputs[0])
    m.cycles.emission_sampling = "NONE"
    return m


def setup(c):
    with np.load(c.water_cache, allow_pickle=False) as d:
        c.tiles = d["skin_tiles"][:48, :, :, 0].astype("f")
        c.nx = 712
        c.ny = 395
        x, y = np.meshgrid((np.arange(c.nx) + 0.5) / c.nx, (np.arange(c.ny) + 0.5) / c.ny)
        p = d["chart_P"]
        points = lookup(p, x * (p.shape[1] - 1), y * (p.shape[0] - 1))
        c.valid = lookup(d["chart_inside"].astype(float), x * (p.shape[1] - 1), y * (p.shape[0] - 1))
        c.tx = x * (c.tiles.shape[2]) - 0.5
        c.ty = y * c.tiles.shape[1] - 0.5
        c.fxyz = points.astype("f")
    with np.load(CHANNELS, allow_pickle=False) as z:
        c.wang = z["c_wiper"].copy()
        c.time = np.arange(len(c.wang)) / float(z["rate"]) + float(z["t0"])
    e = np.arange(c.nx * c.ny).reshape(c.ny, c.nx)[:-1, :-1].ravel()
    me = bpy.data.meshes.new("Wash | moving lamella")
    me.from_pydata(
        points.reshape(-1, 3).tolist(), [], np.stack([e, e + 1, e + c.nx + 1, e + c.nx], axis=1).tolist()
    )
    me.attributes.new("glint", "FLOAT_VECTOR", "POINT")
    me.attributes.new("opacity", "FLOAT", "POINT")
    me.materials.append(mat())
    c.fluid = bpy.data.objects.new("Splash | curved glass boundary layer", me)
    c.s.collection.objects.link(c.fluid)
    c.fluid.parent = c.obj["GLASS_pane"]
    c.fluid.visible_shadow = False
    c.fluid.visible_diffuse = False
    c.fluid.visible_glossy = False
    c.field = np.random.default_rng(8532).standard_normal((512, 512)).astype("f")
    c.angles = np.arctan2(-0.06 - points[:, :, 0], 0.01707 + points[:, :, 1]).astype("f")
    c.radii = np.hypot(0.06 + points[:, :, 0], 0.01707 + points[:, :, 1]).astype("f")
    c.arr = []
    c.finger = []

    def noise(q):
        return lookup(c.field, (q * 1.2 + 114.0) % 510, np.full_like(q, 217.38), True)

    for j in range(2):
        X, Y, Z = c.fxyz.transpose(2, 0, 1)
        centre = -0.22 if j == 0 else 0.315
        # The two fans have independent launch times, crests and lateral momentum.
        t = X - centre + Y * (0.26 if j == 0 else -0.185)
        s = (
            t
            + 1.79 * j
            + 0.015 * lookup(c.field, (X * 16 + 80.5) % 510, Y * 10 + 31, True)
            + 0.005 * lookup(c.field, X * 57 + 63.4, 34 * Y + 61.2, True)
        )
        front = (
            0.059 * noise(6.74 * s)
            + 0.037 * noise(15.7 * s + 7.8)
            + 0.016 * noise(42 * s)
            + 0.008 * noise(83 * s + 21)
            + 0.003 * noise(178 * s)
        )
        acc = 0.5 * np.sqrt(0.00003 + np.sin(s * 26 + 3.0 * noise(s * 21)) ** 2)
        travel = (
            (Y - 0.024) + 0.107 * t * t + 0.30 * (np.sqrt(t * t + 0.012) - 0.1) - front * (0.81 + Y * 0.54)
        )
        c.arr.append(
            (
                np.maximum(0.0, travel)
                * (1.0 + 0.20 * Y)
                / ((8.50 + 1.89 * fade(Y, 0.27, 0.64)) if not j else 9.80)
                + 0.042 * j * (t * t)
                + 0.30 * j
                + 0.012 * (1 - j)
            ).astype("f")
        )
        c.finger.append((front - 0.043 * acc).astype("f"))
    # Studio bulbs on the water are expressed in world coordinates.
    c.plate = c.obj["GLASS_pane"]
    c.obj["GLASS_water_skin"].hide_render = True
    for ob in c.original:
        if ob.name.startswith(("GLASS_blade_smear_", "GLASS_pools_", "GLASS_water_runs")):
            ob.hide_render = True


def update(c, u, f):
    now = (f - 1) / 24
    t = now - 24.40863
    o = c.fluid
    o.hide_render = t < -0.002
    if o.hide_render:
        return

    def noise(x, y):
        return lookup(c.field, x % 509.0 + 1.0, y % 509.0 + 1.0, True)

    X, Y, Z = c.fxyz.transpose(2, 0, 1)
    a = c.angles
    r = c.radii
    theta = np.interp(now, c.time, c.wang)
    # Last sweep is evaluated from the Hermite animation's original 480 Hz channel.
    grid = np.linspace(-1.58, 1.58, 4097)
    last = np.full_like(grid, -10.0)
    k = np.searchsorted(c.time, now)
    for j in range(np.searchsorted(c.time, 24.35), k):
        ta = c.time[j]
        tb = min(now, c.time[j + 1])
        ha = c.wang[j]
        hb = c.wang[j + 1] if tb < now else theta
        if abs(hb - ha) < 1e-9:
            continue
        l, m = np.searchsorted(grid, sorted((ha, hb)))
        if m > l:
            last[l:m] = ta + (grid[l:m] - ha) * (tb - ta) / (hb - ha)
    idx = np.clip(np.rint((a + 1.58) * 4096 / 3.16).astype("i"), 0, 4096)
    passed = last[idx] - 24.40863
    age = np.maximum(0.0, t - passed)
    span = fade(r, 0.163, 0.174) * fade(r, 0.608, 0.596)
    j = min(len(c.tiles) - 2, max(0.0, f - 585.0))
    n = int(j)
    H = lookup(c.tiles[n] * (1.0 - j + n) + c.tiles[n + 1] * (j - n), c.tx, c.ty)
    # World-locked turbulent film. The initially upward velocity decays under air shear and gravity.
    life = np.zeros_like(X)
    front = np.zeros_like(X)
    roll = np.zeros_like(X)
    # Fine breakup riding up with the jets: a ragged foam lip and a few beads shed just ahead of it.
    grain = noise(150.0 * X + 170.0, 150.0 * (Y - 8.5 * t) + 200.0)
    for m, arr in enumerate(c.arr):
        d = t - arr
        fall = t - 0.30 * m
        undisturbed = fade(d, -0.003, 0.0028) * np.exp(-np.maximum(0.0, d) * 2.05)
        mask = span * fade(passed - arr, -0.004, 0.006)
        # Where a second fan arrives after a wipe it is allowed to re-flood that sector.
        sw = 1.0 - mask
        area = undisturbed * sw
        life = np.maximum(life, area)
        front += (
            (
                tri((d - 0.001 + 0.0006 * grain) / 0.0013)
                + 0.8 * tri((d + 0.0042) / 0.0021) * fade(grain, 1.05, 1.75)
            )
            * sw
            * fade(t, 0.30 * m - 0.002, 0.30 * m + 0.004)
        )
        roll += tri((d - 0.005) / 0.0047) * sw
    # Allow water from the measured film to slip back down the outer shoulder of the wiped fan.

    wobble = 0.0065 * noise(24 * X, 18 * Y + 4.0 * t) + 0.002 * noise(62 * X, 31 * Y + 6.0 * t)
    # Only where the returning stroke has passed: a lower, wider, uneven shoulder, not a drawn line.
    back = fade(passed, 0.42, 0.54)
    R = r + wobble * 0.13
    inc = tri((R - 0.601) / (0.004 + 0.0025 * back))
    side = np.sign(c.wang[k] - c.wang[k - 1])
    ahead = (a - theta) * r * side
    contact = (
        fade(t, 0.006, 0.058)
        * span
        * tri((ahead - 0.010) / 0.0062)
        * (0.89 + 0.22 * noise(62 * r + 34.0, 2.0 * a + t * 8.0))
    )
    u1 = X - 0.075 * np.sin(5 * X + 2 * Y) * np.clip(t, 0.0, 0.4) + wobble
    v1 = (
        Y
        - 0.12 * (1.0 - np.exp(-np.maximum(0, t) * 13.0))
        + 0.32 * t * t
        + 0.015 * noise(10.0 * u1, 9.0 * Y + 3 * t)
    )
    # Thin trailing fibres, a narrow water ridge on the leading side, and the collected shoulder arc.
    drape = (
        0.86 * noise(7 * u1 + 21, 6 * v1 + 83)
        + 0.38 * noise(26 * u1 + 10, 15 * v1 + 59)
        + 0.17 * noise(58 * u1 + 129, 26 * v1 + 16)
        + 0.063 * noise(114 * u1, 58 * v1)
    )
    mini = noise(166.0 * u1, 117.0 * v1 + 22.0)
    stable = fade(t, 0.08, 0.21)
    wiped = span * fade(passed, -0.004, 0.0) * (1.0 - fade(age, 0.05, 0.27))
    carry = stable * fade(H, 0.035, 0.50) * (1.0 - wiped) * fade(t, 0.299, 0.32) * fade(t, 0.367, 0.41)
    # Once the second wash loses momentum the remaining film forms tapering fingers,
    # interrupted by the rubber. Filter the macro influence of the low resolution grid
    # separately from the meniscus, so that the running beads retain sharp reflections.
    if t > 0.50:
        w = fade(t, 0.50, 0.80)
        s = H.copy()
        for shift in (6, 4, 3, 2, 1):
            for ax in [0, 1]:
                s = (2 * s + np.roll(s, shift, axis=ax) + np.roll(s, -shift, axis=ax)) * 0.25
        bend = X + 0.0045 * noise(X * 13.0 + 30, Y * 9.0 + t * 4.0) + 0.011 * np.sin(11 * Y + 6 * X + 2 * t)
        channels = noise(58 * bend + 74.0, 7.0 * Y + 3.8 * t) + 0.52 * noise(
            99.0 * bend + 133.0, 4.0 * Y + 2.2 * t
        )
        slender = fade(channels, 0.13, 1.33)
        broad = fade(noise(13 * bend + 51.0, 6.0 * Y + 2.5 * t), -0.88, 0.9)
        wet = fade(s, 0.025, 0.64)
        thinner = wet * (0.19 + 0.33 * broad + 0.78 * slender)
        # Tiny runlets at the upper margin, descending with gravity; suppress those
        # whose base has been crossed by the blade during the returning stroke.
        onset = fade(t, 0.54, 0.82) * (1.0 - fade(t, 1.20, 1.63))
        inside = fade(Y, 0.31, 0.62) * fade(Y, 0.73, 0.64)
        run = onset * inside * slender**3 * (0.32 + 0.62 * broad)
        carry = carry * (1.0 - w) + w * (thinner + run) * (1.0 - wiped)
        H = (1.0 - w) * H + w * s
        life *= 1.0 - 0.06 * w
    life = np.maximum(life * (1.0 - 0.82 * fade(t, 1.045, 1.55)), 0.31 * carry)
    lit = np.maximum(0.09, 1.0 + 0.39 * drape + 0.035 * mini)
    water = life * (0.77 + 0.48 * np.minimum(2.7, H)) * lit
    slime = (
        fade(passed, -0.018, 0.0)
        * span
        * np.exp(-age * 15.0)
        * (0.03 + 0.14 * tri((noise(355 * r, 4 * a + 31) - 1.25) * 4.0))
    )
    edge = (
        inc
        * fade(t, 0.06, 0.19)
        * fade(passed - c.arr[0], -0.001, 0.008)
        * np.exp(-age * (3.5 + 2.0 * back))
        * (1.0 - back * (0.4 + 0.2 * np.tanh(noise(19.0 * a + 60.0, 31.0 * r))))
        * (1.0 - fade(t - c.arr[1], -0.002, 0.005) * (1.0 - fade(passed - c.arr[1], -0.002, 0.005)))
    )
    mm = water + front * (1.15 + 0.79 * mini) + 0.75 * roll + 1.8 * contact + 0.53 * edge + slime
    mm *= fade(c.valid, 0.75, 0.999)
    mm = np.maximum(0.0, mm)
    # A displaced surface with moving studio reflections. Slope and view vector, not screen-space texture.
    grid = np.copy(c.fxyz)
    grid[:, :, 2] += 0.00053 + mm * 0.00140
    dy, dx = np.gradient(grid[:, :, 2], 0.002, 0.002)
    # x of increasing chart coordinate is towards camera right.
    b = c.plate.matrix_world.inverted() @ c.cam.matrix_world.translation
    ex = X - b.x
    ey = Y - b.y
    ez = grid[:, :, 2] - b.z
    mag = np.sqrt(ex * ex + ey * ey + ez * ez)
    ex /= mag
    ey /= mag
    ez /= mag
    q = 2 * (ex * dx - ey * dy + ez) / (1.0 + dx * dx + dy * dy)
    rx = ex - q * dx
    ry = ey + q * dy
    rz = ez - q

    def lobes(z):
        return 0.82 * tri((z + 0.49) / 0.074) + 0.33 * tri((z + 0.53) / 0.19) + 0.48 * tri((z + 0.12) / 0.028)

    spec = (
        lobes(ry - 0.28 * rx) + 0.59 * tri((rx + 0.27 * ry - 0.39) / 0.058) + 0.28 * tri((rz + 0.63) / 0.055)
    )
    spec *= 0.86 + 0.12 * np.tanh(drape)
    spec *= np.clip((np.hypot(dx, dy) - 0.002) * 6.5, 0.04, 1.0)
    froth = np.clip(
        (front * 0.68 + roll * 0.22 + edge * 0.29 + contact * (0.77 - 0.22 * fade(t, 0.50, 0.80)))
        * (0.72 + 0.47 * mini),
        0,
        1.35,
    )
    deep = 0.49 + 0.37 * np.tanh(1.03 * drape + 0.38 * mini + 0.2) + 0.22 * np.minimum(H, 2.0)
    bulk = deep * np.minimum(1.0, mm * 2.9)
    rgb = np.stack(
        [
            0.009 + 0.051 * bulk + 0.58 * spec + 0.66 * froth,
            0.033 + 0.194 * bulk + 1.13 * spec + 1.14 * froth,
            0.059 + 0.265 * bulk + 1.28 * spec + 1.29 * froth,
        ],
        axis=2,
    )
    alpha = np.clip(
        fade(mm, 0.025, 0.36) * (0.58 + 0.30 * fade(mm, 0.38, 1.8))
        + 0.16 * fade(mm, 0.03, 0.10)
        + 0.21 * froth
        + 0.18 * spec
        + 0.16 * contact,
        0,
        0.97,
    )
    # After the second impact, let lighter, thinning portions of the film
    # transmit the stage first, while the wiper still pushes a solid roll.
    if t > 0.42:
        tail = fade(t, 0.42, 0.79)
        drain = fade(t, 0.42, 1.06)
        shallow = fade(Y - 0.15 * X, 0.59, 0.14)
        thickness = fade(H, 0.03, 0.74)
        irregular = np.clip(0.57 + 0.22 * drape + 0.24 * thickness, 0.0, 1.0)
        swept = fade(passed, 0.35, 0.52) * span
        deposit = np.clip(contact * 1.54 + 0.19 * edge + 0.40 * slime, 0, 1)
        loss = tail * (0.21 + 0.14 * shallow + 0.18 * (1.0 - irregular)) + 0.26 * drain
        alpha *= np.clip(1.0 - loss * (1.0 - deposit) * (0.86 + 0.14 * swept), 0.18, 1.0)
        rgb *= 1.0 - (0.14 * tail * (1.0 - irregular) + 0.15 * drain * (1.0 - deposit))[:, :, None]
    me = o.data
    me.vertices.foreach_set("co", grid.astype("f").ravel())
    me.attributes["opacity"].data.foreach_set("value", alpha.astype("f").ravel())
    me.attributes["glint"].data.foreach_set("vector", rgb.astype("f").ravel())
    me.update()
